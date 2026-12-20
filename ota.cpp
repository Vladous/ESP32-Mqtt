#include "ota.h"
#include "mqttHandler.h"  // kvůli debugMQTT
#include <cstring>

#if __has_include("ota_secrets.h")
#include "ota_secrets.h"
#endif

#ifndef ESP32_MQTT_OTA_PASSWORD
#define ESP32_MQTT_OTA_PASSWORD "1"
#endif

static bool otaEnabled = false;
static bool otaConfigured = false;
static uint32_t lastOtaStartAttempt = 0;
static constexpr uint32_t OTA_RETRY_INTERVAL_MS = 5000;

namespace {
    void startOTA() {
        if (WiFi.status() != WL_CONNECTED || otaEnabled) {
            return;
        }

        ArduinoOTA.begin();
        otaEnabled = true;

        debugMQTT("OTA: service started");
    }
}

void initOTA(const char* hostname) {
  ArduinoOTA.setPassword(ESP32_MQTT_OTA_PASSWORD);
  ArduinoOTA.setHostname(hostname);

  ArduinoOTA.onStart([]() {
    // debugMQTT("🔁 OTA aktualizace spuštěna");
  });

  ArduinoOTA.onEnd([]() {
    debugMQTT("✅ OTA aktualizace dokončena");
  });

  ArduinoOTA.onProgress([](unsigned int progress, unsigned int total) {
    // char buf[64];
    // sprintf(buf, "📶 OTA %u%%", (progress * 100) / total);
    // debugMQTT(buf);
  });

  ArduinoOTA.onError([](ota_error_t error) {
    char buf[64];
    sprintf(buf, "❌ OTA chyba: %u", error);
    debugMQTT(buf);
  });

  ArduinoOTA.begin();
  otaEnabled = true;
}

void handleOTA() {
    if (WiFi.status() != WL_CONNECTED) {
        if (otaEnabled) {
            ArduinoOTA.end();
            otaEnabled = false;
            debugMQTT("OTA: service stopped, WiFi disconnected");
        }
        return;
    }

    if (otaConfigured && !otaEnabled &&
        static_cast<uint32_t>(millis() - lastOtaStartAttempt) >= OTA_RETRY_INTERVAL_MS) {

        lastOtaStartAttempt = millis();
        startOTA();
    }

    if (otaEnabled) {
        ArduinoOTA.handle();
    }
}
