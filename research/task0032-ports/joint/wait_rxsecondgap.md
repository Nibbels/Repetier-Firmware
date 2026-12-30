# X44 · Abschluss der ersten E-Ausgabe vor N45

**Bei der geprüften Paketlage ist COMPA spätestens bei C + 2.321.960
wieder gesperrt.** Das erste Byte von N45 endet bei +2.323.713.
Die Differenz beträgt 1.753 Takte. Das ist der Abstand zum Byteende,
keine Aussage über die Lesefrist von N45. C ist 120.474.342 auf
Arduino #2995.

Der [Prüfer](wait_rxsecondgap.py) setzt die Bedingungen der
[beiden E-Impulse](wait_rxsecondservice.md), den
[Vorlauf bis N44](wait_rxnextspan.md) mit den gebundenen
Hotendwerten und die folgenden Mengen voraus. Lage und Dauer
aller einzelnen Timer1-Auswahlen bleiben frei.

## Welche Ausgabe noch hineinpasst

* Vor dem ersten X-Flag ist N35 vollständig gelesen und RX
  zurückgekehrt. N36 beginnt danach. Bis vor dem ersten Byteende
  von N45 liegen neun Pakete zu je 22 Bytes. Das erlaubt 198 RX
  zu je 82 Takten.
* Ab dem frühesten X-Flag bis vor diesem Byteende dürfen einschließlich
  eines Anschnitts höchstens **512 TX-Dienste** zu je 84 Takten
  anfallen. Die vier Referenzfolgen enthalten jeweils 80. Die
  Rechnung verwendet keine ihrer genauen TX-Zeiten.
* Eine hinreichende Bedingung sind die [regulären Antworten](wait_activecredit.md)
  und zusätzlich höchstens 100 andere veröffentlichte Bytes in
  diesem Fenster. Bis zu 63 alte Bytes sind zulässig. Hinzu kommen
  ein bereits laufender TX, eine noch mögliche Leerauswahl und eine
  bereits begonnene Freigabe. Jedes der 30 ACKs von N15 bis N44
  benötigt höchstens sieben Schreibdienste und eine weitere
  Leerauswahl. Der Schreibindex wird nur einmal veröffentlicht.
  Jede Leerauswahl sperrt den Interrupt bis zur nächsten Freigabe.
  Bei Einzelveröffentlichung aller Zusatzbytes sind es daher höchstens
  63 + 3 + 30 × 8 + 2 × 100 = 506 Auswahlen. Für andere
  Ausgaben ist die Mengenbedingung separat nachzuweisen.

## Laufzeit über viele Schritte

Eine neue Interruptlast für jeden Schritt anzusetzen ergäbe
[die grobe Obergrenze](wait_rxsecondservice.md) +4.748.624 für das
Flag von X351. Dabei könnten dieselben Byteenden und Timer0-Flags
immer wieder in ein neues Fenster fallen. Hier erhält jeder
Unterbrecher für die ganze Folge nur einen Platz.

Die nächste Fälligkeit bestimmt entweder der Anker plus Periode
oder die letzte Probe plus Zuschlag. Der [verknüpfte Graph](wait_rxfirstx.md)
liefert für beide Zeitpunkte die eigenen Takte ab Auswahl. Der Prüfer
nimmt das größere Ergebnis über beide TOP-Varianten und addiert
fünf Takte für Lesezeit und Zählerübergang. Über X1 bis X350 sind
es zusammen 1.065.446 Takte. Die Vordergrundverzögerung vom Flag
zur Auswahl kommt je Schritt hinzu.

Bis zur letzten Probe darf ein konkurrierender Dienst den Aufruf
verlängern. Er kehrt vollständig zur unterbrochenen Arbeit zurück.
Nach der Probe gibt es bis RETI keine weitere Öffnung. Ein später
beginnender Dienst kann erst die Auswahl des Folgeaufrufs verzögern.
Damit sind die belasteten Dienste disjunkt. Auch wenn ein angesetztes
Ende mitten in den Aufruf fällt, genügen bis dahin seine eigenen
Kosten bis zur Probe und die bereits begonnenen Unterbrecher.
Nach der Probe steht die späteste folgende Fälligkeit fest.

1. Bis vor B27370 summieren sich die beiden
   [Timer0-Kalender](wait_rxnextgrid.md) ab +940.000 auf 84.106 Takte.
   Die früheren Dienste sind vor dem frühesten X-Flag abgeschlossen.
   Mit [176 Takten](wait_rxfirstrevoke.md) bis zur Timer1-Auswahl,
   allen 198 RX und bereits allen 512 TX ist das Flag von X238 bis
   +1.972.154 fällig. Damit reicht das erste Fenster noch vor dem
   Temperaturtick bei +1.975.002.
2. Für die restlichen Schritte zählen bis zu
   [398 Vordergrundtakte](wait_rxmotionfg.md) je Flag. Ab B27370
   reichen 86 COMPB mit höchstens drei ADC-Veröffentlichungen und
   22 Überläufe. Das sind 86 × 576 + 3 × 246 + 22 × 85 = 52.144
   weitere Takte. Die vorherigen Summen bleiben genau einmal enthalten.
   Vor der Zählerlesung in X351 gibt es noch keinen COMPA.
3. Vom X351-Flag bis zur TCNT0-Lesung kommen bis zu 398 + 586
   eigene Takte hinzu. Damit erreicht die Lesung spätestens
   +2.303.256. Erst für die folgenden 18.704 Takte darf die
   [COMPA-Rechnung](wait_rxsecondservice.md) die konkurrierenden
   Dienste erneut in voller Höhe ansetzen.

| Ereignis | Spätestens ab C | In jeder der vier Aufzeichnungen |
|---|---:|---:|
| Flag X238 | 1.972.154 | 1.801.598 |
| Flag X351 | 2.302.272 | 2.036.404 |
| RETI des letzten COMPA | 2.321.960 | 2.048.002 |

Die [Gegenproben](wait_rxsecondgap_test.py) prüfen auch den
Grenzübergang bei 532 und 533 TX. Eine Überschreitung der Rechnung
belegt keinen erreichbaren Fehler. Keine Freigabe für das Gerät.

Ab `research/task0032-ports` mit aktiven Assertions und allen
Ergebniszeilen einschließlich LF.

```sh
python3 -B -m unittest joint.wait_rxsecondgap_test
python3 -B joint/wait_rxsecondgap.py "$W/observe4" "$ACTIVECREDIT" "$SECONDSERVICE" "$NEXTSPAN" "$ENGAGE" "$FIRSTX" "$SECONDX" "$FIRSTREVOKE" "$MOTIONFG" | sha256sum
```

SHA-256 der Ergebniszeile samt LF
`520ebbaaf93f8e9b3f7bb30fb025fa7d4af75a6a9e8b1846bb48608bc0024c0b`.
