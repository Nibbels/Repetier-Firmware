# X44 · Welche Bytephasen bei der letzten CLI übrig bleiben

**Enden RX und TX auf demselben 640-Takte-Raster, ist bei freiem
Sprung kein RX-Byteende im TX an `0xe802` möglich.** Das gilt auch
für den ersten TX im Timer1. Unter den unten genannten Bedingungen
darf am Sprung sogar COMPA gewinnen. Die beiden Richtungen müssen
dafür dieselbe Phase haben. Gleiche Baudrate allein genügt nicht.

## Freier Sprung

Es gelten der [lange innere X-Schritt](wait_activepath.md) des Arduino
#2995, die normale Vektorpriorität und die UART-Uhr des [Modells](../joint_start.py).
RX und TX sind an den betrachteten Öffnungen durchgehend freigegeben.
Bei gleichzeitiger Ankunft gewinnt RX vor TX. Ein voller UDR0 setzt
UDRE0 erst bei der Übernahme ins Schieberegister, sichtbar bei der
nächsten Auswahl einschließlich eines Gleichstands. Kein fremder
Schreiber, kein älterer RX-Rückstand bei der TX-Auswahl T.

Wenn der Sprung bei `0xe8f6` ohne Interrupt durchläuft, war TX bei
T − 2 noch nicht bereit. Bis T wird UDR0 nicht beschrieben. Also muss
eine ausgehende Übertragung bei **c = T − 1 oder T** geendet und das
wartende Byte übernommen haben. Die tatsächliche TX-Auswahl kann auch
nur den leeren Ring vorfinden. Diese Aussage erfordert keine Mindestzeit
bis zum nächsten Timer1.

Ein Paket beginnt bei b. Seine Bytes enden bei b + 640j, j ≥ 1.
Für ein Byteende während TX bei T + x gilt 1 ≤ x ≤ TX-Dauer. Mit
r = (b − c) mod 640 gilt daher

`max(1, r − 1) ≤ x ≤ min(TX-Dauer, r)`.

Bei bis zu 84 TX-Takten sind nur **r = 1 bis 85** möglich. Eine leere
Schnittmenge oder ein außerhalb des Pakets liegendes Byte schließt den
Fall aus. Das ist zum Beispiel bei einem Paket mit b = ACK-LF + 640
und lückenloser TX-Übertragung von diesem LF bis c der Fall. Auch eine
ganzzahlige Zahl weiterer Bytezeiten ändert r = 0 nicht. Eine frühere
noch laufende Sendung des Hosts, eine neue Pause oder eine Lücke
zwischen Antworten kann eine andere Phase erzeugen.

## Auch mit COMPA am Sprung

Betrachtet werden die sechs offenen Befehle vor T. Kein anderer TX,
COMPB, Überlauf oder Timer3-Dienst darin. Es gelten die [Bedingungen
der Vorgängerrechnung](wait_activequiet.md), höchstens drei alte
Empfangsbytes und ein neues Zielbyte während TX. Die sechs Befehle
kosten zusammen sieben Takte.

1. Selbst sechs Dienste von 233 Takten erreichen den COMPA-Abstand
   von 2.470 nicht. Also passen höchstens ein A und sonst RX hinein.
   In 7 + 233 + 5 × 82 = 650 Takten kann vor dem Zielbyte höchstens
   ein weiteres RX-Byte ankommen. Bei höchstens vier RX und einem A
   gibt es eine freie Öffnung F.
2. An der letzten freien Öffnung ist der Empfänger leer. Danach könnte
   höchstens ein RX vor dem Zielbyte kommen. Doch 7 + 233 + 82 + 84
   bleiben unter 641. Somit ist nach F nur A möglich. Falls A gewinnt,
   liegt F unmittelbar vor dem Sprung und T − F ≤ 3 + 233 = 236.
3. Damit liegt c zwischen T − 235 und T. In der Formel für x ersetzt
   235 die Eins im Term r − 1. Bei 84 TX-Takten sind nur r = 1 bis
   319 möglich. Der gemeinsame Rasterfall bleibt ausgeschlossen.

Der Ausschluss des vorigen TX in diesen sechs Befehlen kann insbesondere
aus der Rechnung über 95 Befehle folgen. Die reale Gegenstelle am anderen Ende
der Verbindung, eine physische USB-Brücke und abweichende Uhren sind
keine Bestandteile dieser Modellannahmen.

## Verbindung mit den zwei direkten Sperren

Bei freiem Sprung sichert x + 1.280 das früheste dritte Byteende.
Für die jeweils [spätere Timer1-Frist](wait_activewire.md) bleiben
daher von den 640 Phasen höchstens die folgenden Bereiche zu prüfen.
Alle Aufrufer-, Zeit- und Betriebsbedingungen der jeweiligen Zeile
gelten weiterhin.

| Fall | TX bis | Alter Rest bis | Nächster Timer1 ab | Noch zu prüfen |
|---|---:|---:|---:|---|
| Einstellungen | 84 | 501 | 1.382 | 1–51 |
| Transport | 84 | 501 | 1.387 | 1–57 |
| Diagnose | 84 | 501 | 1.388 | 1–58 |
| HeatWait | 84 | 501 | 1.464 | 1–85 |
| M116, Hotend entfällt und Bettfrist belegt | 74 | 483 | 1.397 | 1–67 |
| M116, Bett entfällt | 74 | 483 | 1.395 | 1–65 |
| M116, beide entfallen | 74 | 483 | 1.288 | 1–41 |

Diese Zählung beschreibt mögliche Zeitlagen ohne Häufigkeitsaussage.
Das reale Auftreten eines konkreten Aufrufers oder Fehlerwegs bleibt
offen. Keine Übertragung auf andere Builds, keine Hardwarefreigabe.

## Nachprüfung

Ab `research/task0032-ports` mit aktiven Assertions nach der
[Vorgängerprüfung](wait_activequiet.md#nachprüfung). Der [Prüfer](wait_activephase.py)
und seine [Gegenrechnung](wait_activephase_test.py) prüfen alle
640 Phasen für die 36 Fälle sowie die Folgen der sechs Öffnungen.

```sh
python3 -B -m unittest joint.wait_activephase_test
python3 -B joint/wait_activephase.py | sha256sum
```

SHA-256 der sortierten JSON-Zeile mit LF
`9d146865460ee446f767026c66e0e5c8fd09fc43aada3427e87f3cb23e415edc`.
