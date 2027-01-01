# V1 · Die beiden Übergänge neben dem ersten M105

## Nachprüfung und Zeitbezug

Der [Prüfer](planner.py) erhält die Zahlen-Dateien der
[Nachschubfahrten](refill.md) aus `parallel.c.refill`. Ab
`research/task0032-ports` mit aktiven Assertions
`python3 -B -m parallel.c.planner` und dann die Pfade.
`python3 -B -m unittest parallel.c.planner_test` prüft unter anderem
alle Entnahmezahlen zwischen den beiden Prüfungen, fehlerhafte Belege,
die Zählung der Bewegungsplätze bei Wiederholung und beide strikten
Grenzen des ersten Bytes. Alle Zeitangaben in CPU-Takten bei 16 MHz,
absolute Zeitpunkte ab Reset im AVR-Modell. Keine Hardwarefreigabe.

* Jedem veröffentlichten Platz wird auch beim Ringumlauf eine
  fortlaufende Nummer r zugewiesen. Vier vorangestellte Warmups
  zählen als vier Plätze. Waren bei der Veröffentlichung des alten
  letzten Platzes r mindestens drei Plätze belegt, endet die
  Änderbarkeit bei Entnahme r−2. Das ist der Zeitpunkt W. Ab der
  zugehörigen Timer1-Auswahl I läuft bis W kein Vordergrund mehr.
  Bei weniger als drei Plätzen ist der alte bereits bei
  Veröffentlichung geschützt. Dann fehlt ein späteres I als
  Frist für den Planer.
* Bei gelungener Paarprüfung kontrolliert der Prüfer zusätzlich die
  Veröffentlichung vor Entnahme r−1. Bei Wiederholung gibt es keinen
  zusätzlichen Platz. Der Prüfer erkennt sie an fehlender zusätzlicher
  Veröffentlichung bei ausgeführtem G1, positiver Paarprüfung und
  passenden Deltas. Die Annahme der vollständigen Kontur wird im
  [Transportabgleich](transport.py) separat geprüft.
* `stages` zählt die tatsächlichen Vordergrundtakte in fünf
  aufeinanderfolgenden Abschnitten. Diese reichen vom letzten
  Drahtende bis zur FIFO-Annahme, zum Aufruf, zur ersten Prüfung,
  zur zweiten und zur Veröffentlichung. Ohne zweite Prüfung ist der
  vierte Wert null. `ownDelta` zählt die Vordergrundtakte von der
  letzten Prüfung bis I mit Vorzeichen. Bei verspäteter Prüfung ist
  die seit I beanspruchte Vordergrundzeit negativ angegeben. Die
  [Zerlegung](../../solo_joint_cpu.py) zieht auch verschachtelte
  Interrupts nur einmal ab. Der Abstand zweier X-Flanken meint
  steigende STEP-Ausgänge direkt am Zugwechsel.
* Beim Rückstau zählt der Prüfer G1-Aufrufe bei 40 belegten
  Bewegungsplätzen. Die Zeit vom Aufruf bis zur nächsten Entnahme
  enthält auch Arbeit vor der eigentlichen Warteschleife. Der
  RX-Ring wird über die tatsächlichen Schreibzugriffe abgeglichen.
  Die vollständige Quittung N+1 gibt bei fünf offenen Zeilen
  frühestens nach 640 Takten N+6 frei.

## Später N58-Start bei 146.001.721

Die erste vollständige Spur auf Native #1436 hat SHA-256
`8c106bb72f0a25e410a53f772e35e8af23906d6c007177d299cbc309b20422e4`.
Beim ersten Startbit ist noch ein Platz belegt. Für N57 → N59 ist
die Entscheidung schon gefallen.

| Ereignis | Takt |
|---|---:|
| Timer1-Auswahl I für das Ende von N55 | 144.146.698 |
| Letzte Y-Flanke von N55 | 144.147.293 |
| Entnahme W, verbleibende Belegung 2 | 144.147.895 |
| Rückkehr aus Timer1 | 144.148.052 |
| Drahtende N59 | 146.018.361 |
| UDR-Lesung des letzten Bytes von N59 | 146.018.394 |
| Letzte X-Flanke von N57 | 146.025.265 |
| Entnahme N57 mit Belegung null | 146.026.834 |
| Eintritt N59 in die Befehls-FIFO | 146.074.143 |
| Aufruf N59 | 146.077.845 |
| Ende LF der Quittung N59 | 146.079.575 |
| Erste Anschlussprüfung mit Belegung null | 146.109.070 |
| Veröffentlichung mit Belegung 1 | 146.109.327 |
| Erste X-Flanke von N59 | 146.159.382 |

Unter den [Bedingungen am ersten Byte](planner.md#spätes-erstes-byte-vor-dem-letzten-y-schritt-von-n55)
bleibt ab Start **144.146.059** die Schutzentscheidung gleich,
ab **144.147.256** sogar die Entnahme W. N59 liegt in der Spur
tatsächlich noch vor der letzten X-Flanke vollständig im RX-Ring vor.
Die erste Prüfung kommt 1.281.610 Vordergrundtakte nach I. Das
Überschreiten der Schutzgrenze erklärt den Stillstand. Der Abstand
von letzter X-Flanke N57 bis erster X-Flanke N59 beträgt 134.117 Takte.

Von 176 inneren XY-Übergängen erreichen 173 die positive zweite Prüfung.
N59, N60 und N61 scheitern an der ersten. Der kleinste zeitliche
Abstand einer positiven zweiten Prüfung zur maßgeblichen
Timer1-Auswahl beträgt 677.494 Takte bei N62. Für die
[bedingten Ankunftsfenster](planner_cut.md) entfallen N59–61 wegen
der ausdrücklichen Pause. An den übrigen 173 Stellen halten die
Drahtenden die Rechnung mit der tatsächlichen TX-Belegung ein. Diese
beträgt bei Quittungsveröffentlichung höchstens acht, bei ACK55 sieben
Softwarebytes.

117 G1-Aufrufe beginnen mit voller Bewegungsqueue, jeder mit eigener
vollständig versendeter Quittung vor Freiwerden des nächsten Platzes.
Der längste Abstand liegt bei N57 mit 3.052.149 Takten ab Aufruf.
Während eines solchen Abschnitts kommen bis zu 19 weitere RX-Bytes
hinzu. Bis zu 95 Bytes stehen bei Freiwerden im Ring, der Verbrauch
steht jeweils still. Die nächste Zeile gelangt in allen 117 Fällen
erst nach Rückgabe des Kopfes in die Befehls-FIFO.

### Zwei weitere Halte ohne erneuten Leerstand

Der [Wiederanlaufprüfer](planner_restart.py) läuft als
`parallel.c.planner_restart` mit denselben Zahlen-Dateien. Er verbindet
die Schreiber und Leser aller 3.980 Auftragsbytes mit den nummerierten
G1, den Entnahmen und den einzelnen STEP-Flanken.

| Takt oder Zustand | N59 → N60 | N60 → N61 |
|---|---:|---:|
| Letztes Byte des Folgeauftrags im RX-Ring | 146.030.645 | 146.042.774 |
| Vorgänger veröffentlicht und sofort geschützt | 146.109.327 | 146.146.677 |
| Unverbrauchte Bytes im Ring zu diesem Zeitpunkt | 95 | 95 |
| Erstes Byte des Folgeauftrags dem Ring entnommen | 146.117.079 | 146.151.095 |
| Folgeauftrag in Befehls-FIFO | 146.120.628 | 146.154.530 |
| Erste Prüfung des Folgeauftrags | 146.146.420 | 146.184.496 |
| Belegung bei dieser Prüfung | 1 | 2 |
| Folgeauftrag veröffentlicht | 146.146.677 | 146.184.823 |
| Noch belegt nach Entnahme des Vorgängers | 15 | 25 |
| Abstand der STEP-Flanken | 49.091 X → X | 48.926 X → Y |

**Beide Pakete lagen vollständig und ungelesen im RX-Ring, bereits
bevor N59 veröffentlicht wurde.** Beim Wiederanlauf ist N59 der
erste, N60 der zweite Platz. Für diese beiden Vorgänger gibt es
innerhalb des aktuellen Verfahrens überhaupt keinen Zeitpunkt mit
einer änderbaren Endrate. Die Zeilen werden in Reihenfolge verarbeitet.
Eine neue Entnahme von drei auf zwei musste hier nicht erst eintreten.
Ein früherer Sendetermin allein behebt das bei unveränderter
Platzreihenfolge nicht. Daraus folgt keine notwendige Verspätung des
Senders für N60 oder N61.

**Warum die vier Warmups fehlen.** N57 setzt bei der
[optimierten Planung](https://github.com/Nibbels/Repetier-Firmware/blob/c48c392c0f0d8cd2fa074e57079126c48d5ed70c/Repetier/Motion.cpp#L220-L229)
den [Relaxationszähler](https://github.com/Nibbels/Repetier-Firmware/blob/c48c392c0f0d8cd2fa074e57079126c48d5ed70c/Repetier/ExtrusionOutput.h#L95-L106)
auf 70. Während der langen Fahrt bleibt die Queue belegt.
Im regulären Betrieb ohne Pause oder Stoppbremsung kann
[Timer1](https://github.com/Nibbels/Repetier-Firmware/blob/c48c392c0f0d8cd2fa074e57079126c48d5ed70c/Repetier/HAL.cpp#L849-L862)
den Zähler erst wieder bei leerer Queue vermindern, höchstens einmal
je Aufruf. In den 82.493 Takten Leerstand gibt es bis zur Veröffentlichung
von N59 nur 28 Auswahlen, bei der [Warmup-Entscheidung](https://github.com/Nibbels/Repetier-Firmware/blob/c48c392c0f0d8cd2fa074e57079126c48d5ed70c/Repetier/Motion.cpp#L124-L131)
also noch mindestens 42 Rest. Die Spur bestätigt genau eine
Veröffentlichung für N59.

**Stationäre Grenzen.** Bei N59 und N60 bleiben die Auslaufraten null.
[Die Erweiterung](https://github.com/Nibbels/Repetier-Firmware/blob/c48c392c0f0d8cd2fa074e57079126c48d5ed70c/Repetier/MoveQueue.cpp#L101-L136)
kann eine geschlossene Grenze nicht neu öffnen. Ohne Wiederholung
und ohne positive Endrate liefert die Reservierung null. Der
[Abschluss](https://github.com/Nibbels/Repetier-Firmware/blob/c48c392c0f0d8cd2fa074e57079126c48d5ed70c/Repetier/StepExecutor.cpp#L842-L886)
setzt die Rate auf null, der Folgezug beginnt aus Ruhe. Die Pulsfolge
bestätigt jeweils einen separaten Timer1-Aufruf zur Aktivierung zwischen
den Aufrufen der beiden Flanken. Von dessen Fälligkeit zur nächsten
Fälligkeit sind es jeweils 47.339 Takte. Das passt zum
[Anlauf](../../joint/wait_activation.py) mit
⌊√(2·228.570)⌋ = 676 und ⌈32.000.000 / 676⌉ + 1.
Bei N61 → N62 gibt es hingegen keine gesonderte Aktivierung zwischen
den beiden Flanken. Ihr Abstand beträgt 5.192 Takte. Bei beiden
Prüfungen waren drei Plätze belegt. Die geplante positive Rate 3.967
ist der Registerwert bei der Paarentscheidung. Die Ausführungsrate
wurde nicht direkt gelesen. Auf mechanischen Stillstand kann aus
STEP-Abständen allein nicht geschlossen werden.

**Gegenprobe.** Der [Quelltest](planner_source.cpp) prüft 40
Ringanfänge, jeweils mit und ohne vier vorbereitete Warmups. Auf
synthetische X/X/Y/Y-Züge folgen weitere Züge. Ohne Warmups bleiben
die ersten beiden Reservierungen selbst bei erneuter Prüfung mit
16 bzw. 26 belegten Plätzen null. Mit vier vorangestellten Plätzen
bei denselben Prüfungen sind sie positiv. Der Test variiert die
E-Mengen, damit keine Wiederholung entsteht, und gibt die Entnahmen
vor. Er beweist weder das Zeitverhalten der Gegenprobe noch die
Notwendigkeit eines bestimmten anderen Verfahrens. Die Bewertung
folgt dem [Abschlussplan](https://github.com/Nibbels/Repetier-Firmware/blob/971deb03ecd23b69f7c24f9195c0439cbcae80f4/coordination/tasks/Task0032-abschluss.md#L67-L84).
Die verfügbare Planungsentscheidung erklärt den Halt im aktuellen
Verfahren. Die beiden Folgehalte sind getrennt von der verspäteten
Ankunft vor N57 und den früheren V2-Halten zu bewerten.

## Früher N58-Start bei 144.000.000

Die zweite Spur auf Native #1436 hat SHA-256
`43641a8784050942f293efcfbe9e39b27e676fb5d90878fd293ffc65fa2dbe64`.
Drei Plätze sind beim Sendestart belegt. Bei allen 176 inneren
XY-Übergängen gelingt die Paarprüfung. N59 liegt dem jeweils
schützenden Timer1 am nächsten.

| Ereignis | Takt |
|---|---:|
| Drahtende N59 | 144.016.640 |
| UDR-Lesung des letzten Bytes | 144.016.673 |
| Eintritt N59 in Befehls-FIFO | 144.070.349 |
| Aufruf N59 | 144.073.092 |
| Ende LF der Quittung N59 | 144.075.781 |
| Erste Prüfung bei drei Plätzen | 144.098.904 |
| Zweite Prüfung bei drei Plätzen | 144.110.862 |
| Veröffentlichung mit Belegung 4 | 144.111.258 |
| Erste Prüfung N60 bei vier Plätzen | 144.146.647 |
| Timer1-Auswahl I für das Ende von N55 | 144.149.042 |
| Entnahme N55 mit Belegung 3 | 144.150.804 |
| Zweite Prüfung N60 bei drei Plätzen | 144.172.096 |

Ab der zweiten Prüfung von N59 bis I verbleiben **38.180 Takte**,
davon 33.162 im Vordergrund. Von Drahtende bis Annahme, zum Aufruf,
zur ersten und zweiten Prüfung und bis zur Veröffentlichung verbraucht
der Vordergrund 26.327, 2.183, 20.124, 8.989 und 396 Takte. Das sind
beobachtete Zeiten. Allein I liegt 2.344 Takte später als in der
späten Fahrt. Aus den zwei Startpunkten ergibt sich kein allgemeiner
Grenzwert für die längste zulässige Sendepause.

Bei N60 fällt die Entnahme von N55 zwischen die beiden Prüfungen.
Es bleiben aber drei Plätze belegt. Für den Anschluss an N59 wird erst
die Entnahme von N56 bei 145.374.678 maßgeblich. Bei Veröffentlichung
von N59 und N60 enthält der RX-Ring wie im späten Fall jeweils
95 Byte, auch hier einschließlich des ganzen Folgeauftrags.

| Übergang | Geplante Auslaufrate in Schritten/s | STEP-Abstand früh | STEP-Abstand spät |
|---|---:|---:|---:|
| N57 → N59 | 6.009 | 4.972 | 134.117 |
| N59 → N60 | 6.009 | 4.746 | 49.091 |
| N60 → N61 | 987 | 15.601 | 48.926 |
| N61 → N62 | 5.323 | 4.871 | 5.192 |

Die Spalte der Planraten gilt für den frühen Fall. Alle vier frühen
Wechsel kommen ohne separaten Aktivierungsaufruf aus. 118 G1-Aufrufe
treffen auf die volle Bewegungsqueue, je mit eigener Quittung auf dem
Draht vor der Freigabe und nächster Aufnahme erst nach Rückgabe des
Kopfes. Der längste Abstand bleibt der in beiden Fällen gleiche N57.

## Gleicher Weg und Unterschiede bei der E-Ausgabe

Der [Paarprüfer](planner_pair.py) erhält als `parallel.c.planner_pair`
zuerst die frühe, dann die späte Zahlen-Datei. Er prüft beide SHA-256
und die gleiche Vorgeschichte bis zum ersten geänderten Byteende.
Die 19.734 steigenden XYZ-Ausgänge stimmen in Reihenfolge, Achse und
Richtung überein. Das gilt auch für die 842 E-Buchungen einschließlich
ECMP-Verhältnis und Rest. Die Zeitpunkte unterscheiden sich.

An **allen 206 Entnahmen** sind die Positionen XYZ und die fünf
Z-Felder gleich. Die Summe aus ausgegebenen E-Schritten und offenem
Saldo abzüglich Vorhalt stimmt jeweils mit der Zahl der Buchungen
überein. Bei fünf Entnahmen weichen die drei Bestandteile voneinander
ab. Die Tabelle nennt jeweils Nettoausgabe, offenen Saldo und Vorhalt.

| Ende von | Früh | Spät | Gebucht |
|---|---|---|---:|
| N57 | 169, 0, 6 | 163, 0, 0 | 163 |
| N59 | 173, 0, 6 | 169, −2, 0 | 167 |
| N60 | 174, 0, 2 | 173, −1, 0 | 172 |
| N61 | 183, 0, 7 | 181, 0, 5 | 176 |
| N62 | 188, 0, 8 | 186, 0, 6 | 180 |

Von der Entnahme N56 bis zur Entnahme N63 zählt der Prüfer früh
32 positive und vier negative Pulse, spät 39 und elf. Die sieben
zusätzlichen Paare entstehen somit schon hier. Ab Entnahme N63 sind
die weiteren 933 E-Flanken in der Richtung wieder gleich geordnet.

Die **zeitliche Zuordnung zu XY** bleibt davon verschieden. Unmittelbar
vor jeder steigenden XY-Flanke vergleicht der Prüfer die bisher
ausgegebenen vorzeichenbehafteten E-Schritte. Die Zählung nach
Ereignisfolge und die Suche in der Zeitreihe stimmen überein.

| Abschnitt | XY-Flanken | Davon unterschiedlich in E | Spät minus früh in E-Schritten |
|---|---:|---:|---:|
| N16 bis N55 | 6.366 | 0 | 0 |
| N57 bis N62 | 362 | 288 | −7 bis +1 |
| N63 bis N69 | 488 | 15 | −2 bis +1 |
| N70 bis N228 | 10.200 | 152 | −1 bis +1 |

An 455 der 17.416 XY-Flanken unterscheiden sich die Zählerstände.
Die größte Abweichung von −7 liegt bei der zweiten Flanke von N59
sowie der ersten und zweiten Flanke von N60. Die Spuren zeigen lokale
Unterschiede der Ausgabe und keinen wachsenden Zählfehler. Eine
Aussage über Förderdruck, Materialauftrag oder Schrittverluste am Gerät
folgt daraus nicht.
