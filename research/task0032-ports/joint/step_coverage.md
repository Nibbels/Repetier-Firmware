# X44 · Erster wartender TX mit belegten Öffnungen

**Bei fortgesetzter Fahrt mit TX bis 84 bleiben sechs Paare.**
Zuvor waren es je nach Rückstand 20 oder 16. Bei durchgehender
E-Aufnahmereserve bleiben drei. Sind vor dem Schritt zusätzlich die
unten genannten Zeitbedingungen für Z erfüllt, bestehen alle 10.196
gemeinsamen Timerphasen bis zur ersten Empfangslücke.

Der [gemeinsame Lauf](step_coverage.py) verwendet Arduino #2995, die
[beiden Vorlaufklassen](ready_age.md) und die [warme Vorgeschichte](step_third.md).
TX wird schon am ersten NOP angeboten. Beim Ziel-TX ist der Empfänger
ohne Rückstand. Das erste Zielbyte endet in diesem TX, die Byteenden
liegen mindestens 640 Takte auseinander. Timer0 und Timer3 verwenden
den gemeinsamen Vorteiler. Für COMPA (A) gilt der durchgehende autonome
Betrieb bei I = 36. Die [gemeinsame Prüfung](progress.md), die
[Terminalprüfung](step_terminal.md) und die [Bedingungen am Schritt](step_run.md)
gelten weiter. Ein früheres A ab dem ersten NOP ist bereits abgedeckt.

| Rückstand RX / B und O | Vorher | Mit den neuen Uhren | Mit E-Reserve | Dazu Z-Alter ab null und voriger TOP ab 313 | Stattdessen TOP ab 930 bei gleichem Alter |
|---|---:|---:|---:|---:|---:|
| 691 / 1.523 | 20 · 139.247 | 6 · 26.352 | 3 · 12.957 | 3 · 3.432 | 0 · 0 |
| 968 / 1.206 | 16 · 120.128 | 6 · 26.262 | 3 · 12.006 | 3 · 2.481 | 0 · 0 |

Jede Zelle nennt zuerst offene Adresspaare, dann die Summe ihrer
offenen Phasen. Über alle sechs Paare vereinigt sind höchstens
6.192 Phasen betroffen. Bei TX bis 74 verbleiben 23.079 bzw. 22.629
Paar-Phasen, die übrigen drei Ergebnisspalten bleiben gleich.
Jede Spalte gibt hinreichende Bedingungen an. Ein offener Fall ist
kein beobachteter Byteverlust.

## Welche Paare bleiben

Der [Schritt bei `0x2d216`](step_peers.md) kann nur vor dem IN
`0xe436` oder der CLI `0xe438` einen Einwand hinterlassen. In beiden
Fällen müsste die [E-Aufnahme ausgerechnet bei fälligem Z warten](step_wire.md).
Die Rechnung vereinigt die Phasen für beide Richtungen mit Advance
und für abgeschaltetes Advance bitweise. Sie berücksichtigt die
unterschiedliche Lage von IN, A und Timer3-Probe. Für die
[Heizfreigabe direkt vor CLI](step_run.md) reichen alternativ eine
erste A-Auswahl ab Takt 1.040 oder das dritte Byteende ab 1.305.

Am [dritten NOP](step_third.md) bei `0xe7a8` bleiben die Kraftmessung
`0x93aa` sowie die drei CLI-Stellen `0xe438`, `0xf08c` und `0x2b4f8`.
Bei der Kraftmessung entscheidet allein die E-Aufnahme. Für die anderen
drei Stellen ist nur ein A bis Takt 259 relevant. Die
[Uhr vor der Z-Probe](step_third_clock.md) bleibt bei vorherigem TOP
ab 930 ohne erneuten Vergleich, ohne B vor IN bereits ab 313.
Die [gemessenen Mindestwege im Programm](step_prior_top.md)
garantieren TOP ab 932 nach einem regulär fortgesetzten inneren
Schritt mit einer der sieben dort aufgeführten Achsenstellen.
Allein das Dekrement garantiert erst 798. Beim erfolgreichen
Advance-Pfad sind es mindestens 963.

Für die letzte Spalte reicht sogar ein [fortgeschriebenes Alter](step_third_z.md)
ab −127. Am kritischen Schritt muss der alte Timer1 vor jeder
möglichen Rückkehr eine A-Auswahl zulassen. Der Zähler liegt dann
an der ersten Probe mindestens bei 639. Eine letzte Z-Flanke mit
freiem abschließendem Flagtest ergibt unter den dortigen
Voraussetzungen schon beim nächsten Aufruf mindestens 129 Takte
gespeichertes Alter. Eine frühere gesetzte Markierung muss über die
wirklich angerechneten Perioden geprüft werden.

## Wann die E-Aufnahme ausreicht

Bei I = 36 und höchstens 419.431 ECMP-Einheiten von 2²³ reichen
[mit Advance](step_capacity_clip.md) drei Primärschritte je
E-Grundbuchung, wenn jeder produktive Slot die geforderte Achsenstelle
erreicht. Ohne diese Zusatzbedingung reichen vier. Die
[E-Bilanz für beide wiederholten 256-G1-Muster](step_capacity_flow.md)
ist zusätzlich ab ausgeglichener Bilanz geprüft.
[Ohne Advance](step_capacity_plain.md) reichen an Achsenstellen sieben
bei passender Richtung und Rest null, auch mit ECMP-Doppelschritt.
Für beide ganzzahligen X-Muster ist die anfängliche Richtung beliebig,
wenn die erste Buchung keinen ECMP-Übertrag erzeugt und die übrigen
dortigen Voraussetzungen gelten. Die Geometrien belegen keine
tatsächliche Ankunftsfolge, Freigabehistorie oder Achsenbelegung.

## Alternative mit Zeitangaben ab TX-Auswahl

Ohne weitere TOP- oder Altersbedingung genügt jeweils **eine** der
beiden Zeitangaben pro Zeile. Für TX bis 74 sinken die Zahlen um
zehn. Die [Byteprüfung am dritten NOP](step_third_wire.md) lässt die
Zusatzzeit über die ersten drei Byteenden verteilt zu.

| Bei TX bis 84 | Erste A-Auswahl frühestens | Drittes Byteende frühestens |
|---|---:|---:|
| Alle sechs Paare | 1.040 | 1.481 |
| Bei durchgehender E-Aufnahmereserve | 260 | 1.426 |

## Wiederholen

Mit den [Referenzeingaben](../solo_auto.md#wiederholen) und den
unveränderten Quelldateien der Druckmuster im Verzeichnis
`research/task0032-ports` ausführen. Die Prüfung umfasst beide
TX-Preise regulär und mit zusätzlicher Z15-Bedingung. Sie prüft
auch alle zuvor ausgeschlossenen Reihenfolgen an den untersuchten
Stellen. Für jede betroffene Phasenmaske gelten zusätzlich die
bestätigten Grenzen des Hauptberichts.

```sh
python3 -B joint/step_coverage.py "$W/source" "$W/observer" "$W/2995.zip" "$W/1431.zip" \
    "$W/cache" "$W/pruefung.json" --jobs 4 --report "$W/erster-tx.json"
python3 -B -m unittest discover -s joint -p 'step*_test.py'
```

Der Befund setzt die beschriebenen Bedingungen voraus. Er belegt
weder eine konkrete Vorgeschichte noch einen Hardwarelauf.
`releaseProof=False`.
