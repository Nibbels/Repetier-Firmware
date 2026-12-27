# RF2000 Solo · Bedingungen am Beginn eines Zeitfensters

Untersucht wird das Standardprogramm RF2000-X44 aus [#2994](https://github.com/Nibbels/Repetier-Firmware/actions/runs/52096765307) auf `92c853c816a87ebafe1fb12def40e025cdf3eb31`. Für alle Aufrufe gelten die [Eingaben der Zeitprüfung](three-opening.md). `CHECKOUT` bezeichnet hier den Quellstand von #2994 und `CI2994` das vollständige Arduino-Archiv mit SHA256 `3a01fe8f4560426aa9a56beeff89abdc22825b9eb1973383709078cd1ee131d4`. Die Tests laufen im Verzeichnis der Skripte mit aktiven Assertions. In der Arbeitsumgebung wurden die Quelldateien anhand der Git-Blob-IDs geprüft. Die Ergebnisse sind modellabhängig und ändern keine Freigabebedingung.

## Vordergrund mit kurzen Sperren

```bash
python3 solo_short.py "$CHECKOUT" "$CI2994"
```

[solo_short.py](solo_short.py) rechnet den bisherigen Fall `short_one` auf denselben 105.885 Zuständen des Vordergrunds nach. Die Ausschlüsse in [mask_windows.py](mask_windows.py) gelten für die gesamte begonnene Transaktion an beiden Grenzen. Ein maskierter Snapshot der Heizungsuhr darf höchstens einen Synchronisierungsaufruf enthalten. Der frühere Maximierer bei drei offenen Befehlen enthielt den ausgeschlossenen Aufruf der Heizungsrücknahme bei `0x2ca50`. Der Prüfer trennt dort und bei der ausgeschlossenen Entleerung bei `0x2c6d0` die beiden Fragmente. Beide Seiten bleiben als mögliche Startpunkte erhalten.

| Rechnung | Vordergrund bei drei offenen Befehlen | Lesen 1 spätestens | COMPB höchstens für strikte Grenze | Letzte RX-Rückkehr spätestens |
|---|---:|---:|---:|---:|
| Bisherige Rechnung | 399 | 1.279 | 588 | 2.535 |
| Nur Trennung bei der Heizungsrücknahme | 377 | 1.257 | 610 | 2.516 |
| Beide Trennungen, Kosten je genommener Kante | 332 | 1.212 | 655 | 2.470 |
| Zusätzlich ohne die Stellen 0x2c67e und 0x1ba56 | 329 | 1.209 | 658 | 2.468 |

Alle Werte sind CPU-Takte. Lesungen und Rückkehr verwenden **588** für COMPB. Die Spalte für den höchstzulässigen Preis variiert nur diesen Preis. Mit jeweils einem Takt mehr scheitert die Rechnung. Die neue Bewertung der Verzweigungen und Überspringbefehle begrenzt den Snapshot auf 187 statt 229 Takte. Das Programm selbst ist unverändert.

Für die dritte Zeile betragen die vier Leseschranken 1.212, 1.815, 2.328 und 2.417 ab Abschluss des ersten Bytes. Eine unabhängige Aufzählung mit festem Eintritt von Timer1 liefert für das vierte Byte 2.416. Vorausgesetzt sind [die Klassen von joint_prefix](joint_prefix.py) mit einer ununterbrochen wartenden Empfangsfolge, ohne älteres Byte, ohne laufende Sendebehandlung, höchstens einem neuen Timer1 mit den dortigen Bewegungs- oder Leerlaufpfaden einschließlich Z, je höchstens einem COMPB und Überlauf sowie höchstens einem COMPA **erst nach der ersten RX-Auswahl**. Für eine zuvor anstehende COMPB- und Überlaufanforderung genügen bei fortlaufendem Raster, korrekter Neuprogrammierung und ohne verlorene Ereignisse maximal 1.625 bzw. 13.913 Takte Alter am Anfang. Dann kann das nächste Ereignis frühestens bei 2.471 liegen. Die 68 Takte bis zur ersten Grenze belegen keine allgemeine Reserve für weitere Interrupts.

## Befehlsannahme vor und nach einem Transportstopp

```bash
python3 solo_resume.py "$CI2994"
```

[solo_resume.py](solo_resume.py) startet das Programm an Adresse 0 und stellt im Leerlauf zwei `M115` zu. Die erste Abfrage ist mit `ok 0` bestätigt und noch in der Warteschlange. Die zweite liegt mit fünf ungelesenen Bytes im Empfangsring. Die Kontrolle ohne Störung gibt beide Versionsantworten aus.

Ein vorgegebener Status für Datenüberlauf, Rahmen- oder Paritätsfehler vor der Befehlsausführung führt in allen drei Fällen zum Transportstopp. Kein alter Befehl gelangt zur Ausführung. 25 weitere Bytes lösen keinen Befehl aus. Beim Datenüberlauf bleiben auch nach fünf Meldungen, der OK-Taste am Gerät und einer weiteren Gruppe von 25 Bytes die Anzeige und die Sperre bestehen. Ein bereits versandtes `ok` ist somit kein Beleg für die Ausführung.

Beim Datenüberlauf startet der Prüfer die Anwendung getrennt unmittelbar nach der Stopproutine und nach der Meldungsfolge mit übernommenem SRAM und EEPROM sowie zurückgesetzter Peripherie. Zuvor ist die Warteschlange einmal belegt und einmal leer. Beide Durchläufe entfernen die alten Befehlsdaten und lassen den EEPROM-Inhalt unverändert. Drei Schleifendurchläufe melden nur `wait`. Eine neu zugestellte Abfrage liefert genau eine Bestätigung und eine Versionsantwort.

Dieser Funktionstest benutzt simulierte Geräte, Tasten, Takte und serielle Ereignisse. Er zeigt zwei Neustartpunkte im Leerlauf. Die Dauer eines realen Resets, der Bootloader, das Verhalten des Servers und die Fortsetzung der bewegten N169-Spur sind offen.

## Übergabe des letzten E-Schritts

Der [Prüfer für fünf Entleerungswege](solo_handoff.md) stellt die stabile Einzelumkehr im Leerlauf nach. Die bedingte Zeit bis zur tatsächlichen Flanke beginnt am jeweiligen Übergabepfad. Zwischen dem Lesen des Statusregisters und dem Sperren der Interrupts bleibt eine Unterbrechung möglich.

## Frühes COMPA und ein bereits laufender Sendeinterrupt

```bash
python3 solo_early.py "$CI2994"
```

[solo_early.py](solo_early.py) erlaubt COMPA bereits vor der ersten RX-Auswahl. Ist beim ersten Byteabschluss ein Sendeinterrupt im Hauptprogramm aktiv, gehen dessen gesamte 90 Takte in die Rechnung ein. Solange RX ununterbrochen wartet, hat es vor jedem neuen Sendeinterrupt Vorrang. Ein im Timer1 begonnener Sendeinterrupt würde einen anderen Restpfad benötigen.

Die Spalten für COMPB sind die größten zulässigen Preise bei höchstens je einem COMPA, COMPB und Überlauf in der ganzen Kette. Die übrigen Annahmen von [joint_prefix.py](joint_prefix.py) bleiben erhalten. Für jeden Preis prüft eine zweite Rechnung die Reihenfolgen mit einem gemeinsamen Timer1-Eintritt. Ein Takt mehr verletzt bereits die erste Lesefrist in der Abschätzung.

| Vordergrund | TX zu Beginn | Überlauf ab Beginn möglich, aktiv / Leerlauf | Überlauf erst nach RX-Auswahl 1, aktiv / Leerlauf |
|---|---|---:|---:|
| Bis zu 6 Takte je Öffnung | nein | 542 / 654 | 794 / 794 |
| Bis zu 6 Takte je Öffnung | ja | 452 / 564 | 704 / 704 |
| Kurve mit beiden Trennungen | nein | 221 / 333 | 480 / 480 |
| Kurve mit beiden Trennungen | ja | 131 / 243 | 390 / 390 |

In der ersten Klasse dürfen bis zur ersten zulässigen Auswahl und nach jeder weiteren Rückkehr im Vordergrund höchstens sechs eigene Takte vergehen. Die Kurve der zweiten Klasse enthält den ersten laufenden oder nach TX wiederaufgenommenen Befehl bereits. Bei einer Lücke in der RX-Folge sind alle Eingangsbedingungen neu zu prüfen.

Für TX und höchstens sechs Takte im Vordergrund ergeben sich zwei nützliche Fälle.

- Bei **COMPB bis 435** darf der Überlauf mitkommen. Die erste Lesung liegt im aktiven Fall spätestens bei 1.262, im Leerlauf bei 1.150. Die letzte Rückkehr liegt spätestens bei 2.089. Bei fortlaufendem Raster und korrekt neu programmiertem COMPB genügen dann höchstens 2.006 bzw. 14.294 Takte Alter für eine schon vorliegende COMPB- bzw. Überlaufanforderung.
- Bei **COMPB bis 588** einschließlich der genannten ADC- und Tastenklasse genügt ein noch ausstehender Überlauf ohne altes Flag, der frühestens bei 1.131 sichtbar wird. Die Rechnung ohne Überlauf erreicht die erste Auswahl spätestens bei 1.130, die Lesung bei 1.163. Danach ist der Überlauf voll enthalten. Die letzte Rückkehr liegt spätestens bei 2.242. Ein anfangs anstehendes COMPB darf höchstens 1.853 Takte alt sein.

Bei I = 36 beträgt der Mindestabstand bis zur zweiten selbsttätigen COMPA-Auswahl 2.470 Takte, selbst wenn die erste sofort erfolgt. Das setzt den vollständigen autonomen Abstand ohne Rest einer früheren langen Wartezeit und ohne erneutes Aktivieren durch einen anderen Pfad voraus. Bis zum ersten weiteren Ereignis gelten die Preise der begrenzten Kette. In beiden Beispielen endet sie vorher. Die Tabelle allein setzt keine Abstände durch. Der Fall 588 mit frühem Überlauf und TX passt nicht in die obere Abschätzung. Das allein zeigt keinen Byteverlust.

## Welche älteren Dateien weiterhin benötigt werden

```bash
python3 solo_consumers.py "$CHECKOUT" "$CI2994" "$NATIVE1430"
python3 consumer_controls.py "$CHECKOUT" "$CI2994" "$NATIVE1430"
```

Der [Abgleich](solo_consumers.py) bindet 472 ausgewählte Quelldateien und die beiden vollständigen Archive. Die [neun Gegenproben](consumer_controls.py) erkennen unter anderem eine falsch zugeordnete gleichnamige Datei, den Verlust eines Testaufrufs und eine abweichende ELF-Zuordnung.

Die Compilerlisten für alle 51 gemeinsamen C++-Übersetzungseinheiten im Solo-Sketch stimmen zwischen Arduino und dem nativen Build überein. Das sind 3.669 Zuordnungen zu 196 unterschiedlichen lokalen Dateien. Arduino fügt die Einheit für die leere `.ino` hinzu. In diesen Listen stehen keine Dateien aus `tools/task0032`. Die folgenden Feststellungen beziehen sich auf die Quellen und auf die in den Archiven protokollierten Prüfungen.

- `PreparedStepCadence.h` und `RampArithmetic.h` unter `Repetier` sind im Quellinventar enthalten. Sie fehlen in den untersuchten Compilerlisten und werden weiter für Hosttests benötigt.
- Drei ältere Vergleiche entsprechen byteweise ihren Produktionsdateien für Korrekturabstand, Vergleichsfrist und Bremsenergie. Bei Direktbewegungen, Phasenuhr und Resend-Regel unterscheiden sich die Inhalte. Der Dateiname allein entscheidet keine Zuordnung.
- Der Test für das Raster von Task0044 bindet `task0032-ramp.inc` ein und ruft `rampDifferential()` auf. Die Meldung umfasst 24 Pfade, 26.186 Slots, 63 Übergänge und neun Wiederaufnahmen. Weitere aktive Prüfungen benötigen die Referenz für Segmentübergänge und die physische Schrittfolge.
- Die alte FIFO-Gegenprobe mit −75 Takten bleibt absichtlich erhalten. Der Zahlenvergleich lädt zwei Task0039-Skripte für 191 frühere Ganzzahlwerte in 3.437 Fällen. Der separate Wurzelvergleich im Pausentest verwendet die frühere Referenz aus dem Forschungsordner.
- Der erste Abgleich umfasst die Aufrufe und Berichte aller 35 direkten Task0032-Python-Tests unter 253 protokollierten Python-Aufrufen. Der separat archivierte Mesh-Quellstand enthält alle 171 Task0032-Pythondateien durch eine Sammelregel. Daraus allein folgt keine Ausführung.

Der [erweiterte Abgleich](consumer_scope.md) bezieht alle 253 Python-Hosttests und die drei regulären Workflow-Dateien ein. Für diese Befunde wurde nichts gelöscht oder archiviert. Eine Aufräumentscheidung muss auch indirekte Nutzer und die weiterhin benötigten Gegenproben berücksichtigen.

## Direkter Vergleich mit der Z-Uhr der Firmware

```bash
python3 solo_z_deadline.py "$CHECKOUT" "$CI2994"
```

Der [Prüfer](solo_z_deadline.py) verwendet g++ mit C++11 und der Prüfung auf undefiniertes Verhalten. Im regulären Vergleichstest für die Phasenuhr wird der Header aus dem Werkzeugverzeichnis verwendet. Dort fehlt `edgeDeadline()`. Der Testkörper läuft deshalb zusätzlich unverändert mit dem Produktionsheader aus dem zu #2994 gehörenden Quellstand. Beide Läufe melden auf 3,2 Millionen Operationen dieselben Summen, darunter 76.836 zugelassene und 991.480 verschobene Flanken.

Die [gesonderte Rechenprüfung](solo_z_deadline.cpp) erfasst jeden ganzzahligen Alterswert von −65.535 bis 16.777.215 für vier Mindestabstände je Wert und prüft weitere Fälle für Sättigung und ausstehende Vergleiche. Alle 67.502.076 Vergleiche mit der vorzeichenbehafteten Differenz, der Freigabe und dem nächsten Versuch bestehen. TOP null dient nur dem Durchlaufen der ganzzahligen Werte.

Im AVR-Modell des verknüpften Programms folgen 5.918 direkte Aufrufe von `prepareGuardedEdge` und `guardedRise` als Paare. Die erste Routine braucht je 41 Takte. Bei 970 stabilen Freigaben liegt die Z-Flanke neun Takte nach Ende des Befehls zum Lesen des unteren Zählerbytes. Die Uhr speichert den Zeitpunkt einen Takt später. Bei 1.322 vorgegebenen Übertritten an der Flanke liest das Programm den Zähler erneut und markiert den nächsten Vergleich zum Überspringen. 2.256 bereits anstehende Vergleiche, 908 zu frühe Phasen und 462 Werte über 65.535 lösen keinen Schritt aus. Die Auswahl der Eingabewerte prüft Grenzfälle der beiden Routinen, einschließlich künstlicher Registerzustände. Eine gemessene reale Z-Bewegung folgt daraus nicht.

## Gemeinsames Auftreten der drei Timer0-Dienste

```bash
python3 solo_pair.py "$CHECKOUT" "$OBS" "$CI2994"
```

[solo_pair.py](solo_pair.py) verwendet zusätzlich den [Beobachter der Zeitprüfung](three-opening.md) auf `0e71ea8a15103c89ce9c47b9260db9541e0947a2`. Er prüft die tatsächlichen Verzweigungen des E-Dienstes, die beiden Überlaufpfade und die Kosten von COMPB einschließlich der ADC-Kanäle 13, 15 und 12. Die 13 Rechnungen lassen alle drei Dienste bereits vor der ersten RX-Auswahl zu. Der Prüfer übernimmt den Vergleich mit der unabhängigen Aufzählung aus [solo_early.py](solo_early.py).

Betrachtet werden die Paare von COMPB- und Überlaufanforderungen, deren Flags im festgelegten Fenster bis Takt 1.279 sichtbar sind. Die anfangs wartenden Flags dürfen bei fortlaufendem Raster und ohne Ereignisverlust höchstens 1.560 bzw. 2.880 Takte alt sein. Bei Vorteiler 64 liegt die Differenz der Flagzeiten dann zwischen −2.839 und 4.159 Takten. Von den Werten `64 + 4096 × (n − 4m)` liegt nur 64 in diesem Bereich. Für solche Paare ist COMPB Nummer 4m. Der Überlauf wird 64 Takte früher sichtbar, die Reihenfolge der Bearbeitung bleibt offen.

Ausgewählte Obergrenzen in CPU-Takten für den frischen Timer1-Pfad mit höchstens sechs eigenen Vordergrundtakten je Öffnung. Es gelten weiterhin die Bedingungen an die erste RX-Folge, das Ausbleiben weiterer Konkurrenten, den normalen Heiz- und Bewegungszustand und das autonome E-Intervall. Jede Zeile setzt die angegebene Pfadklasse für das ganze Fenster voraus.

| Fall | COMPA | COMPB | Überlauf | TX-Rest | Erste Lesung | Letzte Rückkehr |
|---|---:|---:|---:|---:|---:|---:|
| Aktiv, freie Tasten, keine ADC-Veröffentlichung, X24 beliebig | 250 | 461 | 87 | 90 | 1.276 | 1.590 |
| Aktiv, ADC ohne Tastenscan, Kompensation oder Synchronisierung | 250 | 552 | 87 | 0 | 1.277 | 1.591 |
| Aktiv, ADC mit Tasten oder Kompensation, ohne beide Tick-Aktualisierungen und Synchronisierung | 233 | 569 | 87 | 0 | 1.277 | 1.591 |
| Aktiv, ADC mit erster Synchronisierung, ohne Tasten und Kompensation, E-Schuld leer | 147 | 656 | 87 | 0 | 1.278 | 1.592 |
| Leerlauf inklusive Z, alle acht Paargruppen ohne Synchronisierung | 250 | 653 | 87 | 0 | 1.266 | 2.205 |
| Leerlauf inklusive Z, ADC mit erster Synchronisierung und Kompensation ohne Tasten oder E-Puls | 188 | 724 | 87 | 0 | 1.275 | 2.214 |

In den letzten vier Zeilen gilt X24 gleich null. Bei Tastenscan sind die Tasten losgelassen, es gibt keine frühere Tastenaktion und kein manuelles Bremsen. Die Synchronisierung darf beim ersten Test stattfinden, ohne Wiederholung. Die kleineren COMPA-Werte setzen insbesondere ausbleibende Heizfehler und den ausgewiesenen Puls- oder Leerlaufzweig voraus. Ein allgemeiner Grenzwert für eine aktive Bewegung mit E-Puls und gleichzeitiger ADC-Veröffentlichung samt Timer3-Synchronisierung fehlt.

Bei PWM-Start 0 trifft die gepaarte ADC-Veröffentlichung keinen Tastenscan. Bei Start 204 trifft sie ihn. Beginnen ADC- und Tick-Zähler bei null und wird in jedem COMPB eine Wandlung gelesen, fällt die erste Kombination aus ADC-Veröffentlichung, Kompensation und Scan-Tick in den Phasen 0, 29 und 91 auf COMPB Nummer 117.312, 57.408 und 96.096. Bis einschließlich Nummer 57.407 genügt im Fall mit PWM-Start 0 ohne Synchronisierung, ohne TX und bei X24 gleich null daher für die gepaarte Veröffentlichung ein COMPB-Preis von 568. Mit einem regulären E-Puls bei I = 36 beträgt die erste Leseschranke 1.276. Die Rechnung setzt die genannten Zählerzustände und das Dienstmuster voraus. Sie ist keine Garantie für beliebige vorangegangene Betriebszeiten.
