# X44 · Timer1 nach der Abschaltung an `0x27810` und `0x27812`

Beim [tatsächlichen Z-Warten](wait_deadline.md) darf nach einer
vollständigen Abschaltung **ein weiterer Timer1 mit 149 Takten**
vor der ersten RX-Lücke eintreten. Er löscht seine eigene Freigabe.
An `0xec26 × 0x27810` reichen mit der [Bettfrist](wait_cut.md)
und belegter Queue **1.532 Takte bis zum nächsten Timer1** bei
unverändertem Byteabstand. Am direkten CLI-Einstieg `0x27812`
genügt derselbe Abstand, wenn das dritte Byte frühestens 1.482 Takte
nach TX endet. Beide Aussagen setzen die folgenden Zeitbedingungen
auch auf dem Fehlerweg voraus.

## Welche Kombination reicht?

Alle Zeiten beziehen sich auf die TX-Auswahl. T ist die Untergrenze
für die nächste Timer1-Auswahl, einschließlich des Eintritts nach
gesetztem Terminalbyte. Die Zählerspalte gibt eine hinreichende
Bedingung bei einer gespeicherten Z-Zeitbasis bis 3.002 an.
Die letzte Spalte zählt die offenen Phasen beim Verringern von T
um einen Takt für jede der beiden Stellen.

| Grund und Bedingung | TX bis | F1 bis | T ab | TCNT1 bis | Byte 3 ab bei CLI | Phasen bei T − 1 |
|---|---:|---:|---:|---:|---:|---:|
| Transport oder Diagnosespeicher | 84 | 719 | 1.505 | 1.491 | 1.455 | 492 |
| Beide Tastgrade null | 84 | 730 | 1.516 | 1.480 | 1.466 | 536 |
| M116, beide Teilnehmer entfallen | 74 | 730 | 1.506 | 1.490 | 1.456 | 496 |
| M116, Bett allein entfallen | 74 | 754 | 1.530 | 1.466 | 1.480 | 592 |
| M116, Hotend allein entfallen, Bettfrist eingehalten | 74 | 756 | 1.532 | 1.464 | 1.482 | 600 |

Bei IN reicht in jeder Zeile das dritte Byte ab 1.280. Für die
drei M116-Zeilen gelten der positive Queue-Zähler bei TX und die
[Dispatcher- und Markerbedingungen](heatwait_marker.md). Für ein
weiter beheiztes Bett in der letzten Zeile müssen OCF3B bei TX
frei und 10 bis 12.500 Timer3-Schritte übrig sein. Die
[Zeit bis zu beiden Tests](wait_cut.md) gilt auch am direkten
CLI-Einstieg, wo IN und der vorherige RX entfallen. Eine leere
Queue an `0xec26` bleibt möglich und erfordert eigene Bedingungen.

Vorausgesetzt sind Arduino #2995, die [warmen Dienste](progress.md),
10.196 gemeinsame Phasen, leerer Empfänger bei TX, erstes Byteende
während TX und mindestens 640 Takte Abstand je Byte. Es gelten
die geprüften Objektgrenzen, Register, Stapel, Interrupt- und
Timerbedingungen einschließlich einer wachen CPU. COMPA darf
frühestens 1.179 Takte nach TX gewinnen. Der alte Timer1 hat
höchstens 618 Takte Rest. Frei bleibende Abschlussflags, die
unveränderte CTC-Uhr und der rechtzeitig wirksame TOP müssen
die Frist T tragen. Alternativ zur Zeitbasis bis 3.002 darf
die Summe aus Zeitbasis und TCNT1 höchstens `5.998 − T` sein.
Es gibt bis zur Lücke keine Fremdeingriffe oder Neufreigaben.

## Der echte Folgeeintritt

Der [Prüfer](wait_terminal.py) trennt den kurzen Ausgang bei
`0x27868` vom langen Weg über `0x27838`. Beim kurzen Ausgang
enden bereits zwei RX vor 1.280 und beide Auswahlen liegen vor
1.179. Bei der vollständigen Abschaltung gilt im verknüpften
Programm folgende Folge.

1. Vor dem Abschalten schreibt `0x27830` den Wert 3, 5 oder 6
   nach `0x0aa2`. Die beiden Aufrufe bei `0xdca0` und `0xdca6`
   löschen die Bits 1 und 2 in TIMSK3 und die beiden Tastgrade.
   Der Fehleraufruf bei `0xdc16` kann die Maske nur ganz löschen.
   OCIE0A ist nach dem [E-Widerruf](../solo_tx_fg_terminal.md)
   ebenfalls gelöscht.
2. Beim nächsten Timer1 ist die Maske `TIFR3 & TIMSK3 & 6` null.
   `0xe602` überspringt den Fristfehler auch bei gesetzten Flags.
   Nach der Subtraktion von eins ist das Terminalbyte kleiner
   als sechs. Der Weg über `0xe612` und `0xe618` löscht OCIE1A
   und kehrt ohne weitere Öffnung zurück. Mit acht Takten für
   Eintritt und Sprung sowie fünf für RETI sind es 149.
   Mit offener Heizmaske wären bis zu 175 nötig.
3. Der Prüfer kontrolliert die relevanten Schreiber in COMPB,
   Timer0-Überlauf, RX und Vordergrund bis zur achten Auswahl.
   Die [COMPB-Kosten nach dem Widerruf](../solo_tx_heat_off.md)
   bleiben gültig. Ohne vorigen COMPB läge schon die vierte
   RX-Rückkehr vor 2.560. Ein erstmals bei der achten Auswahl
   eingeschobener COMPB ist damit ausgeschlossen.

## Rechnung bis zur ersten Lücke

Mit `M = TX + 618 + F1` liegt die zweite Auswahl in beiden Fällen
spätestens bei `M + 83`. Bei IN kommt zuerst ein RX, bei CLI folgt
dem ersten RX ein einzelner offener Befehl. Bis einschließlich der
zweiten Auswahl sind Timer1, COMPB und der Timer0-Überlauf mit
`T = M + 84 ≤ 1.532` ausgeschlossen. Am direkten CLI muss Byte drei
daher frühestens bei `M + 34` enden. Bei einem Takt weniger bleiben
dort alle 10.196 Phasen offen.

Danach dürfen alle drei Dienste eintreten. Im gemeinsamen Raster
kann ein Timer0-Überlauf nur zusammen mit der ersten COMPB-Gruppe
auftreten. Für beide zusammen reichen somit 740 Takte. In der
letzten Tabellenzeile ab IN liegen die fünf RX-Auswahlen spätestens
bei 693, 1.531, 2.510, 2.594 und 2.677. Der dritte Lesezugriff
erfolgt bis 2.543 vor der Grenze 2.560. Spätestens nach dem fünften
RX ist die Lücke erreicht. Bei 175 statt 149 Takten für Timer1
blieben hier 518 Phasen offen.

Der Prüfer vergleicht die Präfixsuche mit allen 336 Reihenfolgen
aus bis zu fünf RX und je einem COMPB, Überlauf und Timer1. Gemäß
der [Byteprüfung](wait_wire.md) verschiebt ein späteres Ende
von Byte drei auch die frühesten Folgebytes. Endet das Paket früher,
zählt der Abstand zur nächsten Übertragung.

Für den **vollen Abschaltweg bis 795** und Timer1 bereits ab 1.179
ergibt dieselbe Prüfung bei TX bis 84 eine Alternative ohne Vorgabe
zu Belegung oder Bettfrist. Das dritte Byte muss bei IN frühestens
bei 1.869 enden, bei CLI frühestens bei 2.426. Unter den bisherigen
TX-74-Bedingungen sinken beide Grenzen um zehn. Diese Annahmen an
den tatsächlichen Datenstrom sind gesondert nachzuweisen. Das
Ergebnis gilt ausschließlich bis zur ersten Empfangslücke.

Mit dem [geprüften Zwischenstand](pending.py) und aktiven Assertions
aus `research/task0032-ports` ausführen.

```sh
python3 -B joint/wait_terminal.py /pfad/1b16d032 /pfad/2995.zip /pfad/*.pending
python3 -B -m unittest joint.wait_terminal_test
```

`conditional=True`, `releaseProof=False`.
