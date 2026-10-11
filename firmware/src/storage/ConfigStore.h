#pragma once
#include <Arduino.h>

// Persistent configuration in NVS (survives power loss and reflashing of the
// application partition). Written via the serial provisioning console.
struct DeviceConfig {
  String wifiSsid;
  String wifiPassword;
  String serverUrl;  // e.g. http://192.168.1.10:8000
  uint32_t deviceId = 0;
  String token;
  bool isComplete() const {
    return wifiSsid.length() && serverUrl.length() && deviceId && token.length();
  }
};

class ConfigStore {
 public:
  DeviceConfig load();
  bool set(const String& key, const String& value);  // returns false for unknown keys
  void clear();

  // Last image version that was successfully drawn on the panel.
  String lastImageVersion();
  void setLastImageVersion(const String& version);
};
