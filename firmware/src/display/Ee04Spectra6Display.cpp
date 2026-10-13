// Seeed Studio XIAO ePaper Display Board EE04 (XIAO ESP32-S3 Plus) with the
// 7.3" E Ink Spectra 6 panel (800x480, ED2208 controller, 50-pin FPC).
// The board's jumper must be set to "50 pin".
//
// Pins, init sequence and colour codes are taken from Seeed's Seeed_GFX
// library (MIT): User_Setups/EPaper_Board_Pins_Setups.h (EE04) and
// TFT_Drivers/ED2208_Init.h / ED2208_Defines.h.
//
// The server already delivers the frame in the controller's native format
// (4 bpp, two pixels per byte, high nibble = left pixel, codes black 0,
// white 1, yellow 2, red 3, blue 5, green 6), so the frame is streamed to
// the controller unchanged.

#if defined(INK_DISPLAY_EE04_SPECTRA6)

#include <SPI.h>
#include <driver/gpio.h>

#include "DisplayDriver.h"

namespace {

constexpr int PIN_SCLK = 7;     // D8
constexpr int PIN_MOSI = 9;     // D10
constexpr int PIN_CS = 44;      // D7
constexpr int PIN_DC = 10;      // D16
constexpr int PIN_BUSY = 4;     // D3, low while the controller is busy
constexpr int PIN_RST = 38;     // D11
constexpr int PIN_ENABLE = 43;  // D6, panel power

constexpr uint32_t SPI_HZ = 10000000;
constexpr uint32_t BUSY_TIMEOUT_MS = 60000;  // a Spectra 6 refresh takes ~20 s

class Ee04Spectra6Display : public DisplayDriver {
 public:
  const char* name() const override { return "EE04 + 7.3in Spectra 6 (ED2208)"; }
  uint16_t width() const override { return 800; }
  uint16_t height() const override { return 480; }
  const char* colorMode() const override { return "spectra6"; }

  bool begin() override {
    gpio_hold_dis((gpio_num_t)PIN_ENABLE);
    gpio_deep_sleep_hold_dis();
    pinMode(PIN_ENABLE, OUTPUT);
    digitalWrite(PIN_ENABLE, HIGH);
    pinMode(PIN_BUSY, INPUT);
    pinMode(PIN_RST, OUTPUT);
    pinMode(PIN_DC, OUTPUT);
    pinMode(PIN_CS, OUTPUT);
    digitalWrite(PIN_CS, HIGH);
    SPI.begin(PIN_SCLK, -1, PIN_MOSI, -1);
    delay(10);

    Serial.printf("[display] busy=%d before reset\n", digitalRead(PIN_BUSY));
    digitalWrite(PIN_RST, LOW);
    delay(20);
    digitalWrite(PIN_RST, HIGH);
    delay(10);
    Serial.printf("[display] busy=%d after reset\n", digitalRead(PIN_BUSY));

    cmd(0xAA, {0x49, 0x55, 0x20, 0x08, 0x09, 0x18});  // CMDH
    cmd(0x01, {0x3F, 0x00, 0x32, 0x2A, 0x0E, 0x2A});  // power setting
    cmd(0x00, {0x5F, 0x69});                          // panel setting
    cmd(0x03, {0x00, 0x54, 0x00, 0x44});              // power off sequence
    cmd(0x05, {0x40, 0x1F, 0x1F, 0x2C});              // booster soft start 1
    cmd(0x06, {0x6F, 0x1F, 0x16, 0x25});              // booster soft start 2
    cmd(0x08, {0x6F, 0x1F, 0x1F, 0x22});              // booster soft start 3
    cmd(0x13, {0x00, 0x04});                          // IPC
    cmd(0x30, {0x02});                                // PLL
    cmd(0x41, {0x00});                                // temperature sensor
    cmd(0x50, {0x3F});                                // VCOM / data interval
    cmd(0x60, {0x02, 0x00});                          // TCON
    cmd(0x61, {0x03, 0x20, 0x01, 0xE0});              // resolution 800x480
    cmd(0x82, {0x1E});                                // VDCS
    cmd(0x84, {0x01});                                // T_VDCS
    cmd(0x86, {0x00});                                // AGID
    cmd(0xE3, {0x2F});                                // power saving
    cmd(0xE0, {0x00});                                // CCSET
    cmd(0xE6, {0x00});                                // TSSET
    cmd(0x04, {});                                    // power on
    return waitIdle("power on");
  }

  bool show(const uint8_t* frame, size_t length) override {
    if (length != (size_t)width() * height() / 2) return false;
    command(0x10);  // data transmission
    SPI.beginTransaction(SPISettings(SPI_HZ, MSBFIRST, SPI_MODE0));
    digitalWrite(PIN_DC, HIGH);
    digitalWrite(PIN_CS, LOW);
    SPI.writeBytes(frame, length);
    digitalWrite(PIN_CS, HIGH);
    SPI.endTransaction();

    cmd(0x12, {0x00});  // display refresh
    delay(1);
    return waitIdle("refresh");
  }

  void sleep() override {
    cmd(0x02, {0x00});  // power off
    waitIdle("power off");
    cmd(0x07, {0xA5});  // deep sleep; next begin() hardware-resets the controller
    delay(5);
    SPI.end();
    // Cut panel power and keep it off during ESP32 deep sleep.
    digitalWrite(PIN_ENABLE, LOW);
    gpio_hold_en((gpio_num_t)PIN_ENABLE);
    gpio_deep_sleep_hold_en();
  }

 private:
  void command(uint8_t c) {
    SPI.beginTransaction(SPISettings(SPI_HZ, MSBFIRST, SPI_MODE0));
    digitalWrite(PIN_DC, LOW);
    digitalWrite(PIN_CS, LOW);
    SPI.transfer(c);
    digitalWrite(PIN_CS, HIGH);
    SPI.endTransaction();
  }

  void cmd(uint8_t c, std::initializer_list<uint8_t> data) {
    command(c);
    if (!data.size()) return;
    SPI.beginTransaction(SPISettings(SPI_HZ, MSBFIRST, SPI_MODE0));
    digitalWrite(PIN_DC, HIGH);
    for (uint8_t d : data) {
      digitalWrite(PIN_CS, LOW);
      SPI.transfer(d);
      digitalWrite(PIN_CS, HIGH);
    }
    SPI.endTransaction();
  }

  bool waitIdle(const char* stage) {
    const uint32_t start = millis();
    delay(10);
    while (digitalRead(PIN_BUSY) == LOW) {
      if (millis() - start > BUSY_TIMEOUT_MS) {
        Serial.printf("[display] busy timeout during %s\n", stage);
        return false;
      }
      delay(10);
    }
    Serial.printf("[display] %s done in %lu ms\n", stage, (unsigned long)(millis() - start));
    return true;
  }
};

}  // namespace

DisplayDriver& createDisplayDriver() {
  static Ee04Spectra6Display display;
  return display;
}

#endif
