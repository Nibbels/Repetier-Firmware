# X44 · Timer0 vor dem ersten Byte einer wartenden Folge

**Im engeren Profil bleiben für einen ersten Ausfall am zweiten
wartenden Byte die Positionen 7, 33, 57, 58 und 59.** Am ersten
wartenden Byte bleiben 26 Positionen. Die Zählung beginnt mit der
Eins beim M von M104. Die Zahlen beschreiben offene Zeitrechnungen.
In den [640 simulierten Starts](wait_rxshift.md) kam kein Byteverlust vor.

Es gelten alle Voraussetzungen der [Rückstaurechnung](wait_rxbusy.md)
für Arduino #2995, insbesondere die Phase des zweiten ASCII-Blocks,
bereites Z am Ursprung, kein COMPA, ruhende Tasteneingänge, die
Bett- und X24-Bedingungen, keine Resend-Markierung und das
Acht-Takt-Eintrittsmodell. Ein bei der Auswahl bereits sichtbares
RX schließt TX aus. Für die Standardeingabe wird hier keine bestimmte
Auswahlfolge vorausgesetzt.

## Die vor dem Byteende verstrichene Zeit

Sei s das erste Byteende einer ununterbrochenen Folge. Das ältere
Byte muss strikt vor s aus UDR0 gelesen worden sein. Es gibt zwei
Fälle für B und O, die beiden Timer0-Dienste mit höherem Vorrang.

1. Alle vor s fälligen Dienste waren vor s abgeschlossen. Hier
   dürfen nur Fälligkeiten ab s belastet werden.
2. Mindestens ein Dienst war vor s fällig und bei s noch nicht
   abgeschlossen. Ab seiner Fälligkeit f bis s ist der Dienst
   durchgehend anhängig oder in Ausführung. Danach wartet RX.
   Die ältere RX-Auswahl muss vor f gelegen haben. Sonst hätte
   dieser Timer0-Dienst vor dem älteren RX bereits zurückkehren müssen.
   Ab f genügt somit ein einziger UART-Überhang. Der [Prüfer](wait_rxcarry.py)
   rechnet mit bis zu 82 Takten für den ganzen RX, da dessen Entnahme
   erst zwischen f und s liegen kann.

Im zweiten Fall rechnet der Prüfer ab f die volle Obergrenze für
Timer1, Vordergrund und alle B- und O-Termine seit s − 640. Das
schließt einen weiteren Timer0-Dienst vor s ein, selbst wenn er kurz
vor s endet. Nur für den Zeitursprung verwendet er vorsichtig das
späteste mögliche f vor s. Eine frühere Fälligkeit bringt mindestens
so viel vor s verstrichene Zeit. Beim ersten Zeichen gilt der
nachgewiesene Vorzustand mit vollständig beendetem B und O.

Beide Alternativen müssen reichen. Zusätzlich gilt die Rechnung ab s
mit allen möglichen vorigen Diensten. Ein bei s noch laufender TX
begann spätestens bei s − 1. Es verbleiben höchstens 73 Takte.
Ein früherer RX wurde schon gelesen, damit verbleiben höchstens 49.
Ist kein UART-Dienst in Arbeit, reichen die 73 auch für die sechs
Takte eines angeschnittenen Vordergrundbefehls.

## Wann die letzte Timer1-Öffnung belegt sein kann

Bei einer Zweierfolge wird das erste Byte frühestens bei s + 640
gelesen. Seine RX-Auswahl kann also frühestens bei s + 607 stattfinden.
Für B und O gilt jeweils die eigene Fälligkeit. War noch kein Dienst
bis zur ersten garantierten Öffnung möglich, kann der ältere Timer1
vor der gesuchten Auswahl nur ohne belegte garantierte Stelle
zurückkehren. Andernfalls prüft der Algorithmus zusätzlich jede
Reihenfolge der höchstens drei Dienste für den Fall, dass sie
sämtlich eine garantierte Stelle belegt haben. Vor jeder Stelle
zählen die [eigenen Timer1-Takte](wait_rxwarm.md), der UART-Überhang
und die Kosten aller davor gewählten Dienste. Bei Gleichstand
bleibt die Belegung zulässig. Eine frühere ungezählte Auswahl verbraucht
selbst einen Dienst und verhindert die vollständige Belegung.

Für höchstens drei belegte Stellen erreicht nur die Fortsetzung eines
alten `stepperWait` den RETI-Preis 932. Ohne diese Fortsetzung genügen
604. Die zusätzlichen Bedingungen der Tabelle gelten jeweils am
ersten Byteende s. Ein neuer Timer1 zählt bis zur gesuchten Auswahl.

| Annahme | Offene Positionen für das zweite wartende Byte |
|---|---|
| Engeres Profil | 7, 33, 57, 58, 59 |
| Kein alter Timer1 mit Restzeit | 57, 58, 59 |
| Kein neuer Timer1 | 58, 59 |
| Weder alte Restzeit noch neuer Timer1 | Keine, höchstens 1.120 Takte |
| Keine alte Restzeit und kein Besuch von `0xe438` im betreffenden Vordergrund | Keine, höchstens 1.279 Takte |

Damit brauchen die Fälle 7 und 33 sowohl die alte Fortsetzung als
auch einen neuen Timer1. Die 57 braucht einen neuen Timer1. Bei
58 und 59 muss mindestens eine dieser Zusatzlasten möglich sein.
Am ersten wartenden Byte entfallen gegenüber der vorherigen Rechnung
20, 33, 39 und 52. Die vollständige Liste steht im maschinellen
Bericht unter `regular[0].open`. Für längere Folgen gilt die
vorige Rechnung unverändert.

## Wiederholung

Die [Tests](wait_rxcarry_test.py) prüfen auch das Zusammenfallen von
Auswahl und Fälligkeit, einen bereits vor s beendeten Dienst und den
letzten gedeckten Takt. Ab `research/task0032-ports` mit aktiven Assertions
und demselben Quell- und Prüferstand wie bei der Timer1-Rechnung.

```sh
python3 -B -m unittest joint.wait_rxcarry_test
python3 -B joint/wait_rxcarry.py "$SOURCE" "$ZIP2995" "$FIRMWARE" | sha256sum
```

SHA-256 der Ergebniszeile samt LF
`7f8fb185b06c8492b3216fe274f6b67209e17371d72a792dbb306c7b71aaa26b`.
Keine Freigabe für einen Hardwareversuch.
