#include "NetworkManager.h"

#include <WiFi.h>

bool NetworkManager::connect(const String& ssid, const String& password, uint32_t timeoutMs) {
  WiFi.persistent(false);  // credentials come from our own NVS namespace
  WiFi.mode(WIFI_STA);
  WiFi.setSleep(true);
  WiFi.begin(ssid.c_str(), password.c_str());
  const uint32_t start = millis();
  while (WiFi.status() != WL_CONNECTED) {
    if (millis() - start > timeoutMs) return false;
    delay(50);
  }
  return true;
}

int8_t NetworkManager::rssi() const { return WiFi.isConnected() ? WiFi.RSSI() : 0; }

void NetworkManager::shutdown() {
  WiFi.disconnect(true, false);
  WiFi.mode(WIFI_OFF);
}
