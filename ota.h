#pragma once
#include <Arduino.h>
#include <ArduinoOTA.h>

inline constexpr const char* MODULE_VERSION_OTA = "4.1";

void initOTA(const char* hostname);
void handleOTA();
