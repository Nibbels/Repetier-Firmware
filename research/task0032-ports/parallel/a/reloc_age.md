# Alter der Heizprobe von der Messung bis zur Freigabe

[reloc_age.py](reloc_age.py) verbindet den [Quellstand f37aed6b](https://github.com/Nibbels/Repetier-Firmware/tree/f37aed6bc53913fe7100cc0869e352e302e53b6a/Repetier)
mit den [sechs V1-Abläufen](reloc_six.md) des lokalen X44-Piloten.
16 MHz. Die Prüfung umfasst alle positiven Heizfreigaben einschließlich
der Zeit vor dem ersten Druckbefehl. Die Übertragung auf die offiziellen
Programme setzt den Vergleich der Eingaben und Rohspuren voraus.

## Was als obere Grenze zählt

Für Hotend und Bett reserviert der Regler je einen eigenen Messwert.
Er liest ihn frühestens beim Eintritt in `manageTemperatures` und
spätestens beim Aufruf von `setHeaterDuty`. Nur ein erfolgreicher
Verbrauch dieser Reservierung erlaubt das Schreiben des nächsten
Timer3-Vergleichs. Für jeden Kanal liegt bereits beim Eintritt
eine neue Veröffentlichung nach der vorigen Freigabe vor. In 35 von
804 Fällen wird zwischen Eintritt und Aufruf noch eine neuere Probe
veröffentlicht. Der Prüfer rechnet hier mit der älteren. Der genaue
Lesezeitpunkt muss für diese Schranke nicht rekonstruiert werden.

1. Am älteren Wert gehört der Timer3-Stempel zum vorigen
   veröffentlichenden COMPB, noch vor der ersten Wandlung des neuen
   Blocks. Als frühesten Anfang nimmt die Rechnung dessen Auswahl.
   Die Messung endet erst am Schreiben von TIMSK3 und schließt damit
   auch die spätere Prüfung beim Verbrauch ein.
2. Für die getrennte Millisekundenprüfung ab Veröffentlichung baut
   der Prüfer die Uhr aus allen abgeschlossenen Überlaufdiensten neu
   auf. Je 125 Dienste vergehen 128 ms. Das Raster ab dem ersten
   Überlauf, jeder gespeicherte Stempel und die Reihenfolge der drei
   Kanäle stimmen. Eine Freigabe ohne passenden Einschaltauftrag
   oder Vergleichswert bricht den Test ab.
3. Der Abstand zur Erneuerungsgrenze zählt bis vier Timer3-Ticks
   vor Gleichheit, mit dem real geschriebenen OCR-Wert, auf dem
   gemeinsamen 256er-Raster. Der spätestmögliche Folgezeitpunkt
   ist das nächste Schreiben von TIMSK3 desselben Kanals, am Ende
   dessen Abschaltung. Positiv bedeutet vorher erneuert oder gesperrt.

| Ablauf | Paare | Ab Blockbeginn bis TIMSK3 höchstens, CPU-Takte | Höchstens Timer3-Ticks | Ab Veröffentlichung bis TIMSK3 höchstens, ms | Mindestabstand zur Erneuerungsgrenze, CPU-Takte |
|---|---:|---:|---:|---:|---:|
| steady | 62 | 543.840 | 2.125 | 27 | 1.488.787 |
| fault | 62 | 552.009 | 2.156 | 27 | 1.485.880 |
| aligned | 68 | 535.879 | 2.093 | 25 | 1.517.809 |
| pause | 69 | 537.997 | 2.101 | 25 | 1.472.708 |
| ack | 70 | 559.267 | 2.184 | 26 | 1.498.133 |
| gap | 71 | 569.145 | 2.223 | 27 | 1.451.598 |

## Hinreichender zeitlicher Spielraum

Vorausgesetzt sind die [reguläre Timer0-Folge](reloc_timer.md),
die laufende 32er-Blockbildung ohne verlorene Wandlung, drei
rotierende Kanäle, ein gültiger voriger Block, synchronisierte
Timer3-Zeit und eine gültige Eigentümer- und Überlaufgeschichte.
Sei p die Nummer des COMPB der letzten Veröffentlichung dieses
Kanals bei Reglereintritt. Der Stempel stammt frühestens vom Flag
p−32. Der Eintritt liegt spätestens am Ende von p+96. Pro Raster
4.096 Takte. Für den letzten Dienst zählen konservativ 4.031 Takte
bis OCR0B und noch einmal der gesamte Dienst mit 1.567 Takten.

Damit liegt der Blockbeginn höchstens **529.886 Takte** zurück.
Die Veröffentlichung selbst liegt höchstens 398.814 zurück.
Bei 6.250 zulässigen Timer3-Ticks bleiben vom Reglereintritt
bis einschließlich Freigabe 1.600.000 − 529.886 = **1.070.114
CPU-Takte** für die Altersprüfung. Die Rechnung prüft alle 256
ersten Phasen und die Grenze beim nächsten Takt. Für die
Millisekunden sind seit Veröffentlichung höchstens 90 neue
Überläufe und einer aus der Vorgeschichte anzusetzen. Mit
ungünstigstem Anfangsrest sind das höchstens 94 ms.

In den sechs Spuren werden zwischen Eintritt und TIMSK3 höchstens
69.156 Takte einschließlich aller Interrupts benötigt. Die 1.070.114
sind eine hinreichende Bedingung für das Alter. Sie garantieren weder
den Eintritt des Reglers noch die unterbrechungsfreie Gültigkeit
einer Reservierung oder eine allgemeine Vordergrundfrist. Fehler,
andere Kanalfolgen und ein Ausfall der Probe bleiben gesonderte Fälle.

## Nachprüfung

Mit aktiven Assertions unter CPython, Quellbaum und Spurenverzeichnis
als Argumente. Der Prüfer bindet die 200 Sketchdateien und 21
Eingabedateien. Neun Veränderungen betreffen Stempel, Kanal, beide
Timer0-Grenzen, Zuordnung des Auftrags, Vergleich, Abschaltung
und die beiden Altersgrenzen. SHA-256 der sieben Ergebniszeilen
mit LF `4325e249ff0ef64622671847169bac22c2189c1bf71fc85e912b43c652d8e0a8`.
Keine Hardwareprüfung. `releaseProof=False`.
