# X44 · Der einzelne Grundpuls liegt im buchenden Timer1

**Überlappt ein solcher Puls die durchgehende Wartezeit von RX,
wird UDR0 noch im selben Timer1 gelesen.** Für die erste Lesung reichen damit auch
bei einem gleichzeitigen COMPB und Überlauf mit zusammen 575 Takten
1.272 von 1.279 Takten. Die Aussage gilt für genau einen positiven
E-Grundschritt bei vorher leerem Saldo, positiver Richtung, Rest
null und anfangs ausgeschaltetem COMPA. Die folgende Abschaltung
braucht eine eigene Rechnung.

## Beidseitige Begrenzung

Der [Prüfer](wait_rxpostpulse.py) verwendet die vier
[Buchungspfade](wait_rxrasterx.md) auf Arduino #2995.
Vorausgesetzt sind die [regulären Timer0-Bedingungen](wait_activequota.md)
und genau ein Puls mit nachfolgendem Sperrdienst. Jede neue Gruppe
muss den Mindestabstand von 2.470 Takten einhalten. Bei einem
Abstand von 1.886 bis zur letzten RX-Auswahl und bis zu 231
angeschnittenen Takten genügt dann ein einziger COMPA-Dienst.
Ein [unmittelbarer Neustart](wait_rxrasterjoin.md) ist davon
ausdrücklich ausgenommen.

* Die TCNT0-Probe endet frühestens nach 527 eigenen Timer1-Takten.
  Selbst nach fünf verdrängten Öffnungen bietet ein frischer
  Timer1 die nächste Auswahl spätestens nach 408 eigenen Takten.
  Bereits vor dem Timer1 wartendes RX erhält seine Auswahl also
  vor der neuen Buchung. Die fünf möglichen Verdrängungen sind
  zwei frühere RX sowie je ein COMPA, COMPB und Überlauf.
* Ab der Probe sind Flag und Freigabe [nach höchstens drei
  Zählerticks](wait_rxcruisea.md) bereit. In diesen 192 Takten
  kann Timer1 höchstens ebenso viel eigene Arbeit leisten. COMPA
  hat unter den zugelassenen Einschüben Vorrang. Ab der
  Bereitschaft zählen sechs Takte Anschnitt und die erste
  garantierte Öffnung. Ein bereits laufender anderer Dienst
  verbraucht währenddessen keine eigenen Timer1-Takte.

| Pfad | Puls ausgewählt spätestens ab Probe | Eigene Takte danach mindestens |
|---|---:|---:|
| Neuberechnung, altes Ziel | 420 | 699 |
| Neuberechnung, neues Ziel | 438 | 699 |
| Wiederverwendung, altes Ziel | 420 | 460 |
| Wiederverwendung, neues Ziel | 438 | 460 |

Ohne weitere garantierte Öffnung würde der Timer1 spätestens
nach 215 eigenen Takten zurückkehren. Die verbleibende Arbeit
erzwingt daher eine Öffnung für den Puls. Auch nach seiner
Auswahl bleiben mindestens 460 eigene Takte. Für eine Rückkehr
mit durchgehend wartendem RX und bis zu fünf Verdrängungen
dürften laut [Rückwärtsrechnung](wait_rxwarm.py) höchstens 221
übrig sein. Das schließt die Rückkehr bis zur RX-Auswahl aus.
Das Argument gilt auch, wenn der Puls am ersten Byteende bereits
läuft. Der vollständige Puls wird weiter berechnet.

## Anwendung

Damit genügt in diesem Fall die Kurve des laufenden Timer1.
Bei drei Verdrängungen ergeben sich 84 + 349 + 231 + 575 + 33
= 1.272. Die Folgelesungen brauchen höchstens 1.411 und 1.495
ab dem ersten Byteende. Ein Paarpreis von 582 genügt noch, bei
583 scheitert diese Schranke. Weder der Fall ohne Puls noch der
Sperrdienst werden hierdurch eingeschränkt. Andere Graphen
erfordern eine erneute Prüfung mit `interior`.

Die Eingaben sind die markierten Zeilen `RASTERX` und `RASTERJOIN`
mit LF. SHA-256 der Zeile `WAIT_RXPOSTPULSE` mit LF
`ffa7965009e48372af7dd164fd21021d8bd1fa5dbe00c7c4a1f609997018ba28`.
Die [Gegenproben](wait_rxpostpulse_test.py) prüfen auch Gleichstand
an der Rückkehr und die beiden benachbarten Paarpreise. Keine
Hardwarefreigabe.
