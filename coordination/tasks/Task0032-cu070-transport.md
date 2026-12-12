# Task0032 — CU070 U1/U6: verwaister Formatstatus und ASCII-Report

## Stand — 12.12.2026

**U1/U6 sind auf Main `5ce2dcd4bb47d3b40bd28add8c94e05725445b3d` integriert und innerhalb der bestehenden Entwicklungsgates exakt qualifiziert.** Die Arbeit begann als isolierter lokaler Kandidat auf `a4d788e1d126fe468ca406121370bbd13c2e82eb`, ausschließlich für die ausdrücklich übergebenen Befunde U1/U6. Quellreview, gezielte Hostprüfungen und unabhängige Review sind abgeschlossen. Die [gemeinsame Integrationsakte](Task0032-cu070-integration.md) bindet Canonical #2817/Native #1253/Supplemental #1773, die tatsächlichen Archive, Quellen, vier Images und den endgültigen unabhängigen Paarvergleich.

## Disposition und unveränderter Vertrag

`GCode::params2` ist privat, sein einziger Friend ist `GCodeInput`; `setFormatError()` hat keinen Produktionsaufrufer. ASCII setzt das Wort zunächst auf null und danach ausschließlich Extensionbits 0–10. V1 setzt es auf null. V2 weist `reservedExtensionFields == 0xf800` vor erfolgreichem Parse zurück; ein fehlgeschlagener Parse wird nicht publiziert. Deshalb haben die beiden `hasFormatError()`-Abfragen keinen zulässigen Erzeuger.

Der Kandidat entfernt diese API und Statusbenennung gemeinsam mit `ReceiveSession::formatErrors`, `oldErrors`, Reset-/Restore-/Zählpfaden und `Com::tFormatError`. Das vorhandene `params2`, alle Extension-Präsenzbits, Wirewerte und Reserviertmasken bleiben. `BinaryFrame::size()` zählt weiterhin auch reservierte Payloadbits, damit vollständige ungültige Frames konsumiert und verworfen werden. Preview-, ResendEnvelope- und Parserprüfungen bleiben unverändert.

`reportCorruptCommand()` wird ausschließlich aus dem ASCII-Prüfsummenfehlerpfad aufgerufen. Der Decoder erreicht ihn mit `frame.binary == false`; die Ausgabe pumpt keinen neuen Eingabeframe. Nur der unerreichbare Binärzweig und dessen GCode-Parameter entfallen. ASCII-Ausgabebytes und CRLF bleiben erhalten. `GCode::printCommand()` bleibt wegen des produktiven Unknown-command-Verbrauchers unverändert. Rohumschlag, Sequenz, ACK/Resend, Host-/Loss-Gates, Zeilenrollback und Freigabe geliehenen Texts behalten ihren bisherigen Vertrag.

## Aktuelle Beobachter und Quellenbindung

`command_foreground.py` erwartet den verkleinerten ReceiveSession-Typ mit **18 Byte** und unveränderten Offsets 0/4/8/12/16/17. Der abschließende Report liest Offset 18 nicht mehr. Die vier tatsächlichen 5ce-DWARF-Definitionen und die vier gelinkten `serialReceive`-Objekte wurden unabhängig auf genau diese 18 Byte und sechs verbliebenen Member geprüft. GCode/FIFO/ReceiveFrame werden nicht umgebaut.

Nur diese aktuellen Quellspannen wurden nach der obigen semantischen Prüfung neu gebunden:

| Spanne | Neuer SHA256 |
|---|---|
| `GCodeFields.h`, Namespace bis EOF; ACK- und Queueprüfung | `d9b08265e138b83aaf30ddd6affea9ed0a7e96a424bc3dcbad6345fbd3bba4e5` |
| `GCodeInput.cpp`, `checkAndPushCommand` bis `peekCurrentCommand` | `dab8458cbfb2fdd4ea2c82633f63efbee41928e00efb51521e6a2bb0fb1f6a8a` |
| `GCodeInput.cpp`, `readFrame`/`processFrame` bis `serviceTransportTx` | `87b0d4819af3f173aa73fd11e7cfb3438e0b80ace617f5a4e129f0462a13214e` |

Der unabhängige erwartete GCodeFields-Hash in `tests/task0032-source-spans.py` ist entsprechend migriert; seine Assertion und alle Mutationskontrollen bleiben bestehen. Sämtliche anderen Pins, insbesondere Timer-, Executor-, Queue- und Geometrieverträge, bleiben unverändert. Alte Captureberichte werden nicht mit dem neuen Observer als neue Läufe ausgegeben; spätere Captures benötigen passende tatsächliche Images und Producer.

Die historischen `current-resend-*`-Generatoren/Fixtures bleiben auf ihrem P0 `c31b4d391cc4d2b9cca9ab3f8e236bed805716d9`; `resend-frame-preflight.py` und `resend-stream-preflight.py` auf `4ca16f6e09f8c4d7a8691de34281bee95605c578`. Deren alte Formatstatusassertionen sind historische Reproduktionsinputs. Der Stream-Generator ist zusätzlich als unveränderlicher Blob im Communication-Test gebunden. Keine dieser Quellen oder der alten Loss-Gate-/Transport-Notizen wurde umgeschrieben.

## Tatsächlich geprüfte Verhaltensgrenzen

Der vollständige aktuelle Serial-Replay bestand mit den neuen Verhaltensassertionen zuerst auf den unveränderten Produktionsquellen und danach auf dem Kandidaten. Beide vollständigen Ausgaben sind bytegleich: 7.561 Byte, SHA256 `0fcc3895de6b02f9414d6ce0c57be7b364697782ce3dc62666635e30ddad233f`. Syntax-, Checksum-, Sequenz-, ACK-/Resend-, Loss-, Thermal- und Prioritätstests sowie sechs kompilierte Emergency-Prefix-Mutanten bleiben aktiv.

Die ergänzten Kontrollen prüfen drei konkrete Grenzen:

- Ein unnummerierter falscher ASCII-Checksum erzeugt dieselbe vollständige `Wrong checksum`-/`Corrupted:`-Ausgabe, keinen ACK oder Queueeintrag und anschließend die bisherige unreplayable Terminalreaktion. Dadurch wird der tatsächliche Report erreicht, nicht nur die frühere nummerierte Envelope-Abweisung.
- Im binären Waiting-Zustand werden vier korrekt gechecksummte erwartete Frames für jedes reservierte Bit 11–15 abgewiesen. Sequenz, Textbesitz, Queue, Antworten und Requestzähler bleiben erhalten; die anschließenden echten erwarteten Frames schließen Recovery regulär ab. Die vorhandene Healthy-Abweisung aller fünf Bits und erschöpfende Framingprüfung beider Wörter bleiben bestehen.
- Der G1-Report akzeptiert einen fremden Wert `0xa5` unmittelbar hinter ReceiveSession. Eine separate lokale Negativkontrolle mit dem ursprünglichen Report scheitert genau an dessen veraltetem Zugriff auf Offset 18.

Weitere gezielt bestandene bestehende Tests: `task0032-g1-manifest.py`, `task0032-overcredit-observer.py`, `task0032-g1-heterogeneous.py`, `communication-format.py`, `cu034-dispatch-contract.py`, `cu040-uart-capacity.py` und `task0032-source-spans.py`. CU034 deckt fünf Board-/X45-Konfigurationen einschließlich echter Unknown-command-Ausgabe ab; Source-Spans behält 21 ACK-Pins, EOF-/Feld-/Host-Fence-Prüfungen und alle elf Prefix-Mutationen. Die heterogenen Hostkontrollen sind kein Firmware-Capture. `git diff --check` ist sauber.

## Tatsächliche Imageabnahme und Ressourcengrenze

Quellseitig entfallen ein `uint8_t`-Zustandsfeld, dessen lokaler Snapshot und obsolete Kontroll-/Textpfade. Die tatsächliche AVR-Struktur schrumpft auf allen vier Boards von 19 auf 18 Byte. Der globale SRAM-Saldo der gesamten Integration ist dagegen −2/0/0/−2 Byte für RF1000/RF2000/RF2000v2/X44. Er darf nicht mit dem einzelnen Strukturfeld gleichgesetzt werden. Ebenso begründen die entfernte 13-Byte-Zeichenfolge und Quellzweige keine isolierte Flash-, Stack- oder Zyklusersparnis. Die gemessenen gesamten Flashersparnisse von 1542/1238/1238/1218 Byte gegen 769 umfassen sämtliche integrierten Änderungen.

Die tatsächlichen neuen Canonical-/Native-/Supplemental-Läufe, vollständigen Quell-/Imagebindungen, vier CMake-Paare, Recoveryprüfungen und endgültigen Paarvergleiche sind bestanden. Die aktive Linked-Transport-/Motion-Suite verwendet die neuen Images und den passenden 18-Byte-Beobachter. Der tatsächliche CI-Serial-Log hat dieselben 7561 Byte und denselben SHA256 wie beide lokalen Referenzen oben; keine alte Laufzeit oder Imageidentität wurde allein wegen gleicher Protokollsemantik übertragen. Die [Integrationsakte](Task0032-cu070-integration.md) hält tatsächliche globale Ressourcen-/Stack-/IRQ-Deltas und deren begrenzte Aussage fest. Allgemeine 0032-/P0-/Hardware-/Releasepflichten bleiben offen; keine Hardwareausführung oder Flashfreigabe.
