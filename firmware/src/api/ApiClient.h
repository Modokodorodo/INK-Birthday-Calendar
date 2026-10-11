#pragma once
#include <Arduino.h>

struct Manifest {
  String imageVersion;
  bool forceRefresh = false;
  uint16_t width = 0;
  uint16_t height = 0;
  String colorMode;   // "mono" | "spectra6"
  String rawUrl;      // relative path to the raw payload
  size_t rawSize = 0;
  uint32_t sleepSeconds = 0;
};

struct StatusReport {
  int batteryLevel = -1;        // -1 = unknown / not supported
  float batteryVoltage = -1;
  int8_t rssi = 0;
  String imageVersion;
  bool displayed = false;
  String error;
};

// Talks to the INK Calendar server. See API.md for the protocol.
class ApiClient {
 public:
  ApiClient(const String& baseUrl, uint32_t deviceId, const String& token);

  bool fetchManifest(Manifest& out);
  // Streams the raw image payload into `buffer` (must hold `expected` bytes).
  bool downloadImage(const Manifest& m, uint8_t* buffer, size_t expected);
  bool reportStatus(const StatusReport& r);

  const String& lastError() const { return error_; }

 private:
  String url(const String& path) const;
  String base_;
  uint32_t id_;
  String auth_;
  String error_;
};
