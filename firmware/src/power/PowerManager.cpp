#include "PowerManager.h"

#include <esp_sleep.h>

#include "../Config.h"

RTC_DATA_ATTR static uint8_t rtcFailures = 0;

uint8_t PowerManager::failureCount() const { return rtcFailures; }
void PowerManager::recordFailure() {
  if (rtcFailures < 250) rtcFailures++;
}
void PowerManager::recordSuccess() { rtcFailures = 0; }

uint32_t PowerManager::retrySleepSeconds() const {
  uint32_t s = cfg::RETRY_BASE_SLEEP_S;
  for (uint8_t i = 1; i < rtcFailures && s < cfg::RETRY_MAX_SLEEP_S; i++) s *= 2;
  return min(s, cfg::RETRY_MAX_SLEEP_S);
}

// Battery sensing is board-specific and enabled with build flags:
//   INK_BATTERY_ADC_PIN  ADC input
//   INK_BATTERY_EN_PIN   optional pin that switches the divider on (active high)
//   INK_BATTERY_SCALE    volts = raw / 4096 * scale (12-bit ADC)
float PowerManager::batteryVoltage() {
#ifdef INK_BATTERY_ADC_PIN
  static float cached = -2;
  if (cached > -2) return cached;
#ifdef INK_BATTERY_EN_PIN
  pinMode(INK_BATTERY_EN_PIN, OUTPUT);
  digitalWrite(INK_BATTERY_EN_PIN, HIGH);
  delay(10);
#endif
  analogReadResolution(12);
  uint32_t raw = 0;
  for (int i = 0; i < 10; i++) raw += analogRead(INK_BATTERY_ADC_PIN);
#ifdef INK_BATTERY_EN_PIN
  digitalWrite(INK_BATTERY_EN_PIN, LOW);  // no divider current during sleep
#endif
  const float v = (raw / 10.0f) / 4096.0f * INK_BATTERY_SCALE;
  cached = v < 2.5f ? -1 : v;  // < 2.5 V: no battery connected (USB only)
  return cached;
#else
  return -1;
#endif
}

int PowerManager::batteryPercent() {
  const float v = batteryVoltage();
  if (v < 0) return -1;
  // Rough single-cell Li-ion curve: 3.3 V empty, 4.15 V full.
  const float pct = (v - 3.3f) / (4.15f - 3.3f) * 100.0f;
  return constrain((int)pct, 0, 100);
}

void PowerManager::deepSleep(uint32_t seconds) {
  seconds = max(seconds, cfg::MIN_SLEEP_S);
  Serial.printf("[power] sleeping %lu s\n", (unsigned long)seconds);
  Serial.flush();
  esp_sleep_enable_timer_wakeup((uint64_t)seconds * 1000000ULL);
  esp_deep_sleep_start();
}
