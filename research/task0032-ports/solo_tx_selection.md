# Solo X44 · Welche Timer1-Frist einen frühen Extruderdienst zulässt

**Bei fortgesetzter Fahrt lassen sich 295 der [354 offenen Paare](solo_tx_fg_drain.md) auch mit sofort möglichem COMPA abdecken, falls der nächste Timer1 die jeweilige Frist einhält.** Für diese Teilmenge reichen höchstens 1.511 Takte ab der TX-Auswahl. Bei erster COMPA-Auswahl frühestens nach 1.398 Takten brauchen nur 24 Paare eine zusätzliche Timer1-Frist. Mit dieser Zusatzbedingung besteht die gesamte untersuchte Klasse. Die tatsächliche Einhaltung durch alle Ankunfts- und Bewegungsverläufe ist offen.

## Zwei getrennte Zeitbedingungen

Der [Prüfer](solo_tx_selection.py) betrachtet die erste RX-Folge nach TX innerhalb eines bereits laufenden Timer1. Es gelten weiterhin die Bedingungen des Vorgängers für die fortgesetzte Fahrt mit regulärem ADC-Vorlauf, zweitem Widerruf, vollem autonomen Abstand bei I = 36 und ohne E-Neufreigabe durch den Vordergrund. Die ersten COMPB- und Überlaufflags liegen frühestens 1.532 Takte nach der TX-Auswahl. Die 10.196 gemeinsamen Phasen dürfen alle vorkommen. Ziel- und Istwert der Z-Korrektur müssen nicht übereinstimmen. Aufschübe wegen E oder Z bleiben zugelassen. Die Eingangsdaten und aktiven Assertions entsprechen dem Vorgänger.

Die erste Zeit bezieht sich auf die früheste Auswahl von Timer0-COMPA. Die Rechnung mit den [möglichen Timer1-Aufrufen](solo_tx_chain.md) entscheidet, welche Paare bei diesem Abstand noch eine weitere Bedingung benötigen. Für jedes dieser Paare ermittelt der Prüfer die letzte benötigte Auswahl ohne neuen Timer1 und addiert **einen** Takt. Ein neuer Timer1 darf ab dieser zweiten Frist ausgewählt werden. Die Spalte rechts enthält jeweils die größte dieser Fristen für die abgedeckte Teilmenge. Sämtliche Angaben zählen ab der Auswahl von TX in CPU-Takten.

| Erste COMPA-Auswahl ab | Offen ohne Zusatz | Mit Timer1-Frist abgedeckt | Weiter offen | Größte verwendete Timer1-Frist |
|---:|---:|---:|---:|---:|
| 1 | 354 | 295 | 59 | 1.511 |
| 900 | 105 | 90 | 15 | 1.512 |
| 1.100 | 60 | 50 | 10 | 1.512 |
| 1.200 | 41 | 33 | 8 | 1.194 |
| 1.339 | 30 | 28 | 2 | 1.323 |
| 1.397 | 24 | 23 | 1 | 1.397 |
| 1.398 | 24 | 24 | 0 | 1.398 |
| 1.403 | 22 | 22 | 0 | 1.398 |
| 1.450 | 16 | 16 | 0 | 1.398 |
| 2.531 | 9 | 9 | 0 | 1.398 |

Bei COMPA ab 1.339 bleiben nach Anwendung der Timer1-Fristen nur noch 0xec26 mit 0xe436 oder 0xe438 offen. Bei 1.397 bleibt allein 0xec26 mit 0xe438. Das sind Grenzen der Rechnung. Eine frühere Auswahl beweist keinen Empfangsfehler. Bei [freiem Marker](solo_tx_marker.md) mit TX bis 74 sind bei sofort möglichem COMPA 271 von 322 Paaren unter einer zusätzlichen Timer1-Frist von höchstens 1.531 Takten abgedeckt. Die Teilmenge ist anders zusammengesetzt. Für die vollständige bedingte Abdeckung reichen dann COMPA ab 1.388 und dieselben 24 Fristen wie unten abzüglich zehn Takten.

## Die 24 Fristen für TX bis 84 und COMPA ab 1.398

Ein Strich bedeutet, dass die bisherigen Zeitbedingungen für den neuen Timer1 ausreichen. Für alle übrigen Paare der fortgesetzten Fahrt gilt dies ebenfalls.

| Vordergrund | 0xe7f6 | 0xe802 | 0xec26 | 0x28454 |
|---|---:|---:|---:|---:|
| 0xe436 | 1.193 | 1.187 | 1.397 | 1.322 |
| 0xe438 | 1.194 | 1.188 | 1.398 | 1.323 |
| 0xf08a, 0x2b4f6 | 1.120 | 1.114 | 1.323 | 1.165 |
| 0xf08c, 0x2b4f8 | – | – | 1.311 | 1.153 |
| 0x1f412, 0x1f414, 0x32624, 0x32626 | – | – | 1.119 | – |

Gegenüber den [früheren 26 Paaren](solo_tx_timer_window.md) entfallen vier Kombinationen der geschützten Einzelfahrt. Durch den fünf Takte früher angesetzten COMPA kommen zwei Kombinationen mit 0xe802 hinzu. Bei der bisherigen COMPA-Bedingung von 1.403 entfallen diese wieder. Ein genannter Abstand zum neuen Timer1 ist eine Bedingung an seine Auswahl. Allein der programmierte Sollwert genügt dafür [nicht](solo_tx_timer_compare.md).

## Kontrolle der Auswahlreihenfolge

Für jeden frühen Rückweg übernimmt der Prüfer die passenden Öffnungen vor RETI und erst danach die kumulierten Vordergrundzeiten. Für die Dauer des ersten RX bis zur UDR0-Lesung gelten 33, bis zur Rückkehr 82 Takte. Vor der ersten Empfangslücke sind maximal 233 Takte für den möglichen ersten COMPA nötig. Das Verfahren verzweigt vor jeder RX-Auswahl in die beiden noch zulässigen Fälle mit und ohne COMPA. Sobald eine Auswahl bei oder nach 1.532 liegen könnte, endet diese zusätzliche Abschätzung ohne Freigabe. Ein möglicher späterer Eintritt während eines bereits laufenden RX unterbricht diesen nicht.

Eine zweite Rechnung setzt den COMPA vor das erste, zweite, dritte oder vierte RX oder lässt ihn ganz weg. Beide Rechnungen müssen für jede Zeitreihe dieselbe letzte Auswahl oder dieselbe offene Grenze ergeben. Alle angenommenen Zeitreihen durchlaufen außerdem den bisherigen Vergleich mit 210 Dienstreihenfolgen und den vier COMPB-Preisen. Das Programm gibt die Einzelfristen für den frühesten COMPA und die erste vollständige Zeile aus. `releaseProof=False`.
