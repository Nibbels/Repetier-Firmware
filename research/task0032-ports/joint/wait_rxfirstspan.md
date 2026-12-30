# X44 · Gemeinsame Frist während der ersten X-Schritte

**Alle Byteenden bis C + 1.174.362 sind abgedeckt.** Bei den vier
V2-Folgen auf Arduino #2995 sind das 550 Bytes von N15 bis N39.
C ist 120.474.342. Der [Prüfer](wait_rxfirstspan.py) lässt ab dem
gebundenen Vorlauf beliebige Empfangsphasen mit mindestens 640 Takten
Abstand zu. Die Einordnung der Pakete folgt erst am Ende.

Es gelten die Bedingungen der [Aktivierung](wait_rxengage.md), des
[aktiven Vordergrunds](wait_rxfirstfg.md) und der
[produktiven X-Schritte](wait_rxfirstx.md). Insbesondere läuft N15
mit freiem XMIN, neutraler Intervallskala und unverändertem
[Z-Ziel](wait_rxwakez.md). Der Ring bleibt belegt, E freigegeben,
kein Drain und keine Abschaltung. Die [erste E-Buchung](wait_rxfirste.md)
aktiviert mit Advance noch kein COMPA. Normale Übertragung, keine
fremden Schreiber oder Störungen. Die [Timer0-Bedingungen](wait_rxfirstgrid.md)
bleiben bis vor B27175 erforderlich.

## Gemeinsame Zeitachse

Ab +936.000 ist die Aktivierung abgeschlossen. Frühere COMPB und
Überläufe sind zurückgekehrt und der Vorlauf deckt noch mehr als
1.919 Takte ab. Die erste X-Anforderung kommt frühestens bei +944.809.
Ab jetzt rechnen wir bis zum ersten möglichen Bruch einer Grenze.
Ein erst angeschnittener Dienst wird voll belastet. Für Anfragen am
Horizont genügt der bis dahin erreichte Teil der Rechnung.

* Bei null bis vier verdrängten Öffnungen kostet ein laufender
  Timer1 oder der Weg über RETI, Vordergrund und neuen Timer1
  höchstens 604, 606, 608, 779 und 836 eigene Takte. Das zählt
  jede Verteilung der Konkurrenten auf die drei Abschnitte.
  Ein neuer Timer1 kann mit mindestens 430 Öffnungen bis zur Auswahl
  des wartenden Dienstes nicht zurückkehren.
* Mit bis zu 84 Takten UART-Rest einschließlich der Alternative
  eines Anschnitts ohne UART und vorsorglich 85 Takten bei einem
  laufenden Überlauf ergeben sich 1.187 Takte ab COMPB-Flag
  und 1.273 ab Überlaufflag bis RETI. Das erhält ADC und Raster.
  Die Spanne möglicher konkurrierender Flags ist höchstens
  1.273 + 1.919 − 33 = 3.159 Takte. Damit stören höchstens je ein
  COMPB und Überlauf.
* Timer1 wartet bis zur Auswahl höchstens 498 + 219 + 6 = 723
  Takte. Nach weiteren 163 ist TOP 61.000 wirksam, vor dem alten
  TOP. Die [Dienstzählung](wait_rxsettle.md) liefert in 8.192
  Takten ab Auswahl höchstens 16 RX, 16 TX, vier COMPB und zwei
  Überläufe. Mit 2.142 eigenen Takten reichen 6.960 Takte bis RETI.
  Damit bleiben Anker plus Abstand und die Endprobe samt Zuschlag
  unter 32.768. Es gibt keinen Überlauf und keinen geteilten Auftrag.
  Die letzten 115 Takte ab Probe passen vor den Mindestaufschlag 128.
* Als Mindestabstand zum nächsten Flag summiert die Rechnung den
  frühesten Anker und die berechnete Periode. Sie lässt den zusätzlichen
  Takt des Vergleichs weg und zieht vier weitere Takte ab. Eine
  TOP-Anhebung verzögert den Termin. Für alle erreichten Schritte
  gilt die lange Variante. X31 ist frühestens bei +1.178.294 möglich,
  also bleiben wir weit vor der zweiten E-Buchung.

## Warum der schwere ADC-Fall kein zweites Timer1-Fenster braucht

Mit allen Kosten unabhängig voneinander ergäben sich für die erste
Lesung 84 + 608 + 498 + 85 + 33 = 1.308 Takte. Diese Summe
überschreitet die Grenze 1.279. Sie braucht B27136 oder B27168,
einen Überlauf sowie einen alten und einen neuen Timer1.

Ist ein solcher COMPB bei Byteende noch möglich, liegt selbst die
Lesefrist spätestens bei +1.147.610 + 1.187 + 1.279 = +1.150.076.
X26 ist erst ab +1.153.249 möglich. Die kürzeste Periode bis
einschließlich X25 beträgt 4.688 Takte ab dem maskierten Anker.

Bei einem schon laufenden Timer1 betrachten wir die Zeit ab seinem
Anker bis zur RX-Auswahl oder zu einer früheren erneuten Timer1-Auswahl.
Wird RX noch im alten Timer1 gewählt, ist der Fall erledigt. Sonst
wartet RX bei dessen RETI bereits. Beim Lesen des Ankers läuft
kein verschachtelter Dienst. Bis RETI kann der Vordergrund TX
nicht neu einschalten. Danach geht das wartende RX jedem TX vor.

In 4.600 Takten ab Anker können höchstens elf RX und elf TX anlaufen.
Mit den obigen Rückkehrgrenzen reichen zwei COMPB und ein Überlauf,
auch mit altem Flag. Nur ein COMPB kann eine ADC-Veröffentlichung
enthalten. Für die eigenen Takte nach RETI lassen wir vorsorglich
alle drei Verdrängungen im Vordergrund zu. Damit reichen

**1.395 + 225 + 11 × (82 + 84) + 498 + 379 + 85 = 4.408 Takte.**

Das liegt innerhalb des angesetzten Fensters und vor dem frühesten
neuen Flag. Der alte und der neue Aufruf können in diesem Fall
nicht beide zur ersten Lesung beitragen. Ohne diese Kombination
sinken die eigenen Kosten bei zwei Verdrängungen von 608 auf 438.
Bei den Folgelesungen bleiben beide Aufrufe zugelassen.

| Lesung bei durchgehendem Rückstand | Takte ab erstem Ende | Grenze |
|---|---:|---:|
| Erste | 1.221 | 1.279 |
| Zweite | 1.561 | 1.919 |
| Dritte | 1.700 | 1.919 |

Die dritte Lesung kommt vor dem frühesten vierten Ende. Für die
letzte Folge bleiben 1.919 Takte vor dem Horizont +1.176.281.
N40 beginnt in den Spuren erst mit dem Ende +1.237.160. Keine
Übertragung auf andere Builds oder Freigabe am Gerät.

Ab `research/task0032-ports` mit aktiven Assertions und allen
fünf Ergebniszeilen samt LF.

```sh
python3 -B -m unittest joint.wait_rxfirstspan_test
python3 -B joint/wait_rxfirstspan.py "$W/observe4" "$ENGAGE" "$FIRSTE" "$FIRSTFG" "$FIRSTGRID" "$FIRSTX" | sha256sum
```

SHA-256 der Ergebniszeile samt LF
`f4b38e09aef8541067feaf452932d8f403801bbeba75e7de17008ad9b9566c9c`.
