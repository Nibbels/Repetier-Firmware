# UI resource investigation prompted by zScan

## Decision and measured baseline

The owner asks whether the common LCD/UI/menu implementation should take
priority over further scan-message trimming. Yes: the remaining scan-only
wording opportunities are measured in hundreds of bytes, while the RF2000v2
candidate still needs at least 6554 B after the small presentation reduction.
The shared UI is a sufficiently large, concrete next investigation. Its total
size is not an estimate of removable bytes.

The inspected baseline is immutable source
`d3af35b5a0c2ac555b307623922154e764ad18b2`, RF2000v2 diagnostic ELF SHA256
`099d5947553e5d7fdae5801e7069e07cbfb7fded9334158421804a29effcdb1e`.
That image failed its Flash guard. Attribution uses unique linked address/size
ranges, not source-file line counts or sums of alias names.

| Directly attributable UI group | Flash bytes |
| --- | ---: |
| UIDisplay linked functions | 30736 |
| UIDisplay private Flash strings/tables | 594 |
| Menu/page structures | 2276 |
| Menu/page strings | 2789 |
| Other ui-prefixed objects | 422 |
| LCD/boot and panel helper functions | 648 |
| Glyphs, rounding/row tables and other exclusive data | 227 |
| Total directly attributed core UI | 37692 |

This consists of 31384 B code and 6308 B Flash objects. The
[complete inventory](evidence/ui-inventory-d3.json.gz) lists each unique linked
range. It keeps ThermalEmergency panel helpers, PanelMotion interoperation,
and the shared Com subsystem in separate groups instead of inflating the core
UI subtotal. This is a conservative attributable subset, not the whole cost
of every operation reachable from a menu.

The largest code symbols are `parse` 7636 B, `changeSetting` 3574 B,
`executeCommandAction` 3192 B, `nextPreviousAction` 2422 B,
`changeMicrostepSetting` 1562 B, `changeExtruderSetting` 1470 B and
`changeMotionSetting` 1410 B. Communication functions and their text objects
are shared with the host protocol and are excluded from this UI subtotal.

Recovering the outstanding budget would require roughly 18% of this measured
UI block. No such saving has been demonstrated. A useful next patch must have
an exact linked before/after result and preserve the operator workflows.

## Concrete opportunities and their limits

The [source/template/linked-string audit](evidence/ui-liveness-d3.json.gz)
includes all four preprocessed menu configurations and 151 actual linked
ui-prefixed template strings. Its candidate findings are:

| Candidate | Measured current storage/code affected | Interpretation |
| --- | ---: | --- |
| Twelve groups of byte-identical menu/page text | 164 B duplicate payload | Share strings; added pointer/code cost still needs a build. |
| Plain display/edit rows with unused entry metadata | 76 wrappers, 532 B | A simpler representation could remove wrappers, but reader changes consume code and require admission review. |
| Five live motor-current renderers | 558 B attributed code | Factor by selected motor while preserving output. |
| Three manual-position-mode renderers | 638 B attributed code | Share formatting while retaining Z pause/precision and XY offset distinctions. |
| Acceleration and feedrate renderers | 242 B and 286 B attributed code | Select the axis once, then reuse identical formatting. |
| PID/extruder fields | 902 B enclosing group | Reuse selected-controller lookup; the entire group is not removable. |

These are affected-code sizes or data payloads, **not savings estimates**, and
the rows must not be summed as a promised Flash reduction. The simple shared
renderer families are more promising than deleting short operator messages.

No shipped template consumer was found for `%Dx/%Dy`, `%HO`, `%PN`, `%LL`,
`%Se`, `%Xl`, `%er`, `%X0` through `%X9`, or `%la`. The linked source spans for
these candidates total only 376 B. Several remain documented custom-template
placeholders, so absent shipped consumers do not establish that the feature
contract may be removed. Preserve or explicitly resolve that contract first.

Earlier output-cleanup changes such as compact SenseOffset/PID wording,
the bed-scan prefix, and quiet ZOS progression are already incorporated in
this source. The draft state of their historical PR does not make those
savings available a second time.

## Bounded first work package

Start with `UiFormatting.cpp`, active templates in `UiLang.h`/`UiMenu.h`, and
module-owned flash templates. Produce a consumer table for each field on all
four configured boards, then remove provably unreachable branches and share
repeated numeric formatting where this reduces linked cost. Inspect all
`UI_STATUS`, `setStatusP`, `showMessage` and `showMyPage` consumers as well as
the menu declarations. Historical placeholder comments are not live consumers.

RAM/host status and firmware flash templates have distinct contracts: M117 is
literal, while firmware-owned templates may expand fields. Preserve truncated
field handling, bounded message expansion and the existing per-template
scratch-value behavior. Treat any unsupported configuration or undocumented
consumer as an unresolved reachability question rather than deleting it.

Keep the emergency panel, ISR key/jog-stop path, normal action dispatch,
menu admission filters, pause/homing ownership and serial ACK/resend protocol
outside this initial formatting/data patch. Their independent safety and
service contracts should not be obscured by a general UI rewrite.

Existing affected checks include UI numbers, literal status/width, panel
dispatch, workflows and confirmation, thermal emergency panel/unwind and LCD
GPIO behavior. Changed image layout needs fresh linked identities and final
four-board Flash/recovery/SRAM/stack checks; predecessor hashes do not qualify
the result.

## Ownership and preserved scan work

The existing zScan work is saved on its research/update branches and PR #128.
Its fit, drift admission, physical clearance and protection requirements remain
the selected implementation. The current candidate is not ready for deployment.

Task0032/0039 remains the sole production integrator on `ai-firmware-review`.
The UI investigation must be serialized with that owner's current source.
Task0040 is a narrower deferred operator-guidance restoration task, not a
general renderer rewrite. This handover records a new measured priority and
does not silently assign global UI ownership to Task0040 or alter CI.
