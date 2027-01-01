# V1 · Drahtende vor der letzten Planungsgelegenheit

**Unter den Zeitannahmen der [regelmäßigen Sendefolge](windows.md)
reichen höchstens 49 belegte TX-Softwareplätze bei Veröffentlichung
der hier benötigten Quittungen für eine frühe Ankunft aller 176
inneren XY-Fortsetzungen.** Selbst die knappste endet auf dem Draht
mindestens 468 Takte vor der gewählten vorletzten Motorflanke. Die
für die [Schutzentscheidung](planner.md) maßgebliche Timer1-Auswahl
liegt später. Die 49 sind eine zusätzliche Bedingung an die jeweilige
Belegung einschließlich LF. Der Ring hat weiterhin 63 nutzbare Plätze.

Die folgende Tabelle zählt nur nachgewiesene frühere Drahtenden.
D ist die angenommene Obergrenze für die Softwarebelegung bei jedem
verwendeten ACK. Zeiten in CPU-Takten bei 16 MHz. Bei allen 176
Übergängen ist das Drahtende des neuen G1 gemeint.

| D | Abgedeckt von 176 | N57 → N59 über M105 | N59 → N60 |
|---:|---:|---:|---:|
| 24 | 176 | 48.780 | 36.620 |
| 32 | 176 | 37.873 | 25.713 |
| 40 | 176 | 25.993 | 13.833 |
| 48 | 176 | 14.113 | 1.953 |
| 49 | 176 | 12.628 | 468 |
| 50 | 175 | 11.143 | offen |
| 57 | 169 | 748 | offen |
| 58 | 168 | offen | offen |
| 63 | 152 | offen | offen |

Für N59 und N60 ist der Bezugspunkt jeweils die vorletzte Y-Flanke
von N55. Insbesondere fehlen in der Rechnung die verbleibende Zeit
dieser Y-Bewegung und gegebenenfalls der Z-Wechsel. Eine offene Zelle
zeigt eine Grenze der Rechnung. Eine knappere TX-Belegung sichert
weder eine bestimmte Vordergrundzeit noch den rechtzeitigen Abschluss
beider Prüfungen. Auch bei großer Zeitreserve sind Annahme, Aufruf,
zweite Prüfung, Veröffentlichung und Reservierung einzeln zu prüfen.

## Wahl des früheren Bewegungsschritts

* Jede der 16 Lagen hat zwölf druckende XY-Züge und damit elf innere
  Übergänge. Anfahrt und Z-Wechsel gehören zur Zeitfolge, aber nicht zu
  diesen Paaren. Es gelten fünf offene Pakete, 127 Byte, 640 Takte
  Reaktion und die vollständige gepufferte Folge ohne weitere Wartezeit
  oder Nachforderung. Die künstlich verschobenen [N58-Starts](refill.md)
  fallen außerhalb dieser Aussage.
* Der Planer muss den alten letzten Platz bearbeiten, bevor er von
  vorn der zweite ist. Ist dieser Platz r, bewirkt die Entnahme des
  physischen Platzes r−2 den Schutz. Wurde r erst später veröffentlicht,
  war er schon bei seiner Veröffentlichung geschützt. Die Rechnung
  verwendet auch dann die frühere Entnahme. Bei N57 ist r−2 der
  abgeschlossene N55. Für N59 wäre es ohne neue Warmups der Z-Zug N56.
* Der [Prüfer](planner_cut.py) legt vorsorglich alle geometrisch
  möglichen Doppelbelegungen zusammen. [storeRepeat](https://github.com/Nibbels/Repetier-Firmware/blob/c48c392c0f0d8cd2fa074e57079126c48d5ed70c/Repetier/MoveQueue.cpp#L9-L30)
  verlangt unter anderem gleiche Deltas. Die E-Ziele i/64 mm bei
  neutralem Fluss und 280 Schritten/mm geben nach i Zügen
  ⌊(35·i+4)/8⌋ Grundschritte. Der [Quelltest](planner_source.cpp)
  prüft den Produktionsquantisierer mit Anfangsrest null über alle
  192 Ziele und die 15 unveränderten E-Ziele beim Z-Wechsel. Als
  jeweils zweite Kopie bleiben N35, 62, 88, 115, 141, 168, 194 und
  221 möglich. Andere Bedingungen können die Zusammenlegung verhindern.
* Das Ende von r−2 ist das Ende seiner letzten Kopie. Eine ausbleibende
  Zusammenlegung kann den Abstand von einer früheren Bewegung zu r
  in Plätzen nur vergrößern. Dasselbe gilt für zusätzliche Warmups.
  Unter allen 256 Belegungsmöglichkeiten endet die gewählte Bewegung
  spätestens mit der Entnahme r−2. Bei Z dient die letzte XY-Bewegung
  davor als Bezugspunkt. Auch ein noch früherer XY-Zug darf die
  Ankunft belegen, wenn der neue G1 innerhalb seiner fünf Folgekredite
  liegt. Von allen passenden Untergrenzen darf die größte gelten.
* Die Rechnung verwendet die **vorletzte** Flanke eines solchen
  XY-Zugs. Die letzte benötigt einen weiteren Timer1-Aufruf. Damit
  liegt die vorletzte Flanke vor der Auswahl des entnehmenden Timer1,
  auch wenn schon der letzte Schritt den Platz freigibt. Die gewählte
  Flanke selbst erbringt keine zusätzliche TX-Gelegenheit.

## Warum der 50. belegte Platz die Rechnung ändert

Bei D = 49 sind zum Zeitpunkt der ACK55-Veröffentlichung vor den sieben
Bytes von ACK55 höchstens 42 ältere Softwarebytes übrig. Für das LF von
ACK54, das N59 freigibt, genügt unter den TX-Bedingungen die 43. Buchung
von N55 einschließlich eines möglicherweise belegten UDR. Bei 62
Y-Schritten bis N55-Ende sind es bis zur vorletzten Flanke noch
61 − 43 = 18 Innenabstände. Die früheste garantierte Zeitreserve bis
zum Ende beider G1 N59 und N60 beträgt
18·1.485 − 22 − 3·640 − 38·640 = **468**.
Die anderen Freigaben lassen mehr Zeit. Bei D = 50 kostet diese
Abschätzung einen weiteren Innenabstand. Der Rest von −1.017 belegt
keine tatsächliche Verspätung.

Ab `research/task0032-ports` mit aktiven Assertions.
`python3 -B -m parallel.c.planner_cut` berechnet die Tabelle.
`python3 -B -m unittest parallel.c.planner_cut_test` prüft alle
Wiederholungsbelegungen und für D von 8 bis 63 sämtliche Anker gegen
[absolute Sendetermine](windows_test.py). Die [Bildprüfung](windows_link.py)
und der [Quelltest](planner_source.py) sind getrennt zu wiederholen.
Keine Freigabe und keine gemessene USB- oder Parserfrist.
