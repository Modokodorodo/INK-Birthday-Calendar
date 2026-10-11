#pragma once
#include <Arduino.h>

// Timeouts and retry policy. Credentials are NEVER compiled in: they live in
// NVS and are provisioned over USB serial (see firmware/README.md).
namespace cfg {
constexpr uint32_t WIFI_CONNECT_TIMEOUT_MS = 12000;
constexpr uint32_t HTTP_TIMEOUT_MS = 10000;
constexpr uint8_t MAX_ATTEMPTS = 3;                 // per wake-up
constexpr uint32_t RETRY_BASE_SLEEP_S = 5 * 60;     // 5 min, doubled per failure
constexpr uint32_t RETRY_MAX_SLEEP_S = 6 * 3600;    // bounded backoff
constexpr uint32_t DEFAULT_SLEEP_S = 24 * 3600;     // when the server gave no schedule
constexpr uint32_t MIN_SLEEP_S = 60;
}  // namespace cfg
