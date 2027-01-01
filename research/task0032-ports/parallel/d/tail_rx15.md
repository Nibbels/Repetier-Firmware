# Ein letztes Byte ab 15 Timer0-Ticks

**Bei einem einzelnen letzten Byte reichen 12.271 CPU-Takte ab
Sichtbarkeit bis zur RX-Auswahl und 12.353 bis RETI.** Bei 16 MHz
sind das weniger als 773 µs. Voraussetzung ist der wache, intakte
Dienst mit gültiger Heizprüfung. Ein weiterer wartender Rahmen
vor diesem Byte ist in der Einzelrechnung ausgeschlossen.

## Was bei I = 15 schon erreicht wurde

[A auf fd2a440b](https://github.com/Nibbels/Repetier-Firmware/blob/fd2a440b35046fb747cb38e318a848c4638519a1/research/task0032-ports/parallel/a/reloc_17.md#erzeugbare-e-intervalle)
berichtet über das Pilotprogramm mit ELF-Anfang 9c95d83b.
Der [Versuch](https://github.com/Nibbels/Repetier-Firmware/blob/fd2a440b35046fb747cb38e318a848c4638519a1/research/task0032-ports/parallel/a/reloc_17.py)
setzt bei I = 15 Modus 6 und 169 Schritte/mm bei E-Maximalwert
99 ein. Mit Beschleunigung 3000, Startwert 8, Advance 30 und
Nullversatz bestehen die synthetischen Inhalte der EEPROM-Blöcke
6 und 17 ihre Einzelprüfung. Die vorbereitete Folge mit leerem
Saldo und positiver Richtung veröffentlicht das Intervall, fordert
zwei Vorhalteschritte an und prüft die Portwechsel bei altem Abstand
0, 1 und 2. Die Übernahme beider Blöcke beim Start und der zeitliche
Eintritt im laufenden Druck bleiben offen. Die kurzen Timer1-Paare
der sechs Konturen sind dafür kein Beleg.

D prüft die Zahlen unabhängig nach. 169 × 99 = 16.731.
Die 250.000 Timer0-Ticks pro Sekunde liegen zwischen 14 × 16.731
und 15 × 16.731. Mit Vorgänger des Produkts und Nachfolger des
Quotienten in [PhysicalEClock.h](https://github.com/Nibbels/Repetier-Firmware/blob/f37aed6bc53913fe7100cc0869e352e302e53b6a/Repetier/PhysicalEClock.h)
ergibt sich 14,942325592041016 vor dem Aufrunden. Der [Zahlentest](tail_rx15_test.py)
setzt die Eingaben direkt ein. Der Pilot wurde hier nicht wiederholt.

## Zeitrechnung auf f37aed6b

RF2000-X44 Solo, [Arduino #3006 und Native #1442](x_pair.md#abschluss-auf-f37aed6b).
Es gelten der [Beginn u der zusammenhängenden Belegung und die
UART-Bedingungen](tail_rx.md#warum-der-anfang-u-vor-t-liegen-darf),
die [15er-Bedingungen](solo6.md) und die [gemeinsame Aufteilung](tail_shared.md).
Alle autonomen Abstände und positiven Reste liegen bei 15 bis 254
auch bei erneuter Freigabe. DIR verwendet 40. Pro B höchstens eine
TOV3-Quittierung mit dem vorausgesetzten Vorlauf. Die wachen Preise
sind 231 für A, 85 für Überlauf und 82 für RX. Die Grenze gilt ab
dem letzten sichtbaren Byte, auch nach einer beliebig langen Lücke.
Es kommt bis einschließlich der Frist kein weiteres Byteende hinzu.

Im halboffenen Horizont von 12.288 Takten gibt es höchstens drei
B und einen Überlauf. Die Obergrenzen der vier Verdränger betragen
992, 632, 632 und 85. Die [Abstände](floor15.md) erlauben elf
freie A. Der gemeinsame Preis beträgt
`6 + 111 + 992 + 2 × 632 + 85 + 11 × 231 = 4.999`.

### Ein möglicher Durchgang mit nur einem Verdränger

Ab dem Ende eines freien A müssen mindestens 977 Takte bis zum
nächsten freien A vergehen. Ohne erneute Freigabe passt an den
ersten drei Stellen eines frischen Timer1 nur mit dem einmaligen
teuren B die Folge A, B, A. Ein zweiter Durchgang braucht mindestens
zwei Verdränger. Für drei Durchgänge reichen die vier Verdränger
also nicht. Bei zwei Durchgängen gilt Folgendes.

* Im alten Timer1 bleibt höchstens ein Verdränger bis 632.
  Ab RETI des ersten freien A bis vor ein viertes wären nach Abzug
  der weiteren freien Dienste mindestens 3 × 977 nötig.
  `6 + 632 + Fragment[7] = 2.659` reicht dafür nicht.
  Das zurückkehrende Endstück hat höchstens sechs offene Befehle.
* Für einen achten offenen Befehl im neuen Präfix wären bei zwei
  Verdrängern selbst mit einer dort bezahlten Freigabe mindestens
  fünf freie A nötig. Dagegen reichen vor der letzten Auswahl
  `6 + 992 + 632 + Präfix[7] = 3.115 < 4 × 977`.
  Bei drei Verdrängern hat der andere Durchgang den teuren B bereits
  verbraucht. Dann gilt
  `6 + 2 × 632 + 85 + Präfix[7] = 2.840 < 3 × 977`.
  Jedes neue Präfix hat damit höchstens sieben offene Befehle.

### Vordergrund und mechanische Sperre

Die beiden [Vordergrundkurven](solo6_fg.py) unterscheiden sich
durch 262 Takte je Freigabeschreibzugriff. Für einen Weg ohne
Schreiben reicht die Kurve ohne Zuschlag. Für einen Weg mit
mindestens einem Schreiben können mindestens 262 − 231 = 31
Takte vom Preis der teureren Kurve abgezogen werden. Das Maximum
beider Grenzen ist für jede Zahl offener Befehle zulässig. Die
übrigen Zugriffe behalten alle bisherigen Zuschläge.

Die [Wechselkurve](wrap_early.md) schließt beim ersten Wechsel
die neue Freigabe von A oder Rückzug aus. Selbst die vorläufige
Zählung mit beiden Vordergrundfreigaben erlaubt höchstens
11 + 3 + 4 + 3 + 2 = 23 offene Befehle. Ein erster 24. Befehl
erfordert also bereits mehr Rückkehren, als bis dahin möglich sind.
Nach dem Wechsel kann kein weiteres A beginnen. Ohne
[Rückzugsfreigabe](../../solo_timer_fences.md#warum-a-nach-der-sperre-wegfällt)
gibt es ab dem Wechsel auch keinen regulären Durchgang mehr.
Sind bereits zwei Durchgänge erledigt, bleibt höchstens ein
leichter Verdränger für die mechanischen Rückwege. Damit genügen
höchstens zwei solche Rückwege am Stück.
Bei einer schon vor u bestehenden Sperre darf ein regulärer
Durchgang zwei solche Abschnitte trennen, jeweils mit der gröberen
Grenze von drei Rückwegen. Die früheste
elfte freie Auswahl liegt bei 1.126 + 9 × 1.200 = 11.926.
Die gesamte mögliche Arbeit davor bleibt unter dieser Grenze.
Dazu werden der volle Wechselweg einschließlich beider späterer
Rückkehren im Öffnungsbudget und zehn A berechnet. Die beiden
Rückwegzeiten selbst liegen erst hinter der Auswahl. Bis davor
reichen 11.460. Die Wechselzeile darf also mit zehn A rechnen.

| Verlauf | Bis RX-Auswahl höchstens |
|---|---:|
| Mechanische Sperre besteht schon | 10.501 |
| Alter Timer1 bleibt aktiv oder höchstens ein neuer Durchgang | 11.412 |
| Zwei Durchgänge mit Wechsel | 12.072 |
| Zwei Durchgänge regulär | 12.271 |

Die höchste Summe ergibt sich aus
`4.999 + 2 × 400 + 6.068 + 404`. Das Maximum der gemeinsamen
Aufteilung verwendet fünf alte, vier und vier neue offene Befehle
und 13 im Vordergrund. Die Auswahl liegt 17 Takte vor dem Horizont.
Ab der Auswahl bleibt der Vektor bis RETI ununterbrochen.

## Zwei wartende Rahmen

Für zwei bereits sichtbare, intakte Rahmen ab dem Ende des zweiten
Bytes gilt eine gröbere Folgerung. Beide müssen noch in der FIFO
stehen, die Reihenfolge muss erhalten bleiben und der Ring muss
beide aufnehmen können. Für den vordersten Rahmen beginnt die
Einzelrechnung beim Sichtbarwerden des zweiten. Das spätere Byte
kann ihn nicht überholen und erzeugt vor seiner Auswahl keinen
weiteren Dienst. Der Preis für die Aufnahme eines Bytes gilt
auch bei weiter gesetztem RXC. Ab dem ersten RX-RETI beginnt die
Einzelrechnung erneut für das verbleibende Byte. Die vorige
RX-Auswahl liegt außerhalb der neuen rückwärts bestimmten
Belegung, da bei ihrer Auswahl kein B oder Überlauf warten
konnte. Ein während RX neu fälliges B oder ein Überlauf
darf den Beginn des neuen Abschnitts vor das erste RETI legen.

Damit reichen höchstens **2 × 12.353 = 24.706 Takte** ab dem
sichtbaren Ende des zweiten Bytes. Die Eingangsvoraussetzungen
müssen über beide Abschnitte fortbestehen. Insbesondere kommt
kein drittes Byte bis einschließlich dieser Grenze hinzu. Bei
mindestens 16 Ticks ist die [gemeinsame Rechnung](tail_shared.md)
für zwei Rahmen enger.

## Wiederholung

Wie bei [tail_rx](tail_rx.md#wiederholung) mit den dort gebundenen
JSON-Eingaben. Die [Tests](tail_rx15_test.py) prüfen alle zulässigen
Paare der ersten drei Einschübe, die Aufteilung und Grenzgleichheit.
Zwei zusätzliche Takte je A würden die Rechnung bereits öffnen.

```sh
python3 -B -m parallel.d.tail_rx15 "$OUT/solo6.json" "$OUT/3006.json"
python3 -B -m unittest parallel.d.tail_rx15_test
```

SHA-256 der sortierten JSON-Zeile mit LF
`76cf96130cf8839175b51a0132cd554f26b9f47685aa9f2a798be0d195cf39d0`.
