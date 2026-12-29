# X44 · Die erste Empfangslücke nach dem vierten Byte

Die [bisherige Suche](verification.md) lässt eine Restmenge stehen,
wenn der vierte RX-Dienst erst bei oder nach Takt 2.560 endet. Dabei
kann er sein Byte durchaus rechtzeitig gelesen haben. Die
[Erweiterung](rx_tail.py) prüft solche Fälle bis zum Ende von RX5
oder RX6. An der Lücke endet die Aussage. Die Prüfung umfasst keine
später neu beginnende Kette.

## Bedingungen und Fristen

Es gelten weiterhin die Bedingungen des [RX-Grundlaufs](../solo_tx_print.md)
und des [Nachlaufs](verification.md), einschließlich der warmen
Dienstzeiten und der autonomen E-Uhr mit I = 36. Sie müssen bis zur
geprüften Lücke gelten, längstens bis unmittelbar vor Takt 3.840.
Ausgangspunkt ist die TX-Auswahl mit freiem Empfänger. Das erste Byte
darf unmittelbar danach fertig werden. Bei einem Mindestabstand von
640 Takten ist für Byte Nummer r die strikte Lesegrenze (r + 1) × 640.
Endet Dienst r vor r × 640, ist der Rückstand abgebaut.

Für die ersten drei Lesezugriffe vergleichen wir die Präfixsuche mit
allen 210 Reihenfolgen aus vier RX und drei Nebendiensten. Nur eine
Auswahl bis einschließlich Takt 2.526 kann mit 33 Takten bis zum Lesen
die dritte Frist einhalten. Ein zweites autonomes COMPA ist frühestens
bei 2.531 möglich. Bis zum Ende des verlängerten Fensters können
höchstens zwei COMPA mit je 231 Takten, ein COMPB und ein Überlauf
hinzukommen. Das [gemeinsame Phasenraster](../solo_tx_grid.md)
lässt einen Überlauf vor 3.840 nur in der ersten Kostengruppe zu.
Die anderen Gruppen behalten die längere COMPB-Zeit.

## Zusätzliche Auswahlen prüfen

Die Erweiterung gilt nur bei nachgewiesenem Neueintritt des Timer1
nach zwei bis sechs Auswahlen der betrachteten Folge. Dessen Startzeit
ohne Dienste wird mindestens auf die größte der vorausgehenden
Eigenzeiten angehoben. Die kürzeren Zeitansätze des Präfixes bleiben
dabei ungenutzt. Der IRQ-Graph des Arduino-Bildes #2995 liefert folgende
Grenzen ab Timer1 einschließlich Eintritt.

| Pfad | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | Ende prüfen |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| Positiver Rest | 204 | 205 | 206 | 224 | 225 | 226 | 227 | – | RX5 vor 3.200 |
| Rest null und leerer aktueller Platz | 172 | 173 | 174 | 239 | 240 | 861 | 862 | 863 | RX6 vor 3.840 |

Der Prüfer schließt auf diesen Pfaden eine vorzeitige Rückkehr und
eine neue Freigabe aus. Die Einordnung anhand der Eintrittszeiten gilt
nur für die fest geprüften Zeitsätze. Für RX4 stehen höchstens vier
fremde Dienste vor der Auswahl. Ist der Überlauf ausgeschlossen, reichen
sieben Auswahlen. Das gilt auch, wenn bis zur siebten Auswahl selbst
mit einem COMPA, COMPB, Überlauf und drei RX weniger als 2.470 Takte
ab Ende des TX vergehen. Dann kann das zweite COMPA dort noch nicht
zum Zug kommen. Sonst wird die achte Auswahl berechnet. In beiden
Fällen muss das Lesen strikt vor Takt 3.200 liegen. Das geprüfte Ende
von RX5 oder RX6 deckt alle übrigen Lesefristen mit ab.

[Die Gegenprobe](rx_tail_test.py) zählt die Dienste für die 80 höchsten
angenommenen Startzeiten separat durch und prüft je den ersten
abgewiesenen Nachfolger. Bei TX bis 84 in der ersten Gruppe mit leerem
Platz und zwei vorangehenden Auswahlen sind 930 Takte abgedeckt.
Bei 931 bleibt die alte Rechnung erhalten.

```sh
python3 -B joint/rx_tail.py "$W/source" "$W/2995.zip"
python3 -B -m unittest joint.rx_tail_test
```
