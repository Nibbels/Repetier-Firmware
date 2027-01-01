# N58 mit laufender Statusausgabe und regulären Timer1-Aufrufen

**6.585 reine Reglertakte reichen bei P0 und P1 bis 3.001 auch
ohne eine frühere X-Flanke.** Bei der TX-Auswahl s im produktiven
X-Schritt bleiben dann höchstens zwei Abschlüsse bis einschließlich
N63. Die Rechnung nutzt die Arbeit für den Abbau des TX-Rings.
Beim Beispielwert 6.704 beträgt der Abstand zur Bedingung 119 Takte.
Das Beispiel stammt aus dem Leerlauf. Der Eintritt in der
untersuchten X-Lage bleibt für eine Fahrt ab Start zu belegen.

## Eingaben und Abgrenzung

RF2000-X44 Solo, 16 MHz, Arduino #3006 und Native #1442 auf
f37aed6b. Alle Zeiten in CPU-Takten. Es gelten die [gemeinsamen
Bedingungen für N58](credit_x.md) mit
[Cs V1-Fünferfenster auf 6572c9a9](https://github.com/Nibbels/Repetier-Firmware/blob/6572c9a95fcb93bba5cb89c29f26a87e9952becd/research/task0032-ports/parallel/c/credit_reg.md).
R bezeichnet den Reglereintritt, F die Vordergrundarbeit bis zum
Timer1, der die erste Heiz-CLI unterbricht, s die TX-Auswahl vor
0x2c07a in diesem Aufruf. Es werden nur die ersten fünf Folgepakete
N59 bis N63 gezählt. Für N64 gilt ein eigener Kredit.

* Bis R sind mindestens 84 Bytes hinter LF58 vollständig
  veröffentlicht, einschließlich armTransmit. Davon sind höchstens
  15 im TX-Ring und zwei in der Hardware. Der Ring des Programms
  hat **63** nutzbare Plätze. Die Belegung 15 ist eine Bedingung
  an die konkrete Fahrt. Alternativ genügen 72 veröffentlichte
  Bytes mit unabhängig bestätigten 67 verstrichenen Zeichenzeiten.
* [UART-Modell](../../joint_start.py) mit 640 Takten je Rahmen.
  UDRE wird spätestens 640 nach R oder einem UDR-Schreiben wieder
  sichtbar. Solange Bytes warten, sind Sender und UDRE-Interrupt
  dauerhaft freigegeben. Keine Löschung, Fremdentnahme, Wiederholung
  oder Initialisierung. Im geprüften UsbSerial.cpp löscht der
  Verbraucherdienst UDRIE0 nur bei leerem Ring. Sonst schreibt er
  einmal UDR0. Das gilt bei korrekten Zeigern und regulärem Betrieb.
* Die [Timer1-Voraussetzungen](x_prior.md) gelten einschließlich
  der getrennten ersten beiden Vergleiche, zugelassener TOP-Anhebung
  und intakter CTC-Folge. Jeder frühere Aufruf, der für die beiden
  Termine in Frage kommt, ist regulär über die dritte Öffnung mit
  mindestens 285 eigenen Takten. Die [Vordergrundkurve](solo6.md)
  gilt. Eintritt mit acht Takten, RETI mit fünf. Frühere RX
  erfolgreich, die Hardware bei s leer, alle angesetzten B bedient.
  Keine Aussage über einen etwaigen Verlust vor R oder vor s.

## Gegenannahme mit noch mindestens drei Enden nach s

Bei g ab 67 folgt aus der [Phasengrenze](credit_x.md) für
das letzte Ende E63 höchstens R + 11.252. Eine spätere
Kreditbindung mit höchstens 640 Restzeit reicht nicht für drei.
Für die lückenlose Folge müssten bei R mindestens 17 Enden
übrig sein, denn bei 16 genügen bereits 6.529. Damit gilt

* s − R ≤ 11.252 − 2 × 640 − 1 = 9.971,
* höchstens 15 der bis zu 18 Enden bei R sind bis s bedient,
* F + W ≤ 7.376, mit W als zusätzlicher Arbeit vor s.

W umfasst alle abgeschlossenen Dienste ab R außer den separat
bezahlten neuen RX und den B der Rasteruntergrenze. Der unmittelbar
laufende produktive Timer1 kostet separat mindestens 901. Da das
Fenster höchstens 9.971 Takte lang ist, bezieht sich die
Rasteruntergrenze auf höchstens zwei B. Jeder weitere B darf
zu W zählen. Jeder Dienst zählt genau einmal, auch bei Verschachtelung.

### Zwei frühere Timer1

[Die erste Auswahl](x_prior.md) benötigt höchstens 4.011
Vordergrundtakte. Damit ist g ab 68 bereits ausgeschlossen,
denn 6.585 + 285 ≥ 6.819. Für das erste Beispiel müssen also bei
R alle 15 Ringplätze aus der Belegungsannahme und beide
Hardwareplätze belegt sein. Sonst wären schon mindestens 68 Bytes
übertragen. Im alternativen Fall mit 72 veröffentlichten Bytes
müssen aus demselben Grund mindestens drei im Ring warten.

Für die zweite Auswahl gelten bei einem schon fälligen Vergleich
5.017, bei angehobenem TOP 5.181 Vordergrundtakte. Bleibt der
nominale Vergleich nach dem ersten RETI. Der liegt in verstrichener
Zeit spätestens bei R + 6.010. Bis einschließlich R + 5.120
genügen selbst mit der Vordergrundreserve von 1.006 insgesamt
6.126 Vordergrundtakte. Bei späterer Gleichheit sind schon acht
neue Enden sichtbar geworden. Selbst mit drei unbedienten Bytes
einschließlich Schieber und einem bereits gelesenen ohne RETI
sind vier RX fertig. Die Modell-FIFO fasst nur zwei. Aus

`6.010 − 285 − 4 × 82 + 1.006 = 6.403 < 6.585`

folgt auch dann eine zweite frühere Auswahl. Dieser Abzug betrifft
nur die Timerfrist. Die RX erhalten in W keine zweite Gutschrift.

### Drei TX-Schreibdienste

Nach zwei regulären Timer1 bleiben in der Gegenannahme höchstens
7.376 − 6.585 − 570 = 221 Takte für weitere Dienste neben den
angesetzten RX und B. Jeder weitere vollständige Dienst benötigt
mindestens Eintritt und RETI. Es gibt also bis zur Unterbrechung
des Vordergrunds höchstens

`15 + 2 + 2 + floor(221 / 13) = 36` Rückkehrbefehle.

Angenommen, zuvor sind weniger als drei TX-Schreibdienste beendet.
Der Ring bleibt dann gefüllt. Es gibt bis zu drei Wartephasen von
je höchstens 640 bis zum freien UDR. In den anschließenden
Abschnitten mit dauerhaft fälligem TX kann ein offener
Vordergrundbefehl nur angeschnitten sein oder nach Rückkehr
aus einem Dienst ausgeführt werden. Eine freie Auswahl ohne
höheren Dienst würde sofort TX wählen. Es genügen daher über
alle Abschnitte zusammen 36 + 3 = 39 offene Befehle. Die
Rückkehr aus einem verschachtelten Dienst darf dabei vorsorglich
auch eine Öffnung kaufen, obwohl sie nur Timer1 fortsetzt.

Die rohe [Graphkurve](solo6_fg.py) einschließlich EEPROM erlaubt
für jeden beliebigen Teilweg mit bis zu 20 offenen Befehlen
höchstens 1.119 Vordergrundtakte. Bei insgesamt 39 genügt es,
höchstens einen der drei Abschnitte nach 20 Öffnungen zu teilen.
Mit sechs weiteren Takten je Teil für einen Anschnitt folgt

`F ≤ 3 × 640 + 4 × (1.119 + 6) = 6.420 < 6.585`.

Somit sind vor der Unterbrechung mindestens drei Schreibdienste
mit jeweils [mindestens 74 Takten](next_ack.md) abgeschlossen.
Dann gilt F + W ≥ 6.585 + 570 + 222 = **7.377**. Die
Gegenannahme ist ausgeschlossen. Die beiden Timer1 und drei TX
werden nur im Widerspruch benötigt. Die Aussage verlangt diese
Häufigkeiten nicht in Fahrten mit weniger Restenden.

## Gegenproben und Wiederholung

[Tests](credit_tx_test.py) prüfen alle zulässigen Ring- und
Hardwarebelegungen, die nominalen Vergleichstakte und alle
Verteilungen von bis zu 36 Rückkehrbefehlen auf maximal drei
Abschnitte mit der 23er-Kurve. Ein Reglertakt weniger lässt in
der isolierten Drahtrechnung drei Enden zu. Auch bei g = 66
reicht die Rechnung für den Beispielwert nicht. Beides sind
Grenzen der Methode.

Ab research/task0032-ports wie bei [credit_x](credit_x.md#wiederholung)
und [solo6](solo6.md#wiederholung), zusätzlich Repetier/UsbSerial.cpp
auf f37aed6b. Die Eingaben und der Sender werden auf die geprüften
Stände gebunden. Ausgaben des [Prüfers](credit_tx.py) mit LF,
SHA-256 `906723e424c70f59dcfe0a1960c329f3076c5da140a3130b3d1b826c2c9f7983`.

```sh
python3 -B -m parallel.d.credit_tx "$SOURCE" "$ZIP/3006.zip" "$ZIP/1442.zip" "$OUT/credit_bound.txt" "$OUT/3006.json" "$OUT/prior.json" "$OUT/fg.json"
python3 -B -m unittest parallel.d.credit_tx_test
```
