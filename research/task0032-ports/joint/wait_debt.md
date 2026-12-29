# X44 · Aufgeteilter Z-Warteaufruf vor Vergleich 16

**Ein reiner Zwischenaufruf direkt vor Vergleich 16 lässt für den
benötigten Z-Schritt bei 17 zu wenig Zeit.** Selbst auf der schnellsten
Stufe müsste die erste Z-Probe bei 17 mindestens 1.148 liefern. Für
einen Puls vor der TX-Auswahl bis +797 sind höchstens 761 möglich.
Es fehlen mindestens **387 Takte**.

## Welcher Rest entsteht

Es gelten die [Bedingungen für den Z-Warteweg](wait_clamp.md)
bei nichtnegativer gutgeschriebener Zeit, festem negativem Ziel,
Rückstand mindestens 322, freier Korrektur und bereitem Z-Motor
beim Fristentscheid. Die Queue behält denselben Besitzer. Die
Korrektur bleibt bis zum Zwischenaufruf ausführbar. Kein Stopp,
kein Scan, kein Direktauftrag, keine Umschaltung auf nominelles Z,
keine fremde Änderung an Stufe, Position oder Uhr. Die
[CTC-Zeitbasis](wait_cadence.md) zählt jeden Vergleich genau einmal
und beide Abschlussflags bleiben frei. Die alten Dienstgrenzen
gelten auch für den Zwischenaufruf.

Der reguläre Aufruf f verlangt 3.000. Nach einer Z-Flanke liefert
die Fristrechnung wieder 3.000. Nur ein Aufruf ohne Flanke mit
einer früheren Frist kann daher einen positiven Rest hinterlassen.
Seien B die Zeit nach der Gutschrift und K das aktuelle Stufenintervall.

* Die [letzte Probe](wait_clamp.md) liegt frühestens bei 926
  eigenen Takten. Mit vier Takten Reserve und Anhebung um 128
  gilt für den verkürzten TOP T die Schranke **1.050 bis 2.999**.
* Die Firmware speichert R = 3.000 − T, somit 1 bis 1.950.
  Bei einer künftigen Frist gilt T ≥ K − B. Auch wenn die Frist
  bereits bei der zweiten Probe erreicht wurde, ist deren Wert
  plus eins größer als K − B. Der nächste Aufruf g beginnt
  daher mit B + T + 1 ≥ K + 1. Die Ruhegrenze 102.034 bleibt
  bis zur Z-Probe außer Reichweite.
* g ist der reine Zwischenaufruf mit unverbrauchtem Sollrest.
  Für den vorläufigen TOP reichen selbst 423 + 381 + 192 + 4
  = 1.000 Takte. g gibt den Z-Puls aus und schreibt die Z-Uhr
  auf minus φ, die Probe nach der Flanke bei 0x3121c.
  Die nächste Stufenfrist ist mindestens 6.002 + φ.
  Der Sollwert R − 1 liegt höchstens bei 1.949. Seine Anhebung
  kann keinen weiteren Rest erzeugen.

## Bis zum nächsten Puls

C ist die letzte Zählerprobe in g. Im verknüpften Programm liegen
zwischen φ und C **447 eigene Takte und genau drei Öffnungen**.
Sie liegen bei 0xe7f2, 0xe7f4 und 0xe7f6. Selbst drei Einschübe zu
je 423 Takten sind zugelassen. Die Rechnung braucht keine bestimmte
Phase von PWM, E oder UART.

| Maßgeblicher TOP in g | Gutschrift beim Vergleich 16 | Höchstens |
|---|---|---:|
| Unveränderter Sollrest | R − φ | 1.950 − (534 − 4) = 1.420 |
| Anhebung | C − φ + 129 | 447 + 3 × 423 + 8 + 129 = 1.853 |

Vergleich 16 muss ohne Flanke TOP 3.000 liefern. Damit beträgt
die Gutschrift bei Vergleich 17 höchstens 4.854. Für einen erneuten
Puls braucht die Z-Probe mindestens 6.002 − 4.854 = **1.148**.
Der Treffer liegt bei +40 relativ zur Heizfunktion. Die Probe muss
vor der Flanke und der [vorbereiteten TX-Auswahl](wait_prior.md)
bei +794 liegen. Sogar bei einer Verschiebung bis +797 bleiben
einschließlich vier Takten Reserve nur 797 − 40 + 4 = **761**.
Für diesen Ausschluss ist der tatsächliche TOP von g unerheblich.

## Nachprüfung

Der [Prüfer](wait_debt.py) führt f und g mit erhaltenem SRAM,
Restwort, Z-Uhr, Position und Richtungszustand aus. Zwischen den
Vektoren wird keine Vordergrundausführung simuliert. Zählerzeit
am Eintritt und nach der Flanke ist ein kontrollierter Versatz.
Je Programm gibt es 1.152 Aufteilungen mit künftiger Frist, 768
mit schon erreichter Frist und 384 Kontrollen ohne Aufteilung.
Erfasst sind alle 15 negativen Folgestufen und der Neustart, je
zwei physische Richtungen und Rückstände, die drei E-Pfade und
zwei Zeitansätze. Die [Tests](wait_debt_test.py) prüfen alle
1.950 Restwerte, Fristgleichheit und die Grenze der ersten Probe.

Mit den [Referenzeingaben](../solo_auto.md#wiederholen) und aktiven
Assertions ab research/task0032-ports ausführen.

```sh
python3 -B -m unittest joint.wait_debt_test
python3 -B joint/wait_debt.py "$W/source" "$W/2995.zip" "$W/1431.zip" "$W/3000.zip" "$W/1436.zip"
```

Die vier Berichte und 760 gelesene Befehlsadressen stimmen überein.
SHA-256 der sortierten JSON-Zeile mit LF ist
`1e49b32dd5c9988fd49c90fa8d30b45f2942c99a2a3a2ed3f0dd02e5beabba4f`.

`conditional=True`, `runHistory=False`, `physicalAcceptance=False`,
`releaseProof=False`.
