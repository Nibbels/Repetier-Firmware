# X44 · Empfang während der Beschleunigung von N15

**Die UDR0-Frist gilt bis C + 1.973.082 im unten beschriebenen
Profil.** In den vier Sendefolgen sind damit die 660 Bytes N15 bis
N44 abgedeckt. C ist 120.474.342 auf Arduino #2995. Der
[Prüfer](wait_rxnextspan.py) rechnet mit zwei Varianten. Keine davon
verwendet die später beobachteten Timer1-Auswahlzeiten.

## Gemeinsame Bedingungen

Es gelten der [Vorlauf bis N39](wait_rxfirstspan.md) und die dortigen
Bedingungen für den normalen X/E-Betrieb. Die neue Rechnung beginnt
bei +1.162.000, nach Abschluss der früheren Timer0-Dienste und mehr
als 1.919 Takte vor dem Ende der alten Abdeckung. Ein noch laufender
Timer1 ist zugelassen. Die [neutrale Intervallskala](wait_rxfirstscale.md)
bleibt auch über die neuen DMS-Proben erhalten. Der nächste
[Temperaturtick](wait_rxnextgrid.md) B27370 ist bei +1.975.002 fällig.
Für die letzte Empfangsfolge bleiben 1.919 Takte davor reserviert.

Die [Druckschutzprüfung](wait_rxnextfg.md) hat am gebundenen
Schleifenkopf eine von drei Proben. Bis zum Temperaturtick kann
höchstens eine hinzukommen. Unabhängig vom Messwert erreicht der
einzige Feature-Tick B27175 damit keine Drucksperre. Der Ring bleibt
belegt und für M400 gilt weiter die kurze Abfrage.

## Wie viele X-Vergleiche sind möglich?

Ab dem ersten Flag bei frühestens +944.809 rechnen wir wieder mit
Anker plus Periode, vier Takten Abschlag und ohne das zusätzliche
Zählerintervall. Bei den Folgeschritten sind jetzt beide
[Timer1-Pfade](wait_rxfirstx.md) zulässig. Die letzten 115 oder
106 Takte liegen unter dem Aufschlag von 128 bzw. 160 Takten.
Die Umschaltung auf TOP 61.000 erfolgt wie im Vorlauf vor Erreichen
des alten TOP. Es gibt keinen erneuten Vergleich vor RETI.

| Vergleich | Untergrenze ab C |
|---|---:|
| X345 | 1.973.360 |
| X346 | 1.975.205 |

Bis zum Horizont sind also höchstens 345 Aufrufe möglich. Die für
COMPA nötige zweite E-Buchung bei X351 ist noch ausgeschlossen.
Die Grenzen gelten bis zur ersten denkbaren Abweichung vom Raster
oder vom Bewegungsprofil. Bei allen Varianten genügen höchstens
ein COMPB und ein Überlauf vor der jeweiligen RX-Auswahl.

## Zwei alternative Nachweise

1. **Mit Abstand zu den sechs ADC-Veröffentlichungen.** Für den
   [breiten Vordergrund](wait_rxnextfg.md) reicht es, wenn das erste
   Byte einer Folge mehr als 1.246 Takte vor dem ADC-Flag oder mehr
   als 1.187 Takte danach endet. Dann ist entweder die späteste
   zulässige RX-Auswahl bereits vorbei oder der Dienst abgeschlossen.
   Alle übrigen COMPB kosten höchstens 407 Takte. Für Folgelesungen
   bleibt der volle ADC-Preis erhalten. In den vier Sendefolgen ist
   der geringste Abstand aller Byteenden 24.550 Takte zwischen B27232
   bei +1.409.754 und dem ersten Ende von N42 bei +1.434.304.
2. **Mit den gebundenen Hotendwerten.** Der [engere Vordergrund](wait_rxfirstrevoke.md)
   verwendet die gespeicherten Werte 190 und 210 °C sowie die
   nachgewiesenen Rücksprünge in Planer und DMS. Solange die Werte
   im betrachteten Profil erhalten bleiben, reicht ein Byteabstand
   von 640 Takten. Alle sechs ADC-Veröffentlichungen dürfen mit RX,
   Überlauf, altem und frischem Timer1 zusammentreffen. Für null bis
   vier verdrängte Stellen genügen 555, 557, 558, 730 und 787 eigene
   Takte. Mit 84 Rest, 498 COMPB, 85 Überlauf und 33 bis UDR0 sind
   das bei der ersten Lesung höchstens 1.258 Takte.

| Variante | Erste Lesung | Zweite | Dritte |
|---|---:|---:|---:|
| Abstand zum ADC | 1.221 | 1.561 | 1.700 |
| Hotendwerte gebunden | 1.258 | 1.512 | 1.651 |
| Grenze ab Beginn der zusammenhängenden Folge | 1.279 | 1.919 | 1.919 |

Die letzte Lesung erfolgt vor einem möglichen vierten Byteende.
N45 beginnt in den Spuren erst mit dem Ende +2.323.713. Davor
liegen der nächste Temperaturtick und in den Beobachtungen auch
die Freigabe von COMPA. Keine Gerätefreigabe.

Mit aktiven Assertions ab `research/task0032-ports` und den sieben
markierten Ergebniszeilen samt LF.

```sh
python3 -B -m unittest joint.wait_rxnextspan_test
python3 -B joint/wait_rxnextspan.py "$W/observe4" "$FIRSTSPAN" "$ENGAGE" "$FIRSTX" "$FIRSTSCALE" "$NEXTFG" "$NEXTGRID" "$FIRSTREVOKE" | sha256sum
```

SHA-256 der Ergebniszeile samt LF
`a5633b1b8ec8baac7847abadb9bfeb8dc9e83d2cc2624a508d881e1762a1f1cb`.
