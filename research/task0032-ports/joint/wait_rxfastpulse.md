# X44 · RX bei Grundschritt X1708 und Advance X1754

**Die erste UDR0-Lesung benötigt bei N71 höchstens 1.159 und bei
N72 höchstens 1.245 von 1.279 Takten.** Die frühere Temperaturverwaltung
ist am bestätigten Schleifenkopf beendet. Bis B28543 entsteht kein
weiterer Temperaturtick. Bei B28348 genügt für den Feature-Dienst
weiterhin die [enge Vordergrundkurve](wait_rxcruisefg.md) mit
ausgeschlossenem [Druckstopp](wait_rxpostfg.md). C ist 120.474.342.

## Was die beiden Schnitte festlegen

Der [Prüfer](wait_rxfastpulse.py) beginnt je Paket an einem
[beobachteten Vordergrundzustand](wait_rxlatecut.md) von Arduino
#2995. Bewegungsphase, Restweg, Energie, abgeschlossene Rate und
Vorhalt bestimmen die [weiteren X-Schritte](wait_rxfastx.md).
Die Rechnung umfasst beide Timer1-Endpfade, alle alten oder neuen
OCR0A-Ziele und eine anfangs noch aktive Sperrfolge.

| RX | Schnitt ab C | Erste X-Fälligkeit | Einzige Buchung | Ausgeschlossen ab | Frühestens | Reserve nach letztem Byte + 1.919 |
|---|---:|---|---|---|---:|---:|
| N71 | +5.882.588 | X1708 bei +5.882.604 | X1708 | X1714 | +5.901.119 | 2.116 |
| N72 | +6.011.509 | X1750 bei +6.012.298 | X1754 | X1757 | +6.030.684 | 1.625 |

Der [Kalender](wait_rxpostgrid.md) enthält in beiden RX-Fenstern
genau einen Überlauf. Mit dem folgenden COMPB kostet das Paar
350 Takte. Ein einzelner Dienst kostet bis zu 339. Mit altem
und frischem Timer1 gelten bei null bis fünf Verdrängungen
555, 557, 558, 734, 791 und 793 eigene Takte. Für COMPA bis zur
Auswahl genügen 1.053, für COMPB und Überlauf bis RETI 1.371
und 1.456 Takte. Für Timer1 reichen 674 bis zur Auswahl und
ab dort 9.238 bis RETI. Der Mindestabstand von 2.470 zwischen
zwei Auswahlen derselben positiven E-Folge gilt auch bei beiden
neu betrachteten Buchungen. Bis zum ersten möglichen Verstoß
erzwingen die folgenden Abstände die Trennung von alten Folgen.

## Zwei verschiedene Restfälle

* Bei N71 sind O7710 und B28324 bereits fällig. Beide haben Vorrang
  vor der UART. Die zweite garantierte Öffnung eines frischen
  Timer1 liegt bei 171 eigenen Takten. Erstmals nach 527 Takten
  kann die zugehörige TCNT0-Probe enden. Mit sechs Takten
  Anschnitt und höchstens einer Verdrängung zwischen Vordergrund
  und neuem Timer1 reichen 6 + 341 + 350 = 697 bis zum letzten
  RETI. Beide Dienste enden bis +5.883.285, also 359 Takte vor
  dem ersten Byteende. COMPA war am Schnitt gesperrt. Der neue
  [Grundpuls](wait_rxpostpulse.md) liegt im buchenden Timer1,
  der Sperrdienst beginnt frühestens bei +5.885.601.
* Bei N72 steht noch der Sperrdienst nach dem Grundpuls X1749
  aus. Sein Flag bei +6.012.058 liegt vor dem nächsten Timer1.
  Mit einem TX-Rest und voller neuer Timer1-Auswahl gilt
  84 + 340 + 145 = 569 bis RETI. Damit endet er bis +6.012.627
  vor O7718, B28356 und dem ersten Byteende. Die beiden
  Timer0-Dienste enden bis +6.015.050. Eine damit überlappende
  Folge kann spätestens 1.886 Takte später ihre letzte RX-Auswahl
  erreichen. Die TCNT0-Probe für Advance X1754 endet frühestens
  bei +6.023.767. Im selben Warteabschnitt wie dieser Puls oder
  seine Abschaltung ist also höchstens ein einzelner COMPB möglich.

Beim kurzen TOP verbleiben ab der Advance-Probe nur mindestens
546 eigene Takte. Nach Abzug von 413 bis zur möglichen Pulsauswahl
reichen die verbleibenden 133 für den Rückkehrausschluss von
221 Takten nicht aus. Deshalb rechnet der Prüfer bei N72 mit
der vollen Kombination aus altem und frischem Timer1. Die erste
Lesung erfordert höchstens 84 + 558 + 231 + 339 + 33 = 1.245.
Bei N71 dominiert der Sperrdienst mit 145 anstelle von 231.
Die Folgelesungen bleiben mit 1.417 und 1.556 beziehungsweise
1.503 und 1.642 unter 1.919 Takten ab dem ersten Byteende.

Die Bedingungen des regulären G1-Profils, der gültigen Heiz- und
Fortschrittsfristen und der beiden gespeicherten Zustände bleiben
Voraussetzungen. Keine Hardwarefreigabe. Eingaben sind die markierten
Zeilen mit LF in der Reihenfolge POSTX, POSTGRID, POSTPULSE,
LATECUT und FASTX. Die [Tests](wait_rxfastpulse_test.py) prüfen auch
Gleichstand und den zu kurzen Advance-Rest. SHA-256 der Ergebniszeile
WAIT_RXFASTPULSE mit LF
`83f3a50ec261c71de178e43fb9a082b5ac02280577b4213d6a3c5bdafdeb9eb1`.
