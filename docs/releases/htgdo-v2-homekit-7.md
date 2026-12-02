# HTGDO-v2 HomeKit release candidate 7

`htgdo-v2-homekit-7` is the unified HomeKit firmware candidate for HTGDO-v2.2
and HTGDO-v2.5 ESP32 boards. Apple Home reports the model as `HTGDO-v2` and
the hardware revision as `2`. The firmware identity remains
`htgdo.homekit.v2.esp32`, which preserves the direct OTA path from
`htgdo-v2-homekit-5`. Release 5 remains the stable release during candidate
validation.

## Changes carried forward from prerelease 6

- Security+ opener messages provide obstruction status until an optional GPIO4
  sensor produces valid pulses. The sensor then takes priority until restart.
- Motion appears in Apple Home when the opener's motion sensor is first
  discovered and remains available after a restart.
- Reliability fixes improve Security+ communication, web OTA and interrupted
  upload recovery, and live log streaming over Server-Sent Events (SSE).

## Hardware validation

- Earlier builds in the prerelease 6 line were exercised on both board
  revisions with Security+ 2.0, including basic door control and obstruction
  reporting. The prior hardware tests also covered Wi-Fi setup, Apple Home
  pairing, and OTA from release 5 with settings and pairing retained.
- Before promotion, repeat USB installation and Improv identification, OTA from
  release 5, and basic Apple Home checks using the exact release 7 assets.
  Security+ 1.0 opener testing also remains on the release checklist.
