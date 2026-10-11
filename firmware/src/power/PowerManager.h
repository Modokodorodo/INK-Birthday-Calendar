#pragma once
#include <Arduino.h>

// Deep sleep, wake-up bookkeeping and (optional) battery measurement.
class PowerManager {
 public:
  // Failures since the last successful cycle; kept in RTC memory across deep sleep.
  uint8_t failureCount() const;
  void recordFailure();
  void recordSuccess();

  // Exponential backoff for failed cycles, bounded by cfg::RETRY_MAX_SLEEP_S.
  uint32_t retrySleepSeconds() const;

  // Battery level 0..100, or -1 when the board has no battery sense circuit.
  int batteryPercent();
  float batteryVoltage();

  [[noreturn]] void deepSleep(uint32_t seconds);
};
