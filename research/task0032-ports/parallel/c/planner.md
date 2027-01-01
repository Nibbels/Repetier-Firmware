# H2 · Wann ein Folgeauftrag noch anschließt

RF2000-X44 Solo, c48c392c0f0d8cd2fa074e57079126c48d5ed70c. Die
[Quellenprüfung](planner_source.py) kompiliert die betreffenden Funktionen
aus dem getrennten Firmwarestand. Sie bindet 16 Eingabedateien, prüft die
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
