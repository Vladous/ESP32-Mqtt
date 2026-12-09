#pragma once

#include <stdint.h>

class DbSyncGate {
 public:
  static constexpr uint32_t RETRY_INTERVAL_MS = 5000;
  static constexpr uint32_t TIMEOUT_MS = 30000;
  static constexpr uint8_t MAX_RETRIES = 6;

  bool shouldRequest(uint32_t now) {
    if (!awaiting_) return false;
    if (!started_) {
      startedAt_ = now;
      started_ = true;
    }
    if (retryCount_ >= MAX_RETRIES) return false;
    if (hasRequested_ && (now - lastRequestAt_) < RETRY_INTERVAL_MS) {
      return false;
    }
    lastRequestAt_ = now;
    hasRequested_ = true;
    ++retryCount_;
    return true;
  }

  bool timedOut(uint32_t now) const {
    return awaiting_ && started_ && (now - startedAt_) >= TIMEOUT_MS;
  }

  bool retriesExhausted() const {
    return awaiting_ && retryCount_ >= MAX_RETRIES;
  }

  bool awaiting() const { return awaiting_; }

  void finish() {
    awaiting_ = false;
    started_ = false;
    hasRequested_ = false;
    startedAt_ = 0;
    lastRequestAt_ = 0;
    retryCount_ = 0;
  }

 private:
  bool awaiting_ = true;
  bool started_ = false;
  bool hasRequested_ = false;
  uint32_t startedAt_ = 0;
  uint32_t lastRequestAt_ = 0;
  uint8_t retryCount_ = 0;
};
