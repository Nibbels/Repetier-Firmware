# Ready X/E scoped linked-work costs

The current full linked CFG path budget tracks visited work tags and
maximal own/admission-blocked execution of each tag combination. Keep
the graph, feedback/loop witnesses, charge functions and global maximum
unchanged. Add two descriptive landmarks to split classes, not to
prune data branches from the unconditional safety analysis.

* cmpPendingWork: exact reached entries of the linked
  ZMotion::correctionLimited and CmpCadence::level clones. In the
  reviewed ZMotion implementation these helpers are called by
  correctionCanMove, correctionDelaysQueue, correctionRetryAt,
  stepCorrection or balanceOpposingCorrection only after establishing
  nonzero pending correction. A zero-target/applied, no-Z, no-publication
  ready X/E chain cannot visit either. Stable nonzero-CMP cases retain
  all such paths, including denied or not-yet-due service.
* queueNominalZ: uniquely annotated actual LDI 15 / STS to the
  ZMotion::correctionCadence_ byte in the linked queue performMove
  specialization, from the inlined stepPath reset. Confirm symbol
  address, register, opcode, source annotation and function context.
  This exact store belongs to the nominal Z path, not the autonomous
  CMP helper. The no-Z-slot contract excludes it. It need not tag every
  Z-related calculation to be a valid necessary exclusion.

The source review already pins the relevant StepExecutor and ZMotion
spans plus CmpCadence and ExtrusionOutput. Actual linked replay asserts
the forbidden tags never occur. In Advance-disabled prepared chains
with zero initial lead and no mode changes, updateAdvanceSteps returns
before setLeadSteps and idle cannot release nonzero lead. Exclude
advanceLead only for these chains. Direct owner tags already excluded
by the same ready-chain contract. Compute scoped plan, transition,
rare, long, idle and E-wait costs from retained linked classes;
retain raw all-class cost fields and global releaseProof=false.
Do not infer exclusions from observed maxima.

All four original #1735 disassemblies contain the exact two helper
symbols and a unique queue reset-store pair. Full linked qualification
and comparison of aggregate unchanged safety costs still required.
No production change; no final admission, no flash authorization.
