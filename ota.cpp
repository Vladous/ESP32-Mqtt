#include "ota.h"
#include "mqttHandler.h"  // kvůli debugMQTT
#include <cstring>

#if __has_include("ota_secrets.h")
#include "ota_secrets.h"
#endif

#ifndef ESP32_MQTT_OTA_PASSWORD
#define ESP32_MQTT_OTA_PASSWORD ""
#endif

static bool otaEnabled = false;

void initOTA(const char* hostname) {
  // OTA stays disabled unless the user supplies a private, strong password.
  if (std::strlen(ESP32_MQTT_OTA_PASSWORD) < 16) {
    Serial.println("OTA disabled: configure a private password (16+ characters) in ota_secrets.h.");
    return;
  }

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
  if (otaEnabled) {
    ArduinoOTA.handle();
  }
}
