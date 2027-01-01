# Empfang im ersten produktiven X-Schritt bei frühem COMPB

Die [neue E-Aktivierung](first_e_arm.md) lässt sich ohne Festlegung
auf die bisherigen 10.196 Timer0-Phasen behandeln. Unter den
nachstehenden Voraussetzungen reichen bei **12.132 von 16.384**
Phasen selbst die breiten warmen COMPB-Kosten. Bei ausgeglichenem
Z und B bis 333 reichen **alle** Phasen für die strikte Frist.
Die Anzahlen sind keine Wahrscheinlichkeiten. Eine Phase ohne
Zertifikat kann im Druck sicher oder gar unerreichbar sein.

## Bezugspunkt und Bedingungen

CPU-Takte ab TX direkt vor der CLI `0xe802`, Rückkehr in die
Heiz-CLI `0xe438`. Gleiches Programm, freie Heizprobe G ≤ 392
und Bedingungen für einen inneren X-Schritt wie in
[first_e_arm](first_e_arm.md). Ein B nach der Freigabe darf jetzt
auch früh anstehen. Keine alten RX-, B- oder Überlaufflags, erstes
Byteende x ab eins noch im TX, Folgeabstände mindestens 640.
Wir betrachten den ersten ununterbrochenen Rückstand.
Ein vorgezogener anderer Timer1 oder A darf **bis zur letzten
benötigten Auswahl** nicht gewinnen. Als gemeinsame Grenze
verwenden wir zunächst T = 1.532, Gleichstand ausgeschlossen.

* Bei offenem Z genügen [mit D ≥ 3.000](../../joint/wait_activereturn.md)
  TCNT1 C ≤ 1.464 und Z-Basis + C ≤ 4.466. Ohne die Terminprobe
  bei `0x31008` entfällt die Summenbedingung. Die übrigen
  CTC-Bedingungen, insbesondere die beiden freien Flagtests,
  bleiben erhalten.
* Bei frischer E-Freigabe in diesem Aufruf, Intervall 36 und
  Rest null ist der erste A vor TX erledigt. Der nächste A
  kommt frühestens bei 458 + 2.544 − C − 4, also ab 1.534.
  Bei Vorhalt statt Grundbuchung sind es mindestens 1.605.
  Bei vorheriger Richtungswahl kommen 200 hinzu. Bleibt A bei
  einem gehaltenen Gegenauftrag aus, entfällt dieser Konkurrent.
  Für einen geerbten Rest 36 bzw. 40 genügen C ≤ 1.283 bzw. 1.392
  mit der [Fallunterscheidung](first_e_arm.md#alternative-mit-altem-rest-von-36-oder-40)
  zwischen altem und neuem Ziel.
* Die letzten beiden Tabellenzeilen gelten stattdessen für
  [leere Queue mit ausgeglichenem Z](../../joint/wait_clear.md)
  ab `0xec26`, A aus, nächster Timer1 ab T. Bei TX null liegt x
  nach der letzten offenen Grenze noch in der Sperre vor der ersten
  Öffnung. In diesem Fall gibt es keinen wartenden Sender.

## Gemeinsame Rechnung

R ist die Restlaufzeit des alten Timer1 einschließlich RETI.
Die erste sichere Öffnung nach TX ist spätestens bei TX + R + G.
Die nächsten vier [sicheren Öffnungen](../../joint/grant_clock.md)
liegen je zwei eigene Takte auseinander. Flags nach dem
[Timer0-Raster](../../solo_tx_grid.md) können diese Gelegenheiten
nutzen. Bei einem durchgehend wartenden RX gibt es vor der dritten
Auswahl höchstens einen B und einen Überlauf. Dafür genügen fünf
Öffnungen. Zwei B-Flags brauchen 4.096 Takte. Selbst die
unbeschränkte Kostenaddition bis RX3-RETI bleibt darunter.
Bei zu kleinen Timer1-Abständen wertet der Prüfer den betreffenden
Präfix nur bis zur letzten gedeckten Auswahl aus.

Der [Prüfer](phase.py) berücksichtigt jedes bis zur aktuellen
Obergrenze mögliche Flag mit voller Dienstdauer und zwei Takten.
Dadurch kann ein weiteres Flag in Reichweite kommen. Verlegt man
einen Dienst auf eine frühere Gelegenheit, macht das die Obergrenze
für keine spätere Auswahl kleiner. Bei gleicher Fälligkeit darf
die ungünstige Reihenfolge gewinnen. Jede RX-Auswahl kostet 82
bis RETI, danach höchstens zwei bis zur nächsten Öffnung. Die
erste Lesung benötigt 33 Takte ab Auswahl. Für das j-te Byte ab
null muss die Lesung vor x + (j + 2) × 640 liegen. Im
[USART-Modell](../../joint/wait_overlap.md) darf diese Schranke
um 32 steigen. Vor einer späteren Auswahl ohne volle Deckung
brauchen wir eine sichere Lücke, spätestens bei RX3-RETI vor
x + 1.920. Das Ende eines kürzeren Rückstands erfüllt die
Anforderung bereits früher.

| Pfad | TX | R | G | B | Streng für jedes x | Im Modell für jedes x |
|---|---:|---:|---:|---:|---:|---:|
| X, Z-Termin | 84 | 487 | 392 | warm | 12.132 | 12.132 |
| X, Z-Termin | 84 | 487 | 392 | 333 | 12.384 | 12.384 |
| X, Z-Termin | 84 | 487 | 392 | 264/333 | 12.532 | 12.532 |
| X, Z-Termin, Hotend | 74 | 487 | 381 | 333 | 12.468 | 15.358 |
| X, Z-Termin, Hotend vorher aus | 84 | 487 | 334 | 333 | 15.479 | 15.479 |
| X, keine Terminprobe | 84 | 352 | 392 | 333 | 15.556 | 16.384 |
| X, Z ausgeglichen | 84 | 217 | 392 | 333 | 16.384 | 16.384 |
| Queue leer, Z ausgeglichen | 84 | 317 | 392 | 333 | 16.384 | 16.384 |
| Queue leer, Z ausgeglichen | 0 | 317 | 392 | 333 | 16.384 | 16.384 |

Alle Kostenspalten sind Obergrenzen. Die erste Zeile verwendet
[728 / 837 / 797 / 797](../../joint/pwmprice.md) je Dienstklasse
einschließlich der geprüften ADC- und Timer3-Bedingungen. Die
zusätzlichen Zeilen benötigen eigene Belege für kürzere Dienste.
264/333 verlangt 264 in Zeile 0 des Rasters und 333 sonst.
Die [Heizwerte](../../joint/wait_hotonly.md) 381 und 334
gelten nur auf dem jeweiligen Kanal. Der [TX-Wert 74](../../joint/txready.md)
setzt die dortigen Markerbedingungen voraus.
Die [verknüpfte Gegenprobe](early_b.md) enthält sowohl 264 und 333
als auch eine spätere ADC-Veröffentlichung mit höherem Preis.
Sie liefert keine allgemeine 333er-Grenze.

## Praktische Schnitte für A

* Nur B bis 333, kein Überlauf vor der letzten Auswahl. Bei R ≤ 487,
  TX ≤ 84 und G ≤ 392 ergeben sich höchstens 1.298, 1.382 und
  1.466 bis zur Auswahl und 1.548 bis RX3-RETI. Die erste Lesung
  liegt spätestens bei 1.331. Es genügen **x ≥ 52** für die
  strenge Frist bzw. **x ≥ 20** im Modell. Mit B ≤ 282 gilt
  die strenge Frist für jedes x. Hier reicht T = 1.467, also
  C ≤ 1.529 bei Rest null und Z-Basis + C ≤ 4.531. Ohne weitere
  Änderungen genügen bei Rest 36 bzw. 40 C ≤ 1.348 bzw. 1.457.
* Im selben Schnitt reichen bei G ≤ 381 und TX ≤ 74 für die
  erste Lesung 1.310. Das genügt im Modell schon ab x = 1.
  Bei G ≤ 334 und TX ≤ 84 reichen 1.273 auch für die strenge
  Frist. Die Folgedienste sind durch die drei obigen Auswahlen gedeckt.
* Bei ausgeglichenem Z, leerer Queue und B ≤ 333 darf auch
  der Überlauf mit 85 Takten vorziehen. Einschließlich TX sind
  es **1.248 bis RX1, 1.465 bis RX3-RETI**, ohne TX 1.164 und
  1.381. Weder ein neuer TX noch ein COMPA ist darin enthalten.

## Nachprüfung

Mit aktiven Assertions ab `research/task0032-ports` auf der
Forschungsbasis `da1be986`, Einzelkosten mit den bei D angegebenen
Archiv- und Graphprüfungen für `c48c392c`. Der [Gegenvergleich](phase_test.py)
zählt für den breiten Fall je Phase sämtliche Positionen von B und O
zwischen drei Lesungen unabhängig nach, auch wenn ein bereits
möglicher Vektor noch nicht gewählt wird.

```sh
python3 -B -m parallel.d.phase
python3 -B -m unittest parallel.d.phase_test
```

SHA-256 der sortierten JSON-Zeile mit LF
`196cd50bfa6b6d83c716d2d05b86303f0d261bdfab7e00fc0342d0e6e89540bd`.
`firstCharge` und `thirdCharge` sind rechnerische Kosten ohne
Vorrang durch Timer1 und A. Ab T sind diese Summen allein kein
Zeitnachweis. Ein `strictFrom` größer als die TX-Dauer kann
innerhalb von TX nicht genutzt werden.
