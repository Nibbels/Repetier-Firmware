# X44 · Die Sendezeit nach neuer E-Buchung

**Die neue E-Freigabe passt unter den folgenden Bedingungen nicht
zum vorbereiteten Start von CR aus ACK16 bei −3.090.** Bei einer
Richtungswahl und höchstens einem Puls vor diesem Start reichen
die Grenzen auch für einen zusätzlichen reinen Zwischenaufruf
von Timer1. Die Reserve beträgt dann 343 Takte. Das Ergebnis gilt
für alle [verglichenen A-Phasen](wait_compare.md) mit denselben
Voraussetzungen an die frühere Übertragung.

## Welchen Vorlauf die Rechnung bindet

* [Fünf Pakete, reguläre Antworten und derselbe Reglerweg](wait_chain.md).
  LF von ACK15 endet spätestens bei −15.196. Im Intervall bis −3.090
  liegen 12.106 Takte. Bis einschließlich CR von ACK16 verbleiben
  höchstens sechs Zeichenstarts. Keine weitere Ausgabe oder Nachfüllung
  während des Reglerwegs. Bei freiem UDR und belegtem Ring ist UDRE
  freigegeben. Normales TX kostet 74 Takte, davon 42 bis zum Schreiben.
* [Warmer Betrieb und Eingrenzung der vorigen Dienste](wait_counts.md)
  mit denselben Zählerwerten für PWM und ADC sowie denselben Vektoren
  und Preisen wie auf #2995. B bei −17.664 kann noch überhängen.
  Höchstens vier B kosten 423, 354, 354 und 423, ein Überlauf 85,
  eine Lesung 82 Takte. Der [Prüfer](wait_outlay.py) übernimmt daraus
  nur B, Überlauf und RX. Die autonome A-Abstandsregel ist für einen
  neuen Start entbehrlich.
* Im [1:1-Beispiel](wait_singleline.md) ruht der E-Timer zunächst
  mit einem Gegenschritt. Bis zur Projektion mit zwei offenen
  positiven Schritten kann bei nur einer neuen Freigabe und keiner
  weiteren Buchung nach dem letzten produktiven Aufruf eine
  Richtungswahl D und höchstens ein Puls P erfolgt sein. Der
  produktive Aufruf endet mit zwei oder drei Schritten. D kostet
  180, P 231. Kein älterer E-Dienst am linken Rand.
* Die Zahl und die **Eigenzeiten einschließlich Anschnitten** von
  Timer1 sind Bedingungen an den Vorlauf. Die Vorwärtsrechnung
  erlaubt 1.716 für den produktiven Aufruf, also drei mehr als
  die größte Probe mit Z-Stufe 15. Die folgenden Grenzen müssen
  auch bei eingeschobenen Diensten gelten. Für den frischen
  inaktiven Aufruf mit den Filtern `FRESH` und `IDLE` des
  [Leerlaufgraphen](../solo_adc_idle.py) gelten 1.570, für den
  frischen reinen Zwischenaufruf 1.405. Die beiden gefilterten
  Graphen haben 1.218 bzw. 1.085 Zustände und reichen von der
  Auswahl bis einschließlich RETI. Ein regulärer Z-Warteweg ohne
  Puls kann als engere Annahme mit 1.046 angesetzt werden.

## Prüfung von beiden Seiten

Beginnt der Regler frühestens bei −15.196, bleiben von 3.055
Auswahlstellen selbst nach sieben frei gelegten Intervallen noch
247 zu besetzen. Der Prüfer wiederholt die [Rechnung](wait_chain.py)
auf allen vier Programmen. 5.051 + 247 × 66 = 21.353 übersteigt
das Fenster.

Beginnt der Regler früher, genügt schon ein Präfix der Länge H ab
−15.196. Solange CR noch aussteht, zerfällt dieses in bis zu sechs
Abstände. Auch ein rechts abgeschnittener Abstand zählt mit.
Bei k langen Abständen und n höheren Diensten der Gesamtdauer T
beträgt die obere Grenze bei k ≥ 1

    (6 − k) × 640 + 74 × k + 5 × (k + n) + 214 + T.

Bei k = 0 genügen 3.840. In einem langen Abstand ist UDR bis zum
Schreiben frei. Bis zu 32 Takte alten TX-Rest und 42 bis zum neuen
Schreiben ergeben 74. Jede weitere freie Auswahl muss an einen
höheren Dienst gehen. Die fünf großen Lücken des Reglers liefern
insgesamt 214 Mehrtakte. Alle Timer1 dürfen ihre ganze Zeit
verbrauchen. Die Zahl der lokalen Öffnungen spielt keine Rolle.

Bei **genau einem** langen Abstand wird dessen Dauer separat durch
74 + 5 × (1 + n) + 214 + T begrenzt. Darin können höchstens eine
angeschnittene und die [lokal möglichen Lesungen](wait_counts.py)
liegen. Für jede entfallende Lesung sinkt die Grenze um 87.
Wiederholen bis zur stabilen Zahl ist zulässig, weil jeder Schritt
eine schon bewiesene Obergrenze verwendet. Die B- und Überlaufpreise
bleiben für das ganze Präfix stehen. Der lange Abstand kann überall
darin liegen.

## Grenzen in Takten

Die ersten beiden Zeilen sind auch als Annahmen **nur bis zum
ersten entscheidenden Präfix** verwendbar. Die rechte Spalte gilt
beim Fünf-Paket-Betrieb unter den genannten Bedingungen.

| Timer1-Eigenzeiten | A | Spätester CR-Start | Reserve bis −3.090 |
|---|---|---:|---:|
| kein Timer1 | kein A | −10.304 | 7.214 |
| 1.405 | kein A | −8.187 | 5.097 |
| 1.716 + 1.570 | D und P | −5.532 | 2.442 |
| 1.716 + 1.046 + 1.405 | D und P | −4.044 | 954 |
| 1.716 + 1.570 + 1.405 | D und P | −3.433 | 343 |
| 1.716 + 1.046 + 1.405 | fünfmal 231 | −3.198 | 108 |
| 1.716 + 1.570 + 1.405 | dreimal 231 | offen | 31 fehlen |

Für die fünfte Zeile kostet die grobe Summe 12.198. Der eine
lange Abstand kann darin höchstens 17 statt 22 RX enthalten.
Es bleiben 11.763 Takte. Der letzte Kontrollfall zeigt die
Reichweite dieser Rechnung. Eine zusätzliche Unterbrechung kann
eine stärkere Grenze erfordern. Auch andere Reglerwege oder eine
andere Reihenfolge der Antworten bleiben offen.

Mit [gebundenen Eingaben](../solo_auto.md#wiederholen) und aktiven
Assertions ab `research/task0032-ports` ausführen.

```sh
python3 -B -m unittest joint.wait_outlay_test
python3 -B joint/wait_outlay.py "$W/source" "$W/2995.zip" "$W/1431.zip" "$W/3000.zip" "$W/1436.zip"
```

Die [Tests](wait_outlay_test.py) prüfen auch beide Intervallränder.
Vier Programme, 8.679 verglichene Adressen der IRQ-Graphen.
SHA-256 der sortierten JSON-Zeile mit LF
`7916443a1ad8764442a3fc37019840fc20b3715497054ffbba96c4b8cc77abfe`.

`conditional=True`, `runHistory=False`, `physicalAcceptance=False`, `releaseProof=False`.
