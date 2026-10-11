#include "ConfigStore.h"

#include <Preferences.h>

static const char* NS = "ink";

DeviceConfig ConfigStore::load() {
  Preferences p;
  p.begin(NS, true);
  DeviceConfig c;
  c.wifiSsid = p.getString("ssid", "");
  c.wifiPassword = p.getString("pass", "");
  c.serverUrl = p.getString("server", "");
  c.deviceId = p.getUInt("id", 0);
  c.token = p.getString("token", "");
  p.end();
  return c;
}

bool ConfigStore::set(const String& key, const String& value) {
  Preferences p;
  p.begin(NS, false);
  bool ok = true;
  if (key == "ssid") p.putString("ssid", value);
  else if (key == "pass") p.putString("pass", value);
  else if (key == "server") p.putString("server", value);
  else if (key == "id") p.putUInt("id", value.toInt());
  else if (key == "token") p.putString("token", value);
  else ok = false;
  p.end();
  return ok;
}

void ConfigStore::clear() {
  Preferences p;
  p.begin(NS, false);
  p.clear();
  p.end();
}

String ConfigStore::lastImageVersion() {
  Preferences p;
  p.begin(NS, true);
  String v = p.getString("imgver", "");
  p.end();
  return v;
}

void ConfigStore::setLastImageVersion(const String& version) {
  Preferences p;
  p.begin(NS, false);
  p.putString("imgver", version);  // NVS skips the write when unchanged
  p.end();
}
