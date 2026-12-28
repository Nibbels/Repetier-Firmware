# Solo X44 · RX vor dem endgültigen Timer1-Vergleich

**In einem lokalen Versuch reichen vier bedingte Öffnungen für alle untersuchten kurzen Rückkehrwege.** Bei drei Öffnungen bleiben solche Wege an drei Adressen offen. Die bisherigen Zeitgrenzen für den Vordergrund und eine neue Timer1-Auswahl werden bei einem bestandenen Weg nicht gebraucht. Der Versuch ändert das Programm und seine Zeitlage. Seine Zahlen dürfen nicht mit den [602 offenen Paaren des unveränderten Programms](solo_tx_fg_terminal.md) verrechnet werden.

## Aufbau und Aufwand

Der [Bau](solo_guard_build.py) erzeugt aus 1b16d032 temporäre Arduino-Bilder. `first` und `four` beginnen die gemeinsame Timerprogrammierung unter CLI, nach Ende der Bewegungsarbeit, bei gesperrtem Timer1 und vor dem endgültigen Lesen von TCNT1. Ist RXC0 gesetzt, folgt SEI, NOP, CLI. In der wieder aufgenommenen Ausführung wird RXC0 erneut getestet, höchstens dreimal bzw. viermal insgesamt. Bei fehlendem Byte geht es direkt mit der Timerprogrammierung weiter. Die Prüfschritte verändern weder den Empfangspuffer noch die UART-Vektoren.

Die [Messung der Abfragen](solo_guard_hits.md) zählt sechs eigene Takte ohne Treffer und 13 bei einem Treffer. Die 82 Takte RX fallen für das Byte ohnehin an. Die Zeitanteile erlauben keinen direkten Rückschluss auf die gesamten Mehrkosten des geänderten Programms. Die Bilder belegen 248.056 und 248.070 Byte Flash gegenüber 247.996. Alle drei benötigen 5.594 Byte statisches SRAM.

Zwei Vorversuche `one` und `again` betreffen nur den langsamen Vergleichspfad. Beide lassen frühe Rückgaben über den kurzen Pfad unberührt. Ein weiterer Vorversuch `three` setzt drei unabhängige Abfragen direkt in die ISR. Die normale Inventur lehnt diese Variante bei der Prüfung der sechs vorhandenen ASM-Blöcke ab. Sie scheidet aus. Die verschachtelten Tests in der gemeinsamen Timerprogrammierung bestehen die unveränderte Inventur mit 38.309 und 38.327 Timer1-Zuständen. Der bisherige Quelltextzähler für den ISR-Rumpf umfasst die neuen Abfragen in der aufgerufenen Funktion nicht. Der folgende Prüfer verfolgt sie ausdrücklich im verknüpften Code.

## Zeitrechnung vom TX bis zur ersten Empfangslücke

Zeit null ist die Auswahl des verschachtelten TX. Das erste Byte endet während dieses TX, es gibt keinen älteren Rückstand. Bei TX-RETI ist RXC0 bereits sichtbar. RX und sein Interrupt bleiben aktiv. Neue Byteenden folgen im Abstand von mindestens 640 Takten. Die Rechnung verwendet zunächst das erste Byteende bei null und den dichtesten Folgestrom bis zur ersten Lücke. COMPB und der Timer0-Überlauf sind frühestens bei 1.532 auswählbar. Andere Störer bleiben wie bei der [bisherigen Phasenrechnung](solo_tx_phase.md) außerhalb der betrachteten Klasse. Das gilt auch für Fehler beim Empfang. Die Bedingungen für den gültigen Stack, Objekte und indirekte Zugriffe müssen für eine Übernahme am neuen Bild abgesichert werden.

Die [Vektorprüfung](solo_guard_vectors.py) liest das ELF für jedes Bild neu. Ab Interruptannahme einschließlich RETI gelten höchstens 248 Takte für COMPA, 85 für den Überlauf, 82 für RX und 84 für TX. RX liest UDR0 nach 33 Takten. Ein neuer TX kann vor der ersten Empfangslücke kein bereits wartendes RX verdrängen. Beim positiven Test bleibt RXC0 bis zum Auswahlpunkt gesetzt. Eine Verdrängung durch COMPA verbraucht eine Öffnung.

Die [Pfadprüfung](solo_guard_paths.py) betrachtet alle 21.297 möglichen Fortsetzungskontexte an 4.031 Befehlsadressen vor den neuen Tests. Bei mehreren Wegen zum selben Befehl bleiben die Auswahlzeiten eines einzelnen Wegs zusammen. Die früheste Lücke ist erreicht, sobald nach dem n-ten RX-Dienst dessen Ende strikt vor dem nächsten Byteende liegt. Die n-te Lesung muss strikt vor dem übernächsten Byteende liegen. Die Rechnung endet spätestens bei der fünften Auswahl oder der Timer1-Rückkehr. Jede noch offene Folge bleibt unentschieden. Eine zweite Auswertung prüft dieselben Grenzen über alle festen Positionen der COMPA-Dienste.

| Bedingung für COMPA | Offene Stellen bei drei Tests | Davon kurze Wege | Offene Stellen bei vier Tests | Davon kurze Wege |
|---|---:|---:|---:|---:|
| Höchstens einmal | 15 | 2 | 15 | 0 |
| Höchstens zweimal, unabhängig von Freigaben | 101 | 15 | 95 | 4 |
| Zweites Mal nur bei möglicher erneuter Freigabe | 21 | 3 | 21 | 0 |

Kurze Wege haben vor den Abfragen höchstens zwei garantierte Auswahlpunkte nach TX. Der letzte Fall setzt voraus, dass der autonome E-Dienst vor dem Ende der untersuchten Folge keine weitere Auswahl auslöst und nur ein erneutes Aktivieren durch Timer1 eine zweite erlaubt. Eine mögliche direkte Freigabe im betrachteten Abschnitt reicht aus, um beide Dienste in beliebiger Lage einzusetzen. Die zwei Schreibstellen für die Interruptmaske werden am Bild geprüft. Ein dritter Dienst ist in diesem Modell ausgeschlossen.

Bei vier Tests liegen die drei Lesungen auf den kurzen Wegen der letzten Zeile spätestens bei 1.161, 1.250 und 1.339 Takten. Das letzte RX-Ende liegt spätestens bei 1.388. Andere Wege von denselben Adressen können offen bleiben, etwa bei 0x268a2, 0x268a4 und 0x268b6. In beiden Bildern fehlen über alle Wege weiterhin 21 Adressen.

## Laufende Queue im Versuch mit vier Tests

Die [Zusatzprüfung](solo_guard_queue.py) bindet die sieben Verzweigungen der laufenden Queue an das neue Bild. Direktbewegung, Stoppen, Pausieren und eine leere Queue an der geprüften Abfrage sind ausgeschlossen. Die besondere Öffnung bei 0x268b6 hat ein aktives, gesetztes COMPA-Flag, sodass TX dort nicht gewinnen kann. Es bleiben 17.757 Kontexte an 2.653 möglichen TX-Stellen. Die 13 Freigabekontexte erlauben nur ein Paar aufeinanderfolgender Freigaben innerhalb von fünf Auswahlen, ohne Auswahl zwischen den beiden. Unter der genannten autonomen E-Bedingung genügt die Rechnung mit höchstens zwei COMPA-Diensten.

Bei 2.646 Stellen gilt der Nachweis ohne weitere Wartezeit. Für die sieben übrigen reichen folgende Bedingungen ab TX-Auswahl. Das erste Byte muss weiterhin bis zum tatsächlichen TX-RETI fertig sein.

| Adresse | Erstes Byteende frühestens | Erste COMPA-Auswahl frühestens |
|---|---:|---:|
| 0x268a4 | 0 | 260 |
| 0x26cfa | 0 | 86 |
| 0x26cfc | 0 | 341 |
| 0x30d7e, 0x30d82, 0x30d86 | 0 | 87 |
| 0x30d8a | 16 | 1.439 |

Für den letzten Fall beträgt die erste eigene Zeit bis zur Auswahl auf einem Weg 1.178 Takte. Zusammen mit 84 für TX und 33 bis UDR0 entstehen 1.295. Bei einem Byteende bei +15 ist das exakt die ausgeschlossene Gleichheit mit der 1.280-Takt-Frist. Die Gegenprobe scheitert selbst ohne frühes COMPA. Bei +16 und der angegebenen COMPA-Grenze sind alle Folgen dieses Tests abgedeckt. Der Prüfer testet für jede Zeile auch die um einen Takt frühere COMPA-Auswahl. Die Grenzen gelten für die verwendete Abschätzung. Die tatsächliche Erreichbarkeit dieser Zeitlagen bleibt offen.

## Vier vollständige Verläufe je Bild

Der [unveränderte Datenstrom](solo_guard_run.py) bis M400 und M114 durchläuft vier Sendepausen. Der [Prüfer](solo_guard_check.py) verlangt die vollständigen Protokolle mit unveränderter Nachschubregel, beiden geschützten Entscheidungen und dem richtigen Endzustand. Die 5.734 Bytes, 9.174 X-Anstiege, Z-Endposition 254 und E-Saldo 896 stimmen in jedem Lauf. Alle sieben Gegenproben der Schätzung und zehn der E-Prüfung greifen je Lauf.

| Bild | X ohne Pause in mm/s | X bei 275 ms in mm/s | X-Abstände N238 und N239 in Takten | E rückwärts bei 275 ms | Außerhalb IRQ bei 275 ms |
|---|---:|---:|---|---:|---:|
| Referenz | 30,468 | 28,811 | 49.214 und 49.214 | 20 | 15.276.366 |
| first | 30,398 | 28,748 | 48.977 und 49.420 | 19 | 15.220.828 |
| four | 30,355 | 28,706 | 48.897 und 49.668 | 19 | 15.226.569 |

Die zwei Halte bei 275 ms und die Entleerung bei 500 ms bleiben erhalten. Die längsten beobachteten ersten RX-Latenzen betragen 871 bzw. 842 Takte. In den acht Fahrten gewinnt RX an jeder tatsächlich genutzten Öffnung sofort. Die dritte und vierte Abfrage werden nie erreicht. Sie haben in diesen Fahrten keinen nachgewiesenen Zusatznutzen. Für eine Produktionsänderung fehlen insbesondere die übrigen Timerphasen, die Zulässigkeit der realen E-Zeitlagen, die gemeinsame Antwortzeit der Bewegung und die unabhängige Gegenprüfung des geänderten Programms. Die aktuelle Firmware bleibt unverändert. `releaseProof=False`.

## Wiederholung

Die [lokalen Eingaben](solo_margin.md#wiederholung) verwenden und OBJDUMP als absolute Umgebungsvariable exportieren. Die separate [Zählung](solo_guard_hits.md) ist eine Alternative zum Erzeugen der vier Verläufe und prüft auf identische Bytes.

```sh
set -eu
export SOURCE_DATE_EPOCH=1798372800
export OBJDUMP
python3 -B "$R/solo_booking.py" "$CURRENT" 2995.zip >"$g/booking.json"
for v in first four
do
    python3 -B "$R/solo_guard_build.py" "$CURRENT" "$CLI" "$g/$v" "$v"
    pypy3 -B "$R/solo_guard_run.py" "$FW" "$NEW" "$BOOT" "$OBJDUMP" "$g/$v" "$g/$v-run"
    python3 -B "$R/solo_guard_check.py" "$OBJDUMP" "$g/$v" "$g/$v-run" "$g/booking.json"
done
python3 -B "$R/solo_guard_paths.py" "$CURRENT" "$g/first"
python3 -B "$R/solo_guard_queue.py" "$CURRENT" "$g/four"
```
