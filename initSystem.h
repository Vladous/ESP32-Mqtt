#pragma once
#include <Arduino.h>

inline constexpr const char* MODULE_VERSION_INIT_SYSTEM = "5.1";

void initPins();
void initSerial();
void initSensors();
void initInputs();
void initConnection();
void initTimers();
void reportStatus();