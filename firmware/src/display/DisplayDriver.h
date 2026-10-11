#pragma once
#include <Arduino.h>

// Hardware abstraction for the e-paper panel.
//
// The server delivers a ready-to-show frame in the panel's native orientation:
//   mono:     1 bit per pixel, MSB first, bit set = white, rows padded to 8 px
//   spectra6: 4 bits per pixel (high nibble first), Waveshare colour codes
// A driver only has to push these bytes to the controller: no text layout,
// fonts or image decoding happen on the device.
class DisplayDriver {
 public:
  virtual ~DisplayDriver() = default;
  virtual const char* name() const = 0;
  virtual uint16_t width() const = 0;
  virtual uint16_t height() const = 0;
  virtual const char* colorMode() const = 0;  // must match the server profile
  virtual bool begin() = 0;                    // power up controller
  virtual bool show(const uint8_t* frame, size_t length) = 0;  // full refresh
  virtual void sleep() = 0;                    // deep-sleep the panel (keeps image)
};

// Selected at build time once hardware is chosen (see HARDWARE.md).
DisplayDriver& createDisplayDriver();
