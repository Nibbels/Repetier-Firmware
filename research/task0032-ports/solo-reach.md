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

## Erreichbarkeit langer Empfangslücken

Es gelten die [Eingaben der gemeinsamen Zeitprüfung](three-opening.md). Für die folgenden Befehle bezeichnet `FW` den Quellstand von #2992. `NEW` und `SHA` sind das Archiv dieses Vergleichsstands und seine Prüfsumme. Die Simulation führt den Code aus #2994 aus. `DIR` ist ein neues Arbeitsverzeichnis. Benötigt werden Python mit NumPy und für die Paketreihen ein System mit `fork`. Die sieben Messungen zusammen benötigen rund 1 GiB temporären Speicher.

```bash
mkdir "$DIR"
python3 joint_dated.py prepare "$CI2994" 3a01fe8f4560426aa9a56beeff89abdc22825b9eb1973383709078cd1ee131d4 "$DIR/input"
cases="x8 x19 x45 x47 zero17 phase29 phase91"
for t in $cases; do
    python3 -u joint_reach_capture.py "$FW" "$OBS" "$NEW" "$SHA" "$DIR/input" "$t" "$CI2994" "$DIR/$t" > "$DIR/$t.log"
done
python3 joint_reach.py "$DIR/x8" "$DIR/x19" "$DIR/x45" "$DIR/x47" "$DIR/zero17" "$DIR/phase29" "$DIR/phase91"
python3 -u joint_credit138.py "$FW" "$OBS" "$NEW" "$SHA" "$DIR/input" "$CI2994" > "$DIR/N138.log"
python3 joint_credit138.py "$DIR/N138.log"
```

Die [Aufzeichnung](joint_reach_capture.py) erfasst alle 124.563.352 Zeitpunkte, an denen RX nach der Auswahl höher priorisierter Interrupts zum Zuge kommen kann. Jede Spur enthält 256 Pakete mit 22 Bytes. Die Namen x8, x19, x45 und x47 bezeichnen die X-Position des ersten Mesh-Knotens in Millimetern. Das Anschlussprofil ist immer RF2000-X44. Alle sieben Aufzeichnungen stimmen in den von [joint_match.py](joint_match.py) verglichenen Merkmalen mit den bisherigen Läufen überein.

Die [Auswertung](joint_reach.py) trennt drei Größen in CPU-Takten.

| Folge | Höchstes beobachtetes Bytealter bei UDR | Mit variabler Paketlage bis zur ersten geänderten Auswahl | Längste Lücke plus 32, ohne Rücksicht auf die Sendefreigabe |
|---|---:|---:|---:|
| x8 | 822 | 914 | 1.068 |
| x19 | 934 | 935 | 1.070 |
| x45 | 780 | 862 | 1.090 |
| x47 | 986 | 986 | 1.070 |
| zero17 | 784 | 1.070 | 1.070 |
| phase29 | 825 | 1.001 | 1.178 |
| phase91 | 782 | 885 | 1.258 |

Ein bei leerem Empfangspuffer unmittelbar nach der linken Auswahl fertig gewordenes Byte wartet bis zur rechten Auswahl und 33 weitere Takte bis zum Registerlesen. Das ergibt bei ganzzahligen Zeitpunkten die Differenz plus 32. Für ein bereits älteres wartendes Byte ist eine eigene Rechnung nötig. Von 39.424 beobachteten Bytes sind 91 das zweite einer ohne Unterbrechung wartenden Folge. Für diese zweiten Bytes lag das höchste Alter bei 485 Takten. In 19 Fällen berührten alle drei Timer0-Dienste schon die Wartezeit des ersten Bytes. Sieben Wartezeiten enthielten einen laufenden Sendeinterrupt, davon zwei in Timer1. 21 überschnitten sich mit Timer1-Aufrufen, die auch einen Z-Schritt erzeugten. Diese Gruppen können sich überlappen.

Für variable Paketlagen darf das nächste Paket frühestens nach dem vorherigen Drahtende und der für den 127-Byte-Kredit nötigen vollständigen Bestätigung beginnen. Eine zusätzliche Hostverzögerung wird nicht vorausgesetzt. Das erste Byte ist nach 616 Takten fertig, jedes weitere nach genau 640. Die möglichen Startzeiten bilden bis zur jeweiligen Auswahl ganzzahlige Intervalle. An jeder ungenutzten Gelegenheit fällt der Teil des Intervalls weg, für den das Byte bereits gewählt worden wäre. Eine belegte Gelegenheit bleibt dem früheren Byte vorbehalten. Die Rechnung endet für eine geänderte Auswahl beim Lesen dieses Bytes. Wird eine frühere Auswahl ausgelassen, gilt die spätere Spur ebenfalls nicht mehr. 937 kleine vollständig aufgezählte Beispiele und acht absichtlich veränderte Beobachtungen prüfen die Auswertung.

- **phase91** hat die längste Lücke. Vom frühesten hypothetischen Abschluss bei 16.121.453 bis zur Auswahl bei 16.122.678 entfallen 654 Takte auf zwei Timer1-Anteile, 488 auf COMPB, 80 auf den Überlauf und drei auf das Hauptprogramm. Mindestens einer der Timer1-Aufrufe erzeugt einen Z-Schritt. Für N158 ist das erste Byte erst ab 16.135.848 möglich, also 13.170 Takte nach der Auswahl. Damit sind die 22 Takte rechnerischer Rest hier kein tatsächlich angetroffenes Empfangsfenster.
- **zero17** erlaubt einen früheren Paketbeginn. [N138](joint_credit138.py) prüft 640 Lagen nach der Bestätigung bei 14.150.848 und einem zusätzlichen Abholen bei 14.154.560. Frühester Testbeginn ist 14.154.727. Die engste Lage ist Nummer 320. Das erste Byte ist bei 14.155.663 fertig und wird bei 14.156.733 gelesen, genau wie vorausberechnet. Das lässt **210 Takte** bis 1.280. Alle 14.080 Lesezeitpunkte bestehen einschließlich der Kontrolle des vorherigen Paketendes. Fünf verfälschte Protokolle werden verworfen. SHA256 der 32-Bit-Zeitpunkte in Little-Endian-Reihenfolge ist `88f6b251e8f06ca6107e9a91b7d505e3e0d2446e2164f08c386f5301b16ad2ee`.

Alle zusätzlichen Paketreihen enden beim letzten UDR-Lesen des jeweils verschobenen oder angehängten Pakets. Über die weitere Bewegung nach dieser Abweichung treffen sie keine Aussage.

## Zusätzliches Paket nach der letzten Bestätigung

[joint_tail271.py](joint_tail271.py) verlängert zwei der obigen Abläufe um das nächste reguläre 22-Byte-Paket `N271 G1 X51.4 E3.2125 F5880`. Zuvor sind alle 256 Pakete vollständig bestätigt und die 127 Bytes Kredit wieder frei. Es gelten dieselben Eingaben wie oben.

```bash
for t in phase29 x45; do
    python3 -u joint_tail271.py "$FW" "$OBS" "$NEW" "$SHA" "$DIR/input" "$CI2994" "$t" > "$DIR/N271-$t.log"
    python3 joint_tail271.py "$DIR/N271-$t.log"
done
```

| Ablauf | Letzte Bestätigung am Draht | Host hat sie abgeholt | Frühester Testbeginn | Byte fertig in Lage 320 | Lesen in Lage 320 | Höchstalter | Kleinste Reserve |
|---|---:|---:|---:|---:|---:|---:|---:|
| phase29 | 27.545.600 | 27.552.000 | 31.849.531 | 31.850.467 | 31.851.645 | 1.178 | 102 |
| x45 | 27.369.088 | 27.376.000 | 28.965.756 | 28.966.692 | 28.967.782 | 1.090 | 190 |

Je 640 Lagen mit 22 Lesungen ergeben je 640 verschiedene Zeitreihen. Bei beiden Reihen ist das erste Byte in Lage 320 am ältesten. Die vorhergesagten Auswahlen stimmen auf den Takt genau. Alle 28.160 Lesungen liegen innerhalb der Frist. Die Auswertung weist je fünf veränderte Protokolle zurück. Die SHA256-Summen der 32-Bit-Zeitpunkte in Little-Endian-Reihenfolge lauten

- phase29 `d251ea6a66e5640d3b0c29800668fe7aad18031c176720f2b432bf8b3b345781`
- x45 `51b83696adbb836c50ef25b982e56106fc8b8e032c2d5fa09238da4f95b13f95`

Das belegt den Empfang bis zur letzten Registerlesung von N271. Die Weiterverarbeitung des Zusatzpakets und die nächste Bestätigung liegen außerhalb des Versuchs.

## Gleichzeitiger E-Puls und Abgleich der Heizungsuhr

[solo_admission.py](solo_admission.py) läuft innerhalb von `solo_pair.py`. Er trennt vier Eintrittsbedingungen. In allen Fällen wartet RX ab dem ersten Byteabschluss ununterbrochen, ohne älteres Byte. Es gilt dieselbe Pfadauswahl für Timer1 wie in [joint_prefix.py](joint_prefix.py), mit höchstens einem Timer1 im ganzen Fenster, einschließlich eines bereits laufenden. Bis zum Ende der Folge gibt es höchstens je einen COMPA, COMPB und Überlauf einschließlich laufender Dienste sowie keine weiteren Konkurrenten außer dem ausgewiesenen TX-Rest. Wo das Hauptprogramm beteiligt ist, benötigt es bis zur ersten Auswahl und nach jeder Rückkehr höchstens sechs eigene Takte.

- **top** beginnt im Hauptprogramm oder in einem dort gestarteten TX. Timer1 muss bei der ersten Auswahl nach Byteabschluss bzw. TX-Rückkehr tatsächlich ausscheiden. Hinreichend sind ein anfangs freier Timer1 ohne wartende Anforderung und die erste mögliche Timer1-Auswahl erst nach Takt 6 bzw. 96. Dann kommt zuerst ein Timer0-Dienst oder RX an die Reihe. Der spätere Timer1-Eintritt bleibt frei.
- **serving** beginnt in einem im Hauptprogramm gestarteten Timer0-Dienst. Dessen gesamte Laufzeit geht in die Rechnung ein. Vor diesem Dienst fallen keine zusätzlichen Vordergrundtakte mehr an.
- **nested** beginnt in einem Timer0-Dienst, den der laufende Timer1 an seiner ersten Öffnung angenommen hat. Wieder zählt der volle Timer0-Preis. Die Restpfade ab diesem eindeutigen Ort hat [intergate.py](intergate.py) getrennt berechnet.
- **entry** beginnt innerhalb von Timer1 vor dessen erster Öffnung. Es sind seit der Auswahl einschließlich Vektoreintritt bereits mindestens die ausgewiesenen eigenen Takte verstrichen. Es gab noch keinen eingeschobenen Dienst. Die Rechnung zieht nur diese bereits verstrichene Zeit ab.

Für den regulären E-Puls mit I = 36 gelten 233 Takte, für den Überlauf 87. Die früheren Bedingungen für den ungestörten autonomen Abstand, die Heizfreigabe und die ADC-Kanäle gelten weiter. Ein bereits laufender COMPA kann bei vollständigem Abstand frühestens nach weiteren 2.470 − 233 = 2.237 Takten erneut ausgewählt werden. Die späteste Rückkehr der 14 Fälle liegt bei 2.214. Bei korrekt fortgesetztem Raster ohne verlorene Ereignisse und höchstens 1.560 bzw. 2.880 Takten seit dem ersten COMPB- bzw. Überlaufflag entsteht auch dort kein zweiter Dienst. Ein bereits bearbeitetes Flag zählt mit.

Für die folgenden aktiven Bewegungen gilt X24 gleich null. Die ADC-Veröffentlichung synchronisiert die Heizungsuhr beim ersten Test ohne Wiederholung. Die 724 Takte erlauben Kompensation und beide Tick-Aktualisierungen ohne Tastenscan. Die 725 erlauben einen Scan bei freien Tasten ohne Kompensation und die 614 nur den ersten aktiven Heizkanal mit Innenwert 1 bis 4.091 ohne Tasten, Kompensation und Tick-Aktualisierungen. Die Pfadklasse muss für den tatsächlich anfallenden Dienst gelten.

| Eintritt | COMPB | TX | Timer1 schon vergangen | Lesen 1 | Lesen 2 | Lesen 3 | Letzte RX-Rückkehr |
|---|---:|---:|---:|---:|---:|---:|---:|
| top | 724 | 0 | – | 1.273 | 1.524 | 1.693 | 1.746 |
| top | 725 | 0 | – | 1.274 | 1.525 | 1.694 | 1.747 |
| top | 614 | 90 | – | 1.253 | 1.504 | 1.673 | 1.726 |
| serving | 724 | 0 | – | 1.267 | 1.518 | 1.687 | 1.740 |
| nested | 724 | 0 | – | 1.254 | 1.423 | 1.511 | 1.564 |
| entry | 656 | 0 | 79 | 1.279 | 1.448 | 1.536 | 1.589 |
| entry | 724 | 0 | 147 | 1.279 | 1.448 | 1.536 | 1.589 |

Beispiel für die erste Zeile mit drei Konkurrenten vor RX. Bei einem, zwei oder drei Diensten vor Timer1 kosten Hauptprogramm und Timer1 zusammen höchstens 12 + 174, 18 + 173 bzw. 24 + 172 Takte. Ohne Timer1 reichen 24. Folglich liegt das erste Lesen spätestens bei 196 + 233 + 724 + 87 + 33 = 1.273. Darf Timer1 zuerst gewinnen, wären allein für Hauptprogramm und Timer1 bis zu 6 + 349 Takte anzusetzen.

Eine zweite Rechnung geht die 210 verschiedenen Reihenfolgen mit vier RX und drei Timer0-Diensten unter den jeweiligen Eintrittsbedingungen durch. Beide Verfahren verwerfen den um einen Takt zu hohen COMPB-Preis an jeder errechneten Grenze. Für `entry` scheitert die Abschätzung auch mit einem bereits verstrichenen Takt weniger. Das zeigt die Grenze dieser Rechnung. Offen sind unter anderem der beliebig frühe Timer1-Vorrang, andere Wiedereinstiege, ein in Timer1 laufender TX sowie der Nachweis, welche Voraussetzungen nach einer Lücke wieder gelten.

## Gemessene Eintrittsbedingungen der sieben Druckläufe

[solo_cuts.py](solo_cuts.py) verwendet dieselben sieben Verzeichnisse wie `joint_reach.py`. Der Name x19 steht wie oben für die Lage des ersten Mesh-Knotens im X44-Lauf. Die zusätzlichen Zeitrechnungen laufen mit `solo_pair.py`.

```bash
python3 solo_cuts.py "$DIR/x8" "$DIR/x19" "$DIR/x45" "$DIR/x47" "$DIR/zero17" "$DIR/phase29" "$DIR/phase91"
python3 solo_pair.py "$CHECKOUT" "$OBS" "$CI2994"
```

39.333 Empfangsfolgen beginnen ohne älteres wartendes Byte. 91 davon reichen bis zum zweiten Byte. Ein am Anfang bereits zurückgekehrter Dienst zählt nicht als laufend. Eine Auswahl genau am Beginn zählt als neu. Bei Timer1 wird die früheste freie oder durch einen eingeschobenen Dienst belegte Öffnung bestimmt. Die Tabelle ordnet den **beobachteten** Beginn zu. Sie bestätigt nicht automatisch alle Pfad- und Zeitannahmen der Rechnungen.

| CPU beim ersten Byteabschluss | Folgen | Größtes Alter des ersten Bytes beim Lesen |
|---|---:|---:|
| Hauptprogramm, RX wird zuerst gewählt | 16.940 | 211 |
| Hauptprogramm, Timer1 wird zuerst gewählt | 16 | 545 |
| Hauptprogramm, COMPB wird zuerst gewählt | 1 | 370 |
| Timer0-Dienst im Hauptprogramm | 1.646 | 663 |
| TX im Hauptprogramm | 5 | 99 |
| Timer1 vor oder an der ersten Öffnung | 1.819 | 986 |
| Timer1 nach der ersten Öffnung, gerade ohne eingeschobenen Dienst | 16.989 | 934 |
| Timer0-Dienst in Timer1 | 1.915 | 746 |
| TX in Timer1 | 2 | 69 |

Bei x47, Byteindex 1.463 ab null, sind bei Ankunft 73 Takte seit der Timer1-Auswahl verstrichen. Bis zur RX-Auswahl vergehen weitere 243 eigene Timer1-Takte, 80 für den Überlauf, 145 für COMPA und 485 für COMPB. Mit 33 bis zum Lesen ergibt das die beobachteten 986 Takte. In den sieben Abläufen vergingen bei 20.163 Überläufen maximal 944 Takte vom Ereignis zur Bestätigung. Bei 80.664 COMPB-Ereignissen waren es maximal 485 bis zur Bestätigung und 563 bis zur Neuprogrammierung.

### Zwei Timer1-Aufrufe

Zehn erste Bytes erleben das Ende eines Timer1-Aufrufs und den Beginn des nächsten. Bei allen zehn wird COMPB zwischen den beiden Aufrufen ausgewählt, bei drei kommt ein Überlauf im zweiten Timer1 hinzu. Zwei der zehn überlappen mit einem Timer1-Aufruf mit Z-Schritt. Im längsten Fall x19, Index 3.395, entfallen auf den ersten Timer1-Rest 389 Takte, auf COMPB 264, auf den zweiten Timer1 vor RX 166, auf den Überlauf 80 und auf das Hauptprogramm zwei. Das Register wird nach insgesamt 934 Takten gelesen.

Die [zusätzliche Rechnung](solo_admission.py) setzt für den alten Timer1 den vollständig gesperrten Rest ab der letzten Sperre vor `correctionDeadline` mit bis zu 501 Takten an. Es gelten kurze Vordergrundabstände bis sechs Takte, höchstens ein neuer Timer1, kein TX, COMPA erst nach der ersten RX-Auswahl und die früheren Rasterbedingungen. Bei I = 36 kann der zweite autonome COMPA in einer nicht vorher beendeten Folge frühestens bei 3.110 liegen. Ohne Veröffentlichung, Heizrahmenbeginn oder Tastenaktion lässt die geprüfte Gruppe bei beliebiger X24-Anforderung bis zu 461 COMPB-Takte zu. Erste Lesung spätestens bei 1.272, letzte Rückkehr bei 2.105 für den aktiven Pfad bzw. 2.526 im Leerlauf einschließlich Z. Bei 468 ist das COMPB-Budget ausgeschöpft. Die Messung des Restes allein beweist keinen bestimmten Eintritt in die letzte Sperre.

### Laufender TX in Timer1

Die beiden Fälle in x47 beginnen bei Byteindex 40 und 41. Bei Ankunft verbleiben jeweils 34 Takte des TX. Die Rückkehrorte sind `0x31f0e` und `0x31cd8`. Nach zwei bzw. einem Takt Timer1 erfolgt die RX-Auswahl. Einschließlich der 33 Takte bis zum Registerlesen sind das **69 und 68**.

[solo_nested_tx.py](solo_nested_tx.py) verfolgt ab jedem dieser Orte die nächsten sechs erlaubten Auswahlen über alle Verzweigungen im Programm. Nach jeder Rückkehr wird zunächst ein vollständiger Timer1-Befehl ausgeführt. Auch Sprünge und Aufrufe zählen mit ihrem Preis. Die Rechnung verlangt durchgehend wartenden Empfang ohne älteres Byte, einen laufenden TX mit höchstens 90 Takten Rest und höchstens je einen neuen COMPA, COMPB und Überlauf mit 262, 793 bzw. 87 Takten. Die 793 erlauben ADC-Veröffentlichung, beide Tick-Aktualisierungen, Kompensation, Tastenscan bei freien Tasten und eine Synchronisierung ohne Wiederholung bei X24 gleich null. Die vorherigen Raster- und Eigentümerbedingungen bleiben bestehen. Die Rechnung testet zusätzlich alle 210 Dienstreihenfolgen mit festen Befehlspfaden.

| TX-Rückkehrort | Eigene Timer1-Takte bis Auswahl 1–6 | Lesungen spätestens | Letzte Rückkehr | Grenzpreis COMPB |
|---|---|---|---:|---:|
| `0x31f0e` | 2, 7, 12, 14, 16, 17 | 1.279, 1.367, 1.454 | 1.507 | 793 |
| `0x31cd8` | 1, 2, 4, 5, 8, 9 | 1.270, 1.359, 1.446 | 1.499 | 802 |

Der eine Takt in der ersten Zeile ist eine Reserve der Abschätzung. Die sieben Läufe zeigen an diesen Stellen keinen solchen gleichzeitigen Anfall aller Konkurrenten. Der Nachweis erfasst keine anderen TX-Rückkehrorte.
