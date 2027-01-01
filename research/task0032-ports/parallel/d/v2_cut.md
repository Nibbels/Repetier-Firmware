# V2 am Ende von N237 auf As X44-Pilotprogramm

**Bei 275 ms war N238 schon vollständig aus der UART gelesen,
als die erste Belegungsprüfung nur zwei Einträge fand. Ab 305 ms
ganzer Zusatzpause lässt sich die Entnahme vor dem ersten Bit
von N238 aus dem gemeinsamen Verlauf herleiten.**

Quelle für Messwerte, Zeitnull ab Modellstart und Bedingungen ist
[As Auswertung auf b6828e22](https://github.com/Nibbels/Repetier-Firmware/blob/b6828e224f912ce7d25fabdaac55db65783523a8/research/task0032-ports/parallel/a/reloc_v2.md).
RF2000-X44 Solo, Pilot-ELF 9c95d83b, fünf offene V2-G1,
16 MHz, 640 CPU-Takte pro Byte. D prüft die Rechnung anhand der
veröffentlichten Daten und der Sender- und Auswertelogik. Die
Rohspuren und das Pilotprogramm wurden hier nicht erneut ausgeführt.
Die Zahlen gelten weder für jedes V2-Fenster noch für den
beobachteten V1-Serververkehr oder eine Hardwarefahrt.

## Was die beiden Halte bei 275 ms zeigen

Der erste mögliche Paketstart ohne Pause liegt bei 143.644.506,
nach der Pause bei 148.044.506. Ein Rahmen umfasst 20 Nutz- und
Kopfbytes sowie zwei Prüfsummenbytes. Das erste Ende folgt erst
640 Takte nach Start. Das letzte Ende liegt bei 148.058.586.
Der Prüfer audit_wire verlangt passende Bytes in Reihenfolge und
33 Takte ab Auswahl bis UDR. A meldet höchstens 898 ab Byteende.
Damit liegt das letzte Lesen zwischen 148.058.619 und 148.059.484.

Beim ersten Test um 148.166.726 sind **107.242 bis 108.107 Takte**
seitdem vergangen. Sogar das längste einzelne volle 40er-Fenster
der Fahrt ist um mindestens 12 Takte kürzer. Daraus folgt keine
Aufteilung der Wartezeit auf Vordergrund, Interrupts und Planer.
Der Abstand ist auch keine zulässige Verschiebung des Paketstarts.

Bei N238 und N239 entfällt wegen Belegung zwei der zweite Test.
Ein- und Austrittsrate sind jeweils null. Trotz sechs bzw. 13
verbleibender Einträge nach Entnahme beobachtet A die beiden
X-Lücken von 49.281 bzw. 48.887. Ein auf der Leitung noch fehlendes
N238 erklärt den ersten Test nicht. Der letzte noch sichere
Anschluss benötigt C und A mit nutzbarem Auftrag und Planerzustand.
Für N239 wird kein lückenloser Versand hinter N238 vorausgesetzt.

## Was aus dem Versuch mit 500 ms folgt

Der Sender verzweigt vor der Einplanung von N238 im gleichen
Prozessorzustand. Die Freigaben ändern nur künftige Sendetermine.
Für eine Zusatzpause p in CPU-Takten beginnt N238 bei
143.644.506 + p und das Modell liefert das erste Byte 640 später.
In der 500er-Spur ist N237 bei 148.514.341 entnommen, 3.130.165
Takte vor dem nächsten Startbit. Bis dahin kann auch kein späteres
Paket N238 überholen.

Bleiben Startzustand, übrige äußere Eingaben und Modellentscheidungen
bis zur Entnahme gleich, ist jede Variante ohne Byteende bis
einschließlich dieses Zeitpunkts für die Firmware identisch zur
500er-Spur. Daraus folgen zwei strikte Schnitte.

| Ereignis erst nach der Entnahme | Kleinstes p | Ganze Millisekunden ab |
|---|---:|---:|
| Erstes Byteende | 4.869.196 | 305 |
| Erstes Startbit | 4.869.836 | 305 |

Bei 304 ms lägen neun Byteenden vor der Vergleichszeit. Die zusätzliche
RX-Arbeit kann die Entnahme verschieben. Auch ein erst später fertiges
Paket rechtfertigt dann keine Übernahme dieser Entnahmezeit.
Gleichstände bleiben außerhalb der jeweiligen strikten Grenze.
Die Rechnung bestimmt weder die kleinste Pause mit Halt noch
die Art des Wiederanlaufs nach längeren Pausen.

## Wiederholung

A_PORTS bezeichnet research/task0032-ports auf b6828e22.
[Der Prüfer](v2_cut.py) bindet acht Quelldateien und Berichtseingaben
per SHA-256. [Gegenproben](v2_cut_test.py) prüfen beide Randgleichstände,
304 und 305 ms, eine geänderte Zeitnull sowie Fehler beim Leseabstand.

```sh
python3 -B -m parallel.d.v2_cut "$A_PORTS"
python3 -B -m unittest parallel.d.v2_cut_test
```
