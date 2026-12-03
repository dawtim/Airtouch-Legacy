from __future__ import annotations

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from .spill import parse_groups

from .airtouch_discovery import discover_controller
from .const import DOMAIN, DEFAULT_PORT


class AirTouchConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return AirTouchOptionsFlow()

    async def async_step_user(self, user_input=None):
        errors = {}

        if user_input is not None:
            host = (user_input.get("host") or "").strip()
            port = int(user_input.get("port", DEFAULT_PORT))
            auto_discover = bool(user_input.get("auto_discover", False))

            if auto_discover and not host:
                discovered = await self.hass.async_add_executor_job(discover_controller)
                if discovered:
                    host = discovered["host"]
                else:
                    errors["base"] = "cannot_connect"

            if host:
                await self.async_set_unique_id(f"{host}:{port}")
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=f"AirTouch {host}:{port}",
                    data={"host": host, "port": port},
                )

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Optional("host", default=""): str,
                    vol.Required("port", default=DEFAULT_PORT): int,
                    vol.Required("auto_discover", default=True): bool,
                }
            ),
            errors=errors,
        )


class AirTouchOptionsFlow(config_entries.OptionsFlow):
    async def async_step_init(self, user_input=None):
        errors = {}
        if user_input is not None:
            try:
                groups = parse_groups(user_input['systems'])
                if user_input['spill_enabled'] and not groups:
                    raise ValueError('No systems configured')
            except (ValueError, TypeError, KeyError, AttributeError):
                errors['systems'] = 'invalid_systems'
            else:
                return self.async_create_entry(title='', data=user_input)
        old = user_input or self.config_entry.options
        return self.async_show_form(step_id='init', data_schema=vol.Schema({
            vol.Required('spill_enabled', default=old.get('spill_enabled',False)): bool,
            vol.Required('systems', default=old.get('systems','[]')): str,
            vol.Required('poll', default=old.get('poll',60)): vol.All(vol.Coerce(int),vol.Range(min=5,max=300)),
            vol.Required('travel', default=old.get('travel',15)): vol.All(vol.Coerce(int),vol.Range(min=1,max=120)),
            vol.Required('reduction_delay', default=old.get('reduction_delay',30)): vol.All(vol.Coerce(int),vol.Range(min=0,max=600)),
        }), errors=errors)
