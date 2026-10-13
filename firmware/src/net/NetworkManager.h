#pragma once
#include <Arduino.h>

// Wi-Fi lifecycle. The radio is only on between connect() and shutdown().
class NetworkManager {
 public:
  bool connect(const String& ssid, const String& password, uint32_t timeoutMs);
  int8_t rssi() const;
  void shutdown();

 private:
  void diagnose(const String& ssid);
};
