# Hardware

> **Status:** hardware is not finalized. The server side is complete and tested
> with simulated panels. The firmware (`firmware/`) implements the full network
> and power cycle with a placeholder display driver. No pinouts or vendor
> drivers are assumed.

## Target setup

- **MCU:** ESP32-S3 (Wi-Fi, deep sleep ≈ 10–20 µA on good boards, PSRAM recommended).
- **Panel:** 7.5″/7.3″, 800×480, mounted in the glass of an interior bathroom
  door and read from about 0.5–1.5 m.
- **Power:** single-cell Li-ion/LiPo; one refresh per day by default.

## Supported display profiles

| Profile | Resolution | Colours | Payload | Size | Verified |
|---|---|---|---|---|---|
| `TRMNL_OG` | 800×480 | black/white | 1 bpp, MSB first, bit set = white | 48,000 B | no |
| `WAVESHARE_7_3_SPECTRA6` | 800×480 | black, white, red, yellow, blue, green | 4 bpp, Waveshare codes 0/1/2/3/5/6 | 192,000 B | no |

"Verified" means tested on a physical panel; both are pending. Things to
confirm during integration:

- **Bit polarity and byte order** for the mono controller (invert in the driver
  if the panel expects bit set = black).
- **Spectra 6 colour codes**: taken from Waveshare's `EPD_7IN3E` example
  driver. Adjust `Spectra6Adapter.codes` in `backend/app/rendering/adapters.py`
  if they differ.
- **Native orientation and mounting**: portrait layouts are rotated −90°
  server-side. If the panel is mounted the other way, rotate in the driver or
  add a 180° option to the profile.

The server never sends anything that requires layout, fonts or decoding on the
device. The raw payload maps 1:1 onto the controller's frame buffer.

## Memory

| Panel | Frame | Fits in |
|---|---|---|
| Mono 800×480 | 48 kB | internal SRAM |
| Spectra 6 800×480 | 192 kB | PSRAM (recommended), or stream in chunks to the controller |

The firmware uses `ps_malloc` with a fallback to `malloc`. For boards without
PSRAM and a colour panel, stream the HTTP body straight into the controller
row by row (most controllers accept sequential writes).

## Power budget (estimate, to be measured)

| Phase | Duration | Current |
|---|---|---|
| Wake, Wi-Fi connect, manifest (unchanged image) | ~2–4 s | ~100 mA |
| + download 48–192 kB | +0.5–2 s | ~120 mA |
| Panel refresh (Wi-Fi already off) | 3–4 s mono / ~15–20 s Spectra 6 | 20–40 mA |
| Deep sleep | rest of the day | 10–20 µA (board-dependent) |

At one refresh per day this comes to well under 1 mAh/day plus sleep current,
so battery life is dominated by sleep current and self-discharge. **Choose a
board with a low-quiescent regulator and a switchable battery divider.**
Keep the refresh interval at 1× per day unless needed.

## Firmware integration checklist (later phase)

1. Choose panel + driver board; note SPI pins, BUSY/RST/DC/CS, panel power switch.
2. Implement `DisplayDriver` for the panel (`firmware/src/display/`), selected
   with a build flag (`-DINK_DISPLAY_SELECTED -DINK_DISPLAY_<MODEL>`).
3. Confirm bit polarity, colour codes and rotation with the simulator's
   *Exacte pixels* PNG (`/api/device/{id}/image?format=png`) as reference.
4. Battery: wire a divider (switched off during sleep) and set
   `-DINK_BATTERY_ADC_PIN=<pin> -DINK_BATTERY_DIVIDER=<ratio>`.
5. Measure deep-sleep current; disable LEDs, USB-serial chips and the panel's
   power rail during sleep.
6. Mark the profile `verified=True` in `backend/app/rendering/profiles.py`.

## Adding a new panel profile

1. Add a `DisplayProfile` in `backend/app/rendering/profiles.py` (resolution,
   `color_mode`, adapter key).
2. If the colour capability or byte format is new, add an adapter class in
   `adapters.py` with `quantize`, `preview`, `encode` and `to_png_image`.
3. Layouts are resolution-independent in principle (geometry lives in
   `variants.py`), but a new resolution needs its own frame/density metrics.
   The 800×480 metrics are the reference.
4. Add a test in `tests/test_rendering.py` for the payload size and encoding.
