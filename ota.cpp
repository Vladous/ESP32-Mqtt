#include "ota.h"
#include "mqttHandler.h"  // kvůli debugMQTT
#include <cstring>
#include <ESPmDNS.h>

#if __has_include("ota_secrets.h")
#include "ota_secrets.h"
#endif

#ifndef ESP32_MQTT_OTA_PASSWORD
#define ESP32_MQTT_OTA_PASSWORD "1"
#endif

static bool otaEnabled = false;
static bool otaStartAttempted = false;
static uint32_t lastOtaStartAttempt = 0;
static constexpr uint32_t OTA_RETRY_INTERVAL_MS = 5000;
static String otaHostname;
static constexpr uint16_t OTA_PORT = 3232;

namespace {
    void startOTA() {
        if (WiFi.status() != WL_CONNECTED || otaEnabled) {
            return;
        }

        if (!MDNS.begin(otaHostname)) {
            Serial.println("OTA mDNS start failed");
            return;
        }
        MDNS.enableArduino(OTA_PORT, ESP32_MQTT_OTA_PASSWORD[0] != '\0');

        ArduinoOTA.begin();
        otaEnabled = true;

        debugMQTT("OTA: service started");
    }
}

void initOTA(const char* hostname) {
  otaHostname = hostname;
  ArduinoOTA.setPassword(ESP32_MQTT_OTA_PASSWORD);
  ArduinoOTA.setHostname(hostname);
  ArduinoOTA.setPort(OTA_PORT);
  ArduinoOTA.setMdnsEnabled(false);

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

}

void handleOTA() {
    if (WiFi.status() != WL_CONNECTED) {
        if (otaEnabled) {
            ArduinoOTA.end();
            MDNS.end();
            otaEnabled = false;
            debugMQTT("OTA: service stopped, WiFi disconnected");
        }
        otaStartAttempted = false;
        return;
    }

    const uint32_t now = millis();
    if (!otaEnabled &&
        (!otaStartAttempted || static_cast<uint32_t>(now - lastOtaStartAttempt) >= OTA_RETRY_INTERVAL_MS)) {
        otaStartAttempted = true;
        lastOtaStartAttempt = now;
        startOTA();
    }

    if (otaEnabled) {
        ArduinoOTA.handle();
    }
}
