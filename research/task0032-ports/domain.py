"""Conditional physical E service. All prices are CPU clocks.
The tests of arithmetic boundaries are independent of motion admission.
"""


# k is the count of full or partial compare chunks.
def service(R, i):
    K = (i + 253) // 254
    B = 64 * (i + 2 * K) + K * R
    D = 42 * 64 + R
    F = R + 129 + max(0, D - B) + D
    return B, F


def check(rows, *, single=False):
    expected = {"RF1000": 4096, "RF2000": 4673, "RF2000v2": 4673, "RF2000-X44": 4225}
    assert rows == ({"RF2000-X44": expected["RF2000-X44"]} if single else expected)
    checked = 0
    for name, R in rows.items():
        calibrated = (79, 40, 20) if name.endswith("v2") else (72, 36, 18)
        for i in [*range(1, 1025), 4095, 4096, 65535, 65536, 2**32 - 1]:
            B, F = service(R, i)
            assert R + 192 <= B and 0 < F <= R + 129 + 39 * 64 + 42 * 64 + R
            assert 10 * F < 32 * B
            h = 1 + (80 * B + 9 * (F + B)) // (10 * B)
            assert h <= 12
            for n in range(2, 65):
                for e in range(1, n + 1):
                    need = 20 * B * e
                    slots = 9 * (n - 1)
                    t = (need + slots - 1) // slots
                    assert (t - 1) * slots < need <= slots * t
                    checked += 1
            if i in calibrated:
                assert h == 11

                def threshold(n, e):
                    return (20 * B * e + 9 * (n - 1) - 1) // (9 * (n - 1))

                # Illustrative integer ceilings, never inferred from requested speed.
                print(
                    name,
                    dict(
                        interval=i,
                        B=B,
                        F=F,
                        excess=h,
                        period30=threshold(30, (2, 4, 7)[calibrated.index(i)]),
                        period9=threshold(9, (1, 2, 3)[calibrated.index(i)]),
                        withoutAdvance=F + 2 * B,
                    ),
                )
    print("Integer period boundaries and immediate negative controls:", checked)
    cases = 0
    for n in range(1, 129):
        for e in range(n + 1):
            # Independent signed phase recurrence, arbitrary consecutive range.
            balance = 0
            sums = [0]
            for j in range(1, n + 1):
                balance -= e
                book = int(balance < 0)
                balance += n * book
                sums.append(sums[-1] + book)
                assert sums[-1] == (j * e + n - 1) // n
            for width in range(1, n + 1):
                a = (width * e + n - 1) // n
                assert sums[-1] - sums[-1 - width] == width * e // n
                assert n * (sums[-1] - sums[-1 - width]) <= e * (width - 1) + n
                for l in range(n + 1 - width):
                    demand = sums[l + width] - sums[l]
                    assert demand <= a and n * demand <= e * max(width - 2, 0) + 3 * n
                    cases += 1
    print("Ordered contiguous slices", cases)
    print("shared profile ceilings M / window / drain")
    B, F = service(rows["RF2000-X44"], 36)
    for M in (2, 19, 21, 22, 24, 16383 + 12):
        print(M, F + (M - 1) * B, F + M * B)
