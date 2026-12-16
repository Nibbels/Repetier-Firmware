#include "Repetier.h"
#include "AvrClock.h"

void initializeAvrPeripherals() {
    cli();

    // Do not admit inherited timer IRQs or output-compare pin overrides.
    // The pinned bootloader/CRT contract enters with a reset peripheral
    // clock domain. Clear sticky flags explicitly (write-one-to-clear).
    TIMSK0 = 0;
    TCCR0B = 0;
    TCCR0A = 0;
    TCNT0 = 0;
    OCR0B = 159; // Keep the first PWM target stable from before the clock starts.
    TIFR0 = _BV(TOV0) | _BV(OCF0A) | _BV(OCF0B);

    // Keep the historical initial phase-correct /64 timer configuration
    // until the existing motion, lease, lighting and watchdog owners take
    // over. No compare output is connected and no IRQ is admitted here.
    TIMSK1 = 0; TCCR1B = 0; TCCR1A = 0; TCCR1C = 0; TCNT1 = 0;
    TIFR1 = _BV(TOV1) | _BV(OCF1A) | _BV(OCF1B) | _BV(OCF1C) | _BV(ICF1);
    TCCR1A = _BV(WGM10); TCCR1B = _BV(CS11) | _BV(CS10);

    TIMSK2 = 0; TCCR2B = 0; TCCR2A = 0; TCNT2 = 0;
    TIFR2 = _BV(TOV2) | _BV(OCF2A) | _BV(OCF2B);
    TCCR2A = _BV(WGM20); TCCR2B = _BV(CS22);

    TIMSK3 = 0; TCCR3B = 0; TCCR3A = 0; TCCR3C = 0; TCNT3 = 0;
    TIFR3 = _BV(TOV3) | _BV(OCF3A) | _BV(OCF3B) | _BV(OCF3C) | _BV(ICF3);
    TCCR3A = _BV(WGM30); TCCR3B = _BV(CS31) | _BV(CS30);

    TIMSK4 = 0; TCCR4B = 0; TCCR4A = 0; TCCR4C = 0; TCNT4 = 0;
    TIFR4 = _BV(TOV4) | _BV(OCF4A) | _BV(OCF4B) | _BV(OCF4C) | _BV(ICF4);
    TCCR4A = _BV(WGM40); TCCR4B = _BV(CS41) | _BV(CS40);

    TIMSK5 = 0; TCCR5B = 0; TCCR5A = 0; TCCR5C = 0; TCNT5 = 0;
    TIFR5 = _BV(TOV5) | _BV(OCF5A) | _BV(OCF5B) | _BV(OCF5C) | _BV(ICF5);
    TCCR5A = _BV(WGM50); TCCR5B = _BV(CS51) | _BV(CS50);

    // Existing ADC owner starts the actual temperature conversions later.
    ADCSRA = _BV(ADEN) | _BV(ADIF) | _BV(ADPS2) | _BV(ADPS1) | _BV(ADPS0);
    // Disconnect bootloader USART0 until UsbSerial::begin takes ownership.
    UCSR0B = 0;

    // Normal mode, 256 counts per overflow, same timebase as fast PWM.
    TCCR0B = _BV(CS01) | _BV(CS00);
    TIMSK0 = _BV(TOIE0);
}

int main() {
    initializeAvrPeripherals();
    Printer::setup();
    initRF();
    for (;;) Commands::commandLoop();
}
