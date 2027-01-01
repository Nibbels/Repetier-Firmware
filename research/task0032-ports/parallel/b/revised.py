"""X44 after changing ECMP to forward deposition. Keep separate CI pins."""
from .images import verified

SOURCE = '28e1858993da11ef2d3a5470f8c3ee63fc26de21'
PINS = {
    1437: ('5e655a65c858db70a9aa41fe090bf84f2cc410d5a2b3e41e21f9eb3a0c83391a',
           '8a7f02a88c48dfea1abcc14bd87194c69a3fdff0a42e30a516f733346397057d',
           '3b1cbbee65f05033e04fcbb8a880546a677d8f55b8e368e4501ecaf9853c11ff'),
    3001: ('a2df6ae2e4883ffa3ff86faa09664d3c3c273377db68b7af415d7c761c3c63d7',
           '64311861453194c9152fe40a71436efdc292c5ccc57d1eddbdd4902778730b78',
           'cea14efb47223843226419e8afc5e643f3ca87a109dda92a6960f5e2e13d2944'),
}


# Both workflows failed. Only the exact failed artifacts are accepted for diagnosis.
ARDUINO_FAILURE = ("host/task0032-refill-arrival: Command '['/usr/bin/python3', '/home/runner/work/Repetier-Firmware/Repetier-Firmware/tests/task0032-refill-arrival.py']' returned non-zero exit status 1.",)


def load(path, number):
    return verified(path, PINS[number], SOURCE, 0x31364, 0x2ee4a,
                    ARDUINO_FAILURE if number==3001 else ())
