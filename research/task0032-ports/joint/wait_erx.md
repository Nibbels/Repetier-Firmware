# X44 · E-Dienst vor dem ersten oder zweiten RX

**Die berechneten 1.278 Takte bis zum ersten UDR0-Lesen werden im
vorbereiteten Wartefall tatsächlich erreicht.** Die [Rechnung](wait_early.md)
und die [Ausführung](wait_erx.py) stimmen bei beiden E-Restzeiten
überein. Ein E-Schritt an derselben Stelle braucht weitere 75 Takte.
Die [getrennte Prüfung mit vier Eingangsbytes](wait_overlap.md)
enthält auch die Zeitlagen außerhalb der strengen Lesegrenze.

## Geänderte Vorbereitung

Gegenüber dem [Grundlauf](wait_grant_trace.md) sind Z und E0 wach,
bereit und freigegeben. Die Z-Position und der Sollstand beginnen
bei 1.000, das Korrekturziel bei −400, der Ist-Ausgleich bei null.
Die Rampe beginnt auf Stufe 15, die Zeitbasis liegt vor der
Periodengutschrift bei 48.016 und danach bei 51.017. Die negative Flanke ändert den
Motorstand auf 999. Die Z-Warteschwelle beträgt 320. Die alten
OCR3A- und OCR3B-Fristen liegen bei 14.400 und 7.000. Die
reservierte Bettprobe ist aktuell. Beide Anforderungen sind positiv.

Advance ist aktiv. Der letzte Richtungsbesitzer ist die Queue,
der Ruhezähler steht bei 70. Richtung und Ausgang stehen auf vorwärts, das
E-Intervall beträgt 36. TIMSK0 enthält auch OCIE0A. Im alten
Timer1 kostet der damit erreichte Flagtest bei `0xe7b2` zwei weitere
Takte. Für die [beiden TX-Dienste](wait_train.md) verschiebt sich
die erste UDRE-Flanke von 34 auf 36 und die zweite von 674 auf
676. Bei der zweiten Auswahl gilt B = −587, C = 676. Der
verbleibende Timer1 dauert weiterhin 611 Takte.

Der Timer0 startet bei 213 mit Teiler 64. OCR0A = 225 oder 241
ergibt das erste Flag 116 oder 1.140 Takte nach der zweiten
TX-Auswahl. Das erste Flag wird vor RX1 bedient, das zweite
während des ersten RX gesetzt und vor RX2 bedient. Überlauf und
COMPB folgen frühestens bei 2.036 und 2.100. Der Interpreter prüft
auch das Zurücksetzen des Flags, die neue Vergleichslage bzw.
das Abschalten, den Stack und die E0-Flanken.

## Dreierfolge bei TX bis 84

Die Tabelle zeigt Takte ab der zweiten TX-Auswahl bei `0xec26`
mit Markertreffer. Zeitlage ist der Abschluss des ersten Eingangsbytes.
Die folgenden beiden Byteenden haben jeweils 640 Takte Abstand.

| E-Vorgang | Position | Erste Zeitlage | Lesen 1 | Lesen 2 | Lesen 3 | RX3 beendet |
|---|---|---:|---:|---:|---:|---:|
| Leer, Rest null | vor RX1 | 1 | 1.267 | 1.351 | 1.435 | 1.484 |
| Warten 36 oder 40 | vor RX1 | 1 | 1.278 | 1.362 | 1.446 | 1.495 |
| Schritt | vor RX1 | 74 | 1.353 | 1.437 | 1.521 | 1.570 |
| Leer, Rest null | vor RX2 | 1 | 1.120 | 1.351 | 1.435 | 1.484 |
| Warten 36 oder 40 | vor RX2 | 1 | 1.120 | 1.362 | 1.446 | 1.495 |
| Schritt | vor RX2 | 1 | 1.120 | 1.437 | 1.521 | 1.570 |

Die 599 Fälle je Programm prüfen die Zeitlagen der Tabelle bis 84
einschließlich. Bei frühem Schritt sind dies nur elf Zeitlagen.
Die Ausführung reproduziert auf Arduino #2995 und #3000 sowie Native
#1431 und #1436 dieselben Verläufe und Speicherzustände. Die 1.246
abgerufenen Befehlsadressen schließen die [Prüfung der E-Dienste](wait_eprice.md)
mit 141 Fällen und sechs Gegenproben ein. Sie gelten für diese
Ausführungen. Der Erwerb des Heiztickets, das Einreihen des
Bewegungsauftrags und die vorherigen E- und Senderzustände sind
vorgegeben. Die Prüfungen beginnen am vorbereiteten Funktionsaufruf.
Die beiden Fälle mit positivem E-Rest testen den Dienst für sich.
Bei I = 36 verbraucht eine gewöhnliche Neuprogrammierung den Rest
36 oder 40 bereits vollständig. Das Beibehalten eines alten Vergleichs
beim Start mit Abstand null oder eins erklärt die hier gesetzten
größeren Abstände nicht. Die Schrittgruppe verwendet Rest null.

[Tests](wait_erx_test.py) mit den [Referenzeingaben](../solo_auto.md#wiederholen)
ab `research/task0032-ports`. Die Ausgabe mit einem oder vier
Prozessen hat SHA-256 `70126dd0369f4fb76da9ad4766fda5005d6600ddd9aad18559baca6f46c53a38`.

```sh
python3 -B joint/wait_erx.py "$W/source" "$W/2995.zip" "$W/1431.zip" \
    "$W/3000.zip" "$W/1436.zip" --jobs 4
python3 -B -m unittest joint.wait_erx_test
```

`prepared=True`, `runHistory=False`, `physicalAcceptance=False`,
`releaseProof=False`.
