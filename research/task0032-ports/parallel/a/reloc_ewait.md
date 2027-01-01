# RF2000-X44 Solo, E-Dienst bei M400 und Wiederanlauf

Die [Funktionsprüfung](reloc_ewait.py) auf dem X44-Pilotbild
`9c95d83b6f60111159ab09180e8d5e2f6fdc7f74720c48c096e717f2be4af375`
mit dem Quellbaum `f37aed6b` reproduziert die M400- und Anschlussfälle
[von B](https://github.com/Nibbels/Repetier-Firmware/blob/d9390045f541f077a711130020d97b95c3238bcf/research/task0032-ports/parallel/b/revised_check.md).
Der Unterschied beim Z-Hub ist behoben. **Alle drei Planungsfolgen
liefern 36 E-Schritte** auf dem ersten X-Zug. Die geprüften Reste
sind ebenfalls gleich.

## Übergänge im verknüpften AVR-Programm

| Prüfung | Beobachtung |
|---|---|
| 474 M400-Folgen, Intervall 36 bis 40 | 448 gehaltene Einzelaufträge bei erneutem Z-Warten, 5.724 Pulse, 384 Richtungswahlen, 108 Warte- und 922 Abschaltvorgänge |
| 16 frische Freigaben bei TCNT0 = 255 | Altes Ziel bei Abstand 0 und 1 beibehalten, bei 2 und 255 auf zwei Ticks gesetzt. Je eine Richtungswahl und ein Schritt. |
| Alter E-Vergleich und periodischer Mesh-Aufruf | Der wartende Vergleich verbraucht sein Restwort. Z-Ziel −128 bei angewandter Korrektur null. Nach DIR wird der alte Schritt trotz erneutem Z-Warten ausgegeben. |
| Acht Folgen mit spät eingeschobener COMPA | Für 1, 2, 7 und 39 Rückschritte sind es 4, 6, 16 und 80 offene Freigaben. Bei zwischenzeitlichem Widerruf 4, 5, 15 und 79. |
| Anschluss ohne neue E-Grundbuchung | Bei Rate 869 bleibt der Vorhalt eins ohne Puls. Bei 990 steigt er auf zwei. Es folgen zwei Vorwärts- und zwei Rückpulse. |
| N59, N56 und N48, insgesamt 48 Varianten | Die ersten beiden angeforderten Perioden ab Aktivierung sind 47.338 und 19.608 Takte. Ohne ECMP-Übertrag erlaubt der zweite produktive Aufruf die Richtungswahl. Mit Übertrag genügt der erste. |
| Drei zugehörige stehende Vorgänger | Ohne Aufwärmeinträge entsteht p = −2 bei DIR vorwärts, mit vier Aufwärmeinträgen p = −1 bei DIR rückwärts. Jeweils h = 0, Restwort null und COMPA eingeschaltet. |
| V1 mit geänderten Flussfaktoren | Die Grundmengen 1, 0, 0, 0, 1 gehören zu 62, 154, 80, 79, 79 Achsschritten. Bis zur folgenden positiven Buchung liegen damit 375 Schritte. Die Q16-Faktoren sind 9, 0, 7, 7, 7. |

Der [zusätzliche N57-Versuch](https://github.com/Nibbels/Repetier-Firmware/blob/d9390045f541f077a711130020d97b95c3238bcf/research/task0032-ports/parallel/b/final_arm.md)
erreicht beide Endlagen nach 79 von 80 X-Schritten. Er variiert
alle 256 alten Zielabstände je Richtung am Zählerüberlauf. Die
erste Auswahlstelle nach der Vorhaltfreigabe liegt bei `0x1a746`.
Zwischen Probe und Auswahlstelle liegen bei Δ = 0, 1 und ab 2
je 16, 16 und 34 Takte. Mit Bs Vergleichssemantik sind es dann
bis zum Flag höchstens 49, 113 und 159 Takte. Der erste Dienst
benötigt im Modell mit fünf Eintrittstakten 183 für die Richtungswahl
oder 231 mit Rückpuls. Beim Richtungswechsel bleiben noch zwei Pulse
offen. Welche Endlage [in den sechs V1-Spuren](reloc_endings.md)
vorkommt, ergibt sich aus der jeweiligen Vorgeschichte.

## Z-Hub und stationärer Wiedervorschub

Der [bisherige Hubfall](https://github.com/Nibbels/Repetier-Firmware/blob/d9390045f541f077a711130020d97b95c3238bcf/research/task0032-ports/parallel/b/hop.md)
beginnt bei X65 Y40 Z2,25. Für den neuen Versuchsaufbau werden das
Mesh und die sechs Schichtwörter aus der [geprüften Planung](verify-crossing.md)
übernommen. Die eigentliche Folge beginnt aus Ruhe. Der erste X-Zug
hat 38 Achsschritte und 35 E-Grundbuchungen. Nach dem ersten
X-Schritt ruft der Prüfer bei anstehender Aktualisierung den
periodischen Dienst auf.

* Bei früh geplantem Wiedervorschub auf Z2,50 bleibt die vorgemerkte
  Höhe 3.200 bis zur Rückkehr nach Z2,25 erhalten.
* Bei später Planung bleibt die Höhe bis zum Ende des ersten X-Zugs
  vorgemerkt. Die Rückkehr löscht sie ebenfalls.
* Beim Wiedervorschub nach dem Absenken ist die Vormerkung schon
  vor dem reinen E-Zug gelöscht.

In allen drei Varianten bleibt der Zuschlag 419.430 / 2²³ erhalten.
Der Rest nach 35 Buchungen ist 6.291.442. Die Prüfung endet vor
der Ausführung von Rückzug, Hub und Rückkehr. Als Gegenprobe bestätigt
ein neuer XY-Zug mit derselben positiven E-Menge oben die Schicht
3.200 tatsächlich. Dabei bleibt das gespeicherte Ausblendpaar
2.560 / 2.880 für den vorigen Zug erhalten.

## Reichweite und Wiederholung

Der Prüfer übernimmt Bs Funktionsaufrufe und verschiebt ausschließlich
deren Beobachter im Arbeitsspeicher des Python-Prozesses. Er prüft die
Symbole und Maschinenbefehle der neuen Bilder. Der M400-Zweig beginnt
bei `0x20c5c`, der Aufruf des periodischen Diensts liegt bei `0x11500`,
die Entleerung bei `0x18346` und die Aktualisierung der Z-Korrektur
bei `0xeb96`. Für den Z-Hub prüft er die geänderten Schichtzustände
einschließlich der zwei zusätzlichen Wörter.

Die Versuche verwenden vorbereitete Zustände und schieben Timerdienste
an den festgelegten Stellen ein. Ein Teil der M400-Fälle setzt den
Z-Rest an der Warteschleife direkt. Der gesonderte Mesh-Fall durchläuft
die echte Aktualisierung. Die Höhe der Zeitkosten und die tatsächliche
Auswahl der Dienste im Dauerbetrieb sind gesondert zu prüfen.
Kein Hardwareversuch und keine Freigabe.

Aufruf mit den [Eingaben der 20-mm-Prüfung](verify-crossing.md#aufruf),
hier mit `B_DIR` von
[d9390045](https://github.com/Nibbels/Repetier-Firmware/tree/d9390045f541f077a711130020d97b95c3238bcf/research/task0032-ports/parallel/b).
Zusätzlich zu den dort verifizierten Sketchdateien werden `HAL.cpp`,
`ExtrusionOutput.h`, `GCodeCommands.cpp` und `Commands.cpp`
an den Quellbaum gebunden. Die beiden Archivaufrufe sind für die
separate Nachprüfung der CI-Bilder vorgesehen.

```sh
set -- "$FW" "$PORTS" "$B_DIR" "$OBJDUMP"
P="$PORTS/parallel/a/reloc_ewait.py"
python3 -B "$P" "$@" "$PILOT"
python3 -B "$P" "$@" "$ARDUINO" --build "$COMMIT" --sha256 "$SHA_A"
python3 -B "$P" "$@" "$NATIVE" --build "$COMMIT" --sha256 "$SHA_N" --canonical "$ARDUINO" "$SHA_A"
```

SHA-256 der letzten Pilotzeile mit `RESULT` und LF
`9b2a72e0098e97c08bf9ec58173acccf622ba3b8f0d333b20ba04b0aef9f4392`.
