// Placeholder driver used until the physical panel is selected.
// It validates the frame and logs a checksum, which allows the full
// network/sleep cycle to be tested on a bare ESP32-S3 dev board.
//
// To add a real panel: implement DisplayDriver in a new file (e.g.
// TrmnlOgDisplay.cpp wrapping the vendor driver), guard it with a build flag
// such as -DINK_DISPLAY_TRMNL_OG, and return it from createDisplayDriver().

#include "DisplayDriver.h"

#ifndef INK_DISPLAY_SELECTED

class NullDisplay : public DisplayDriver {
 public:
  const char* name() const override { return "null"; }
  uint16_t width() const override { return 800; }
  uint16_t height() const override { return 480; }
  const char* colorMode() const override { return "mono"; }
  bool begin() override { return true; }
  bool show(const uint8_t* frame, size_t length) override {
    uint32_t sum = 0;
    for (size_t i = 0; i < length; i++) sum = (sum * 31) + frame[i];
    Serial.printf("[display] null driver: %u bytes, checksum %08lx\n", (unsigned)length, (unsigned long)sum);
    return true;
  }
  void sleep() override {}
};

DisplayDriver& createDisplayDriver() {
  static NullDisplay display;
  return display;
}

#endif
