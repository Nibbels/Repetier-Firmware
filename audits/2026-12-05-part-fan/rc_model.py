#!/usr/bin/env python3
"""Stationary voltage across a resistor and capacitor in parallel.

The switch connects a series resistance and a DC source during ON. During OFF
the source is disconnected, so discharge occurs through the load. The source
represents the supply after an idealized constant diode drop. The ohmic load
is a numerical example, not a model of fan speed, commutation or startup.
Run with Python 3 and Matplotlib to print a check table and draw kennlinie.png.
"""

from itertools import groupby
from math import expm1, gcd, isclose
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


SOURCE_V = 12.0
SERIES_OHM = 1.0
LOAD_OHM = 120.0
C_F = 220e-6
TICK_S = 256e-6
ON_LIMIT_V = SOURCE_V * LOAD_OHM / (SERIES_OHM + LOAD_OHM)
TAU_ON_S = C_F * SERIES_OHM * LOAD_OHM / (SERIES_OHM + LOAD_OHM)
TAU_OFF_S = C_F * LOAD_OHM


def pwm_cycle(code, divisor):
    # Firmware holds the PWM pin high continuously at code 255.
    high_ticks = 256 if code == 255 else code
    return [(True, high_ticks * divisor), (False, (256 - high_ticks) * divisor)]


def pdm_cycle(code):
    # Starting at zero fixes the phase of a full accumulator period.
    error = 0
    levels = []
    for _ in range(256 // gcd(code, 256)):
        total = error + code
        levels.append(total >= 256)
        error = total % 256
    return [(high, sum(1 for _ in group)) for high, group in groupby(levels)]


def stationary_voltage(cycle):
    """Return exact periodic mean, min and max using piecewise RC solutions."""
    intervals = []
    from_zero = 0.0
    period_over_tau = 0.0
    for high, ticks in cycle:
        if ticks == 0:
            continue
        dt = ticks * TICK_S
        limit = ON_LIMIT_V if high else 0.0
        tau = TAU_ON_S if high else TAU_OFF_S
        fraction = -expm1(-dt / tau)
        intervals.append((dt, limit, tau, fraction))
        from_zero += (limit - from_zero) * fraction
        period_over_tau += dt / tau

    # Over one complete cycle U_end = A*U_start + from_zero.
    # In a periodic solution U_start = U_end and A = exp(-sum(dt/tau)).
    voltage = from_zero / -expm1(-period_over_tau)
    low = high = voltage
    integral = 0.0
    period = 0.0
    for dt, limit, tau, fraction in intervals:
        integral += limit * dt + (voltage - limit) * tau * fraction
        voltage += (limit - voltage) * fraction
        low = min(low, voltage)
        high = max(high, voltage)
        period += dt
    return integral / period, low, high


def draw():
    modes = [
        ("PWM · Teiler 1", "#2468a2", "-", lambda n: pwm_cycle(n, 1)),
        ("PWM · Teiler 3", "#b56313", "--", lambda n: pwm_cycle(n, 3)),
        ("PWM · Teiler 7", "#686387", "-.", lambda n: pwm_cycle(n, 7)),
        ("PDM", "#008070", "-", pdm_cycle),
    ]
    codes = range(256)
    fig, (full, detail) = plt.subplots(
        1, 2, figsize=(11.0, 5.7), sharey=True,
        gridspec_kw={"width_ratios": [1.50, 1.0]},
    )
    fig.subplots_adjust(left=0.075, right=0.972, top=0.695, bottom=0.17, wspace=0.15)
    color_text = "#21354a"
    fig.text(0.075, 0.931, "Spannung am gefilterten Lüfterausgang",
             fontsize=21, weight="bold", color=color_text)
    fig.text(0.075, 0.871, "RC-Ersatzmodell  ·  12 V hinter idealisierter Diode  ·  "
             "1 Ω in Reihe  ·  220 µF parallel zu 120 Ω Last", fontsize=11, color=color_text)
    print("n = 32         Mittel [V]    Min [V]    Max [V]")
    for label, color, line, make_cycle in modes:
        values = [stationary_voltage(make_cycle(n)) for n in codes]
        mean = [point[0] for point in values]
        print(f"{label:<14} {mean[32]:9.5f}   {values[32][1]:8.5f}  {values[32][2]:8.5f}")
        for ax in (full, detail):
            ax.plot(codes, mean, color=color, linestyle=line, linewidth=2.2, label=label)
        detail.scatter(32, mean[32], s=28, facecolor=color, edgecolor="white", linewidth=0.7,
                       zorder=4)
        text_y = mean[32] + (0.18 if label == "PWM · Teiler 3" else 0)
        detail.annotate(f"{mean[32]:.2f} V".replace(".", ","), (32, text_y),
                        xytext=(6, 3), textcoords="offset points", color=color,
                        weight="semibold", fontsize=8.5,
                        bbox={"facecolor": "white", "edgecolor": "none", "pad": 0.3})

    full.set_xlim(0, 255)
    full.set_xticks([0, 32, 64, 96, 128, 160, 192, 224, 255])
    detail.set_xlim(0, 48)
    detail.set_xticks([0, 8, 16, 24, 32, 40, 48])
    full.axvspan(0, 48, color="#eaf1f6", alpha=0.7, linewidth=0, zorder=-1)
    detail.axvline(32, color="#95a7b5", linewidth=1.0, zorder=0)
    for ax, title in ((full, "Gesamter Stellbereich"), (detail, "Ausschnitt 0 bis 48")):
        ax.set_title(title, fontsize=11, color=color_text, weight="bold", loc="left", pad=9)
        ax.set_xlabel("Stellwert am Modulator", fontsize=10, color=color_text, labelpad=6)
        ax.set_yticks(range(0, 13, 2))
        ax.set_ylim(-0.15, 12.3)
        ax.grid(axis="y", color="#dce4e9", linewidth=0.7)
        ax.tick_params(length=0, pad=5, colors="#42586a", labelsize=9)
        for direction in ("top", "right"):
            ax.spines[direction].set_visible(False)
        for direction in ("bottom", "left"):
            ax.spines[direction].set_color("#aebdc8")
    full.set_ylabel("Mittlere Klemmenspannung (V)", fontsize=10, color=color_text, labelpad=7)
    handles, labels = full.get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper left", bbox_to_anchor=(0.07, 0.84), ncol=4,
               fontsize=10, handlelength=2.3, frameon=False, labelcolor=color_text)
    fig.text(0.075, 0.037,
             "Stationäre Mittelwerte an einer ohmschen Ersatzlast. Für Motorstart und Drehzahl "
             "wird die Kennlinie des Lüfters benötigt.", fontsize=9, color="#526675")
    fig.savefig(Path(__file__).with_name("kennlinie.png"), dpi=160, facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    # Code 1 has one ON tick and 255 OFF ticks under PWM divisor 1 and PDM.
    assert isclose(stationary_voltage(pwm_cycle(1, 1))[0], stationary_voltage(pdm_cycle(1))[0])
    assert isclose(stationary_voltage(pwm_cycle(255, 7))[0], ON_LIMIT_V)
    assert stationary_voltage(pdm_cycle(0))[0] == 0.0
    draw()
