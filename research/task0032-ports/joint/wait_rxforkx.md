# X44 · Bewegungszustände nach den vier Pausen

[FORKX](wait_rxforkx.py) bindet für #2995 die vier Aufzeichnungen
an Speicherbilder vor dem ersten Byteende von N238. Alle Zeiten
gelten ab C = 120.474.342. Der Zustand umfasst die Warteschlange,
die Schrittrate, das Energielimit, die E-Buchung und die
Z-Korrektur. Alle vier Eingänge haben eine ausgeglichene
Z-Korrektur und keinen offenen Timer1-Rest.

| Pause | Schnitt | X | Z | Netto-E | Kopf | Restschritte | Belegung der ersten Folge |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 ms | 23.146.907 | 6792 | 248 | 637 | 191 | 5 | 40 |
| 200 ms | 26.345.994 | 7733 | 250 | 745 | 221 | 8 | 14–15 |
| 275 ms | 27.547.078 | 8086 | 251 | 786 | 233 | 21 | 2–3 |
| 500 ms | 31.146.026 | 8168 | 251 | 780 | leer | – | 0–5 |

Die aktiven Eingänge haben 6.080 Schritte je Sekunde und 14
Schritte Vorhalt. Ohne Pause trifft der fünfte Timer1-Termin
noch in den Nachlauf, während X6797 erst danach folgt. Bei 200 ms
ist die zweite Verwendung des wiederholten Eintrags 221 aktiv.
Der Timer1-Termin liegt 584 Takte vor dem ersten Byteende. Bei
275 ms ist das Bremsflag noch gelöscht. Die Ausgangsenergie ist
bereits auf 27.885.540 begrenzt. Nach X8107 bleiben nur zwei
Einträge. Die bisherige Voraussetzung von zwei Nachfolgern
gilt ab dieser Entnahme nicht mehr.

Für N238 bis N273 zählt der Prüfer jeden Schreibzugriff auf
die Belegung und vergleicht jeden entnommenen Eintrag mit der
X-Position des zugehörigen G1. Die vier Mindestbelegungen
betragen 38, 14, 2 und 0. Die Liste `frames` enthält je Paket
die Nummer, Kopf, Belegung und X am Startbit sowie Minimum und
Maximum bis zum letzten Byteende. Die Liste `exits` nennt Takt,
logischen Eintrag, letztes G1 und X. Bei den vier Warteeinträgen
steht anstelle der G1-Nummer `null`. Diese Füllstände gelten
für die aufgezeichneten Fahrten.

## Bedingte Grenze für die ersten 154 Bytes bei 500 ms

Die [erste Folge](wait_rxforkgrid.md) läuft von +31.147.637 bis
+31.245.557 und mit 1.919 Takten Nachlauf bis +31.247.476.
Beim Eintritt sind Vorhalt, Relaxationszähler, E-Schuld und
Schrittrate null. Nach dem Leerlaufen zeigen sich 1.056
Timer1-Termine im Abstand von 3.001 Takten vor der ersten
Veröffentlichung. Vier Warteeinträge stehen vor der neuen
Bewegung. Ihre Entnahmen erfolgen bei +31.206.007, +31.305.917,
+31.405.918 und +31.506.001. Der erste Warteeintrag wird schon
während des Empfangs entnommen. Bis einschließlich Nachlauf
zeigt die Spur keinen X-, Y-, Z- oder E-Puls.

Vorausgesetzt sind ein normaler optimierter Neustart mit den
vier Warteeinträgen, keine direkte Bewegung, kein Abbruch und
keine Löschung der Wartezeit. Der früheste neue Eintrag braucht
das vollständige N238, also mindestens +31.161.077. Unter der
zusätzlichen Voraussetzung, dass der zugehörige Timer1-Vergleich
bei dieser Veröffentlichung höchstens 3.001 Takte alt sein kann,
liegt der früheste Vergleich bei +31.158.076.

Die Wartezeit TOP 100.000 entspricht 100.001 Takten. Die drei
Intervalle der Spur umfassen 32.769, 32.769 und 34.463 Takte.
Bei geändertem TOP bleibt die Summe aus verstrichener Zeit und
Rest mindestens so groß wie das Soll. Ein bereits gesetztes
Vergleichsflag erhält die gesamte Restzeit. Ein Folgetermin
mit Rest bedient nur die Korrektur. Damit kann der nächste
reguläre Eintrag frühestens bei +31.258.077 folgen. Das sind
**10.601 Takte Abstand** zum Ende des Nachlaufs. Auch ein
Alterslimit bis 13.601 Takte reicht noch. Diese Voraussetzung,
die tatsächlichen ISR-Preise und die RX-Fristen müssen separat
abgesichert werden. Die Hardware bleibt gesperrt.

## Reproduktion

Die vier Speicherbilder umfassen je 8.704 Bytes und 32 Register.
Die Dateinamen bestehen aus Pause in Millisekunden, Bindestrich
und Schnittzeit ohne Tausendertrennzeichen. Der Prüfer bindet die
Bilder und sechs Quelldateien per SHA-256. Die [Tests](wait_rxforkx_test.py)
prüfen beide Seiten der Altersgrenze, fehlerhafte Zugriffe und
sämtliche programmierten 16-Bit-TOP-Werte für fünf Sollwerte.

```sh
python3 -B -m unittest joint.wait_rxforkx_test
python3 -B joint/wait_rxforkx.py "$W/observe4" "$W/Csrc" "$W/snap238" | sha256sum
```

SHA-256 von `WAIT_RXFORKX` mit LF
`9ccb19a20715f5febf377f772c60481e4c8a60374195e99938c73855050b2013`.
