# X44 · Eintrittszustände für N107 bis N122

Der [Prüfer](wait_rxturncut.py) setzt die Simulation von #2995 vom
Reset bis hinter N122 fort. Die Zeitangaben zählen CPU-Takte ab
C = 120.474.342. Vor jedem Paket wird ein freier Vordergrundschnitt
ein bis fünf Takte nach einem Timer1-RETI gewählt. Alle bisherigen
Bytes sind dort gelesen. Die beiden Schleifenköpfe bei 10.037.538
und 10.845.612 trennen die [Vordergrundintervalle](wait_rxturnfg.md).

## Was jeder Schnitt belegt

Die Prüfsumme über 8.704 Bytes Speicher und 32 Register, der
Programmzähler und der Stapelzeiger binden jeden Eintritt an den
konkreten Lauf. Die Felder für die aktiven Achsen, die Steuerung des
Extruders und die Geschwindigkeit werden zusätzlich mit dem
[Bewegungsmodell](wait_rxturnx.md) verglichen. Als Referenz dienen
alle 24 vollständigen Einträge N73 bis N96 aus dem [früheren
Schnitt X3154](wait_rxmorecut.md) bei 9.919.054. Beim aktiven
Eintrag ändert sich nur der Restweg. Die beiden Nachfolger werden
über alle 65 Bytes verglichen, auch beim Ringübergang N74 auf N75.

Alle vier Pausenspuren liefern dieselben Byteenden, Timer1-Eintritte,
COMPA-Paare und Änderungen des Füllstands in den geprüften
Ausschnitten. Von X3154 bis zum Ende des letzten Fensters sind 16
Entnahmen und 16 Veröffentlichungen belegt. Der kleinste Füllstand
ist 26, innerhalb jedes Paketfensters mindestens 27.

## Besondere Eintritte

| Paket | Letztes X | Eintritt | Erster Byteabschluss | Befund |
|---|---:|---:|---:|---|
| N107 | 3200 | 10.051.358 | 10.053.470 | Ein Schritt vor dem Wechsel nach N74 |
| N111 | 3341 | 10.492.059 | 10.492.250 | E-Saldo −1 bei gesperrtem COMPA |
| N114 | 3422 | 10.766.452 | 10.769.698 | COMPA noch für 10.767.514 vorgesehen |
| N118 | 3525 | 11.118.265 | 11.121.465 | Vor dem Extruderschritt und dem nächsten COMPB |
| N121 | 3608 | 11.409.341 | 11.412.623 | COMPA noch für 11.410.458 vorgesehen |

Für N107 liegt bei 10.060.164 zusätzlich ein Schnitt nach X3202
mit elf gelesenen Paketbytes vor. Der spätere N118-Schnitt nach
X3526 bei 11.121.453 hat bereits den COMPB von 11.121.370
anstehen. Bis zum ersten Byte bleiben zwölf Takte. Für beide
Schnitte prüft der Lauf auch die aktiven COMPA-Termine. Sie stehen
unter `inside` und `extra` getrennt von den 16 Haupteintritten.

Die Beobachtungen gelten für diese Eingaben. Sie legen die
Ausgangszustände fest. Die Kosten der überlappenden Dienste und
aller zulässigen Zwischenverläufe benötigen einen eigenen Nachweis.

## Wiederholung

`joint.wait_rxturncut` erhält die Ergebniszeilen POSTFG, MORECUT,
MORESPAN und TURNGRID jeweils mit abschließendem LF, dann das
Verzeichnis der vier Pausenspuren und die sechs Simulationseingaben
in der Reihenfolge von [MORECUT](wait_rxmorecut.md). Die
[Tests](wait_rxturncut_test.py) prüfen unter anderem eine abweichende
Timerphase, verlorene Queue-Änderungen und die Trennung von
ausstehendem COMPA und rückständigem E-Saldo.

SHA-256 von `WAIT_RXTURNCUT` samt LF
`4e4120fe4d2d524391233fae337dc551d5d1965fa1e30c274a559de6a32a349e`.
