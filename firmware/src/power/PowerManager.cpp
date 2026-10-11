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

// Battery sensing depends on the board (divider ratio, ADC pin). It is
// implemented in the hardware integration phase; -DINK_BATTERY_ADC_PIN and
// -DINK_BATTERY_DIVIDER enable it.
float PowerManager::batteryVoltage() {
#ifdef INK_BATTERY_ADC_PIN
  uint32_t mv = 0;
  for (int i = 0; i < 8; i++) mv += analogReadMilliVolts(INK_BATTERY_ADC_PIN);
  return (mv / 8.0f) * INK_BATTERY_DIVIDER / 1000.0f;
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
