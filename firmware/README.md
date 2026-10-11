# INK Calendar firmware (ESP32-S3)

Architecture skeleton for the e-ink client. It implements the complete wake cycle
against the server API; only the panel driver is a placeholder (`NullDisplay`)
until the hardware is chosen. See `../HARDWARE.md` and `../API.md`.

```
src/
  main.cpp                 wake cycle / state machine
  Config.h                 timeouts and retry policy (no credentials)
  net/NetworkManager       Wi-Fi on/off
  api/ApiClient            manifest, raw image download, status report
  display/DisplayDriver.h  panel abstraction (+ NullDisplay placeholder)
  power/PowerManager       deep sleep, bounded backoff, battery sensing
  storage/ConfigStore      NVS configuration + last drawn image version
```

## Build & flash

```bash
pip install platformio
cd firmware
pio run -t upload && pio device monitor
```

## Provisioning (no credentials in source)

On first boot (or press a key within 2 s after reset) a serial console opens:

```
set ssid MyWifi
set pass ********
set server http://192.168.1.10:8000
set id 1
set token ink_xxxxxxxx      # shown once when the device is added under Display → Apparaten
show
run
```

Values are stored in NVS. A captive-portal/BLE setup flow can replace this later.

## Behaviour

- Total awake time is a few seconds when the image is unchanged (manifest only).
- Image version unchanged and no refresh requested → no download, no panel refresh.
- Wi-Fi is switched off before the slow panel refresh.
- Failures keep the previous image and retry after 5 min, 10 min, 20 min, … max 6 h.
- The server returns `sleep_seconds` until the next scheduled refresh (DST-aware),
  so the device needs no RTC or NTP.

## OTA (later)

Reserve a dual-OTA partition table and add an optional `firmware` field to the
manifest. Only download when the battery is above a threshold. Not implemented
yet, so the current firmware stays simple and reliable.
