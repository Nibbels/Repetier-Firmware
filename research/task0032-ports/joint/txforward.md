# X44 · Erster TX nach einer Schreibung vor Timer1

**Bei fortgesetzter Fahrt sind alle Paare für den ersten TX abgedeckt,
wenn zwischen der vorherigen und der betrachteten TX-Auswahl ein COMPA
lief, danach kein COMPB mehr lief und beim Rückweg die Z-Korrektur
ausgeglichen ist.** Für den letzten Punkt genügt auch der Weg ohne
Z-Uhrabfrage und Pause mit stabilen Endschalterwerten. Das gilt bei
anfangs vollem UDR0 unter den folgenden Betriebsbedingungen.

Der [Prüfer](txforward.py) verwendet Arduino #2995 und die
[gemeinsamen Bedingungen ab TX](../solo_tx_print.md) bis zur ersten
Empfangslücke. Bereits ab der vorherigen TX-Auswahl gelten der
[UART-Betrieb](txready.md), die [autonome E-Uhr](../solo_auto_cooldown.md)
bei I = 36 ohne Neufreigabe, das durchgehende PWM-Raster mit warmen
Diensten und mindestens 640 Takte Abstand der RX-Byteenden. Das nächste
Byte endet während des betrachteten TX. Wie beim [späteren TX](later.md)
ist die erneute Sichtbarkeit von UDRE0 spätestens **640 CPU-Takte ab
Ende der vorherigen Schreibung** eine eigene Bedingung.

## Wie viele Paare bleiben

Die Zahlen beziehen sich auf die regulären
[Ausgangsmasken](continuation.md) vor weiteren Verfeinerungen. A steht
für COMPA, B für COMPB und O für den Überlauf. Die Bedingungen mit und
ohne vorgegebene Reihenfolge sind getrennte Fälle. Die letzten drei
Zeilen verwenden jeweils die geordnete Vorgeschichte und eine der
[Rückwegbedingungen](later_again.md).

| Voraussetzung | Breit 84 | Breit 74 | Fahrt 84 | Fahrt 74 |
|---|---:|---:|---:|---:|
| Ausgangsmasken | 280 | 273 | 219 | 214 |
| Erster TX mit anfangs vollem UDR0 | 223 | 216 | 174 | 169 |
| A ab der ersten Öffnung, beliebige Reihenfolge mit B | 107 | 103 | 87 | 83 |
| A seit der früheren TX-Auswahl, kein B nach dem letzten A | 35 | 31 | 22 | 17 |
| Ohne Z-Uhrabfrage und Pause, Endschalter stabil | 3 | 2 | 0 | 0 |
| Z-Korrektur ausgeglichen | 3 | 1 | 0 | 0 |
| Z-Korrektur ausgeglichen und QueueTaskId null | 1 | 0 | 0 | 0 |

Im breiten Fall mit 84 Takten bleibt in der letzten Zeile
`0x2d216 × 0x27812`. Für dieses Paar gilt der
[gesonderte Dispatch-Nachweis](heatwait_marker.md). Jede Zahl ist eine
Obergrenze. Ein Paar entfällt erst bei vollständiger Deckung seiner
Phasen. Die Rechnung verkleinert die allgemeinen Masken nicht.

## Warum es eine freie Öffnung geben muss

Die Uhr beginnt bei der vorherigen TX-Auswahl. Diese liegt außerhalb
des betrachteten Timer1. Die Schreibung endet bei Takt 42. Die erste
Öffnung `0xe7a4` liegt frühestens bei `42 + 32 + 1 + 8 + 118 = 201`.
Solange UDR0 dort noch belegt ist, liegt sie spätestens bei 681. Das
[Angebot nach spätestens 481 Takten](late_clock.md) deckt bereits
`0xe8f4`, `0xe8f6` und `0xe802` einschließlich des kurzen Rückwegs ab.

Für alle anderen Stellen ermittelt der Prüfer die längste eigene
Restzeit ab jeder der letzten 137 garantierten Öffnungen oder ab dem
ersten NOP, falls der Weg kürzer ist. Bei einer Obergrenze D für die
Zeit zwischen beiden TX-Auswahlen können höchstens
`⌊(D + TX − 1) / 640⌋` ältere RX bedient worden sein. Das erste
Byte konnte frühestens einen Takt nach der vorherigen TX-Auswahl enden.
Der Rückstand am ersten NOP bleibt zulässig.

Zusammen mit der Zahl der A, B und O ergibt sich eine Obergrenze m der
vorrangigen Dienste. Die (m + 1)-te vorherige Pflichtöffnung liegt
spätestens bei 681. Sonst hätte TX bereits gewonnen. Die neue Schranke
addiert zu 681 die eigene Restzeit, die Dienste und bis zu 111 Takte
für Timer3. Der Prüfer beginnt bei `58.785 + 681`, dem
[Timer1-Budget](timer_phase.md) zuzüglich des Vorlaufs. Er wiederholt
die Rechnung bei jeder Verkleinerung.

Bei `0xec26` und TX bis 84 sinkt D auf 2.894. In diesem Abschnitt
genügen ab dem ersten NOP ein A, ein B, ein O und vier RX. Mindestens
neun Pflichtöffnungen liegen vor dem TX. An mindestens einer lief
also kein vorrangiger Dienst. Als neuen Ausgangspunkt verwendet der
Prüfer die letzte solche Öffnung oder einen noch späteren Timer3.
Dort waren B, O und RX frei. Ab dann kosten höchstens drei RX Zeit.
Die siebtletzte Öffnung lässt höchstens 689 eigene Takte übrig.
Für den Abschnitt bis TX genügen damit
`111 + 689 + 233 + 850 + 3 × 82 = 2.129`.

## Engste Stellen der geordneten Vorgeschichte

* Kam B nach dem neuen Ausgangspunkt, liegt das nächste B frühestens
  bei `4.097 − 2.129 = 1.968` ab Ziel-TX. Der letzte A kam nach B.
  Nach seinem RETI bleiben höchstens `689 + 87 + 3 × 82` Takte. Der
  nächste A liegt damit frühestens bei 1.299. Für das Paar
  `0xec26 × 0xe438` mit ausgeglichener Z-Korrektur genügen bei Fahrt
  und TX bis 84 auf den verbleibenden 8.516 Phasen bereits 1.238.
* Ohne B ab dem neuen Ausgangspunkt kann auch kein O mehr bedient
  werden. Der zugehörige B wäre spätestens nach 64 Takten fällig.
  War der letzte A schon früher, endet sein RETI frühestens bei
  `42 + 32 + 1 + 121 = 196`. Dann bleiben ab dem Ausgangspunkt
  höchstens 112 Takte. Auf allen 10.196 Phasen gilt A frühestens
  bei `2.321 − (681 − 196 + 112) = 1.724`. Benötigt werden 1.373.
* Bei `0xe7f6 × 0xe438` mit stabilen Endschaltern, ohne Pause und
  ohne Z-Uhrabfrage genügen entsprechend 1.172 bzw. 1.307 Takte.
  Der Prüfer ermittelt 1.296 bzw. 1.566. Beide Nachprüfungen behalten
  die ursprüngliche Phasenmaske und verwenden keine gemeinsamen
  Zeitabzüge für den nächsten Timer1.
* Bei `0xe7a8` und `0x2d216` fehlt die erzwungene freie Öffnung.
  Der aktive Eintrag schließt den langen Zugang zu `0x2d216` aus.
  Die zusätzliche Öffnung `0xe7ba` würde selbst A auswählen.
  Ohne A im Timer1 bleiben daher höchstens drei frühere Dienste.
  Lag der letzte A schon vor dem ersten NOP, genügen selbst mit
  Timer3, O und RX noch `2.321 − (681 − 196 + 179 + 111 + 87 + 82) = 1.377`
  Takte bis zum nächsten A.

## Wenn das Angebot früher kommt

Die Tabelle nennt für jedes Ziel, bis wann UDRE0 ab dem ersten NOP
sichtbar sein muss, damit der erste TX dort ausscheidet. Wartende B,
O und RX sind am NOP erlaubt. Die zweite Spalte setzt zusätzlich
voraus, dass seit diesem NOP kein A lief.

| Ziel | Angebot spätestens | Ohne A ab NOP |
|---|---:|---:|
| `0xe7f4`, `0xec24` | 1 | 2 |
| `0xe7f6` | 2 | 16 |
| `0xec26` | 2 | 35 |
| `0x31464` | 2 | 119 |
| `0x28454` | 117 | 121 |
| `0x31478` | 152 | 154 |
| `0x3147c` | 153 | 155 |
| `0x2ca4e` | 170 | 173 |

Der gemeinsame Lauf verwendet `linked` zusammen mit den Bildprüfungen
[für die Vorgeschichte](later.py) und [für die Rückwege](later_again.py).
`qualify` verarbeitet die jeweils verbliebenen Einzelkurven.
Die [Tests](txforward_test.py) prüfen unter anderem ein Byteende am
letzten Takt, die Reihenfolgen nach der freien Öffnung und beide
A-Schwellen auf einen Takt genau.

```sh
python3 -B -m unittest joint.txforward_test
```

Die Bedingungen sind keine Aussage zur tatsächlichen Häufigkeit auf dem
Drucker. Spätere TX im selben Timer1 werden [separat geprüft](later.md).
`releaseProof=False`.
