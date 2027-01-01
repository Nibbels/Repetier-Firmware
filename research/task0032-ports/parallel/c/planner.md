# H2 · Wann ein Folgeauftrag noch anschließt

RF2000-X44 Solo, c48c392c0f0d8cd2fa074e57079126c48d5ed70c. Die
[Quellenprüfung](planner_source.py) kompiliert die betreffenden Funktionen
aus dem getrennten Firmwarestand. Sie bindet 21 Eingabedateien, prüft die
Aufrufreihenfolge und verwendet ein [Hostmodell](planner_source.cpp) mit
vorbereiteten, bereits zugelassenen X/E- und Y/E-Zügen. Aufruf über Python 3
mit dem Verzeichnis dieses Firmwarestands als einzigem Argument. Erforderlich
sind ein C++11-Compiler und UBSan. Die Reihenfolge dieser Ereignisse hat
keine Uhr. Die Zeitwerte des AVR-Laufs werden gesondert ermittelt.

## Reihenfolge bei gewöhnlichen Bewegungen

1. Die Firmware kann einen geprüften Befehl in die Befehls-FIFO legen und
   das nummerierte `ok` vorbereiten, bevor der Planer ihn aufruft. Bei
   40 belegten Bewegungsplätzen bleibt der aufgerufene G1 am Kopf der FIFO.
   Der [Wartedienst](https://github.com/Nibbels/Repetier-Firmware/blob/c48c392c0f0d8cd2fa074e57079126c48d5ed70c/Repetier/Commands.cpp#L200-L242)
   erreicht im gewöhnlichen `Processing` ohne StartLine oder Druckabschluss
   keinen seiner beiden direkten regulären Empfängeraufrufe. Das Modell
   lässt den Kopf deshalb während der gesamten Wartezeit stehen. Bei
   zusätzlich schon belegtem zweiten Platz sperrt auch `receiveReady`
   die Aufnahme weiterer regulärer Befehle.
2. [Die Paarplanung](https://github.com/Nibbels/Repetier-Firmware/blob/c48c392c0f0d8cd2fa074e57079126c48d5ed70c/Repetier/MotionPlanner.cpp#L502-L554)
   braucht beim Lesen des alten Endes **und** beim Festschreiben der
   Endgeschwindigkeit mindestens drei veröffentlichte Einträge. Nur dann
   liegt dieses Ende außerhalb des aktiven und des unmittelbar folgenden
   Platzes. Erreicht Timer1 vor der zweiten Prüfung die ersten beiden
   Plätze, verwirft der Planer auch den berechneten Anlauf. Bei 3 → 2
   endet somit die Änderbarkeit. Im konkreten Ablauf ist die letzte
   Vordergrundzeit davor schon mit dem Eintritt in den entnehmenden
   Interrupt vorbei. Der Zeitstempel des Schreibens der Belegung liegt
   innerhalb dieses Interrupts.
3. Für eine durchgehende Fahrt muss der Anschluss kompatibel und beidseits
   positiv sein. Zudem braucht [die Reservierung bei Aktivierung des
   Vorgängers](https://github.com/Nibbels/Repetier-Firmware/blob/c48c392c0f0d8cd2fa074e57079126c48d5ed70c/Repetier/StepExecutor.cpp#L578-L600)
   den bereitgestellten Nachfolger. Sind beide Prüfungen rechtzeitig
   erfolgt, darf die Veröffentlichung des Nachfolgers **nach** dem Wechsel
   auf zwei liegen. Bei dann noch zwei belegten Plätzen ist der Vorgänger
   frühestens der zweite. Ein zusätzlicher Übergang auf einen Platz vor
   Veröffentlichung verlangt eine gesonderte Prüfung des Reservierungszeitpunkts.
   Wiederholungen im selben Platz und erweiterte Bremswege haben eigene Regeln.

## Grenzfälle im Quelltest

Für alle 40 Ringanfänge und Eintrittsbelegungen 1 bis 40 testet der
Prüfer bei geöffneter erster Prüfung jede mögliche Zahl von Entnahmen
zwischen den Prüfungen. Bei voller Queue gibt der zweite simulierte
Wartungsbesuch zunächst einen Platz frei. Die 34.240 Reihenfolgen teilen
sich auf 80 abgewiesene erste Prüfungen, 4.560 abgewiesene zweite Prüfungen
und 29.600 positive Paare auf. Im positiven Hauptfall ist der Nachfolger
vor der Reservierung veröffentlicht. Die reservierte Energie stimmt dann
mit dem Quadrat der geplanten Auslaufrate überein.

Eine weitere Gegenprobe pro Ringanfang beginnt mit voller Bewegungsqueue
und zwei vorbereiteten FIFO-Plätzen. Die Annahme wird erst nach Rückgabe
des ersten Befehls wieder frei. Diese Vorbereitung belegt keine Erreichbarkeit
der doppelten FIFO-Belegung im gewöhnlichen Druck.

Zwei Gegenproben pro Ringanfang beginnen mit drei belegten Plätzen. Bei
aktivem Advance vom Druckzug zur Fahrt ohne E entfällt die zweite Prüfung.
Im anderen Fall besteht das Paar beide Prüfungen. Zwei vorbereitete
Entnahmen vor der Veröffentlichung lassen nur den Vorgänger übrig.
Die Reservierung gibt dann null zurück. Die zweite Gegenprobe zeigt
die erforderliche Reihenfolge. Ob für beide Entnahmen in einem realen
AVR-Ablauf Zeit wäre, bleibt davon offen. Sensoren, Motortreiber und
Fehlerstatus sind vorgegeben. Keine Hardware- oder Freigabeaussage.

## Spätes erstes Byte vor dem letzten Y-Schritt von N55

Im gepufferten V1-Profil unterbricht N58 M105 die Folge N57, N59.
N55 endet bei Y = 1,27 mm. Es folgen der Z-Zug N56 und der X/E-Zug
N57. Sei **W** die Entnahme des abgeschlossenen N55, ab der N57 bei
ausbleibendem Nachschub geschützt ist. Sei **I** die Auswahl des
zuständigen Timer1-Interrupts. Zeitangaben in CPU-Takten bei 16 MHz,
Nullpunkt Reset im AVR-Modell. Voraussetzung sind dieselbe Vorgeschichte,
ein freier Empfänger und keine zusätzlichen oder vorgezogenen Bytes.

* **Ab Startbit W − 639** kommt bei einer Zeichenzeit von 640 Takten
  das erste Byteende frühestens bei W + 1. Damit bleibt die Entnahme
  selbst unverändert. Bei W − 640 liegt Gleichstand vor.
* **Ab Startbit I − 639** bleibt zumindest die Auswahl unverändert.
  Unter den folgenden Bedingungen kann ein nachträglich eingeschobener
  RX-Dienst die Entnahme zwar verschieben, aber zwischen Auswahl und
  Entnahme keine neue Planungsgelegenheit schaffen. Für diese Grenze
  wird die Zeit W der Referenz nicht auf geänderte Abläufe übertragen.

Vorausgesetzt wird ein regulärer Abschluss des letzten Y-Schritts von
N55 bei aktivem Advance, unveränderte Achsen- und Endschalterzustände,
keine Fremdbewegung, kein Abbruch, keine verletzte Zeit- oder
Speichergrenze und Fortschritt der beteiligten Interrupts. Der
[Empfangsinterrupt](https://github.com/Nibbels/Repetier-Firmware/blob/c48c392c0f0d8cd2fa074e57079126c48d5ed70c/Repetier/UsbSerial.cpp#L215-L233)
veröffentlicht nur im Empfangsring. Während Timer1 sich selbst sperrt,
kann kein weiterer Timer1 und kein Vordergrund planen. Es ist aber
zusätzlich auszuschließen, dass Timer1 ohne Entnahme zurückkehrt.

1. Von Y = 1,68 auf 1,27 mm fällt die Schrittposition von 256 auf 194.
   Der Zug enthält weder nominales Z noch eine direkte Fahrt. Bei E
   startet die [Fehlerphase](https://github.com/Nibbels/Repetier-Firmware/blob/c48c392c0f0d8cd2fa074e57079126c48d5ed70c/Repetier/StepExecutor.h#L58-L81)
   mit null. Für jede Grundmenge d von 0 bis 61 beträgt sie nach
   61 Schritten (−61d) mod 62 = d. Die Bedingung für einen fehlenden
   E-Platz verlangt Phase < d und ist im letzten Schritt falsch.
   Der Quelltest prüft alle 62 Möglichkeiten. Mit d = 62 fällt
   tatsächlich eine Buchung an, die Grenze gilt dort nicht.
2. Die [letzte E-Prüfung](https://github.com/Nibbels/Repetier-Firmware/blob/c48c392c0f0d8cd2fa074e57079126c48d5ed70c/Repetier/StepExecutor.cpp#L1225-L1236)
   kann bei aktiviertem Advance keinen Warteweg wählen.
   [nominalDebtLocked](https://github.com/Nibbels/Repetier-Firmware/blob/c48c392c0f0d8cd2fa074e57079126c48d5ed70c/Repetier/ExtrusionOutput.h#L17-L19)
   liefert für alle 65.536 Salden falsch. Der Quelltest prüft auch den
   Gegenfall ohne Advance. Eine Z-Korrektur neben der Y-Bewegung hat
   hier keinen Rücksprung zur Wiederholung des nominalen Schritts.
3. Dies ist das Ende des physischen Platzes, bei einer zusammengelegten
   Wiederholung also bereits die letzte Kopie. N56 ohne Extrusion bildet
   mit Advance eine stationäre Grenze. Die gespeicherte Auslaufenergie
   bleibt null. [finishQueuedSegment](https://github.com/Nibbels/Repetier-Firmware/blob/c48c392c0f0d8cd2fa074e57079126c48d5ed70c/Repetier/StepExecutor.cpp#L819-L885)
   gibt den Platz im selben Aufruf frei. Die beiden verbleibenden Plätze
   sind geschützt, bevor der Vordergrund erstmals N58 verarbeiten könnte.

Beide Fenster sind hinreichend für die Ablehnung eines durchgehenden
Anschlusses. Frühere Ankünfte können gleichfalls zu spät sein. Für den
Zeitbedarf der Interrupts und die Gültigkeit ihrer Grenzen bleibt die
gemeinsame Prüfung mit D erforderlich.

## Regelmäßiger Nachschub vor dem Schutz

Die [Rechnung über alle 176 inneren XY-Übergänge](planner_cut.md)
verwendet die vorletzte Flanke eines früheren Zugs. Unter den dort
genannten Annahmen an den TX-Ring erreicht der nächste G1 das Drahtende
vor dem Timer1, der das alte Ende schützt. Die tatsächlich verfügbare
Vordergrundzeit ist gesondert zu prüfen.

## Ausschluss allein aus der bisherigen Pause

Die [bisherige Referenzfahrt](../../joint/solo_focus.md#n58-erst-nach-dem-leerstand)
hat den Leerstand **E = 146.025.721**. Sie erlaubt schon ohne genaue
Messung von W eine strenge Grenze. Nach W folgen auf N56 noch die
80 X-Flanken von N57. Wenn g deren kleinster Innenabstand ist, gilt
W < E − 79·g. Damit bleibt ab dem Startbit E − 79·g − 640 die
Vorgeschichte bis einschließlich W gleich. Die [Rechnung](planner_window.py)
bezieht den Abstand allein aus der Fahrt **ohne** früheren Nachschub.

| Annahmen im alten Verlauf | g mindestens | W höchstens | Start N58 ab |
|---|---:|---:|---:|
| Je Timer1 höchstens ein Schritt, keine Selbstunterbrechung | 383 | 145.995.463 | 145.994.824 |
| Zusätzlich die [Perioden- und Ankerbedingungen](windows.md) | 1.482 | 145.908.642 | 145.908.003 |

Die erste Zeile verwendet nur den [geprüften kürzesten Weg](windows_link.py)
vom Timer1-Funktionsbeginn bis zur X-Flanke auf #3000 und #1436.
Die erste X-Flanke sowie der Z-Zug erhalten keine Zeitgutschrift.

Bei bereits offenen Krediten und zusammenhängendem Versand sind die
7 Byte M105 und 19 Byte G1 in 16.640 Takten vollständig. Bis Start
**146.009.080** endet selbst N59 auf dem Draht vor E. Für 14.257 bzw.
101.078 einzelne Starttakte gilt folglich beides zugleich. N57 ist
bereits vor dem ersten Byteende geschützt und N59 endet noch vor dem
**alten** Leerstand. Das gilt auch für den Prüfpunkt 146.001.721.
Der tatsächliche Leerstand und die Bedienzeiten des geänderten Laufs
bleiben gesondert zu messen.

Ab `research/task0032-ports` mit aktiven Assertions laufen
`python3 -B -m parallel.c.planner_window` und
`python3 -B -m unittest parallel.c.planner_window_test`. Die Gegenprobe
erreicht beide Grenzgleichheiten im Rechenmodell. Keine Aussage über die
Erreichbarkeit genau dieser Gleichheiten auf dem AVR.

## Messpunkte im verlinkten AVR-Programm

Der [Bildtest](planner_guard.py) ruft `updateLookahead` in Arduino #3000
und Native #1436 mit zwei vorbereiteten X/E-Zügen auf. In fünf Ringlagen
je Bild umfasst die Vorgeschichte drei veröffentlichte Plätze. Eine
optionale Ausführung von `retireFront` wirkt an einer vorgegebenen
Befehlsgrenze bei freigegebenen Interrupts. Ein eigener Registersatz
führt die Entnahme bis zur Rückkehr aus, übernommen werden nur die
Änderungen an den Queue-Zeigern und der Belegung.

| Entnahme von 3 auf 2 | Letzte Belegungslesung | Bis SREG wiederhergestellt | Auslauf und Anlauf in Schritten/s |
|---|---|---:|---:|
| Vor erstem CLI | `0x170ee` | 14 | 0 |
| Vor zweitem CLI | `0x175e4` | 12 | 0 |
| Nach zweiter Freigabe | `0x175e4` | 19 | 6.009 |
| Ohne Entnahme | `0x175e4` | 19 | 6.009 |

Bei der zweiten Lesung sind Anlauf im unveröffentlichten Platz und
Auslauf im Registerpaar r18/r19 bereits positiv. Nach fünf Takten
beginnt bei nur noch zwei Plätzen das Zurücksetzen des Anlaufs bei
`0x17600`. Bei drei Plätzen beginnt der Erfolgsweg nach vier Takten
bei `0x175ec`. Die Tabelle zählt ab Beginn des jeweiligen LDS das
abschließende OUT mit. Bei den Belegungsänderungen zeigen die Spuren
den nächsten Programmzähler nach dem STS, also `0x28484` bei Entnahme
und `0x1707a` bei Veröffentlichung.

Die 40 Fälle prüfen die Wirkung der Reihenfolge. Die 6.009 dienen nur
zur Kontrolle der vorbereiteten Geschwindigkeiten. Die Unterbrechung
ist vorgegeben, es gibt keine gemeinsame Peripheriezeit. Aufruf ab
`research/task0032-ports` über `python3 -B -m parallel.c.planner_guard`
mit Quellverzeichnis von c48c392c, ZIP #3000 und ZIP #1436 in dieser
Reihenfolge.

### Eine notwendige Zeitbedingung im selben Ablauf

Auf beiden Bildern ermittelt der [Bildtest](planner_guard.py) zusätzlich
die kürzesten Wege im Programm von `updateLookahead`. Für die positive
Entscheidung sind mindestens **73 eigene Takte** bis zum Beginn des
ersten LDS, **584 weitere** bis zum zweiten LDS und **19 weitere** über
den Erfolgsweg bis einschließlich SREG-Wiederherstellung nötig. Das
sind 676 eigene Takte. Für jede Verzweigung lässt der Prüfer beide
Wege zu, selbst wenn dies nicht für dieselbe Registerbelegung möglich
ist. Für direkte CALLs zählt er nur den Aufrufbefehl. Die Helfer selbst
und ihre Rückkehr kosten in dieser Untergrenze null.

Im gesunden V1-Ablauf mit Startbit S von N58 ist die
[Vormerkung der Quittung N59](binary.md) frühestens bei S + 17.853
möglich. Erst danach kann der Vordergrund die Bewegung planen.
Für eine positive zweite Prüfung von N57 → N59 ist also
**I ≥ S + 18.529** notwendig. Beim zusammenhängenden Versand sind
das mindestens 1.889 Takte ab Drahtende von N59. Die dazwischen
liegenden Abläufe wie M105, TX, Bewegungsberechnung vor der Paarprüfung
und zusätzliche Interrupts können mehr Zeit benötigen.

I bezeichnet hier ausdrücklich die Auswahl im **selben** Ablauf.
Ein früherer Sendestart kann auch die Auswahl verschieben. Darum wird
dieser Wert nicht von I einer anderen Fahrt abgezogen. Für verschiedene
Startzeiten bei unverändertem Vorlauf gelten die [beiden Grenzen am
ersten Byte](#spätes-erstes-byte-vor-dem-letzten-y-schritt-von-n55).
