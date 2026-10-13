#include "NetworkManager.h"

#include <WiFi.h>

bool NetworkManager::connect(const String& ssid, const String& password, uint32_t timeoutMs) {
  WiFi.persistent(false);  // credentials come from our own NVS namespace
  WiFi.mode(WIFI_STA);
  WiFi.setSleep(true);
  WiFi.begin(ssid.c_str(), password.c_str());
  const uint32_t start = millis();
  while (WiFi.status() != WL_CONNECTED) {
    if (millis() - start > timeoutMs) {
      diagnose(ssid);
      return false;
    }
    delay(50);
  }
  Serial.printf("[wifi] connected in %lu ms, rssi %d dBm, ip %s\n", (unsigned long)(millis() - start),
                WiFi.RSSI(), WiFi.localIP().toString().c_str());
  return true;
}

// Only runs after a failed connection: explains why on the serial log.
void NetworkManager::diagnose(const String& ssid) {
  const int status = WiFi.status();
  Serial.printf("[wifi] connect failed, status %d (1=SSID not found, 4=connect failed/wrong password, 6=disconnected)\n",
                status);
  WiFi.disconnect();
  const int n = WiFi.scanNetworks(false, true);
  bool found = false;
  for (int i = 0; i < n; i++) {
    if (WiFi.SSID(i) == ssid) {
      found = true;
      Serial.printf("[wifi] '%s' visible: channel %d, rssi %d dBm\n", ssid.c_str(), WiFi.channel(i), WiFi.RSSI(i));
    }
  }
  if (!found) {
    Serial.printf("[wifi] '%s' not visible (%d networks seen; 2.4 GHz only, check the antenna)\n", ssid.c_str(), n);
    for (int i = 0; i < n && i < 8; i++) Serial.printf("[wifi]   %s (%d dBm)\n", WiFi.SSID(i).c_str(), WiFi.RSSI(i));
  }
  WiFi.scanDelete();
}

int8_t NetworkManager::rssi() const { return WiFi.isConnected() ? WiFi.RSSI() : 0; }

void NetworkManager::shutdown() {
  WiFi.disconnect(true, false);
  WiFi.mode(WIFI_OFF);
}
