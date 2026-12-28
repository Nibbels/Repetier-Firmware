# Solo X44 · Einmal vor N238 alle fünf Bestätigungen abwarten

**Die Paketgrenze vor N238 erlaubt es, alle zwölf möglichen Überschneidungen des ersten Bytes mit einem verschachtelten TX zu vermeiden.** Im simulierten Sender genügt dafür eine einmalige Regel. Nach N237 wartet der Host bis zum Ende von `ok 237` einschließlich LF. Dann nutzt er wie bisher bis zu fünf Paketplätze. Im vollständigen zusätzlichen Lauf bleibt die Bewegungsqueue bis zum Eintrag von N238 mit mindestens 39 von 40 Plätzen belegt.

Das gilt für die hier festgehaltene Vorgeschichte der 256 binären G1 auf RF2000-X44. Die [Zeitrechnung für die 14 bekannten Sendefenster](solo_tx_matched.md) besteht schon ohne diesen Eingriff. Der Versuch zeigt, welche Überschneidungen ein Sender vermeiden kann. Er begründet keine allgemeine Änderung der Senderegel.

## Wo eine Pause wirkt

Der [Prüfer](solo_tx_packet_gap.py) untersucht die [vier Vergleichsfahrten](solo_tx_arrivals.md) bei 0, 200, 275 und 500 ms freiwilligem Aufschub vor N238. Für jede Ankunft gilt dieselbe Vorgeschichte bis zum nächsten Eingangsbyte. Ein Zeichen braucht 640 CPU-Takte. Ein TX bezeichnet hier den in Timer1 verschachtelten UART-Sendedienst.

- Zwischen den jeweils 259 Paketen gibt es 6, 11, 11 bzw. 12 Übergänge ohne Pause. Jede positive Lücke beträgt mindestens 24.834 Takte.
- Die 1.008 bisher zugelassenen Bytezeiten sinken bei lückenlos gesendeten Einzelpaketen auf **864**. Davon betreffen 862 das erste Byte von N238. Für Byte 9 und 10 von N240, ab null gezählt, fixiert das vorangehende Byte jeweils genau eine Zeit. Beide enden im 275-ms-Lauf zwei Takte nach TX-Auswahl.
- Keine der drei Positionen ist das letzte Byte eines Pakets. Eine zusätzliche Pause zwischen Paketen kann daher den Abstand **zum Folgebyte** an diesen Stellen nicht vergrößern. Bei N240 endet es jeweils bei Takt 642 ab TX-Auswahl. Eine Änderung am Anfang von N240 würde bereits die Vorgeschichte ändern.

## Welches ACK genügt?

Der normale Sender darf N238 nach dem Ende des ACK für N233 starten. Er braucht 640 Takte zum Reagieren und 640 weitere bis zum Ende des ersten Zeichens. Der früheste Abschluss liegt bei 143.621.979. Bis zum ersten geänderten Byte gilt die Spur mit 500 ms Aufschub. Alle früheren Eingänge und verschachtelten TX-Starts werden mit den anderen drei Läufen abgeglichen. Der Prüfer rekonstruiert jedes ACK-Ende aus den UDR-Schreibzeiten und der Drahtzeit.

Ein Byte, das schon bei TX-Auswahl bereitsteht, hat Vorrang. Für einen TX von s bis e zählen deshalb alle Byteabschlüsse mit s < d ≤ e. Der Prüfer schneidet diese Intervalle mit dem möglichen ersten Abschluss nach jeder zusätzlichen Bestätigung. Freiwilliges späteres Senden bleibt bis 500 ms erlaubt.

| Abgewartetes ACK | Frühester zusätzlicher Aufschub in Takten | Verbleibende TX-Fenster | Mögliche Bytezeiten |
|---|---:|---:|---:|
| N233 | 0 | 12 | 862 |
| N234 | 107.632 | 10 | 714 |
| N235 | 203.047 | 8 | 566 |
| N236 | 308.745 | 5 | 357 |
| N237 | 418.615 | 0 | 0 |

Das letzte betroffene TX endet bei 144.038.735. Der LF von N237 ist bei 144.039.314 vollständig übertragen. Bis zum ersten möglichen Byte von N238 bei 144.040.594 bleiben damit 1.859 Takte Abstand zum letzten TX-Ende. In der 500-ms-Spur findet zwischen dem abgeschlossenen ACK und dem ersten Byte überhaupt kein TX-Dienst mehr statt.

Bei frei gewähltem Aufschub liegen die 862 Treffer zwischen 103.154 und 416.756 Takten. Ab 416.757 Takten bis zum untersuchten Ende gibt es keinen Treffer. Auch viele kürzere Aufschübe sind frei. Von den 5.001 exakt im 100-µs-Raster liegenden Startzeiten trifft keine ein Fenster. Schon 57 Takte später als bei genau 26 ms tritt der erste Treffer in der Nähe dieses Rasters auf. Daraus folgt keine entsprechende Genauigkeit eines realen Hosts.

## Vollständiger Lauf mit der einmaligen Regel

Der geänderte Simulator reagiert auf die tatsächlichen ACKs. Er füllt nach N233 bis N236 keinen Paketplatz nach. Mit dem ACK für N237 gibt er N238 bis N242 in Folge frei. Danach arbeitet der normale Sender weiter. Der Aufschub von 418.615 Takten oder rund 26,16 ms ist das Ergebnis dieses Ablaufs.

| Beobachtung | Ohne Aufschub | Einmal bis ACK N237 warten |
|---|---:|---:|
| Verschachtelte TX-Starts | 859 | 867 |
| Während TX abgeschlossene G1-Bytes | 0 | 0 |
| Größtes Alter eines G1-Bytes beim Lesen | 918 | 918 |
| X-Abstand beim Übergang N237 zu N238 | 4.170 | 4.170 |
| Letzte X-Flanke | 151.958.263 | 151.958.258 |
| Letzte E-Flanke | 151.961.810 | 151.961.811 |
| Beginn des abschließenden M114 | 151.979.723 | 151.982.587 |

Die Zeitangaben in der Tabelle sind CPU-Takte. Im neuen Lauf wird das erste N238-Byte nach 34 Takten gelesen. An den 867 TX-Starts ließe die gewöhnliche Kreditregel bei jeweils unveränderter Vorgeschichte nur die zwölf N238-Fenster zu. Bei allen zwölf war das ACK für N237 noch ausstehend. Die Zusatzregel schließt sie aus. Das schon bekannte ASCII-Byte 56 im Vorlauf bleibt davon unberührt.

Das ACK bestätigt die Annahme. Der Eintrag von N237 in die Bewegungsqueue folgt erst bei 144.124.465, der von N238 bei 144.218.942. Der Prüfer ordnet die Einträge anhand der ausgeführten Befehle zu. Alle 5.734 Bytes wurden verarbeitet. Die 910 E-Pulse ergeben netto 896 Schritte. M114 beginnt nach der letzten physischen Flanke. Eine andere Vorgeschichte, weitere Änderungen der Pausen oder andere Befehlsfolgen sind durch den Lauf nicht abgedeckt. Keine Firmwareänderung, kein Hardwareversuch, `releaseProof=False`.

## Wiederholung

Die Eingaben und die Vorbereitung von APP entsprechen der [Reproduktion der vier Vergleichsfahrten](solo_tx_arrivals.md#reproduktion). ZIP ist das offizielle Arduino-Archiv #2995, DIR ein neues Verzeichnis, FIFTH eine neue JSON-Datei. Der Rechenlauf verwendet PyPy3 für die Simulation und Python ab 3.11 mit aktiven Assertions für die Prüfung.

```sh
pypy3 -B "$R/solo_tx_arrivals.py" "$REF" "$BASE" "$BOOT" "$OBJDUMP" "$APP" "$ZIP" "$DIR"
pypy3 -B "$R/solo_tx_packet_gap.py" run "$REF" "$BASE" "$BOOT" "$OBJDUMP" "$APP" "$ZIP" "$FIFTH"
python3 -B "$R/solo_tx_packet_gap.py" check "$ZIP" "$DIR" "$FIFTH"
```
