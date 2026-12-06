# Drive system

This page describes the design and candidate implementation in [PR #117](https://github.com/Nibbels/Repetier-Firmware/pull/117). [Motion timing](motion-timing.md) records the current evidence and pending admission proof.

| Layer | Responsibility | Source |
| --- | --- | --- |
| Command and application | Interpret a command, apply process and protection policies, request motion | [G-code entry points](gcodes.md), [printer state](../Repetier/Printer.cpp) |
| Geometry and planning | Transform calibrated millimetres and feed rates into exact signed step counts, calculate lookahead and publish a prepared move | [MotionPlanner](../Repetier/MotionPlanner.cpp), [MoveQueue](../Repetier/MoveQueue.cpp) |
| Execution | Account for progress in steps and ticks, arbitrate queued and guarded moves, handle compare deadlines, controlled stopping and publication | [StepExecutor](../Repetier/StepExecutor.cpp), [HAL](../Repetier/HAL.cpp), [ZMotion](../Repetier/ZMotion.cpp) |
| Physical E output | Accept nominal and ECMP demand and optional Advance lead. Own pulse timing, direction and signed pending steps in both modes | [ExtrusionOutput](../Repetier/ExtrusionOutput.h), [PhysicalEClock](../Repetier/PhysicalEClock.h) |

For a normal print move, the planner prepares the queue entry and Timer1 drives its execution. Guarded direct moves use the shared executor and protection boundaries with their own admission. The E publisher and Timer0 COMPA service are coordinated through a shared physical output owner. First-layer correction, Z compensation and material response remain documented in their [process references](first-layer-control/README.md).

The numeric domain distinguishes host nominal rate, actual reduced or braking rate, representation, service capacity and mechanical or electrical limits. Exact steps, direction and terminal behavior are required throughout. The E-chain replays exercise the linked candidate and record conditional demand and service. Whole-workload bounds for nested interrupts and foreground publication remain part of the [motion-domain proof](https://github.com/Nibbels/Repetier-Firmware/blob/2e89bbc5c441c4a0d6607700163421483e37b5bf/coordination/tasks/Task0032-motion-domain.md). [Linked E chains](../tools/task0032/advance_chain_linked.py)
