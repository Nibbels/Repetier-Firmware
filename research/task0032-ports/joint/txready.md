# X44 · Welche Stellen kann der erste wartende TX erreichen?

Im [Ausgangsmodell](../solo_auto.md) mit TX bis 84 bleiben breit 328 Paare
und bei fortgesetzter Fahrt 259 Paare offen. **Wartet der erste TX schon
an der ersten Öffnung und liegen dort weder B noch O noch RX an, bleiben
unter den folgenden Bedingungen zwei bzw. ein Paar.** Das Ergebnis gilt
nur für diesen ersten TX des alten Timer1. Ein erst später frei werdendes
UDR oder weitere TX desselben Aufrufs brauchen eine eigene Rechnung.

## Eintritt und Prioritäten

Am NOP bei `0xe7a4` sind UDRIE0 und UDRE0 gesetzt. Die nächste Auswahl
kann unmittelbar stattfinden. COMPB (B), Überlauf (O) und RX haben
keinen Rückstand und werden frühestens einen Takt später sichtbar.
Das [normale PWM-Raster](../solo_tx_grid.md), die
[warmen B-Grenzen](../solo_tx_rearm.md) und die nominalen 640 Takte
pro empfangenem Byte gelten bereits ab hier. Timer1 sperrt sich selbst.
Die Vektoren 21, 22, 23 und 25 haben Vorrang vor TX (26). Daher kann
an dieser Stelle ausschließlich COMPA (A) den TX verdrängen.
Kein anderer Interrupt nimmt das TX-Angebot zurück.

Es gelten der reguläre Bewegungspfad und die [autonome E-Uhr](../solo_auto_cooldown.md)
bei I = 36 mit abgeschlossenem Reset, gültiger Vergleichsprogrammierung
und ohne fremde Neufreigabe. Die [Bedingungen ab TX](../solo_tx_print.md)
einschließlich der gemeinsamen 10.196 Phasen bleiben gesondert erforderlich.

[Der Prüfer](txready.py) ermittelt am verknüpften Graphen die späteste
Öffnung in eigenen Timer1-Takten. Bis zur achten garantierten Öffnung
ergeben sich ab `0xe7a4` höchstens 0, 1, 2, 203, 1.016, 1.027, 1.029 und
1.030 Takte. Für eine neue E-Freigabe im Timer1 wären mindestens 34
vorherige Öffnungen nötig. Zusätzliche Öffnungen können die achte
Auswahl nur vorziehen.

Bis zur achten Auswahl genügen 1.030 + 233 + 850 + 4 × 82 = **2.441 Takte**.
Der Prüfer kontrolliert die Grenze vor jeder weiteren Auswahl. Vor Takt
2.470 kann A nur einmal laufen. B und O kosten zusammen höchstens 850,
denn wenn beide auftreten, kostet B höchstens 739 und O höchstens 87.
Das fünfte neue RX-Byte kann erst bei Takt 2.561 enden. Damit können
höchstens sieben vorrangige Dienste die ersten acht Öffnungen belegen.
Zwölf der 14 offenen Stellen benötigen schon vor TX mindestens acht
Öffnungen und scheiden aus.

| TX-Stelle | Frühere Auswahlen | Eigene Takte höchstens | A frühestens ab TX |
|---|---:|---:|---:|
| `0xe7a8` | 2 | 2 | 2.470 − 2 − 233 − 850 = 1.385 |
| `0x2d216` | 3 | 177 | 2.470 − 177 − 233 − 850 − 82 = 1.128 |

A lief in beiden Fällen an der ersten Öffnung. Ein zusätzlicher Halt
bei `0xe7ba` würde einen weiteren freigegebenen und fälligen A erfordern.
Der längere Zugang über `0xec24` überschreitet schon die Öffnungsgrenze.
Mit diesen Untergrenzen für A bleiben allein `0x2d216 × 0xe438` und im
breiten Modell zusätzlich `0x2d216 × 0x27812`. Beim ersten Paar genügt
für den folgenden Timer1 eine zusätzliche Untergrenze T ab TX von
1.092 Takten, bei fortgesetzter Fahrt 1.075. Mit TX bis 74 sind es
1.082 bzw. 1.065. Die [vier N238-Simulationen](../solo_tx_arrivals.md)
hatten keinen Timer1-Eintritt bei `0xe438`. Daraus folgt keine allgemeine
Untergrenze.

## Unabhängige Bedingung für die TX-Laufzeit

[Die Ringprüfung](txring.py) gilt auch nach früheren TX im selben
Timer1. An keiner der 85 Vordergrundstellen ist die Übergabe zwischen
Markerablage und Veröffentlichung des neuen Schreibzeigers unterbrochen.
Der markierte Aufruf bei `0x106a8` übergibt denselben gültigen Puffer
und dieselbe Länge wie beim Kapazitätstest. Bis zur Veröffentlichung
bei `0x2a02a` kann der Verbraucher nur alte Bytes entfernen. Der zweite
Kapazitätstest besteht daher auch bei zwischenzeitlicher Entnahme.

Bei gesetztem Marker liegt sein Abstand zum Lesezeiger zwischen eins
und Füllstand minus vier. Neue Veröffentlichungen erhöhen nur den
Füllstand. TX vermindert beide Werte um eins oder löscht beim Treffer
das Bit. RX erhält es. Der Prüfer zählt 35.990 Übergaben und 1.770
markierte Zustände bis auf Rotation des Rings. Voraussetzung sind die
[Zugriffs- und Objektbedingungen](../solo_auto_uart.md) seit abgeschlossener
UART-Initialisierung. Andere Schreibzugriffe oder ein Reset sind ausgeschlossen.

**Höchstens vier veröffentlichte Bytes beim Timer1-Eintritt genügen
für TX bis 74**, ohne den Marker zu lesen. Für die offenen Paare gilt
damit die 74er-Spalte mit 310 bzw. 247 Paaren. Bei fünf Bytes ist ein
84er-Dienst möglich. Ohne UDRIE0 beim Eintritt kann gar kein TX folgen.

## Wiederholung

Im Verzeichnis `research/task0032-ports` mit aktiven Assertions und
dem gleichen Python-Pfad wie für [solo_auto_run.py](../solo_auto_run.py).
Der Modellteil des dort erzeugten JSON wird per SHA-256 gebunden.
Die Prüfung verwendet Arduino #2995 und Native #1431.

```sh
python3 -B -m unittest joint.txready_test
python3 -B joint/txready.py "$SOURCE" "$ARDUINO" "$NATIVE" "$REPORT"
```

Der Lauf ändert keine Firmware und liefert keine Freigabe.
