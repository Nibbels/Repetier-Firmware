"""Small input controls for solo_auto_stack, independent of CI storage."""
import unittest
from unittest.mock import Mock, patch

import solo_auto_stack as stack


class StackInputTest(unittest.TestCase):
    def test_exact_pairs(self):
        for pair in (stack.inventory.DURABLE, *stack.inventory.ARCHIVES):
            current = stack.inventory.ARCHIVES.get(pair) == stack.CURRENT
            if pair != stack.inventory.DURABLE and not current:
                with self.assertRaises(ValueError):
                    stack.identify(pair)
                continue
            rev, pins = stack.identify(pair)
            self.assertIn(rev, stack.P0)
            self.assertEqual(tuple(pin[0] for pin in pins), pair)
            expected = stack.inventory.IMAGES if current else tuple(p[1:] for p in stack.irq.PINS)
            self.assertEqual(tuple(pin[1:] for pin in pins), expected)

    def test_mixed_and_swapped_archives(self):
        old = stack.inventory.DURABLE
        new, = [k for k, v in stack.inventory.ARCHIVES.items() if v == stack.CURRENT]
        for pair in (old[::-1], new[::-1], (old[0], new[1]), (new[0], old[1]), old[:1]):
            with self.assertRaises(ValueError):
                stack.identify(pair)

    def test_wrong_report_before_analysis(self):
        source = Mock()
        source.read_bytes.return_value = b'{}'
        with patch.object(stack, 'digest', side_effect=stack.inventory.DURABLE), \
                patch.object(stack.irq, 'run') as check:
            with self.assertRaisesRegex(ValueError, 'wrong strict P0 replay'):
                stack.run(None, None, None, source)
            check.assert_not_called()

    def test_recovery_and_boot(self):
        app = bytes(247996)
        text = app[:247316]
        loader = bytes(261406-253952)
        boot = app + b'\xff'*(253952-len(app)) + loader
        with patch.object(stack, 'BOOT', stack.sha256(loader).hexdigest()):
            stack.recovery(app, text, None)
            stack.recovery(app, text, boot)
            for offset in (0, 247315, 247316, 247995, 247996, 253951, 253952, 261405):
                changed = bytearray(boot)
                changed[offset] ^= 1
                with self.assertRaises(AssertionError):
                    stack.recovery(app, text, changed)
            for changed in (text[:-1], text[1:]+b'\1'):
                with self.assertRaises(AssertionError):
                    stack.recovery(app, changed, None)


if __name__ == '__main__':
    unittest.main()
