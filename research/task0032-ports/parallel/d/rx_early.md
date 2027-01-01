# Letztes Byte mit frühen Rückwegen von Timer1

**Auf RF2000-X44 bei I = 36 beträgt die Grenze bis zum Ende des
letzten RX-Dienstes 11.555 CPU-Takte auch mit einem älteren wartenden
Byte.** Der [vorige Nachweis](rx_last.md) verlangt reguläre Eintritte
und hat schwächere Anforderungen an die B-Kosten. Diese Rechnung
erfasst auch eine mechanische Sperre und die letzte terminale Rückkehr.

## Eingänge und Ergebnis

Zeitnull t ist das sichtbare Ende des letzten Bytes. Für den gesamten
Bereich gelten die Empfangsbedingungen von [rx_last](rx_last.md)
einschließlich ununterbrochen lesbarer Rahmen in Reihenfolge, gültigem
Ring mit Platz für alle noch zu schreibenden Bytes und ausbleibendem
Nachschub bis zum jeweiligen RETI. Ein höher priorisierter Abbruch
oder eine abgeschaltete UART ist ausgeschlossen. Die Fristen setzen
die [15er-Bedingungen](floor15.md) mit gültiger Timer3-Vorgeschichte
voraus. Alle wirksamen E-Abstände und alle positiven Reste liegen
zwischen dem angegebenen Minimum und 254 Timer0-Ticks. DIR bleibt 40.
Gültig für die [gebundenen Programme](revisions.md#25b4c05f) bei 16 MHz.

| Minimum | Noch ausstehende ältere RX-Auswahlen | Zusatzbedingung | Bis Auswahl | Bis RETI |
|---:|---:|---|---:|---:|
| 36 | 0 | – | 11.378 | 11.464 |
| 36 | 1 | – | 11.469 | 11.555 |
| 24 | 1 | – | 12.280 | 12.366 |
| 16 | 0 | – | 14.430 | 14.516 |
| 16 | 1 | ohne Überlauf | 14.429 | 14.515 |
| 15 | 0 | ohne TOV3-Quittung | 14.301 | 14.387 |
| 15 | 1 | ohne TOV3-Quittung und ohne Überlauf | 14.300 | 14.386 |

Ohne Überlauf bedeutet keine wartende oder neu erforderliche
Überlaufauswahl ab dem unten bestimmten Anfang u bis zum Ende des
Auswahlhorizonts. Ein schon laufender Überlauf darf enden. Ohne
TOV3-Quittung betrifft jeden beteiligten B **vollständig**, bei einem
Anschnitt auch den Teil vor u. Ein bei t bereits ausgewählter älterer
RX darf als Anschnitt gelten. Wenn u früher als t liegt, kann während
des durchgehenden höheren Bedarfs keine solche Auswahl neu erfolgen.

Die kleinste Reserve beträgt acht Takte bei Minimum 24. Dort endet
der Auswahlhorizont bei 12.288. Nach Auswahl bleibt I bis RETI
gesperrt. Die 12.366 dürfen daher jenseits des Horizonts liegen.
Die Schranken sind für endliche letzte Bytes gedacht. Sie belegen
weder einen kontinuierlichen 640er-Strom noch eine Planerannahme.

## Anfang des Fensters und bezahlter Teil von B

Wie bei [rx_last](rx_last.md#warum-der-schnitt-verschoben-werden-darf)
beginnt das Fenster beim ältesten bei t noch nicht ausgewählten B-
oder Überlaufflag. Gibt es kein solches Flag, läuft aber gerade B,
beginnt es beim Flag dieses B. Sonst gilt u = t. Ein damals älterer
wartender Überlauf hätte B nicht überholen können und wäre bei t
noch da. Vor t reicht der zusammenhängende höhere Bedarf einschließlich
eines laufenden B, danach der wartende RX.

Bei u als B-Flag hat ein noch laufender Vorgänger mindestens
4.096 − 3.834 = 262 Takte verbraucht. Bei u als Überlaufflag sind es
wegen der [Lage des B-Vergleichs](../../solo_timer_chunks.md)
mindestens 4.032 − 3.834 = 198. Die frühere Auswahlgrenze 3.834
folgt aus der vollständigen Kostensumme 3.946 mit festem Präfix 112.
Das bloße Einhalten der OCR-Frist würde nicht reichen. Ein anderer
Anschnitt mit höchstens 111 ist durch 632 − 198 abgedeckt. Bei
laufendem A entfällt dieser Posten vollständig.

## Gemeinsame Rechnung

Sei c gleich eins bei A-Anschnitt, sonst null. Mit H = 12.288
für Minimum 24 und 36, 14.831 für 16 und 14.325 für 15 genügen
b = ⌈H / 4.096⌉ B, bis zu ein Überlauf o und bis zu ein älterer RX r.
Die Tabelle hat v = b + o + r ≤ 5. Für B gelten L = 632 und
P = 992 bzw. 863 ohne TOV3-Quittung. Einschließlich Anschnitt und
sechs Takten für einen laufenden Befehl genügen

`W = 6 + 87o + 86r + P + (b − 1)L + (1 − c)(L − 198)`.

Die [erste und spätere Wartezeit](floor15.md) liefern bei Minimum i
die Abstände g = 101 + 64(i+1) + 1 und
d = min(175 + 64(i+1) + 1, 119 + 41×64 + 1, 113 + g).
Für die freie A-Zählung begrenzen wir den Horizont auf
h = min(H, g + 11d − 262c − 1). Damit gelten
a = 2 + ⌊(h + 262c − g) / d⌋ ≤ 12 und höchstens W + 236a
gemeinsame Kosten. Jede Auswahlgrenze muss strikt unter ihrem
eigenen h liegen. Bei Minimum 15 und r = 0 sind es 14.301 < 14.325
und 13.867 < 14.063. Ein neuer regulärer Timer1 benötigt mindestens
zwei der v Dienste, weil P + 2 kleiner als die Restzeit ab A-RETI ist.

Die [Aufteilung des Timer1-Budgets](wrap18.md) mit m ≤ ⌊v/2⌋
verwendet 4+a+m+v offene Befehle, davon maximal 2+a+v im alten
Endstück. Für den Vordergrund genügen a+6+v−m. Ein durchgehend
aktiver alter Timer1 erhält die Fragmentkurve für 3+a+v.

* Bei [neuer mechanischer Sperre](wrap_early.md) schließt die
  Wechselkurve innerhalb der ersten 23 offenen Befehle die erneute
  Freigabe von A oder Rückzug aus. Bis zum ersten denkbaren
  Überschreiten reichen a+3+v−m+j ≤ 23 Stellen. Die j kurzen
  Auswahlen kosten je 306. Eine vierte erfordert 6.000 Takte,
  doch 3×306 + F(4+v) + W liegt darunter. Bleibt nach 2m
  verbrauchten Diensten höchstens einer, reichen zwei Auswahlen,
  denn 2×306 + F(4) + 6 + 992 = 2.612 < 3.000.
* Bei bereits bestehender mechanischer Sperre ohne A erfordert ein
  vollständiger Durchgang drei der v Dienste. Er kann die Folge
  mechanischer Rückwege unterbrechen. Für m ≤ ⌊v/3⌋ genügen
  j = 3(m+1), zusammen 1+v offene Timer1-Befehle und
  1+v+1+m+j+1 offene Vordergrundbefehle. Eine alleinige terminale
  Rückkehr mit noch aktivem A bleibt in der regulären Rechnung.

## Wiederholung

[Graphlauf](rx_early.py) wie bei [floor15](floor15.md).
[Gegenproben](rx_early_test.py) prüfen alle zulässigen Aufteilungen,
die drei Engstellen bei Gleichheit und das unzulässige sechste
Verdrängungsereignis. SHA-256 der sortierten JSON-Zeile mit LF
`ab1123f9302224a24122d7f534ddd723d47d9a4450f547c94cea500555d6f8f5`.

```sh
python3 -B -m parallel.d.rx_early "$SOURCE" 3002.zip 1438.zip
python3 -B -m unittest parallel.d.rx_early_test
```
