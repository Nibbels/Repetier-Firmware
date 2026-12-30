# X44 · Timer1 an der Höchstrate von N15

**Von X488 bis X912 werden je 1.072 Takte zum Anker addiert.**
X488 erreicht die Energiegrenze, X489 berechnet den Abstand
nochmals. Erst X490 verwendet den gespeicherten Abstand direkt.
Dieser günstigere Weg gilt bis einschließlich X912 und umfasst
die dritte E-Buchung bei X702.

Der [Prüfer](wait_rxcruisex.py) setzt die [Rechnung bis X487](wait_rxsecondx.md)
auf Arduino #2995 unter denselben Bedingungen fort. N15 bleibt
aktiv. Die Skala steht auf null, der Zielwert auf 14.939 und die
Z-Korrektur ist ausgeglichen. Der X-Endschalter bleibt frei. Kein
Direktauftrag, Eingriff der Drucksperre, Heizungsfehler, Stopp
oder Bremsbefehl. Für X702 muss die [erste COMPA-Folge](wait_rxfirste.md)
abgeschlossen sein. Die Anhebung des endgültigen Timer1-TOP kann
den tatsächlichen Abstand verlängern.

## Drei Wege zur gleichen Intervalllänge

* In X488 liegen 488 × 457.140 = 223.084.320 Energieeinheiten und
  die Rate 14.936 an. Die nächste Addition überschreitet 14.939²
  = 223.173.721. Bei `0x2ce04` übernimmt der Pfad die Zielenergie
  und bei `0x2ce8c` die Zielrate. Die Summe beider Raten ist 29.875.
* In X489 ist die gespeicherte vorige Rate 14.936 noch kleiner
  als die aktuelle 14.939. Der Vergleich bei `0x2dcea` erzwingt
  erneut den Aufruf von `armQueuedEnergy`. Bei `0x2ce22` bleibt
  die Rate erhalten. Die Summe beträgt jetzt 29.878. Die aufgerundete
  Division von 32.000.000 ergibt in beiden Fällen 1.072.
* Von X490 bis X912 stimmen vorige, abgeschlossene und angeforderte
  Rate überein. Nach jedem Schritt bleiben mindestens 490 weitere
  Schritte. Das übersteigt den Bremshorizont 489. Der Zweig bei
  `0x2dd1e` überspringt den Vergleich mit der Austrittsenergie.
  Skala, Bremsprüfung und Quadratvergleich lassen den gespeicherten
  Abstand bei `0x2dd98` zu. Alle Wege schreiben die abgeschlossene
  Rate ab `0x2d9c0` für den nächsten Eintritt.

## Dritte E-Buchung

Nach X701 ist die Phase null. Beim nächsten Abziehen von vier
entsteht ein E-Schritt. Das Ende der vorigen Folge hinterlässt
Saldo null, positive Richtung, Rest null und COMPA gesperrt.
Der neue Saldo +1 reicht damit zur Freigabe. Der Richtungstest
bei `0x2edf6` springt unmittelbar zu `0x2ee0e`. Eine erneute
Richtungswartezeit entfällt. Es folgen ein Puls und der Dienst
zum Sperren. Die Phase bleibt bis X912 positiv.

Die TCNT0-Lesung ist nach 527 bis 577 eigenen Takten abgeschlossen.
Alle Werte ab Auswahl enthalten Eintritt und Vektorsprung. Bei alter
Differenz 0 oder 1 bleibt das Ziel erhalten. Sonst genügt wegen
Rest null der neue Abstand 2. Die erste Auswahlmöglichkeit bei
`0x2d5c0` liegt in beiden Fällen 79 bis 87 Takte nach Freigabe.
Die erreichten Flags liegen ab Lesung bei Differenz 0 nach 1 bis
64 Takten, bei 1 nach 65 bis 128 und bei 2 nach 129 bis 192.
Für die genaue Phase gilt `wait_rxfirste.flag` ab Lesung.

| Messpunkt in X702 | Ziel erhalten | Neues Ziel |
|---|---:|---:|
| TIMSK0 fertig | 535–585 | 553–603 |
| Erste Öffnung nach Freigabe | 614–672 | 632–690 |
| Beginn des X-Pulsbefehls | 658–716 | 676–734 |
| Beginn der Ankerlesung | 687–745 | 705–763 |

Bei den übrigen Schritten beginnt der X-Pulsbefehl nach 546 bis
600 Takten und die Ankerlesung nach 575 bis 629. Die drei möglichen
Wege am COMPA-Test vor der Bewegung bleiben zugelassen. Wie zuvor
zählt die zusätzliche Öffnung bei `0xe7ba` für die Höchstzahl
der Einschübe. Die RX-Garantie benötigt sie nicht.

## Weitere Messpunkte

Die Angaben enthalten jeweils die obere Schranke der eigenen Takte
für den langen und kurzen Pfad. Der vorläufige TOP ist in allen
Fällen nach spätestens 163 Takten geschrieben.

| Pfad | Letzte Öffnung | Probe | OCR1A fertig | RETI fertig |
|---|---:|---:|---:|---:|
| X488 | 1.407 / 1.406 | 1.507 / 1.407 | 1.521 / 1.421 | 1.622 / 1.513 |
| X489 | 1.404 / 1.403 | 1.504 / 1.404 | 1.518 / 1.418 | 1.619 / 1.510 |
| X490–701 und X703–912 | 1.157 / 1.156 | 1.257 / 1.157 | 1.271 / 1.171 | 1.372 / 1.263 |
| X702 Ziel erhalten | 1.273 / 1.272 | 1.373 / 1.273 | 1.387 / 1.287 | 1.488 / 1.379 |
| X702 neues Ziel | 1.291 / 1.290 | 1.391 / 1.291 | 1.405 / 1.305 | 1.506 / 1.397 |

Die zehn Graphen sind nach den Zweigprüfungen schleifenfrei.
Der Prüfer gleicht 2.550 Ausführungsproben für alle 425 Schritte
mit ihren Kanten, Kosten und Zustandsübergängen ab. Eingesetzte
Flagmuster, getrennte COMPA-Aufrufe und TCNT1-Verschiebungen
prüfen die Wege unabhängig von der Erreichbarkeit ihrer Zeitlage.

## Wann beginnt die Bremsung?

Ab X913 hängt die Folgerate von der wirksamen Austrittsenergie e²
ab. Dabei ist e bei fehlender Reservierung null. Für e unter 14.939
bereitet erstmals der folgende Schritt eine echt kleinere Energie vor.

`k = 1.402 − ceil((14.939² − e²) / 457.140)`

Bei e = 0 ist das X913, bei e = 299 erst X914 und bei e = 987
erst X915. Bei e = 299 wird das Bremsmerkmal schon in X913 gesetzt,
weil die Obergrenze dort exakt der Höchstenergie entspricht.
Bei e = 14.939 gäbe es keine Absenkung innerhalb der Linie.

Die aufgerundete Division ergibt genau 1.072 für eine Wurzelsumme
von 29.851 bis 29.878. Das gilt für alle 14.940 betrachteten
Austrittsraten noch in X913 und X914. In X915 reicht es erstmals
nur ab e = 614. Der Prüfer kontrolliert die Grenze zusätzlich mit
36 verknüpften Proben von X913 bis X916. Die Zeitgraphen dieses
Prüfers enden bei X912.

## Wiederholung

```sh
python3 -B -m unittest joint.wait_rxcruisex_test joint.wait_rxsecondx_test joint.wait_rxfirstx_test joint.wait_rxfirste_test
python3 -B joint/wait_rxcruisex.py "$W/source" "$W/2995.zip" "$W/Csrc" | sha256sum
```

SHA-256 der Ergebniszeile samt LF
`36aa25350f7c6a7a1b7d84cae7751827fe48a814c2abeee24c024166fe720fe2`.
Die [Tests](wait_rxcruisex_test.py) prüfen auch Bremsbeginn,
Rundung und unvollständige Graphen. Keine Hardwarefreigabe.
