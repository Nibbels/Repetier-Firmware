# Task0032 · XEF-Geschwindigkeit und G1-Kosten auf RF2000

**Frage.** Genügt eine lokale Einsparung in der G1-Vorbereitung für 75 bzw. 100 mm/s? Im beheizten AVR-Replay auf [#2952](https://github.com/Nibbels/Repetier-Firmware/commit/67dfd05ec956c7ec7939debe17346897646fde0e) überschreitet schon die beobachtete Timer1-Eigenzeit je Weg das gesamte Sollbudget. Eine schnellere Vorbereitung kann den Nachschub verbessern. Wie sich dadurch Timerphasen, Queue und Tempo ändern, muss ein neues Bild zeigen.

Der erste Eingang verwendet die aufgezeichneten Serverbytes. Der zweite ist eine synthetische Folge mit F6000. Beide enthalten 256 nummerierte V1-G1 mit X, E und F zu je 19 B, 127 B Hostkredit, 40 Queueplätzen und aktiver Z-Kompensation. Die Firmware läuft im Modell. Hostzeit und Anfahrt sind vorgegeben. Die 20.000 B/s sind die angebotene Rate. Das Sollbudget folgt hier ausschließlich aus Weg und Vorschub. Keine Hardwaremessung oder Freigabe.

| N79–206, 128 G1 | 0,0625 mm, F4500 | 0,2 mm, F6000 |
|---|---:|---:|
| X-Flanken | 1.219 | 3.901 |
| X von erster bis letzter Flanke in mm/s | 13,355 | 28,380 |
| Sollbudget in CPU-Takten | 1.706.667 | 4.096.000 |
| Timer1-Eigenzeit im Bewegungsfenster | 2.122.327 | 6.342.340 |
| G1-Eigenzeit im Befehlsfenster | 3.886.240 | 3.928.122 |
| G1 abzüglich der gesamten Wartefunktion | 3.881.376 | 3.923.258 |
| updateLookahead | 1.040.170 | 1.025.697 |
| darin beide limitRestProfileSpeed-Aufrufe je Übergang | 597.197 | 585.180 |
| prepareCheckedMove | 796.274 | 802.683 |
| prepareDestinationSteps, alle drei Achsen | 485.505 | 483.917 |
| extendLookahead | 285.956 | 326.638 |
| Gleiche Eingänge für die gemeinsame Grenzrate | 4 von 128 | 6 von 128 |
| Kosten der zweiten Begrenzung auf diesen Übergängen | 3.892 | 5.838 |
| Als zweite G1 im selben Slot veröffentlicht | 4 | 1 |

**Abgrenzung.** Das X-Tempo ergibt sich aus den Flankenabständen bei 152,38 Schritten/mm. Timer1 umfasst alle Aufrufe vom ersten bis zum letzten zugehörigen X-Handler inklusive der drei Aufrufe ohne X in der langen Variante. Verschachtelte Interrupts sind abgezogen. G1 umfasst die 128 Befehlsausführungen ohne IRQ. Befehls- und Bewegungsfenster sind zeitlich versetzt. Ihre Dauern dürfen nicht als ein gemeinsames Zeitfenster addiert werden.

Bei allen 128 Eintritten in `waitForFreeLine` war jeweils Platz. Die Funktion selbst kostete beide Male 128 × 38 = 4.864 Takte. Einschließlich Interrupts verstrichen 6.951 bzw. 12.663 Takte. Über die vollen 256 G1 gab es dagegen 16 bzw. 8 Eintritte bei voller Queue. Die Wartefunktion einschließlich ihrer Vordergrunddienste belegte insgesamt 704.318 bzw. 184.821 eigene Takte. Im gesamten Lauf wurden 10 bzw. 4 zweite G1 im selben Slot veröffentlicht. Die X-Geschwindigkeit ab zweiter Zeile lag bei 14,591 bzw. 30,489 mm/s.

**Entscheidung.** Der [frühere Versuch mit gemeinsamem Grenzwert](Task0032-rx-g1.md#gleiche-grenzwerte-am-übergang) verlangte bitgleichen Kehrwert, identische Höchstrate, Primärbeschleunigung und Schrittzahl. Seine damaligen 442–446 B Mehrbedarf übersteigen bereits die 316 B bis zur Bootgrenze. Die wenigen passenden Übergänge oben rechtfertigen keine Wiederaufnahme.

Ein kleiner Prüfpunkt bleibt die Umrechnung bei exakt null Direct-Zielschritten. In beiden Mittelfenstern entfielen auf 384 solche Achsaufrufe je 9.600 Takte für die Konvertierung, 28.800 für die Multiplikation und 37.632 für die Addition zur Grenzprüfung. Zusammen 594 Takte je G1 vor den Kosten der neuen Verzweigung. Der atomare Snapshot, die positive endliche Skalierung, Grenzprüfung, Jog- und Wobble-Folgen müssten erhalten bleiben. Das ist eine Hypothese ohne geändertes Firmwarebild oder Nachweis der tatsächlichen Einsparung.

## Tatsächliche X-Flanken und Quittungen bei gleicher Geometrie

[12 Replays auf den exakten #2952-Bildern](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50587724921) · [Prüfer](../../tools/task0032-xef-real.py) · [Ablauf](../../.github/workflows/task0032-xef-real.yml). Die Rechnungen mit voller Queue im [Befüllungsversuch](Task0032-x-budget.md) und die folgenden Laufzeiten beschreiben unterschiedliche Randbedingungen.

Die vier Boards verarbeiten je drei Folgen von 256 nummerierten XEF-Befehlen. In V1 sind es 19 B und in V2 22 B pro Befehl. Die V2-Folgen laufen zusätzlich durch eine getrennte Dekodierung mit einem verfälschten Byte je Rahmen als Gegenprobe. Für die XEF-Ziele bei 0,2 mm sind X = i/5, E = i/80 und F = 6.000 festgelegt. Bei 0,0625 mm gelten X = i/16, E = i/256 und F = 4.500. Die Bezeichnung `all60` des alten Hilfsprogramms wählt in den neuen 100er-Prüfungen lediglich die Laufdauer für 29 Heizfreigaben. Der Prüfwert F und alle Drahtbytes sind durch die Eingabeprüfsumme festgelegt.

20.000 B/s sind das **Angebot** des Hosts bei freiem Kredit. Der Modellhost gibt insgesamt 127 B frei und belastet den Kredit immer mit vollständigen Rahmen. In V1 passen sechs, in V2 fünf Rahmen. Vor Erhalt einer vollständigen Quittung kann der jeweilige Kredit nicht wieder genutzt werden. Die modellierte UART läuft mit 640 CPU-Takten je Byte. Das Solltempo würde bei 0,2 mm pro Befehl nominell 9.500 B/s in V1 und 11.000 B/s in V2 verlangen. Bei 0,0625 mm und 75 mm/s wären es bereits 26.400 B/s in V2, mehr als das angesetzte Hostangebot.

| Board | Eingabe | X-Soll mm/s | X erreicht mm/s | Bestätigte B/s | G1-Eigentakte | Alle IRQ-Takte im selben Befehlsfenster |
|---|---|---:|---:|---:|---:|---:|
| RF1000 | [V1](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50587724921/job/156094601964) | 100 | 28,508 | 2.546,98 | 3.909.960 | 9.684.123 |
| RF1000 | [V2](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50587724921/job/156094602085) | 100 | 28,796 | 3.021,71 | 3.916.481 | 9.028.927 |
| RF1000 | [V2](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50587724921/job/156094601994) | 75 | 13,435 | 5.050,98 | 3.852.417 | 3.576.500 |
| RF2000 | [V1](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50587724921/job/156094601966) | 100 | 28,380 | 2.670,33 | 3.928.122 | 8.585.009 |
| RF2000 | [V2](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50587724921/job/156094601811) | 100 | 28,715 | 3.010,23 | 3.917.652 | 8.954.779 |
| RF2000 | [V2](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50587724921/job/156094602002) | 75 | 13,605 | 4.935,26 | 3.883.440 | 3.711.569 |
| RF2000v2 | [V1](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50587724921/job/156094602071) | 100 | 28,598 | 2.823,34 | 3.876.750 | 8.195.400 |
| RF2000v2 | [V2](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50587724921/job/156094601931) | 100 | 29,770 | 3.058,37 | 3.889.730 | 9.120.465 |
| RF2000v2 | [V2](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50587724921/job/156094602039) | 75 | 13,263 | 4.833,14 | 4.058.924 | 3.732.830 |
| RF2000-X44 | [V1](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50587724921/job/156094601959) | 100 | 29,181 | 2.536,05 | 3.902.900 | 9.485.685 |
| RF2000-X44 | [V2](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50587724921/job/156094602036) | 100 | 28,863 | 2.910,94 | 3.905.364 | 9.559.039 |
| RF2000-X44 | [V2](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50587724921/job/156094602234) | 75 | 13,261 | 5.051,88 | 3.829.946 | 3.592.341 |

**Messfenster.** Geschwindigkeit aus 3.901 bzw. 1.219 tatsächlichen steigenden X-Flanken der Generationen N79 bis N206. Der Abstand von der ersten bis zur letzten Flanke enthält eine Periode weniger als die Flankenzahl. Die Quittungsrate zählt die Bytes von 128 vollständigen Befehlen vom Empfang der Quittung für N78 bis zu der für N206. G1-Eigenzeit und Interruptzeit werden zwischen den entsprechenden Rückgaben aus der Befehlsausführung getrennt, einschließlich der tatsächlichen Unterbrechungen ohne doppelte Berechnung. Die X-Flankenspanne liegt zeitlich versetzt dazu. Das Addieren der X-Spanne und des Befehlsfensters wäre falsch.

Alle Eingabebytes wurden gelesen und verbraucht. Am Ende waren in allen zwölf Replays E-Saldo und Advance null. Die Nettoschritte betragen für die langen Segmente 896 bzw. auf RF2000v2 819 und für die kurzen 280 bzw. 256. Der höchste beobachtete E-Rückstand betrug zwei bzw. drei Schritte. Die kleinste beobachtete FIFO-Reserve betrug 130 Takte. Das ist eine Auswertung dieses Modells mit festgelegter Anfangsbewegung, Heizung, Kompensation und tatsächlicher AVR-Befehlsfolge. Keine Zusage für andere Phasen, den realen USB-Weg oder den Motor.

**Entscheidung.** Selbst in der 0,2-mm-Folge mit niedrigerem Datenbedarf wird das Solltempo klar verfehlt. Bei 0,2 mm beanspruchen schon die G1-Eigentakte des RF2000 mehr als 95 % der 4.096.000 Takte für 128 Befehle. Über die acht 100er-Spuren hinweg beträgt die gesamte Vordergrundarbeit ohne Interrupts 5.488.194 bis 5.586.172 Takte. Schon die reine Interruptzeit lag bei 8.195.400 bis 9.684.123 Takten. Bei unveränderten jeweils anderen Kosten würde damit sogar das vollständige Weglassen eines der beiden Blöcke das Soll verfehlen. Eine andere Ausführungszeit ändert auch die Anzahl periodischer Aufrufe. Dieser Vergleich ist daher eine Bilanz der beobachteten Arbeit, keine Untergrenze für einen geänderten Ablauf. Vor einer weiteren Optimierung ist der Aufwand pro Wegstrecke zusammen mit der Verteilung zwischen Vordergrund und Timer1 zu ändern. Keine Erhöhung der Freigabelimits, keine pauschale Kürzung der Schrittintervalle.

## Nachstellen

[Kostenprüfung](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50588702823) · [Prüfprogramm](../../tools/task0032-xef-cost.py) · [Ausführung](../../.github/workflows/task0032-xef-cost.yml).

Im Diagnose-Checkout die vorhandene V1-Umgebung mit entpacktem Canonical-Archiv als `evidence` und dem unveränderten ZIP verwenden. Die 100er-Variante erzeugt im temporären Verzeichnis nur die synthetischen Eingabewerte und zugehörigen Erwartungen für die längere V1-Prüfung. Das Skript bindet den Testmerge und das ZIP per SHA-256 und gibt die Messwerte als `XEF` aus.

```sh
python3 -B tools/task0032-xef-cost.py evidence firmware.zip 75
python3 -B tools/task0032-xef-cost.py evidence firmware.zip 100
```

- ZIP `7ed778c405b22d910d14942b8dd51c26f961fa066162a5cfdee9d37c0e33de52`
- Serverfolge `5099457754f6dcf076016d4302b2875794c3ed37436b1a0df6ba0bcb56ecbff7`
- Synthetische Folge `88f309aae86b675f5e515700a775c501ad679052cb2c8ebeb010c62d8a8632ab`
