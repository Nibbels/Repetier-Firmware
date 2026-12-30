# X44 · Welche Timer0-Dienste schon vor dem neuen Timer1 liegen dürfen

**Bei einer Ankerperiode ab 4.056 Takten ist die folgende Kombination
unter den angegebenen Bedingungen unmöglich.** RX wartet bei der
Rückkehr des alten Timer1 bereits auf die erste Lesung einer Folge.
Ein neuer Timer1 kommt ihm zuvor. Erst in diesem neuen Aufruf
verdrängen COMPA, COMPB und der Überlauf alle drei ersten
Öffnungen. Die Reihenfolge der drei Dienste bleibt beliebig.

## Voraussetzungen

Der [Prüfer](wait_rxrastertail.py) verwendet den [Kalender](wait_rxbrakegrid.md)
auf Arduino #2995 nach der [Rückkehr vor N58](wait_rxjoincut.md).
Er gibt die 39 zulässigen Paarindizes einzeln aus. Das Paar kostet
höchstens 350 Takte. Für COMPB und Überlauf gelten ab Flag bis RETI
höchstens 1.917 und 2.109 Takte. Bis zum ersten denkbaren Verstoß
muss das Raster eingehalten sein.

* Der alte Timer1 hat ab seinem maskierten Anker höchstens 1.500
  eigene Takte übrig. Bis zur Auswahl des nächsten Timer1 kann
  höchstens eine E-Freigabe arbeiten, mit höchstens einem Puls
  und einem Sperrdienst. Diese Voraussetzung muss auch für einen
  alten Rest gelten. Ein Segmentwechsel ist gesondert zu prüfen.
* Die UART-Bedingungen der [ersten Zählung](wait_rxsettle.md)
  gelten. Der Vordergrund hat ab der Rückkehr höchstens 170
  eigene Takte bis zur Auswahl ohne Verdrängung. Bei schon
  wartendem RX kommt TX dort nicht mehr zur Auswahl.
* Der neue Timer1 erreicht die dritte garantierte Öffnung nach
  höchstens 172 eigenen Takten. Die Ankerperiode wird um höchstens
  vier Takte verkürzt. Eine spätere Anhebung von TOP ist zulässig.

## Rückschluss vom benötigten Paar

Sei L die Zeit ab dem alten Anker bis zur neuen Timer1-Auswahl.
Bis dahin dürfen COMPA, COMPB und Überlauf für die drei fraglichen
Verdrängungen noch nicht ausgewählt worden sein. Früher gesetzte
Flags sind möglich. Eine weitere Verdrängung seit Beginn der
RX-Wartezeit gehört nicht zu diesem Fall.

1. In 5.250 Takten können höchstens zwei COMPB und ein Überlauf
   arbeiten, einschließlich eines schon fälligen Rests. Nur einer
   der beiden COMPB kann eine ADC-Veröffentlichung enthalten.
   Mit zwölf Diensten je UART-Richtung ergeben sich höchstens
   1.500 + 170 + 231 + 145 + 12 × 166 + 563 + 407 + 85 = 5.093.
   Damit muss L bereits in diesem Fenster enden.
2. Beide später benötigten Flags müssen spätestens 172 + 231 + 350
   = 753 Takte nach der frischen Auswahl gesetzt sein. Andernfalls
   kommt RX schon bei einer der drei Öffnungen zum Zug. Vom
   frühesten alten COMPB-Flag bis zum benötigten COMPB-Flag liegen
   höchstens 1.917 + 5.250 + 753 = 7.920 Takte. Zwei Rasterabstände
   wären 8.192. Beim Überlauf sind 2.109 + 5.250 + 753 kleiner
   als 16.384. Vor der neuen Auswahl bleibt folglich höchstens
   **der direkte Vorgänger des benötigten COMPB**.
3. Dieser Vorgänger kostet über alle 39 Paare höchstens 345 Takte.
   In 5.093 Takten reichen elf RX und elf TX. Es bleiben höchstens
   1.500 + 170 + 376 + 11 × 166 + 345 = 4.217. Damit genügen
   sogar zehn je Richtung. Der stabile obere Wert für L ist
   **4.051**. Schon 4.056 − 4 = 4.052 widerspricht diesem Wert.

Der Schluss betrifft nur die Dreifachverdrängung nach einem alten
Timer1 bei der ersten Lesung. Er benötigt keine festgelegte
Auswahlzeit des alten Timer1. Die anschließende RX-Rechnung muss
die übrigen Verteilungen, beide Folgelesungen und die tatsächlichen
Schrittklassen berücksichtigen. Keine Freigabe am Gerät.

Der Aufruf erwartet die Zeilen `JOINCUT` und `BRAKEGRID` mit LF,
jeweils als eigene Datei und mit aktiven Assertions. SHA-256 von
`WAIT_RXRASTERTAIL` samt LF
`5542a32a35319e4202b96358eedff2b84299b7b0efc514bcd34d0179195b6c42`.
Die [Tests](wait_rxrastertail_test.py) prüfen auch Gleichheit
an der Frist, den Sprung um einen UART-Rahmen und beide Rastergrenzen.
