# AirTouch Legacy

HACS-compatible Home Assistant integration for legacy Polyaire AirTouch / ZoneTouch controllers.

## v2.6.2 damper-only build

This build removes zone switches entirely and keeps only the working damper logic.

Included:
- TCP control on port `8899`
- UDP discovery on `48899`
- 6 non-optimistic damper controls
- live damper readback from the controller frame

Not included:
- zone switches
- climate entity
- temperature sensors

## Entities created

- `number.airtouch_zone_1_damper`
- `number.airtouch_zone_2_damper`
- `number.airtouch_zone_3_damper`
- `number.airtouch_zone_4_damper`
- `number.airtouch_zone_5_damper`
- `number.airtouch_zone_6_damper`

## Live frame parsing used in this build

Based on the live diagnostic frame:

- damper bytes: `309..314`

Damper values are interpreted as raw steps `0..10` and displayed as percentages `0..100`.

## Installation

1. Remove the old AirTouch integration entry
2. Replace the old `custom_components/airtouch_legacy` folder with this one
3. Restart Home Assistant
4. Add **AirTouch Legacy** again

## Note

This build intentionally removes the zone switch write path because it was not validated.

## v2.7.0 stability build (hardware testing pending)
- Existing entity names and IDs preserved; rename in Home Assistant if desired.
- Poll every 60 seconds; serialize polling and commands; read current state before writing.
- Verify each relative step, stop on unexpected readback; never replay a write after failure.
- Retry read-only requests once; reject missing header and out-of-range damper bytes.
- No incoming checksum validation: frame format remains unverified.
- Zone mapping: 1 Living/Dining, 2 Entry, 3 Theatre, 4 Master Bedroom, 5 Master Ensuite, 6 Office.
- System 1: 1/4/5; System 2: 2/3/6 (inferred). No automatic airflow control.
- Upgrade: back up existing folder, replace files, restart HA. Keep existing config entry and entity IDs. Roll back by restoring backup and restarting.
- Test one 10% step first; each step may take ~1.7 seconds. Manual changes can still race with commands; no protocol-level atomicity.

## v2.8.0 experimental supplementary spill management
Disabled by default. Six protocol-validated zones only. Existing entity IDs retained; rename through HA. Configure via integration options. Systems JSON is a list of objects with `weights` (zone number strings mapped to calibrated capacity), `minimum` (same units), and `spill` (ordered zone numbers). Example ONLY, not commissioned values:

```json
[{"weights":{"1":60,"4":30,"5":10},"minimum":35,"spill":[1]},{"weights":{"2":30,"3":40,"6":30},"minimum":35,"spill":[3]}]
```

Weights are a linear approximation, not measured airflow. A spill can close to zero if other requested openings meet the target. If configured spill capacity is insufficient, the allocation raises an error and refuses the requested change; it does not shut down the AC. Native protection must remain independent. This experimental version applies protection even when AC is off; no climate-state link yet. Polling detects wall changes only at intervals, and cannot distinguish a manual request equal to the current forced position. Requested positions are in memory only and initialized from controller readback on restart. Automatic reductions wait for the configured delay and next poll. No zone on/off writes; zero is a damper request, not verified physical closure. A failed command may leave partial changes; inspect the controller. Do not use as a safety interlock. Existing 60-second default polling retained; configure as appropriate. Test with AC off first. No live hardware or HA runtime testing performed. GitHub documentation URL in manifest remains a placeholder until repository is created.
