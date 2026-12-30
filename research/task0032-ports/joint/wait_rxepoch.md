# X44 · Timer1 nach dem dritten Z-Korrekturschritt

Für die ersten **sechs Intervalle** des zweiten ASCII-Blocks folgt
der Abstand von 3.001 Takten aus dem Referenzpräfix und der unten
genannten Antwortzeit. Bleibt die Queue bei den folgenden fünf
Entscheidungen ebenfalls leer, reicht derselbe Nachweis bis zum
Flag bei +32.999. Der nächste Abstand darf kürzer sein.

Der [Prüfer](wait_rxepoch.py) verwendet die RF2000-X44 aus Arduino
#2995. Zeit null ist das erste Byteende bei 114.638.895. Zeiten in
der Tabelle bezeichnen die Fälligkeit, die Auswahl kann später erfolgen.

| Ab null gezählte Flags | Fälligkeit relativ zum ersten Byteende |
|---|---|
| 0 bis 6 | −12, 2.989, 5.990, 8.991, 11.992, 14.993, 17.994 |
| 7 bis 11 bei weiterem Leerlauf | 20.995, 23.996, 26.997, 29.998, 32.999 |

## Was vorausgesetzt wird

* Das [ASCII-Profil nach G28](wait_rxascii.md) und der Fall
  [origin](wait_rxwarm.md) gelten bis zur jeweiligen Entscheidung.
  Timer1 läuft im CTC-Modus ohne Teiler mit kohärenten Registerzugriffen,
  TOP + 1 Takten bis zum nächsten Flag und ohne fremde Schreiber.
  Beim ersten Flag bei −12 gilt TOP 3.000, kein älterer Timer1 läuft,
  `stepperWait` und `skipCompare` sind null.
* **Vom jeweiligen Flag f bis einschließlich RETI vergehen höchstens
  2.667 Takte.** Diese Voraussetzung umfasst die Wartezeit bis zur
  Auswahl und alle eingeschobenen Interrupts. Der Prüfer bestimmt die
  nächste Fälligkeit jeweils unter dieser Bedingung für den gerade
  betrachteten Dienst. Er beweist dessen Antwortzeit nicht selbst.
* Bis zum betrachteten Flag gilt bei jedem vorangehenden Dienst
  die Leerlaufentscheidung mit nominellem TOP 3.000. Für die ersten
  sechs Intervalle folgt sie aus der Befehlsfolge. Das LF des ersten
  G1 endet bei +17.280. Selbst wenn der bei +14.993 fällige Timer1
  dann noch wartet, hat er Vorrang vor RX. Ein eingeschobener RX
  gibt dem Vordergrund vor Timer1-RETI keine Gelegenheit, G1 zu
  veröffentlichen. Das Flag bei +17.994 ist damit noch bestimmt.
  Die weitere Reihe setzt eine leere Queue bei den Prüfungen der
  Dienste 6 bis 10 voraus. Ein teilweise veröffentlichter Warmup
  kann bereits TOP 2.000 liefern.

## Alter und Mindestabstand der Korrektur

Die vier [gebundenen Fahrten](wait_actual.py) liefern vor dem Schnitt
genau drei positive Korrekturflanken bei 114.537.351, 114.585.690 und
114.631.715. Der Prüfer übernimmt aus den Timer1-Zeilen ab dem Schnitt
nur die erste Fälligkeit. Spätere Ausführungszeiten und Impulse gehen
nicht in die Rechnung ein.

Nach der dritten steigenden Flanke bei `0x311e8` liest Timer1 den
Zähler bei `0x3121c` und speichert dessen negativen Stand ab
`0x31248`. Das gilt auch bei einem Korrekturschritt in einem
Restintervall. Die angerechnete Zeit kann bei −12 nach dem Verbuchen
des vorigen Vergleichs höchstens 7.168 Takte betragen. Der konkrete
Abtastzeitpunkt darf später als die Flanke liegen.

Das Stufenbyte `0x020d` startet bei 15. Drei der vier Schreiber
setzen es auf 15. Nur `0x31294` kann die Stufe vermindern, um höchstens
eins pro ausgeführtem Korrekturimpuls. Nach dem dritten Impuls
bleiben zehn Schritte zum Ziel 13 und die folgende Stufe ist mindestens
12. Die [Stufenrechnung](wait_activereturn.md) ergibt damit mindestens
14 × 3.001 = **42.014 Takte** bis zur nächsten erlaubten Flanke.
Das ist frühestens +34.834.

## Fortschreibung bis +32.999

Sei a die obere Grenze des angerechneten Alters am Flag. Solange
`a + 2667 < 42014` bleibt, gibt es während des ganzen Dienstes
keinen weiteren Impuls. Ein früherer Termin aus der Korrektur kann
nur dann TOP 3.000 senken, wenn der Termin positiv und kleiner als
3.000 ist. Er beträgt bei anstehender, zulässiger Korrektur mindestens
`42014 − a`. Bei gesperrter Korrektur liefert die Prüfung null.

Beim Dienst 10 ist a höchstens 37.178 und der früheste Termin 4.836.
Der vorläufige TOP 61.000 läuft während des Dienstes nicht ab.
Die letzte Probe bei `0xe83c` liefert höchstens 2.667. Auch mit
128 Takten Zuschlag bleibt der Wert unter 3.000. Deshalb bleibt
der geschriebene TOP 3.000, der Rest null und das nächste Flag folgt
genau 3.001 Takte später. Es gibt keinen alten anstehenden Vergleich.
Damit wächst a je Intervall um höchstens 3.001.

Am Flag 11 beträgt die Altersgrenze dagegen 40.179. Bei Stufe 12
ist ein positiver Termin von 1.835 möglich. Ein vorbereiteter
verknüpfter Ausschnitt schreibt dann TOP 1.835 und speichert
1.165 Takte Rest. Diese Gegenprobe zeigt die Grenze der Rechnung
mit den zugelassenen Alterswerten. Sie trifft keine Aussage über die
exakte nächste Fälligkeit der vier Referenzfahrten.

## Wiederholung

Ab `research/task0032-ports` mit aktiven Assertions, NetworkX 3.4.2,
Quellstand `1b16d032` und den vier Dateien `pause-*.json`.

```sh
python3 -B -m unittest joint.wait_rxepoch_test
python3 -B joint/wait_rxepoch.py "$W/source" "$W/2995.zip" "$W/Csrc" "$W/traces" | tail -1 | sha256sum
```

Der Prüfer verwirft neun Operandänderungen und führt 372 vorbereitete
Ausschnitte aus. Die [vier Tests](wait_rxepoch_test.py) prüfen auch
den Gleichstand bei TOP 3.000, die Zuschlagsgrenze und eine zusätzliche
Flanke. SHA-256 der letzten Ergebniszeile samt Kennung und LF
`6d457729a94422f65bd0793b30f88396ea0b8e63cc32f3ccda0e53b5d8e8885f`.
Keine Hardwarefreigabe.
