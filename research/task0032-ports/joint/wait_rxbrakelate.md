# X44 · Letzte E-Buchung und innere Schritte bis X1401

**X1052 bucht den vierten positiven E-Schritt.** Nach X1401
bleibt genau ein X-Schritt in N15 übrig. Der
[Prüfer](wait_rxbrakelate.py) führt die
[Bremsrechnung](wait_rxbrakex.md) auf Arduino #2995 für jede
dort zugelassene Austrittsrate e fort. Der Segmentwechsel bei
X1402 bleibt offen.

## E-Saldo und Freigabe

Vorausgesetzt wird die abgeschlossene [COMPA-Folge](wait_rxfirste.md)
aus X702. Richtung positiv, Rest, Saldo und Vorhalt null, TIMSK0
gleich 5. Die E-Phase sinkt bei X1052 von 2 auf −2 und wird auf
1.400 angehoben. Der neue Saldo +1 gibt COMPA frei. Der Vorhalt
bleibt auch während der Verzögerung null. Bei X1401 steht die
Phase auf 4, X1402 käme ohne weiteren Übertrag auf null.

Die Zählerlesung bei `0x2ee12` ist nach 527 bis 577 eigenen Takten
ab Auswahl beendet. Bei Differenz 0 oder 1 bleibt das Ziel erhalten,
sonst gilt der neue Abstand 2. Die [Flagrechnung](wait_rxfirste.md)
ab der Lesung bleibt unverändert. Nach dem Schreiben der Maske
vergehen bis zur ersten Öffnung noch 79 bis 87 eigene Takte.

| Punkt ab Auswahl | Ziel erhalten | Neues Ziel | X1053–1401 |
|---|---:|---:|---:|
| TIMSK0 fertig | 535–585 | 553–603 | entfällt |
| Erste Öffnung nach Freigabe | 614–672 | 632–690 | entfällt |
| Beginn des X-Pulsbefehls | 658–716 | 676–734 | 546–600 |
| Beginn der Ankerlesung | 687–745 | 705–763 | 575–629 |

Ein Puls und der anschließende Sperrdienst stellen Saldo null
und TIMSK0 gleich 5 wieder her. Für die zeitliche Trennung ist
die Antwortgrenze von COMPA separat nachzuweisen. Die späteren
Timer1-Graphen lassen alle drei Wege am COMPA-Test zu.

## Intervall und eigene Zeit

Bei X1052 bleibt die nächste Energie mindestens 349 × 457.140.
Damit genügen die schnellen Rechenwege der vorherigen Phase.
Das Intervall liegt zwischen 1.072 und 1.266 Takten. Die Tabelle
enthält die oberen Schranken für den langen und kurzen Pfad.
Der vorläufige TOP ist in allen Fällen nach 163 Takten geschrieben.

| Schritt | Letzte Öffnung | Probe | OCR1A fertig | RETI fertig |
|---|---:|---:|---:|---:|
| X1052 Ziel erhalten | 2.098 / 2.097 | 2.198 / 2.098 | 2.212 / 2.112 | 2.313 / 2.204 |
| X1052 neues Ziel | 2.116 / 2.115 | 2.216 / 2.116 | 2.230 / 2.130 | 2.331 / 2.222 |
| X1053–1401 | 2.178 / 2.177 | 2.278 / 2.178 | 2.292 / 2.192 | 2.393 / 2.284 |

* Bis einschließlich X1364 bleibt die nächste Energie mindestens
  37 × 457.140. Für e ab 4.096 genügt allein e² bis X1401.
  In beiden Fällen liegt die Energie bei mindestens 2²⁴ und die
  Wurzelsumme bei mindestens 8.192. Für diese Schritte ohne
  Buchung gelten daher auch die engeren Graphen aus
  [BRAKEX](wait_rxbrakex.md) mit 2.197 / 2.088 Takten.
* Ab X1365 bei e unter 4.096 beträgt das Intervall mindestens
  2.767 Takte. Das folgt aus dem kleinsten k und größten e
  dieses Bereichs. Der erweiterte Graph erlaubt den langsameren
  Wurzelweg ab `0xddca` mit bis zu 14 Rücksprüngen und die
  drei Schiebeschleifen der Division mit zwei, vier und fünf
  Rücksprüngen.
* Für X1401 bei e = 0 überspringt `0x2ce9a` die Wurzel aus
  null. Die aktuelle Rate beträgt noch 676. Somit bleibt die
  Wurzelsumme auch hier mindestens 512 und der Weg über
  `0x2cacc` ist zulässig. Der Abstand erreicht 47.338 Takte.
  Der Timer1-Nachweis muss den Anker samt Abstand unter 65.280
  halten, damit `0xe816` keine Aufteilung verlangt. Außerdem
  muss der endgültige TOP rechtzeitig vor dem vorläufigen
  Vergleich bei 61.000 geschrieben sein.
* Bei e = 14.939 greift auch bei X1401 die Wiederverwendung
  des Intervalls. Die rechnerische Gleichheit der Grenze mit der
  Höchstenergie setzt auf diesem Weg kein Bremsmerkmal.

Für e = 987 beträgt der Abstand bei X1052 genau 1.263 Takte,
bei X1401 sind es 14.659. Dann stehen X auf 31 und die vorbereitete
Energie auf 974.169. Die aktuelle Rate ist 1.196, die folgende 987.

## Gegenproben und Wiederholung

Neun Austrittsraten, je zwei TCNT1-Verschiebungen und alle 350
Schritte ergeben 6.300 Ausführungsproben. Sie prüfen Kanten,
Kosten, Zustände und Schutzanhebung. Die getrennt ausgeführten
COMPA-Aufrufe nach X1053 und X1054 prüfen die Zustandsübergänge.
Ihre tatsächliche Lage hängt vom Timer0-Raster und der Antwortzeit
ab. Die [Tests](wait_rxbrakelate_test.py) prüfen auch den Einsatz
der kleinen Nenner und die Grenzen der schnellen Wege.

```sh
python3 -B -m unittest joint.wait_rxbrakelate_test joint.wait_rxbrakex_test
python3 -B joint/wait_rxbrakelate.py "$W/source" "$W/2995.zip" "$W/Csrc" | sha256sum
```

SHA-256 der Ergebniszeile samt LF
`a8c3e0ce12945f00579f3d798f10311ea0c8e438ddb7be7bf7a76d5691d5b19a`.
Keine Hardwarefreigabe.
