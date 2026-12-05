"""Current AVR PrintLine addresses used by linked fixtures, checked against ELF DWARF."""

SLOT_SIZE = 85
QUEUE_METADATA = 24 * SLOT_SIZE
QUEUE_COUNT = QUEUE_METADATA + 4
QUEUE_SIZE = QUEUE_COUNT + 1

PROFILE = 68
PROFILE_MEMBERS = {'fAcceleration': 0, 'vMax': 4, 'vStart': 6, 'vEnd': 8, 'advanceL': 10}
V_MAX = PROFILE + PROFILE_MEMBERS['vMax']
V_START = PROFILE + PROFILE_MEMBERS['vStart']
V_END = PROFILE + PROFILE_MEMBERS['vEnd']
ADVANCE = PROFILE + PROFILE_MEMBERS['advanceL']
REMAINING = PROFILE + 12
TASK = REMAINING + 4

PRINT_LINE = (SLOT_SIZE, {'joinFlags': 0, 'flags': 1, 'primaryAxis': 2, 'dir': 3,
                          'delta': 4, 'fullSpeed': 20, None: 24, 'stepProfile': PROFILE,
                          'stepsRemaining': REMAINING, 'task': TASK})
STEP_PROFILE = (12, PROFILE_MEMBERS)
MOVE_QUEUE = (QUEUE_SIZE, {'slots_': 0, 'active_': QUEUE_METADATA, 'readIndex_': QUEUE_METADATA + 2,
                           'writeIndex_': QUEUE_METADATA + 3, 'count_': QUEUE_COUNT})
