# X44 #3000 · Welche Sendepausen vor N58 sind bis zur ersten Lesung abgedeckt?

**Von null bis zwei Sekunden zusätzlicher Pause vor N58 erreicht
das erste Byte UDR0 rechtzeitig.** Ab Byteende dauert es im Modell
höchstens 1.070 Takte bis zum Lesen. Die strikte Grenze beträgt 1.280.
Das schließt den Übergang von einer laufenden in eine leere
Bewegungsqueue ein. Es setzt einen unveränderten Anfang bis N57 und
die [Hostregeln dieser Kontur](solo_focus.md) voraus. Für die
Folgebytes nach verändertem Empfang gilt diese Rechnung nicht.

## Auswertung der vier unveränderten Fahrten

Der [Beobachter](solo_focus_admit.py) setzt nach dem gemeinsamen
Vorlauf bei Takt 120.503.505 vor N15 ein und läuft bis nach dem
letzten ACK. Alle vier Rohspuren des verknüpften Arduino-Programms
stimmen mit den [hinterlegten Prüfsummen](solo_focus_pins.py) überein.
Die Zählung trennt die [Unterbrechung des Hauptprogramms](solo_focus_cpu.md)
von zwei verschiedenen Fragen.

* **Global.** Wann erlaubt das I-Bit zusammen mit dem vorgeschriebenen
  Folgebefehl nach einer Freigabe wieder eine Interruptauswahl?
* **RX.** Wann kommt ein wartendes Byte an die Reihe? Dafür müssen
  zusätzlich die höher priorisierten Vektoren 17, 21, 22 und 23 frei
  sein. Ein TX an dieser Stelle würde durch RX verdrängt.

| Fahrt | Globale Gelegenheiten | Größter Abstand | RX-Gelegenheiten | Größter RX-Abstand | Leseschranke ab freiem Empfänger | Tatsächliches höchstes Lesealter ab N15 |
|---|---:|---:|---:|---:|---:|---:|
| steady | 38.818.940 | 643 | 38.767.916 | 1.039 | 1.071 | 719 |
| pause | 43.030.724 | 674 | 42.972.740 | 1.038 | 1.070 | 617 |
| aligned | 42.904.839 | 674 | 42.847.067 | 997 | 1.029 | 817 |
| fault | 38.803.614 | 647 | 38.752.595 | 1.123 | 1.155 | 820 |

Zeiten in CPU-Takten. Bei unmittelbar aufeinanderfolgenden Gelegenheiten
p und t kann das Byte frühestens bei p + 1 fertig werden, ohne schon
bei p berücksichtigt zu werden. Die Auswahl bei t führt nach weiteren
33 Takten zur Lesung. Somit genügen t − p + 32 Takte. Das gilt nur für
das erste geänderte Byte ab freiem Empfänger, solange der vorherige
Ablauf bis zur Auswahl gleich bleibt. Die Beobachtung prüft die
RX-Freigabe, die Registerlesungen im RX-Dienst und die Zeit bis UDR0.
Der [Gegenvergleich](solo_focus_admit_check.py) gleicht Histogramme,
Anzahl höher priorisierter Auswahlen, UDR-Lesungen und Maximalstellen
mit der ursprünglichen Zeitspur ab.

Der weiteste Abstand beginnt in fault bei 168.922.306 am Heizabschnitt
`0xe438`. Dort ist die Bewegungsqueue voll und UDRIE0 aus. Zuletzt kam
N162. Erst bei 168.943.326 endet die Quittung N158, die Platz für N163
schafft. Der größte Abstand ist also kein gemessenes Warten eines
tatsächlich gesendeten Bytes. Die Maxima in steady und pause liegen
sogar nach dem letzten Eingangsbyte.

## Warum der ganze Pausenbereich folgt

Bei Takt 124.239.670 ist N57 vollständig gelesen. Das Ende von ACK53
bei 124.378.360 gibt den fünften Platz frei. Mit einer Zeichenzeit
Reaktion und einer Zeichenzeit für das erste Byte ist das früheste
Byteende 124.379.640. In pause wird das erste Byte von N58 erst bei
156.379.640 fertig. Dazwischen liegt kein anderer Empfang, auch
`wait` ändert die Modellpause nicht. Damit deckt dieser eine Präfix
alle 32.000.001 ganzzahligen Zeitlagen ab. Der längste RX-Abstand
des gesamten Laufs liefert eine konservative Grenze. Bei zeitlich
geändertem Folgeverkehr oder einer anderen Reaktion des Servers
muss der dann erreichte Zustand berücksichtigt werden.

## Wiederholen

Ab `research/task0032-ports` unter Linux mit denselben
[Eingaben für #3000](solo_focus_pair.md), PyPy 3.11.13 und aktiven
Assertions. Neues Zielverzeichnis außerhalb des Repositorys.
Die vier Profile teilen sich den Vorlauf. Die vollständigen früheren
Spuren sind optional und können vor dem Zielverzeichnis als zusätzliches
Argument für den Bytevergleich angegeben werden.

```sh
set -eu
pypy3 -B -m joint.solo_focus_admit "$FW" "$NEW" "$BOOT" "$OBJDUMP" "$ARDUINO" "$CANDIDATE" "$out"
python3 -B -m joint.solo_focus_admit_check "$out"
python3 -B -m joint.solo_focus_check "$out"
```

Der Zeitabgleich ergibt über vier Zeilen mit LF SHA-256
`2657520c72fd9ac717e4b314023806171e1a545a5eae1cbeaa22ebb1e7412cc9`.
Der Konturbericht ergibt unverändert `c49ecbdfbe538822326668102853a438db823ee9dc42029f8e67cdf864b1d40f`.
Keine Freigabe für beliebige Eingaben oder physische Geräte.
