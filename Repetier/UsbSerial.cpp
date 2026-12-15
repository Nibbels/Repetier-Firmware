/*
    This file is part of the Repetier-Firmware for RF devices from Conrad Electronic SE.

    Repetier-Firmware is free software: you can redistribute it and/or modify
    it under the terms of the GNU General Public License as published by
    the Free Software Foundation, either version 3 of the License, or
    (at your option) any later version.

    Repetier-Firmware is distributed in the hope that it will be useful,
    but WITHOUT ANY WARRANTY; without even the implied warranty of
    MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
    GNU General Public License for more details.

    You should have received a copy of the GNU General Public License
    along with Repetier-Firmware.  If not, see <http://www.gnu.org/licenses/>.
*/

/*
  UsbSerial.cpp - RFx000 USART0 transport, derived from the Wiring HardwareSerial library
  Copyright (c) 2006 Nicholas Zambetti.  All right reserved.

  This library is free software; you can redistribute it and/or
  modify it under the terms of the GNU Lesser General Public
  License as published by the Free Software Foundation; either
  version 2.1 of the License, or (at your option) any later version.

  This library is distributed in the hope that it will be useful,
  but WITHOUT ANY WARRANTY; without even the implied warranty of
  MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the GNU
  Lesser General Public License for more details.

  You should have received a copy of the GNU Lesser General Public
  License along with this library; if not, write to the Free Software
  Foundation, Inc., 51 Franklin St, Fifth Floor, Boston, MA  02110-1301  USA

  Modified 28 September 2010 by Mark Sproul

  Modified to use only 1 queue with fixed length by Repetier
*/

#include "UsbSerial.h"
#include <avr/io.h>
#include <avr/interrupt.h>

UsbSerial::Ring<UsbSerial::receiveBufferSize> UsbSerial::rx_;
UsbSerial::Ring<UsbSerial::transmitBufferSize> UsbSerial::tx_;
bool UsbSerial::blockingTxFailed_ = false;

volatile uint8_t UsbSerial::lossFlags_ = 0;
uint16_t UsbSerial::txPublished_ = 0;
volatile uint8_t UsbSerial::resyncTxMarker_ = 0;
bool UsbSerial::tryWriteResendSpan(const char* bytes,uint8_t count,uint8_t prefix) {
    if(!bytes || !prefix || prefix>count || count>transmitFree())return false;
    const uint8_t previous=SREG;
    cli();
    if(lossFlags_ || blockingTxFailed_) {
        asm volatile("" ::: "memory");
        SREG=previous;
        asm volatile("" ::: "memory");
        return false;
    }
    rx_.tail=rx_.head;
    resyncTxMarker_=uint8_t(tx_.head+prefix)&(transmitBufferSize-1);
    lossFlags_=0x80;
    asm volatile("" ::: "memory");
    SREG=previous;
    asm volatile("" ::: "memory");
    // ISR consumption can only increase space; sole foreground producer.
    return tryWriteSpan(bytes,count);
}

uint16_t UsbSerial::transmitRetired() {
    // Head/producer count are foreground-only; sample ISR tail once.
    const uint8_t used = uint8_t(tx_.head-tx_.tail)&(transmitBufferSize-1);
    return uint16_t(txPublished_-used);
}


// Foreground only; this reopens the byte ring, not command admission.
// Any pending hardware byte/error remains for the real RX ISR to sample.
// The parser still has to discard stale tails and prove the expected frame.


void UsbSerial::begin() {
    static_assert(F_CPU == 16000000UL, "RFx000 application UART clock");
    UCSR0B = 0; // USART0 exclusively owned; disable receiver/TX and IRQs
    UCSR0A = 0; // normal 16x sampling
    UBRR0H = 0;
    UBRR0L = 3; // fixed 250000 baud
    UCSR0C = _BV(UCSZ01) | _BV(UCSZ00); // async, no parity, 1 stop, 8 bits
    // Cold application start only, before any accepted command.
    rx_.head = rx_.tail = 0;
    tx_.head = tx_.tail = 0;
    txPublished_ = 0;
    lossFlags_ = 0;
    blockingTxFailed_ = false;
    asm volatile("" ::: "memory");
    UCSR0B = _BV(RXEN0) | _BV(TXEN0) | _BV(RXCIE0);
}

bool UsbSerial::available() {
    return rx_.head != rx_.tail;
}

int UsbSerial::read() {
    // Only this foreground reader advances the tail. The RX interrupt
    // publishes the head after the byte and never changes an unread slot.
    const uint8_t tail=rx_.tail;
    if (tail==rx_.head)
        return -1;
    asm volatile("" ::: "memory");
    const uint8_t byte=rx_.bytes[tail];
    asm volatile("" ::: "memory");
    rx_.tail=rx_.next(tail);
    return byte;
}

// Only the foreground publisher enables UDRE; the non-nesting consumer
// can only disable it after draining the published ring. If the snapshot
// is disabled, that consumer cannot run until our enable store. If it is
// enabled, it already owns delivery. Do not rearm a drained publication.
static inline void armTransmit(volatile uint8_t& tail, uint8_t publishedHead) {
    const uint8_t mask = UCSR0B;
    if (!(mask & _BV(UDRIE0)) && tail != publishedHead)
        UCSR0B = mask | _BV(UDRIE0);
}

void UsbSerial::write(uint8_t byte) {
    if(blockingTxFailed_)return;
    const uint8_t next = tx_.next(tx_.head);
    if(next==tx_.tail) {
        uint16_t budget=4096;
        while(next==tx_.tail) {
        if(!(SREG & 0x80) || !--budget) {
            blockingTxFailed_=true;
            return;
        }
        }
    }
    tx_.bytes[tx_.head] = byte;
    asm volatile("" ::: "memory");
    tx_.head = next;
    ++txPublished_;
    armTransmit(tx_.tail, next);
}

// Task0034: emergency reporting must not stall when the TX ring is full.
// Keep legacy write/flush semantics unchanged for ordinary protocol traffic.
bool UsbSerial::tryWrite(uint8_t byte) {
    const uint8_t next = tx_.next(tx_.head);
    if (next == tx_.tail)
        return false;
    tx_.bytes[tx_.head] = byte;
    // Publish payload before the ISR can observe the new head, including LTO.
    asm volatile("" ::: "memory");
    tx_.head = next;
    ++txPublished_;
    armTransmit(tx_.tail, next);
    return true;
}

uint8_t UsbSerial::transmitFree() {
    return uint8_t(tx_.tail-tx_.head-1)&(transmitBufferSize-1);
}

bool UsbSerial::tryWriteSpan(const char* bytes, uint8_t count) {
    // Only the foreground publishes head; ISR consumption can increase
    // free space after this snapshot but cannot invalidate our reservation.
    if (!count) return true;
    if (!bytes || count >= transmitBufferSize) return false;
    uint8_t head = tx_.head;
    const uint8_t free = uint8_t(tx_.tail - head - 1) & (transmitBufferSize - 1);
    if (count > free) return false;
    do {
        tx_.bytes[head] = uint8_t(*bytes++);
        head = tx_.next(head);
    } while (--count);
    // Publish exactly once so the ISR never observes an incomplete span.
    asm volatile("" ::: "memory");
    txPublished_ += uint8_t(head-tx_.head)&(transmitBufferSize-1);
    tx_.head = head;
    armTransmit(tx_.tail, head);
    return true;
}

bool UsbSerial::writeStopLine(const char* bytes, uint8_t count) {
    if (blockingTxFailed_) return false;
    // Only the ISR can move the tail. Each retired byte starts a new
    // bounded budget just as in write(). Never publish a partial line.
    uint8_t available = transmitFree();
    uint16_t budget = 4096;
    while (available < count) {
        if (!(SREG & 0x80) || !--budget) {
            blockingTxFailed_ = true;
            return false;
        }
        const uint8_t next = transmitFree();
        if (next != available) budget = 4096;
        available = next;
    }
    return tryWriteSpan(bytes, count);
}

void UsbSerial::flush() {
    if(blockingTxFailed_)return;
    uint16_t budget=UINT16_MAX;
    while(tx_.head!=tx_.tail) {
        if(!(SREG & 0x80) || !--budget) {
            blockingTxFailed_=true;
            return;
        }
    }
}

inline void UsbSerial::receiveInterrupt() {
    const uint8_t status = UCSR0A;
    const uint8_t byte = UDR0;
    const uint8_t state=lossFlags_;
    const uint8_t loss=state | (status & (_BV(FE0) | _BV(DOR0) | _BV(UPE0)));
    if(loss) {
        if(loss!=state)lossFlags_=loss;
        return;
    }
    const uint8_t head = rx_.head;
    const uint8_t next = rx_.next(head);
    if (next == rx_.tail) {
        lossFlags_ |= 1;
        return;
    }
    rx_.bytes[head] = byte;
    asm volatile("" ::: "memory");
    rx_.head = next;
}

inline void UsbSerial::transmitInterrupt() {
    const uint8_t tail=tx_.tail;
    if(tx_.head==tail) {
        UCSR0B &= ~_BV(UDRIE0);
        return;
    }
    UDR0=tx_.bytes[tail];
    const uint8_t next=tx_.next(tail);
    tx_.tail=next;
    if((lossFlags_&0x80) && next==resyncTxMarker_)lossFlags_ &= 0x7f;
}

ISR(USART0_RX_vect) {
    UsbSerial::receiveInterrupt();
}

ISR(USART0_UDRE_vect) {
    UsbSerial::transmitInterrupt();
}
