# RF2000-X44 · Warum aus 98 mm/s auf der Geraden 58,46 mm/s werden

**Arduino #3000 und Native #1436 liefern für die 80-mm-Fahrt mit
Extrusion dieselbe Spur.** Zwischen den Messpunkten vergehen
1.143,95 ms bei einer nominellen Periodensumme von 682,73 ms.
Allein die Timer1-Arbeit für den gegenwärtigen Einzelschrittpfad
braucht bereits 789,20 ms. Im Messabschnitt gibt es keinen
Empfangsinterrupt. Das nächste G1 spielt hier keine Rolle, die
ganze Strecke steckt in einem einzigen Befehl.

## Zeit zwischen den X-Flanken

Die [Fahrt](solo_speed_pair.py) verwendet die unveränderte
[Referenz](../solo_group_long.md) mit X von 9,4 bis 89,4 mm,
E3,2 und F5880. Sie enthält ein synthetisches Bettgitter und eine
Hotend-Anforderung. Der [Abgleich](solo_speed_split.py) übernimmt
die mittleren 10.190 X-Abstände und lässt an beiden Enden jeweils
1.000 aus. Alle 12.191 X-Flanken und netto 896 E-Schritte sind
vor M114 ausgegeben. Die folgenden Beträge gelten für das mittlere
Fenster, ohne Verallgemeinerung auf eine mechanische Höchstgeschwindigkeit.

| Abschnitt oberhalb der Referenz von 1.072 Takten je Abstand | Takte | Anteil an der Mehrzeit |
|---|---:|---:|
| Bis zur nächsten Fälligkeit von Timer1 über die Referenz hinaus | 400.480 | 5,43 % |
| Von Fälligkeit bis zur Auswahl des Interrupts | 182.546 | 2,47 % |
| Von Auswahl bis zur X-Flanke, eigene Arbeit von Timer1 | 6.110.968 | 82,81 % |
| Im selben Abschnitt verschachtelte Dienste | 685.594 | 9,29 % |
| Summe | 7.379.588 | 100 % |

[StepExecutor.cpp](https://github.com/Nibbels/Repetier-Firmware/blob/c48c392c0f0d8cd2fa074e57079126c48d5ed70c/Repetier/StepExecutor.cpp)
nimmt für die nächste Periode den Zeitstempel an der aktuellen
Flanke. Der Queuepfad zieht die Zeit für den folgenden Eintritt
nicht ab. Bis zur neuen Flanke vergehen durchschnittlich noch
600 Takte eigener Arbeit und 67 Takte anderer Interrupts. Der
Aufschlag ist gemessen. Ihn einfach vom Termin abzuziehen würde
keine frühere sichere Ausführung belegen.

Ein zweiter Abgleich ordnet dieselben 18.303.268 Takte ihren
CPU-Nutzern zu. Auf Timer1 entfallen 12.627.262, auf E 281.624,
PWM und ADC 1.374.017, Überlauf 89.490, TX 1.637 und auf das
Hauptprogramm 3.929.238. Die beiden Zerlegungen lassen sich nicht
addieren. Ein Teil der Arbeit erfolgt bereits während der nominellen
Periode. Dass noch Zeit für das Hauptprogramm bleibt, bedeutet
keine frei einsetzbare Reserve an der nächsten Flanke.

## Grenzen des Planers

[Die Einzelachsenprüfung](../solo_limits.py) wiederholt je Bild 694
Aufrufe der verknüpften Bewegungsplanung einschließlich 50 erwarteter
Ablehnungen. Die Ausgaben von #2992, #3000 und #1436 stimmen überein.
Für XY32 bei Werkskalibrierung, 98 mm/s nach M220 und hinreichender
Queuebelegung ohne laufende Nachschubbegrenzung ergeben die reinen
X-Proben 14.939 Schritte/s, aufgerundet 1.072 Takte als Periode.
Die 512-Takt-Grenze greift hier nicht. Die 80-mm-Fahrt ist ein
getrennter Versuch mit Extrusion, Referenzperiode wie im früheren
[Vergleich](../solo_rate.md).

## Nachprüfung

Ab `research/task0032-ports`, Linux, aktive Assertions, CPython
3.12.16, PyPy 3.11.13, g++ 14.2.0. `CURRENT` ist der unveränderte
Checkout `c48c392c`. `FW` bezeichnet `35798809` für die vorbereiteten
EEPROM-Daten, `NEW` das Archiv #2992. Die Archive `CANDIDATE`
und `NATIVE` sind [#3000 und #1436](https://github.com/Nibbels/Repetier-Firmware/blob/ecdd5e918571e5f3a70a7633a95953fedce68066/coordination/tasks/Task0032-auto.md#eingaben-für-die-gemeinsame-abnahme-von-0032-und-0039).
Bootloader und avr-objdump wie beim [Bildvergleich](solo_focus_pair.md#wiederholen).
Der native Planertest verwendet seine eigene ELF. Für den Interpreter
liest er zwei Sketchheader aus dem Arduino-Archiv und prüft sie
gegen den Quelltext und die nativen Eingabehashes.

```sh
set -eu
mkdir -p "$out"
python3 -B solo_limits.py "$FW" "$NEW" > "$out/2992"
python3 -B solo_limits.py "$CURRENT" "$CANDIDATE" > "$out/3000"
python3 -B solo_limits.py "$CURRENT" "$NATIVE" "$CANDIDATE" > "$out/1436"
cmp "$out/2992" "$out/3000"
cmp "$out/3000" "$out/1436"
g++ -std=c++17 -ffp-contract=off -Wall -Wextra -Werror -O2 -I"$CURRENT/Repetier" solo_ranges.cpp -o "$out/ranges"
"$out/ranges" > "$out/host"
for kind in arduino native
do
  pypy3 -B -m joint.solo_speed_pair "$kind" "$FW" "$NEW" "$BOOT" "$OBJDUMP" "$CANDIDATE" "$NATIVE" "$out/$kind"
done
python3 -B -m joint.solo_speed_split "$out/arduino" "$out/native" > "$out/result"
sha256sum "$out/3000" "$out/host" "$out/arduino" "$out/result"
```

| Ausgabe mit LF | SHA-256 |
|---|---|
| Planer je Bild | `449f02bb9eef399361cd10814ca7c55fe71889d3a4aedec227cd159272c216fa` |
| Hostgrenzen | `555dc9b2f47d11bdf94ec250dbcfee7a4f10652095cd84e162e2d47a534346f1` |
| 80-mm-Rohspur je Bild | `1f4444f41828cddbf0c1b59d5fd3e0e9fb08e1d6283e1f770cf89f7d6497de0d` |
| Zeitaufteilung | `f0c214609cf1bbb3b1a6e57d9c93ceb7ce67a15274e479142af761f7a4944ebe` |
