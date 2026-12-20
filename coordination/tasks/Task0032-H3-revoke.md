# Task0032 · Zeit bis zum Abschalten eines Heizausgangs

Der bestehende A73-Nachweis enthält die vollständige Dauer von `revokeHeaterLocked` mit gesperrten Interrupts einschließlich Unteraufrufen und RET. Damit lässt sich auch der kürzere Abschnitt vom Lesen des Timer3-Zählers bis zum PORT-Löschen im selben Aufruf nach oben begrenzen. Der zweite Prüfer kontrolliert für jeden bestückten Kanal, dass der entsprechende PORT vor der Rückkehr tatsächlich auf Low geschrieben wird.

| Bild | Prüfung der Heizfristen | Gesamter Einzelaufruf | Ab CLI bei Leistung null | Ab CLI bis Ende des letzten Einzelaufrufs der Gruppe | Kompletter Gruppenaufruf bei I=0 |
|---|---:|---:|---:|---:|---:|
| RF1000 | 92 | 182 | 188 | 377 | 388 |
| RF2000 | 116 | 209 | 215 | 646 | 657 |
| RF2000v2 | 116 | 209 | 215 | 646 | 657 |
| RF2000-X44 | 87 | 174 | 180 | 361 | 372 |

Hergeleitete Obergrenzen in CPU-Takten bei 16 MHz, bestätigt für #2943, #2946 und #2952. Ein erfolgreicher aktiver Fristvergleich verlangt 5 bis 12500 verbleibende Timer3-Ticks. Bei Teiler 256 und ungünstiger Phase sind vier volle Ticks oder 1024 CPU-Takte verfügbar. Die Obergrenze von 209 Takten für die Einzelroutine entspricht 13,0625 µs. Auch die 646 Takte für den gemeinsamen Aufruf ab CLI bleiben darunter. Die Gruppenrechnung enthält CLI und pro fest eingebautem Kanal LDI, CALL und die vollständige Einzelroutine. Die positive Heizfreigabe, bereits fällige Abläufe vor dem Sperren, die Verzögerung bis zur Ausführung des Befehls und die elektrische Schaltzeit benötigen eigene Nachweise.

`H3_REVOKE=1` ergänzt den normalen Lauf von `tools/task0032/h3_control.py` um den Abgleich aller direkten und aufgelösten indirekten Eingänge mit den gesperrten A73-Aufrufen. Die Prüfung kontrolliert die CLI-Stellen, die Reihenfolge der Kanäle, den Timer3-Zählerzugriff und die Vergleichskonstanten. Acht Gegenproben je Bild verfälschen Eingänge, Sperren, Fristvergleich oder den A73-Nachweis. Ohne den Schalter bleibt die bisherige Ausgabe bestehen.

## Widerruf auf dem gelinkten Programm

Die [Pfadprüfung](../../tools/task0032-point5/revoke_paths.py) verwendet denselben [ELF-Leser](../../tools/task0032-point5/grant_paths.py) wie die lokale Prüfung einer positiven Freigabe. Die Zuordnung von Kanal und Anschluss stammt aus der getrennten Ausgangsprüfung. Die Kontrolle bindet die Maschinenbytes an das Disassembly, löst Sprünge und den einzigen Aufruf von `checkHeaterLeases` auf und prüft je Kanal beide Werte von `SampleMatch` bei Rückkehr aus diesem Aufruf. Die Nachbedingungen beziehen sich auf den dann erreichten Zustand. Der Aufruf kann selbst bereits alle Ausgänge abgeschaltet haben.

- Bei passender Reservierung geht auch `SampleFresh` verloren. Sonst bleibt es unverändert. `SampleReserved`, `SampleMatch` und `ReservationPrevious` werden immer gelöscht. Die übrigen Zustandsbits bleiben erhalten.
- Der Widerruf löscht das zum Kanal gehörende Compare-Bit in TIMSK3 und das Fortschrittsbit. Jeder Schreibwert entsteht aus dem zuvor gelesenen Byte und der zum Kanal gehörenden Maske. Es gibt keinen Schreibzugriff auf TIFR3.
- Der Zielwert für die Leistung wird null. Der zugehörige Ausgang geht auf Low. Die Prüfung umfasst PB4 sowie abhängig vom Board PH5, PH6 und PE2. Andere Bits desselben Ports bleiben erhalten. Alle Anweisungen der Funktion sind in mindestens einem verifizierten Pfad enthalten.

| Board | Geprüfte Pfade | Instruktionen der Funktion | Abgewiesene Änderungen |
|---|---:|---:|---:|
| RF1000 | 4 | 58 | 87 |
| RF2000 | 6 | 64 | 100 |
| RF2000v2 | 6 | 64 | 100 |
| RF2000-X44 | 4 | 56 | 83 |

Lokal auf #2943, #2947 und #2952. Je Stand 370 Änderungen unterhalb der Archivprüfung. Ersetzt werden jede einzelne dekodierte Operation und zusätzlich ausgewählte Adressen, Masken und Sprungziele. Vorausgesetzt sind regulärer Aufruf mit gültiger Kanalnummer, nicht überlappende lebende Objekte, AVR-ABI mit Nullregister r1 und ununterbrochene Sperre. Die [Aufrufprüfung](../../tools/task0032/h3_revoke.py) ergänzt die Sperr- und Zeitbedingungen. Die lokale Rechnung lässt fremde Schreiber zu anderen Zeiten, das übergeordnete Abschaltverhalten sowie die elektrische Wirkung offen.
