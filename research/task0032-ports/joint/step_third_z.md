# X44 · Alter der letzten Z-Flanke am dritten NOP

Für die [erste wartende TX-Probe bei `0xe7a8`](step_third.md)
genügt bei `0xe438`, `0xf08c` und `0x2b4f8` ein fortgeschriebenes
Z-Alter von **mindestens −127 Takten**, wenn das Vergleichsflag bei
`0xe796` im alten Timer1 frei ist. Damit entfällt der Z-Aufschub in
allen noch offenen Fällen. Bei `0x93aa` gilt bereits der getrennte
[Nachweis für die Kraftmessung](../solo_tx_strain_retry.md).
Zur Abdeckung aller vier Stellen bleibt die [freie E-Kapazität](step_capacity_flow.md)
oder ein separater Nachweis für deren Aufschub erforderlich.

Die Aussage gilt für Arduino #2995 unter den Eintrittsbedingungen von
[THIRD](step_third.md), mit erhaltener Uhr, intakten Registern,
eindeutigen Speicherbesitzern und einem regulären, durchgehenden CTC-Takt.
Alle Vergleiche bis zum Umschreiben auf 61.000 müssen spätestens beim
Test bei `0xe796` sichtbar sein. Die [TOP-Bedingungen](step_third_clock.py)
sind eine Möglichkeit zum Nachweis des freien Flags. Die Zeit bis
zur ersten RX-Lücke sagt nichts über frühere Verluste oder spätere
Empfangsfolgen aus.

## Warum noch eine negative Zeitbasis reicht

Der [Prüfer](step_third_z.py) ermittelt auf dem verknüpften
Bewegungsgraphen die kürzesten Wege bis zum ersten Lesen von TCNT1
bei `0x2d270`. Die beiden früheren Dienste am ersten und zweiten NOP
können nicht allein RX gewesen sein. Vom ersten NOP bis zum Ende von
TX wären dann höchstens `2 + 2 × 82 + 84 = 250` Takte vergangen.
Selbst bei 968 Takten Rückstand bräuchten die drei Byteenden
`2 × 640 − 968 = 312` Takte. Einer der Dienste muss also mindestens
die 80 Takte des Überlaufs oder die 232 von COMPB benötigen.

| Kosten bis zur Zählerprobe | Mindestens |
|---|---:|
| Eintritt einschließlich Vektorsprung | 8 |
| Timer1 bis `0xe7a4` | 118 |
| Eigene Arbeit bis `0x2d216` | 143 |
| Eigene Arbeit bis `0x2d270` | 46 |
| Zwei frühere Dienste | 66 + 80 |
| TX | 61 |
| Untergrenze nach Abzug von vier Takten Unsicherheit | 518 |

Für alle noch offenen Fälle muss [COMPA (A) bis TX + 175](step_third_wire.py)
gewonnen haben, also spätestens bei Takt 259 ab der Auswahl von TX.
Beide Z-Aufschübe sind von Beginn der CLI bei `0x2d216` bis RETI
vollständig gesperrt. Selbst der kürzeste Weg zur nächsten
Vordergrundauswahl braucht `61 + 141 + 190 + 5 = 397` Takte ab TX.
Das erforderliche A liegt somit vor der Zählerprobe. Dafür genügen
als Untergrenze 121 Takte, selbst wenn der Graph die Pulsschleife
verkürzt. Die Gegenrechnung benötigt keine Annahme über die
Drehrichtung oder einen tatsächlichen Puls.

Das bei `0xe796` freie Flag bleibt bis zur Z-Abfrage frei. Mit
[1.780 Takten bei TX](step_third.md) beträgt die Obergrenze
`1.780 + 84 + 177 + 231 + 82 + 52 + 4 = 2.410`, weit unter 61.000.
Der erste Messwert liegt damit mindestens bei 518, mit A bei 639.
Der signierte Vergleich bei `0x2dc8a` überspringt die Wiederholung
genau dann, wenn der Zähler mindestens `512 − Alter` erreicht.
Ohne A reichen −6, mit A −127 Takte. Gleichheit ist zugelassen.

## Fortführung ab der letzten gespeicherten Flanke

Der Prüfer kontrolliert im regulären Bewegungsgraphen 30.483 Zustände
und alle direkten Schreibstellen der fünf Bytes ab `0x0208`.
Vorausgesetzt sind die regulären Bewegungspfade einschließlich
Terminalbyte null für die ausgewertete Vorgeschichte. Bei einem
späteren Einstieg genügt ein belegter Anfangszustand der Z-Uhr.
Weder ein Reset noch eine Übernahme durch eine Direktfahrt ist Teil
dieser Rechnung.

* Zu Beginn stehen im Bild der Wert 16.777.215 und ein freies
  Markierungsbyte. Dieser Zustand bleibt bis zur ersten Flanke
  gesättigt.
* Bei einem nominalen Schritt ab `0x2db4a` und bei der Korrektur ab
  `0x3121c` liest die Firmware TCNT1 und das Flag. Ist das Flag
  gesetzt, liest sie TCNT1 erneut und setzt die Markierung. Die
  Schreibstellen `0x2db76` und `0x31248` speichern jeweils den
  negativen Wert der ausgewählten 16-Bit-Probe P.
* Der nächste reguläre Eintritt liest OCR1A und die Markierung.
  Bei gesetzter Markierung löscht er sie und lässt das Alter
  unverändert. Sonst addiert er ab `0xe6c2` den Wert TOP + 1 und
  begrenzt das Ergebnis auf 16.777.215. Ein bereits gesättigter
  Zustand bleibt erhalten. Der kleinste mögliche Wert −65.535
  und die größte Addition von 65.536 passen jederzeit in die
  vorzeichenbehaftete 32-Bit-Rechnung.
* Eine erneute Flanke ersetzt P und beendet die bisherige Folge.
  Eine Korrektur im laufenden Timer1 vor dem betrachteten Schritt
  bräuchte ab THIRD schon mindestens acht Öffnungen. Die hier
  ausgewerteten frühen Rückwege haben nur eine oder zwei.

Sei S die Summe der seit P gutgeschriebenen Perioden einschließlich
des Eintritts in den betrachteten Timer1. Ein übersprungener Vergleich
trägt null bei. Nach jeder dieser Fortschreibungen gilt damit

`Alter = min(16.777.215, S − P)`.

Jede weitere Gutschrift ist nichtnegativ. Die Begrenzung nach jeder
Addition liefert deshalb dasselbe Ergebnis wie einmaliges Begrenzen
am Ende. Es genügt `S ≥ P − 127`, unabhängig von P genügen 65.408
gutgeschriebene Takte. Für die strengere Aussage ohne A sind es
`S ≥ P − 6` bzw. 65.529 Takte.

## Kürzerer Nachweis bei freiem Flag im Flankenaufruf

War beim letzten Vergleichstest des Aufrufs mit der letzten Flanke
das Flag frei, reicht schon der erste Folgeeintritt. Dafür müssen die
bisherigen Bedingungen für erhaltene Flags, kohärente Lesezugriffe,
wirksame TOP-Werte und die [Addition ohne Überlauf](../solo_tx_spacing.md)
gelten. Eine ältere Markierung wurde beim Eintritt verbraucht. Keine
der neuen Markierungen könnte bei freiem Abschlusstest gesetzt worden
sein, weil das Flag bis zur nächsten Vektorauswahl erhalten bleibt.

Zwischen der Flankenprobe und der letzten Zählerprobe dieses Aufrufs
lag dann kein Vergleich. Der gespeicherte TOP beträgt also mindestens
P + 128 oder P + 160. Die nächste Gutschrift bringt das Alter
mindestens auf 129 bzw. 161 Takte. Alle späteren Aufrufe ohne neue
Flanke erhalten oder erhöhen diesen Wert, auch wenn sie eine
Gutschrift auslassen. Bei gesetztem Flag im Flankenaufruf bleibt die
allgemeine Summenbedingung maßgeblich.

Die [Tests](step_third_z_test.py) prüfen alle 65.536 gespeicherten
Phasen, die exakten Grenzfälle des Vergleichs, wiederholte Eintritte
mit und ohne Markierung, Sättigung sowie die letzte mögliche
A-Auswahl für beide TX-Preise. Ab `research/task0032-ports` ausführen.

```sh
python3 -B -m unittest joint.step_third_z_test
```

Der verknüpfte Lauf benötigt dieselben Archiv- und Graphprüfungen wie
[THIRD](step_third.md). `releaseProof=False`.
