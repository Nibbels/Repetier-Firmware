"""Regression for a linked serial stop above the 16-bit SRAM range."""
from types import SimpleNamespace
from g1_rx_m112 import serial_stop_addresses


def main():
    if not __debug__:
        raise RuntimeError('Assertions required')
    stop = 'Commands::emergencyStop()'
    caller = '(anonymous namespace)::resetFromSerial()'
    for pc in (0x7f1a, 0x224c6):
        # Both the old 16-bit alias and the real function point at valid
        # instructions. Only the linked CALL proves the program address.
        image = SimpleNamespace(symbols={stop: pc, caller: 0x1e76c},
            sizes={stop: 50, caller: 24}, addr=lambda key: pc & 0xffff,
            code={address: (2, 'in', (), '') for address in (pc, pc & 0xffff)})
        image.code[0x1e77a] = (4, 'call', (hex(pc),), '')
        assert serial_stop_addresses(image) == (pc, 0x1e77e)
    image.symbols[stop] &= 0xffff
    try:
        serial_stop_addresses(image)
    except ValueError:
        pass
    else:
        raise AssertionError('serial CALL to a different flash address accepted')
    print('M112 low/high entry and mismatched CALL guard PASS')


if __name__ == '__main__':
    main()
