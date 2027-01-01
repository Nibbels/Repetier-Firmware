# Wie viele Bytes vor der nächsten Quittung genügen?

**81 Zwischenbytes schließen das dritte Ende bis +4.084 aus.
82 halten schon das erste Byte von N64 aus dem Fenster.**
Entscheidend ist die Reihenfolge am Sender. Bei 84 Zwischenbytes
liegt das erste Ende von N64 frühestens bei +5.389. Dieselben 84
Statusbytes **nach** ok 59 geben keine solche Frist für N64.

## Bezug und Grenzen

RF2000-X44 Solo, f37aed6b, 16 MHz, [X-Weg auf #3006 und #1442](x_pair.md#abschluss-auf-f37aed6b).
Null ist die TX-Auswahl s vor 0x2c07a. Von N59 bis N63 stehen
noch genau ein oder zwei Enden nach s aus. Das erste fällt in
diesen TX, frühestens bei +1. Alle anderen Eingangsbedingungen
des X-Weges gelten. Für null alte Enden braucht der folgende
Dienst eine eigene Zeitnull. Es gelten [Cs gesunder V1-Weg](https://github.com/Nibbels/Repetier-Firmware/blob/6572c9a95fcb93bba5cb89c29f26a87e9952becd/research/task0032-ports/parallel/c/credit_bound.md)
und die [gebundene Antwort](https://github.com/Nibbels/Repetier-Firmware/blob/6572c9a95fcb93bba5cb89c29f26a87e9952becd/research/task0032-ports/parallel/c/current_floor.md).
Fünf Pakete, 640 CPU-Takte je Zeichen, keine zusätzlichen
Hostpausen ab N58, keine Wiederholung.

A ist das Drahtende von LF58, E das letzte Ende von N63. Für
die durchgehende Folge gilt mit der [frühesten ACK-Auswahl](credit_x.md)
`E − A ≤ (95 − 7) × 640 − 2.146 − 42 = 54.132`.
Bei einer späteren Kreditbindung bleibt das Maximum aus
68, 56, 44, 32 und 20 Zeichenzeiten kleiner. Der Abstand braucht
keinen bestimmten Reglereintritt. Der Prüfer liest die Paketlängen
aus der hinterlegten Serverfolge.

Zwischen A und dem Anfang von ok 59 stehen mindestens m weitere
Antwortbytes. Zusätzlich gesicherte Leerlaufzeit der **Sendeleitung**
zwischen den beiden LF sei h. Das erste Ende von N64 kommt frühestens
nach den sieben Zeichen von ok 59, einer Zeichenzeit Reaktion und
einer Übertragung. Vom Ende E an beträgt der Mindestabstand

`G = max(640, (m + 9) × 640 + h − 54.132)`.

Bei zwei alten Enden ist E mindestens +641. Bei einem alten Ende
ist E mindestens +1, das dritte Ende braucht ein zweites neues
Byte. In beiden Fällen kommt der dritte Abschluss frühestens bei
**+641 + G**. Diese Schranke gilt auch bei einer schon veranlassten
Quittung. Sie erlaubt es, [die erste Empfangslücke](next_ack.md)
bis zu den berechneten RX-RETI-Grenzen zu verfolgen.

| m | G bei h = 0 | Erstes neues Ende ab s mindestens | Drittes Ende ab s mindestens | h ausreichend für drittes Ende nach +4.084 |
|---:|---:|---:|---:|---:|
| 66 | 640 | 641 | 1.281 | 9.576 |
| 79 | 2.188 | 2.189 | 2.829 | 1.256 |
| 80 | 2.828 | 2.829 | 3.469 | 616 |
| 81 | 3.468 | 3.469 | 4.109 | 0 |
| 82 | 4.108 | 4.109 | 4.749 | 0 |
| 84 | 5.388 | 5.389 | 6.029 | 0 |

Bei m = 66 kann ein Teil der zusätzlichen Drahtzeit zunächst
parallel zu N63 vergehen. Darum wird h im zweiten Term des Maximums
addiert. Die [Tests](credit_next_test.py) prüfen die Vorwärtsfolge,
alle ersten Enden von +1 bis +84, die beiden Restzahlen und den
letzten unzureichenden Takt jeder positiven h-Grenze.

## Erreichbare Gegenprobe

[C auf 26490111](https://github.com/Nibbels/Repetier-Firmware/blob/264901115f1be948b1ebb990144fc832ab2a9346/research/task0032-ports/parallel/c/current_seam.md#gegenprobe-mit-zwei-belegten-befehlsplätzen)
findet bei S = 144.024.319 im Arduino-Modell ok 59 im TX-Ring
vor Ausführung von N58. Beide Statuszeilen folgen erst danach.
Das ergibt m = 0. N64 startet direkt am Ende von N63 bei
S + 65.280, das erste neue Ende liegt 640 später. Ein Regler
zwischen S und dem G1-Aufruf fehlt. Diese Beobachtung widerlegt das
pauschale Zählen von 84 Zwischenbytes bei beliebiger Reihenfolge.
Sie belegt keinen Fehler beim produktiven X-Schritt.

## Wiederholung

[Prüfer](credit_next.py) ab research/task0032-ports mit den
[Eingaben](credit_x.md#wiederholung). Ergebnis mit LF, SHA-256
`ad1246ff50f35c353c54eca9abf994d6ad982084cbfde340f860423d2ec31b9a`.

```sh
python3 -B -m parallel.d.credit_next "$OUT/credit_bound.txt" "$OUT/3006.json"
python3 -B -m unittest parallel.d.credit_next_test
```
