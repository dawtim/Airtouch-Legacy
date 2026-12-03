from __future__ import annotations
from datetime import timedelta
import logging
import asyncio
import time
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from .spill import allocate, parse_groups
_LOGGER = logging.getLogger(__name__)

class AirTouchCoordinator(DataUpdateCoordinator):
    def __init__(self, hass, client, options=None):
        options = options or {}
        super().__init__(hass, _LOGGER, name='AirTouch', update_interval=timedelta(seconds=options.get('poll',60)))
        self.client = client
        self.command_lock = asyncio.Lock()
        self.groups = parse_groups(options.get('systems','[]')) if options.get('spill_enabled',False) else []
        self.travel = options.get('travel',15)
        self.delay = options.get('reduction_delay',30)
        self.requested = None
        self.last = None
        self.reduce_after = 0

    def _observe(self,state):
        actual = [z['damper'] for z in state['zones']]
        if self.requested is None:
            self.requested = actual.copy()
        elif self.last is not None:
            for i,v in enumerate(actual):
                if v != self.last[i]:
                    self.requested[i] = v
                    self.reduce_after = time.monotonic()+self.delay
        self.last = actual
        return actual

    async def _apply(self,state, explicit=None):
        actual = self._observe(state)
        if explicit is not None:
            self.requested[explicit[0]] = explicit[1]
            self.reduce_after = time.monotonic()+self.delay
        target = allocate(self.requested,self.groups)
        # Only control configured spill zones plus the explicitly requested zone.
        managed = {z-1 for g in self.groups for z in g['spill']}
        if explicit is not None:
            managed.add(explicit[0])
        # Non-spill manual changes are never overwritten by polling.
        for i in range(6):
            if i not in managed:
                target[i] = actual[i]
        opened = False
        for i in sorted(managed):
            if target[i] > actual[i]:
                state = await self.hass.async_add_executor_job(self.client.set_damper_absolute,i,target[i])
                self.last = actual.copy()
                self.last[i] = state['zones'][i]['damper']
                if any(state['zones'][j]['damper'] != actual[j] for j in range(6) if j != i):
                    raise ValueError('Concurrent manual change; reassess on next poll')
                actual = self.last.copy()
                opened = True
        if opened:
            self.reduce_after = max(self.reduce_after,time.monotonic()+self.delay)
            if explicit is not None and target[explicit[0]] < actual[explicit[0]]:
                await asyncio.sleep(self.travel)
        for i in sorted(managed):
            if target[i] >= actual[i]:
                continue
            if (explicit is None or i != explicit[0]) and time.monotonic() < self.reduce_after:
                continue
            fresh = await self.hass.async_add_executor_job(self.client.fetch_state)
            if [z['damper'] for z in fresh['zones']] != actual:
                raise ValueError('Concurrent manual change; reduction cancelled')
            state = await self.hass.async_add_executor_job(self.client.set_damper_absolute,i,target[i])
            self.last = actual.copy()
            self.last[i] = state['zones'][i]['damper']
            if any(state['zones'][j]['damper'] != actual[j] for j in range(6) if j != i):
                raise ValueError('Concurrent manual change; reassess on next poll')
            actual = self.last.copy()
        return state

    async def async_set_damper(self,zone,target):
        async with self.command_lock:
            if not self.groups:
                state = await self.hass.async_add_executor_job(self.client.set_damper_absolute,zone,target)
            else:
                state = await self.hass.async_add_executor_job(self.client.fetch_state)
                state = await self._apply(state,(zone,target))
            self.async_set_updated_data(state)

    async def _async_update_data(self):
        try:
            async with self.command_lock:
                state = await self.hass.async_add_executor_job(self.client.fetch_state)
                if self.groups:
                    state = await self._apply(state)
                return state
        except Exception as err:
            raise UpdateFailed(f'Error communicating or allocating spill: {err}') from err
