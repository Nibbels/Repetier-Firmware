"""Current AVR PrintLine addresses used by linked fixtures, checked against ELF DWARF."""

SLOT_SIZE = 65
QUEUE_CAPACITY = 40
QUEUE_METADATA = QUEUE_CAPACITY * SLOT_SIZE
QUEUE_COUNT = QUEUE_METADATA + 4
QUEUE_SIZE = QUEUE_COUNT + 1

LOOKAHEAD = (28, {'speedX': 0, 'speedY': 4, 'speedZ': 8, 'speedE': 12, 'invFullSpeed': 16,
                  'distance': 20, 'accelerationPrim': 24})
ACCELERATION = 24 + LOOKAHEAD[1]['accelerationPrim']
PROFILE = 24 + LOOKAHEAD[0]
PROFILE_MEMBERS = {'vMax': 0, 'vStart': 2, 'vEnd': 4, 'advanceL': 6}
V_MAX = PROFILE + PROFILE_MEMBERS['vMax']
V_START = PROFILE + PROFILE_MEMBERS['vStart']
V_END = PROFILE + PROFILE_MEMBERS['vEnd']
ADVANCE = PROFILE + PROFILE_MEMBERS['advanceL']
REMAINING = PROFILE + 8
TASK = REMAINING + 4

PRINT_LINE = (SLOT_SIZE, {'joinFlags': 0, 'flags': 1, 'primaryAxis': 2, 'dir': 3,
                          'delta': 4, 'fullSpeed': 20, None: 24, 'stepProfile': PROFILE,
                          'stepsRemaining': REMAINING, 'task': TASK})
STEP_PROFILE = (8, PROFILE_MEMBERS)
MOVE_QUEUE = (QUEUE_SIZE, {'slots_': 0, 'active_': QUEUE_METADATA, 'readIndex_': QUEUE_METADATA + 2,
                           'writeIndex_': QUEUE_METADATA + 3, 'count_': QUEUE_COUNT})
