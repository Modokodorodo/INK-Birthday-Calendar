#include "ApiClient.h"

#include <ArduinoJson.h>
#include <HTTPClient.h>

#include "../Config.h"

ApiClient::ApiClient(const String& baseUrl, uint32_t deviceId, const String& token)
    : base_(baseUrl), id_(deviceId), auth_("Bearer " + token) {
  while (base_.endsWith("/")) base_.remove(base_.length() - 1);
}

String ApiClient::url(const String& path) const { return base_ + path; }

bool ApiClient::fetchManifest(Manifest& out) {
  HTTPClient http;
  http.setTimeout(cfg::HTTP_TIMEOUT_MS);
  http.begin(url("/api/device/" + String(id_) + "/manifest"));
  http.addHeader("Authorization", auth_);
  const int code = http.GET();
  if (code != 200) {
    error_ = "manifest HTTP " + String(code);
    http.end();
    return false;
  }
  JsonDocument doc;
  DeserializationError err = deserializeJson(doc, http.getStream());
  http.end();
  if (err) {
    error_ = String("manifest JSON: ") + err.c_str();
    return false;
  }
  out.imageVersion = doc["image_version"] | "";
  out.forceRefresh = doc["force_refresh"] | false;
  out.width = doc["width"] | 0;
  out.height = doc["height"] | 0;
  out.colorMode = doc["color_mode"] | "mono";
  out.rawUrl = doc["image"]["raw_url"] | "";
  out.rawSize = doc["image"]["raw_size"] | 0;
  out.sleepSeconds = doc["sleep_seconds"] | cfg::DEFAULT_SLEEP_S;
  return out.imageVersion.length() && out.rawUrl.length() && out.rawSize;
}

bool ApiClient::downloadImage(const Manifest& m, uint8_t* buffer, size_t expected) {
  HTTPClient http;
  http.setTimeout(cfg::HTTP_TIMEOUT_MS);
  http.begin(url(m.rawUrl));
  http.addHeader("Authorization", auth_);
  const int code = http.GET();
  if (code != 200) {
    error_ = "image HTTP " + String(code);
    http.end();
    return false;
  }
  WiFiClient* stream = http.getStreamPtr();
  size_t received = 0;
  const uint32_t start = millis();
  while (received < expected && http.connected()) {
    const size_t avail = stream->available();
    if (avail) {
      received += stream->readBytes(buffer + received, min(avail, expected - received));
    } else if (millis() - start > cfg::HTTP_TIMEOUT_MS * 3) {
      break;
    } else {
      delay(2);
    }
  }
  http.end();
  if (received != expected) {
    error_ = "image truncated (" + String(received) + "/" + String(expected) + ")";
    return false;
  }
  return true;
}

bool ApiClient::reportStatus(const StatusReport& r) {
  JsonDocument doc;
  if (r.batteryLevel >= 0) doc["battery_level"] = r.batteryLevel;
  if (r.batteryVoltage >= 0) doc["battery_voltage"] = r.batteryVoltage;
  if (r.rssi) doc["rssi"] = r.rssi;
  doc["firmware_version"] = INK_FIRMWARE_VERSION;
  if (r.imageVersion.length()) doc["image_version"] = r.imageVersion;
  doc["displayed"] = r.displayed;
  if (r.error.length()) doc["error"] = r.error.substring(0, 250);
  String body;
  serializeJson(doc, body);

  HTTPClient http;
  http.setTimeout(cfg::HTTP_TIMEOUT_MS);
  http.begin(url("/api/device/" + String(id_) + "/status"));
  http.addHeader("Authorization", auth_);
  http.addHeader("Content-Type", "application/json");
  const int code = http.POST(body);
  http.end();
  return code == 200;
}
