#ifndef RF_AVR_CLOCK_H
#define RF_AVR_CLOCK_H

// Firmware-owned ATmega2560 clock. The C signatures retain the familiar
// Arduino-compatible ABI but the definitions are in AvrClock.cpp.
extern "C" {
unsigned long millis();
unsigned long micros();
void delay(unsigned long milliseconds);
void delayMicroseconds(unsigned int microseconds);
}

// Called once by the application entry after AVR CRT initialization.
// Leaves interrupts disabled; Printer::setup controls first admission.
void initializeAvrPeripherals();

#endif
