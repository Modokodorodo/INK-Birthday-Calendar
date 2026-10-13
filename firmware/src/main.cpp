// INK Calendar firmware: one short wake cycle, then deep sleep.
//
//  1. wake        2. Wi-Fi        3. manifest       4. download if changed
//  5. draw        6. report       7. deep sleep until the server's schedule
//
// On any failure the previous image stays on the panel (e-paper keeps it
// without power) and the device retries with bounded exponential backoff.
// Time is not kept on the device: the server computes how long to sleep.

#include <Arduino.h>

#include "Config.h"
#include "api/ApiClient.h"
#include "display/DisplayDriver.h"
#include "net/NetworkManager.h"
#include "power/PowerManager.h"
#include "storage/ConfigStore.h"

static ConfigStore store;
static NetworkManager network;
static PowerManager power;

// Draws six vertical colour bands (or black/white stripes on a mono panel)
// without any network: a quick check of the panel, wiring and driver.
static void drawTestPattern() {
  DisplayDriver& display = createDisplayDriver();
  const bool color = strcmp(display.colorMode(), "spectra6") == 0;
  const size_t length = color ? (size_t)display.width() * display.height() / 2
                              : (size_t)display.width() * display.height() / 8;
  uint8_t* frame = (uint8_t*)ps_malloc(length);
  if (!frame) frame = (uint8_t*)malloc(length);
  if (!frame) {
    Serial.println("out of memory");
    return;
  }
  const size_t row = color ? display.width() / 2 : display.width() / 8;
  for (size_t y = 0; y < display.height(); y++) {
    for (size_t x = 0; x < row; x++) {
      const size_t band = x * 6 / row;  // 6 bands across the width
      if (color) {
        static const uint8_t codes[6] = {0x0, 0x1, 0x2, 0x3, 0x5, 0x6};  // K W Y R B G
        frame[y * row + x] = (codes[band] << 4) | codes[band];
      } else {
        frame[y * row + x] = band % 2 ? 0xFF : 0x00;
      }
    }
  }
  Serial.printf("[test] drawing on %s...\n", display.name());
  const bool ok = display.begin() && display.show(frame, length);
  display.sleep();
  free(frame);
  Serial.println(ok ? "[test] done" : "[test] FAILED (busy timeout: check the 50-pin jumper and ribbon cable)");
}

// Serial provisioning console: `set <key> <value>`, `show`, `clear`, `test`, `run`.
// Entered when the configuration is incomplete or when a key is pressed
// within 2 seconds after reset.
static void provisioningConsole() {
  Serial.println("\nINK Calendar setup. Commands: set ssid|pass|server|id|token <value>, show, clear, test, run");
  String line;
  while (true) {
    if (!Serial.available()) {
      delay(10);
      continue;
    }
    const char c = Serial.read();
    if (c != '\n' && c != '\r') {
      line += c;
      continue;
    }
    line.trim();
    if (line.startsWith("set ")) {
      const int sp = line.indexOf(' ', 4);
      const String key = line.substring(4, sp);
      const String value = sp > 0 ? line.substring(sp + 1) : "";
      Serial.println(store.set(key, value) ? "ok" : "unknown key");
    } else if (line == "show") {
      DeviceConfig c = store.load();
      Serial.printf("ssid=%s server=%s id=%lu token=%s\n", c.wifiSsid.c_str(), c.serverUrl.c_str(),
                    (unsigned long)c.deviceId, c.token.length() ? "(set)" : "(missing)");
    } else if (line == "clear") {
      store.clear();
      Serial.println("cleared");
    } else if (line == "test") {
      drawTestPattern();
    } else if (line == "run") {
      return;
    }
    line = "";
  }
}

[[noreturn]] static void failAndSleep(const String& reason, ApiClient* api = nullptr) {
  Serial.printf("[ink] failed: %s\n", reason.c_str());
  power.recordFailure();
  if (api && network.rssi()) {
    StatusReport r;
    r.error = reason;
    r.rssi = network.rssi();
    r.batteryLevel = power.batteryPercent();
    api->reportStatus(r);
  }
  network.shutdown();
  power.deepSleep(power.retrySleepSeconds());
}

void setup() {
  Serial.begin(115200);
  delay(200);
  Serial.printf("[ink] firmware %s, wake cause %d (0 = reset/power-on)\n", INK_FIRMWARE_VERSION,
                (int)esp_sleep_get_wakeup_cause());

  DeviceConfig config = store.load();
  const bool coldBoot = esp_sleep_get_wakeup_cause() == ESP_SLEEP_WAKEUP_UNDEFINED;
  if (!config.isComplete() || (coldBoot && [] {
        const uint32_t t = millis();
        while (millis() - t < 2000) if (Serial.available()) return true;
        return false;
      }())) {
    provisioningConsole();
    config = store.load();
    if (!config.isComplete()) power.deepSleep(cfg::RETRY_MAX_SLEEP_S);
  }

  if (!network.connect(config.wifiSsid, config.wifiPassword, cfg::WIFI_CONNECT_TIMEOUT_MS)) {
    failAndSleep("wifi");
  }

  ApiClient api(config.serverUrl, config.deviceId, config.token);
  Manifest manifest;
  bool ok = false;
  for (uint8_t attempt = 0; attempt < cfg::MAX_ATTEMPTS && !ok; attempt++) {
    ok = api.fetchManifest(manifest);
    if (!ok) delay(1000 * (attempt + 1));
  }
  if (!ok) failAndSleep(api.lastError(), &api);

  DisplayDriver& display = createDisplayDriver();
  if (manifest.width != display.width() || manifest.height != display.height() ||
      manifest.colorMode != display.colorMode()) {
    failAndSleep("profile mismatch: server sends " + manifest.colorMode, &api);
  }

  StatusReport report;
  report.rssi = network.rssi();
  report.batteryLevel = power.batteryPercent();
  report.batteryVoltage = power.batteryVoltage();
  report.imageVersion = manifest.imageVersion;

  const bool changed = manifest.imageVersion != store.lastImageVersion();
  if (changed || manifest.forceRefresh) {
    // 48 kB (mono) or 192 kB (Spectra 6): allocate in PSRAM when available.
    uint8_t* frame = (uint8_t*)ps_malloc(manifest.rawSize);
    if (!frame) frame = (uint8_t*)malloc(manifest.rawSize);
    if (!frame) failAndSleep("out of memory", &api);

    if (!api.downloadImage(manifest, frame, manifest.rawSize)) {
      free(frame);
      failAndSleep(api.lastError(), &api);
    }
    // Wi-Fi is no longer needed while the (slow) panel refresh runs.
    network.shutdown();

    const bool drawn = display.begin() && display.show(frame, manifest.rawSize);
    display.sleep();
    free(frame);
    if (!drawn) {
      power.recordFailure();
      power.deepSleep(power.retrySleepSeconds());
    }
    store.setLastImageVersion(manifest.imageVersion);
    report.displayed = true;

    if (!network.connect(config.wifiSsid, config.wifiPassword, cfg::WIFI_CONNECT_TIMEOUT_MS)) {
      power.recordSuccess();  // drawing succeeded; status will be sent next time
      power.deepSleep(manifest.sleepSeconds);
    }
  }

  api.reportStatus(report);
  network.shutdown();
  power.recordSuccess();
  power.deepSleep(manifest.sleepSeconds);
}

void loop() {}  // never reached
