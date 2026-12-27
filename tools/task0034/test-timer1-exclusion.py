"""Regression cases for SREG.I / OCIE1A and linked delay admission."""
import unittest
import networkx as nx
from timer1_exclusion import timer1_exclusion


class Timer1GateTest(unittest.TestCase):
    def check(self, enables, mask_instruction, open_at_store=False):
        graph = nx.DiGraph()
        states = [(i, level) for i, level in enumerate((0, 0, int(open_at_store), int(enables)))]
        graph.add_edges_from(zip(states, states[1:]))
        instructions = [(2, "nop", ""), (2, *mask_instruction), (4, "sts", "0x006F, r24"), (2, "nop", "")]
        return timer1_exclusion(graph, states[0], instructions)

    def test_clear_before_open(self):
        self.assertEqual(self.check(True, ("andi","r24, 0xFD"))["writes"], {"0x2":[False]})

    def test_open_before_clear(self):
        with self.assertRaisesRegex(ValueError, "self-preemption"):
            self.check(True, ("andi","r24, 0xFD"), True)

    def test_set_before_open(self):
        with self.assertRaisesRegex(ValueError, "self-preemption"):
            self.check(True, ("ori","r24, 0x02"))

    def test_two_predecessors_share_store(self):
        graph = nx.DiGraph()
        states = [(i, 0) for i in range(5)] + [(5, 1)]
        graph.add_edges_from((states[a],states[b]) for a,b in ((0,1),(0,2),(1,3),(2,4),(4,3),(3,5)))
        instructions = [(2,"nop",""), (2,"andi","r24, 0xFD"), (2,"ori","r24, 0x02"),
                        (4,"sts","0x006F, r24"), (2,"rjmp",""), (2,"nop","")]
        with self.assertRaisesRegex(ValueError, "self-preemption"):
            timer1_exclusion(graph, states[0], instructions)

    def test_unknown_writer(self):
        with self.assertRaisesRegex(ValueError, "unknown OCIE1A"):
            self.check(False, ("mov","r24, r1"))


class AdmissionBoundaryTest(unittest.TestCase):
    def test_consecutive_enables_do_not_create_service_window(self):
        import runpy
        from pathlib import Path
        fn = runpy.run_path(str(Path(__file__).with_name("irq-mask-cfg.py")))["admission_blocked_states"]
        states = [(0,0), (1,1), (2,1), (3,1), (4,0), (5,1), (6,1), (7,1)]
        graph = nx.DiGraph()
        graph.add_edges_from(zip(states,states[1:]))
        instructions = [
            (2,"sei",""), (2,"sei",""), (2,"nop",""),
            (2,"cli",""), (2,"out","0x3f, r18 ; 63"),
            (2,"nop",""), (2,"nop",""), (2,"reti",""),
        ]
        self.assertEqual(fn(graph,instructions), {states[i] for i in (0,1,2,4,5)})

    def test_nested_return_into_cli(self):
        import runpy
        from pathlib import Path
        report = runpy.run_path(str(Path(__file__).with_name("irq-mask-cfg.py")))
        states = [(pc, int(pc in (2, 3, 8, 9, 10))) for pc in range(13)]
        opcodes = ["nop", "sei", "nop", "cli", "nop", "nop", "reti",
                   "sei", "nop", "nop", "cli", "nop", "reti"]
        instructions = [(2, op, "") for op in opcodes]
        graph = nx.DiGraph()
        graph.add_edges_from(zip(states[:6], states[1:7]))
        graph.add_edge(states[0], states[7])
        graph.add_edges_from(zip(states[7:12], states[8:13]))
        paths = report["pending_e_resume_paths"](graph, instructions, {states[0]}, 3)
        self.assertEqual(paths["afterE"]["toReti"], 8)
        self.assertEqual(paths["afterLower"], paths["afterE"])
        graph.add_edge(states[4], states[4])
        with self.assertRaises(nx.NetworkXUnfeasible):
            report["pending_e_resume_paths"](graph, instructions, {states[0]}, 3)


class PairedAdmissionTest(unittest.TestCase):
    """Run the actual gate certificate on a small Timer1 instruction graph."""
    @classmethod
    def setUpClass(cls):
        import runpy
        import timer1_exclusion as audit
        from pathlib import Path
        from types import SimpleNamespace
        cls.certify = staticmethod(runpy.run_path(
            str(Path(__file__).with_name("irq-mask-cfg.py")))["pending_advance_gate"])
        hal = Path(audit.__file__).resolve().parents[2] / "Repetier" / "HAL.cpp"
        cls.archive = SimpleNamespace(read={"build/sketch/HAL.cpp": hal.read_bytes()}.__getitem__)

    def check(self, *, change=None, omit=None, gap=False, extra=None, cmp_below_entry=False):
        # Both disabled/not-pending exits converge on a long closed tail
        # or on CMP service or an idle correction. The two-cycle idle
        # branch replaces two closed NOPs. The terminal bypass stays closed.
        ops = [
            ("start", "breq done"), ("entry", "sei"), ("first_nop", "nop"),
            ("second_nop", "nop"), ("third_nop", "nop"), ("first_cli", "cli"),
            ("enable", "lds r0, 0x006e"), ("mask", "sbrs r0, 1"), ("disabled", "rjmp dispatch"),
            ("flag", "sbis 0x15, 1"), ("absent", "rjmp dispatch"),
            ("e", "sei"), ("e_nop", "nop"), ("e_cli", "cli"), ("dispatch", "breq pre"),
            ("idle_test", "breq idle"),
            *[(f"tail{i}", "nop") for i in range(10)], ("done", "reti"),
            ("idle", "sei"), ("idle_a", "nop"), ("idle_b", "nop"), ("idle_cli", "cli"),
            ("correction", "nop"), ("idle_done", "sei"),
            *[(f"idle_done{i}", "nop") for i in range(5)], ("idle_done_cli", "cli"),
            ("idle_ret", "reti"),
            ("pre", "sei"), *[(f"pre{i}", "nop") for i in range(4)], ("pre_cli", "cli"),
            ("post", "sei"), *[(f"post{i}", "nop") for i in range(3)], ("post_cli", "cli"),
            ("resume", "nop"), ("end", "reti"),
        ]
        if gap:
            ops.insert(ops.index(("enable", "lds r0, 0x006e")), ("gap", "nop"))
        if omit:
            ops = [(name, text) for name, text in ops if name != omit]
        graph, states, ins = nx.DiGraph(), {}, {}
        enabled = 0
        pc = 0x1000 if cmp_below_entry else 0
        for name, text in ops:
            if cmp_below_entry and name == "pre":
                pc = 0x100
            op, _, arg = (change or {}).get(name, text).partition(" ")
            states[name] = (pc, (), enabled)
            size = 4 if op == "lds" else 2
            ins[pc] = (size, op, arg)
            pc += size
            if op in ("sei", "cli"):
                enabled = int(op == "sei")
        for i, (name, _) in enumerate(ops):
            st = states[name]
            size, op, arg = ins[st[0]]
            if op not in ("rjmp", "reti"):
                graph.add_edge(st, states[ops[i+1][0]])
            if op in ("sbrs", "sbis"):
                graph.add_edge(st, states[ops[i+2][0]])
            if op in ("rjmp", "breq"):
                graph.add_edge(st, states[arg])
                ins[st[0]] = (size, op, hex(states[arg][0]))
        if extra:
            graph.add_edge(states[extra[0]], states[extra[1]])
        return self.certify(self.archive, "", graph, states["start"], ins)

    def test_entry_distinct_from_identical_post_cmp_gate(self):
        for base, below in ((0, False), (0x1000, True)):
            with self.subTest(cmp_below_entry=below):
                report = self.check(cmp_below_entry=below)
                self.assertEqual(report["gateInstructions"], [hex(base+i) for i in range(2, 12, 2)])
                self.assertEqual(int(report["cmpServiceAdmissionGate"], 16) < base, below)

    def test_lower_vector_must_recheck_pending_advance(self):
        report = self.check()
        self.assertEqual(report["pendingGateThroughNopUpperCycles"], 2)
        paths = report["resumePaths"]
        # CLI, LDS, two conservative 3-cycle skips, SEI, NOP.
        self.assertEqual(paths["afterLower"]["firstCliToPendingAdmission"], 11)
        self.assertEqual(paths["afterLower"]["toOpen"], 11)
        # A lower IRQ can still return to the last CMP CLI, NOP, RETI.
        self.assertEqual(paths["afterLower"]["toReti"], 7)
        # With later visibility the unrestricted closed tail remains possible.
        for context in ("afterGate", "afterE"):
            self.assertEqual(paths[context]["toReti"], 30)
            # The path to idle traverses one extra two-cycle branch.
            self.assertEqual(paths[context]["toOpen"], 15+2)
        self.assertNotEqual(report["idleCorrectionAdmissionGate"], report["gateEntry"])
        self.assertNotEqual(report["idleCorrectionReturnGate"], report["idleCorrectionAdmissionGate"])

    def test_invalid_pair_rejected(self):
        for mutation in (
            dict(change={"mask": "sbrs r0, 2"}), dict(change={"flag": "sbis 0x15, 2"}),
            dict(change={"enable": "lds r0, 0x006f"}), dict(change={"flag": "sbis 0x16, 1"}),
            dict(change={"disabled": "rjmp pre"}), dict(change={"absent": "rjmp pre"}),
            dict(omit="first_nop"), dict(omit="second_nop"), dict(omit="third_nop"),
            dict(change={"second_nop": "sei"}), dict(change={"third_nop": "sei"}),
            dict(extra=("dispatch", "second_nop")), dict(extra=("dispatch", "third_nop")),
            dict(omit="post2"), dict(extra=("dispatch", "post2")),
            dict(omit="e_nop"), dict(gap=True),
            dict(omit="first_cli"), dict(omit="e_cli"),
            dict(extra=("post_cli", "enable")), dict(extra=("post_cli", "e")),
            dict(extra=("post_cli", "first_cli")), dict(extra=("post_cli", "e_cli")),
            dict(extra=("first_cli", "dispatch")),
            dict(omit="idle_a"), dict(omit="idle_cli"),
            dict(extra=("dispatch", "idle_b")),
            dict(omit="idle_done2"), dict(omit="idle_done_cli"),
            dict(extra=("dispatch", "idle_done4")),
        ):
            with self.subTest(mutation=mutation), self.assertRaises((AssertionError, ValueError)):
                self.check(**mutation)


class MillisecondDelayMarkerTest(unittest.TestCase):
    """Exercise the actual IRQ traversal with declared synthetic call paths."""

    @classmethod
    def setUpClass(cls):
        import runpy
        from pathlib import Path
        cls.inventory = staticmethod(runpy.run_path(
            str(Path(__file__).with_name("irq-mask-cfg.py")))["inventory"])

    def check(self, wrapped=False, wrapper_present=False, enabled=False,
              backend="delay"):
        from types import SimpleNamespace
        from unittest.mock import patch

        def instruction(pc, raw, op, args=""):
            return f" {pc:x}:\t{' '.join(f'{b:02x}' for b in raw)} \t{op}\t{args}\n"

        def call(pc, dest):
            return instruction(pc, b"\x0e\x94" + (dest // 2).to_bytes(2, "little"),
                               "call", f"0x{dest:x}")

        vector = 17 if enabled else 25
        dump = f"00000100 <__vector_{vector}>:\n"
        pc = 0x100
        if enabled:
            # Only Timer1 may reopen I, after clearing its own OCIE1A.
            dump += instruction(pc, b"\x80\xe0", "ldi", "r24, 0x00")
            dump += instruction(pc + 2, b"\x80\x93\x6f\x00", "sts", "0x006F, r24")
            dump += instruction(pc + 6, b"\x78\x94", "sei")
            dump += instruction(pc + 8, b"\x00\x00", "nop")
            pc += 10
        dump += call(pc, 0x180 if wrapped else 0x200)
        dump += instruction(pc + 4, b"\x18\x95", "reti")
        if wrapped or wrapper_present:
            dump += "00000180 <HAL::delayMilliseconds(unsigned int)>:\n"
            dump += call(0x180, 0x200)
            dump += instruction(0x184, b"\x08\x95", "ret")
        dump += f"00000200 <{backend}>:\n"
        dump += instruction(0x200, b"\x08\x95", "ret")
        dump += "00000300 <delayMicroseconds>:\n"
        dump += instruction(0x300, b"\x08\x95", "ret")
        files = {
            "synthetic/verification.json": b'{"status":"verified"}',
            "synthetic/symbols.txt": f"00000100 00000010 T __vector_{vector}\n".encode(),
            "synthetic/disassembly.txt": dump.encode(),
        }
        # Isolate one declared vector; its complete interprocedural graph,
        # SREG propagation and delay-return detection remain the real code.
        with patch.dict(self.inventory.__globals__, {"VECTORS": (vector,)}):
            return self.inventory(SimpleNamespace(read=files.__getitem__), "synthetic")[vector]

    def test_inlined_wrapper_still_reports_masked_delay(self):
        self.assertEqual(self.check()["maskedDelayReturnChains"],
                         [["__vector_25+0x4"]])

    def test_retained_wrapper_reports_nested_masked_delay(self):
        self.assertEqual(self.check(wrapped=True)["maskedDelayReturnChains"],
                         [["__vector_25+0x4", "HAL::delayMilliseconds(unsigned int)+0x4"]])

    def test_direct_call_is_tracked_with_unused_wrapper_present(self):
        self.assertEqual(self.check(wrapper_present=True)["maskedDelayReturnChains"],
                         [["__vector_25+0x4"]])

    def test_interrupt_enabled_delay_is_not_reported_as_masked(self):
        for wrapped in (False, True):
            self.assertEqual(self.check(wrapped=wrapped, enabled=True)["maskedDelayReturnChains"], [])

    def test_missing_backend_is_rejected_even_with_wrapper_present(self):
        with self.assertRaises(KeyError):
            self.check(wrapper_present=True, backend="unknown_millisecond_backend")


if __name__ == "__main__":
    unittest.main()
