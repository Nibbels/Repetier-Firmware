# Solo X44 · E-Freigabe im Vordergrund bis zum letzten G1

**Bei belegter Queue kann der reguläre Vordergrund COMPA nicht neu freigeben.** Auch die tatsächliche Freigabe durch M400 unmittelbar nach dem normalen letzten G1 ist für die warme ADC-Rechnung abgedeckt. Im neuen Fall bleiben mindestens **104 CPU-Takte** bis zur nächsten ADC-Abfrage. Über alle bisherigen und neuen Fälle zusammen bleibt die kleinste Reserve bei **10 Takten**.

Es gelten die [Bedingungen für beliebige Probenzähler](solo_adc_phase_free.md), insbesondere 64 abgeschlossene warme COMPB-Dienste als Vorlauf, das laufende Raster, das feste E-Intervall 36 und die geprüften Timer1-Entscheidungen für planare Queue-Fahrt. Die bisherige Annahme über E-Neufreigaben durch den Vordergrund wird im Folgenden ersetzt. Fremde Zugriffe, Neustart, Sperren, Abschaltungen und die ausgeschlossenen Fehlerübergänge bleiben außen vor. Die Bedingungen gelten für ganze betroffene Transaktionen, auch wenn deren Eintritt vor dem B-Flag lag.

## Wer tatsächlich freigeben kann

Der [Prüfer](solo_adc_rearm.py) untersucht alle 107.545 Vordergrundzustände aus #2995 einschließlich der 60 vollständig maskierten Aufrufkontexte. Der einzige reguläre Schreibzugriff, der OCIE0A setzen kann, steht bei `0x2ee72`. Die übrigen direkten TIMSK0-Schreibstellen gehören zur Initialisierung, zum Reset oder löschen das Bit. Der Prüfer verfolgt beide Kontexte der Schreibstelle durch die im Zeitgraphen zusammengefassten Aufrufe bis zu diesen acht Aufrufkontexten an sechs Adressen.

| Aufruf | Wann er infrage kommt |
|---|---|
| `0xa998` | `Extruder::applyCurrentSettings` ändert das physische E-Intervall. Gleichheit überspringt bei `0xa974` die Änderung samt Neustart. |
| `0x13af8` | `PrintPause::finishExtrusion` oder die in `moveWhile` eingebundene Schleife wartet in der passenden Pausephase ohne Direktfahrt und ohne Panel-Jog. |
| `0x1d58e` | `PrintPause::dispatchPendingMotion` bearbeitet manuelle Extrusion während Pause oder Standby. |
| `0x274b8` | `Printer::finishPrintStop` hat die Stoppbremsung positiv geprüft, die Bewegung steht, Direktfahrt ist aus und die E-Ausgabe ist nicht gesperrt. |
| `0x282cc` | Der Abschlussrückzug in `PrintJob::servicePendingOutput` oder `runCompletion` wartet innerhalb seiner Frist ohne aktive Direktfahrt. |
| `0xa046` | `Commands::waitForMotion` wartet auf alle Ausgänge. Dazu gehört der M400-Aufruf bei `0xb34e`. |

Im regulären Betrieb ohne Kalibrierungswechsel, Pause, Druckstopp und Abschlussrückzug bleibt nur der letzte Aufruf. Er ist auch für andere Befehle mit `MotionWait::AllOutputs` relevant. Der eindeutige Vorgängerpfad ab CLI bei `0x9fe0` verlangt gleichzeitig den Queue-Zähler null beim Lesen von `0x168f` bei `0x9fe6`, ein falsches Ergebnis von `needsCMPwait`, den Wartemodus 1, keine Pause und keine Direktfahrt. Bis `0xa046` bleibt I gelöscht. Eine belegte Queue am zugehörigen Test oder der Modus `QueueAndZ` genügt zum Ausschluss. Eine frühere Momentaufnahme am B-Flag genügt dafür allein nicht.

Der Aufruf von `drain` garantiert noch keine Freigabe. Die Routine baut den Vorhalt ab und prüft den Rest. `startTimer` verlangt einen offenen Saldo, keine Sperre, ein positives Intervall, fehlerfreie Freigaben und eine zulässige Richtung. Beide Versuche liegen im selben maskierten Abschnitt. Nach einer ersten erfolgreichen Freigabe überspringt der zweite Test bei `0x2eed4` bis `0x2eeda` den zweiten Start. Zwischen beiden kann kein COMPA eintreten.

## Wenn die Queue gerade leer wird

Für eine Freigabe bei `0xa046` gibt es zwei zusätzlich nachgewiesene Fälle.

1. Ab dem B-Flag läuft kein alter Timer1 nach seiner ersten Öffnung. Ein neu eintretender regulärer Timer1 erreicht die ersten drei Öffnungen innerhalb von 206 Takten. Eine bereits angeschnittene maskierte Vordergrundtransaktion wird vollständig berechnet.
2. Der bereits geöffnete Timer1 kehrt vor der Freigabe zurück und durchläuft in **diesem Aufruf** den stationären Abschluss von `finishQueuedSegment` bei `0x2d0aa`. Die Bedingung darf schon vor dem Flag erfüllt worden sein. Das ist der reguläre letzte G1 mit Rückgabewert 1.000. Ein beliebiger leerer Queue-Zähler beweist diesen Fall nicht.

Alle Rückwege vom Aufruf bei `0x2d0aa` laden ab `0x2d108` den Wert 1.000 in r22 bis r25. Bis zum Vergleich bei `0xe8f4` werden nur andere Register wiederhergestellt. Da 1.000 kleiner als 3.000 ist, führt dieser Test stets zu `0xe8f8`. Der Prüfer hält sämtliche Vorgänger und die mit dieser Kante vereinbaren Nachfolger im Graphen, auch bei einem Anschnitt mitten im Epilog. Über 4.689 Zustände kosten die Rückwege bis RETI höchstens 277 Takte ohne weitere verdrängte Öffnung und 282 mit einer.

Nach der [Timer1-Prüfung](solo_adc_grid.md) kann kein alter Timer1 auf einem solchen Rückweg seit dem Anschnitt selbst COMPA freigeben, sogar bei zwei verdrängten Öffnungen. Somit kann bis zur ersten Freigabe im Vordergrund höchstens ein COMPA vorliegen. Ein zweites ist danach erlaubt. Bis zu einem hypothetischen dritten COMPA können vor und nach `0xa046` zusammen höchstens der angeschnittene oder fortgesetzte Vordergrundbefehl und die Fortsetzungen nach den beiden COMPA offen ausgeführt werden. Ein neuer Timer1 kann seine ersten drei Öffnungen dabei nicht überwinden. Der Prüfer gewährt **jeder Seite separat vier** offene Befehle und alle gesperrten Abschnitte. Er findet keinen weiteren möglichen Freigabeaufruf. Für die linke Seite fallen höchstens 163 Takte an, für den Aufruf samt rechter Seite 341. Die vollen Kosten maskierter Aufrufe und EEPROM-Zuschläge sind enthalten.

| Ab B-Flag | Auswahl B spätestens | Ende B bei höchstens 850 Takten | Reserve bis 2.529 |
|---|---:|---:|---:|
| Ohne alten Timer1 | 1.293 | 2.143 | 386 |
| Mit stationärem Abschluss | 1.575 | 2.425 | 104 |

Die erste Zeile berechnet 111 + 2 × 236 + 206 + 163 + 341 Takte. Die zweite addiert 282. Selbst 1.575 + 236 bleibt unter dem autonomen Mindestabstand 2.470. Damit kann bis zum ersten denkbaren Verstoß gegen die Wartegrenze kein weiteres autonomes COMPA eintreten. Ohne tatsächliche Neufreigabe oder bei weiterlaufendem alten Timer1 gilt die bisherige Rechnung.

Der Nachweis gilt für die beschriebene Übergabe. Weitere Timer1-Aufrufe einer leeren Queue, Sonderaufträge, eine vollständige M400-Laufzeit und eine durchgehende UART-Garantie folgen daraus nicht. Nach [solo_adc_phase_free.py](solo_adc_phase_free.py) den Prüfer wie [solo_adc_queue.py](solo_adc_queue.py) mit den beiden Argumenten Firmware-Checkout und vollständiges CI-Archiv #2995 ausführen. `releaseProof=False`.
