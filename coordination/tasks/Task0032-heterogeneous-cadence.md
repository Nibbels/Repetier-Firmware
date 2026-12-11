# Task0032: heterogene Mehrschrittkadenz

## Wiedereinstieg

1. **Ziel und offene Abnahme:** Eine vorab festgelegte Kette aus drei echten X+F-G1 mit 64, 128 und 256 Primärschritten vollständig prüfen: unabhängiges Slot-Soll, tatsächliche Energie und Periodennutzung, Timer1-Commit und physische X-Flanken. Mindestens ein ungleicher, tatsächlich zugelassener Übergang und Cruise ohne neuen Periodenstore müssen enthalten sein. Noch kein Linked-Nachweis dieses Falls.
2. **Qualifizierte Grundlage:** Main `1418a5f907adb07aa5b5a83716f653d4d9579b04`, Canonical #2778 / `48722765330`, Native #1214 / `48722765414`, Supplemental #1734 / `48722765395`. Vollständige Abnahme in [Throughput-Fortsetzung](Task0032-throughput-next.md#exakter-main-1418--abgenommen). Der gemeinsame Timer-Consumer auf `d1626aad677570e2461d8cbf3c0746da79ab808b` befindet sich separat in exakter Main-Qualifizierung; dessen Abnahme wird nicht vorweggenommen.
3. **Gesicherte Vorbereitung:** Auf Basis `d1626aad` wurden ausschließlich die vorhandenen G1-Manifest-/Foreground-Testwerkzeuge und ihr Hosttest um optionales F und einen unabhängig deklarierten Feedverlauf ergänzt. Ein gezielter Hostlauf bestand beim ersten Versuch. Keine Produktionsänderung, kein Firmware-Capture, keine Main-Abnahme dieses Zwischenstands.
4. **Nächster Schritt und Zuständigkeit:** Task0032/0039 sichert diesen Werkzeugstand separat. Danach gemeinsame Integer-Orakellogik und einen expliziten Mehrschritt-Consumer vorbereiten, vorhandene Timerarithmetik weiterverwenden und erst nach deren Review und abgeschlossener laufender Main-Welle einen neuen endlichen Fall erfassen. Keine parallele Produktionszuständigkeit, keine Änderung von Task0044.

## Bereits geprüfter F-Vertrag

X/Y/Z/E bleiben die vier Geometrieachsen. F besitzt ausdrücklich Bit `0x0100`, folgt im Binary-V2-Drahtformat auf die vorhandenen XYZ/E-Felder und liegt im tatsächlichen 45-Byte-GCode bei Offset 26. Der feste, unabhängig kodierte Anker N1/G1/X1/F1200 lautet `8d110000010001000000803f000096443b9f` und ist 18 Bytes lang. Der DWARF-Vertrag des vorhandenen Foreground-Werkzeugs bindet den F-Offset zusätzlich.

Die externe Erwartungsliste enthält bei veränderlichem Feed pro Zeile `feedrateBeforeHex` und `feedrateAfterHex`: jeweils vier Little-Endian-Binary32-Bytes als acht kanonische Hexzeichen. Das Werkzeug kopiert und versiegelt die vollständige kontinuierliche Folge vor Ausführung. Positive F-Skalierung wird nicht aus dem beobachteten SRAM nachgerechnet. Erster Eintritt, jeder tatsächliche Execute-Eintritt und jede Rückkehr müssen mit dem deklarierten Zustand übereinstimmen. Modes und Multiplier bleiben konstant; der anfängliche Modalzustand wird nicht überschrieben.

Fehlendes oder nichtpositives F verlangt unveränderte Feedbytes. Fehlendes F darf alte, nicht gültige F-Slotbytes im FIFO stehenlassen. Achsen-NoMotion mit F kann den Feed ändern und muss ohne Bewegungsaktivität bleiben. F-only bleibt ausdrücklich außerhalb dieses Linked-Manifestdomains, da es keinen prepareQueueMove-/logicalCommit-Pfad durchläuft. Der gemeinsame Reporter akzeptiert einen optionalen erwarteten Endmodalzustand; ohne diesen Zusatz behält er seinen strengen bisherigen Default. Alte Manifeste ohne F und ohne Feedvorgaben behalten ihre Berichtform und konstanten Modalprüfungen.

Der erste und einzige lokale Lauf von `tests/task0032-g1-manifest.py` bestand: bestehende 90 Binary32-/Maskenfälle, 30 FIFO-Dekodierungen und 11 Rücksprungmutanten sowie bisherige NoMotion-/Unveränderlichkeits-/Korruptionskontrollen; zusätzlich feste 18-Byte-/XYZEF-Anker, 8 FIFO-Dekodierungen, 4 deklarierte Feedrückgaben einschließlich 2 NoMotion-Fällen und 44 gezielte Ablehnungen. Das ist eine lokale Teilprüfung, kein Ersatz für exakte CI oder gelinkte Ausführung.

Die anschließende unabhängige Quellreview fand keinen konkreten Fehler. Sie bestätigte die drei Postimage-Hashes, den unveränderlich kopierten Sollverlauf, den bisherigen Reporterdefault und die unveränderten ASTs sämtlicher alter Manifest-Testfunktionen nach Abzug ausschließlich des zusätzlichen Aufrufs der neuen Feedkontrollen. Der vorhandene Erstlauf wurde nur gelesen; keine Wiederholung oder zusätzliche Firmwareausführung.

| Gepflegter Quellpfad | SHA-256 dieses Werkzeugzwischenstands |
|---|---|
| `tools/task0032/g1_manifest.py` | `a5db44e1740d33c1743ec1a66c426bc67b3ca7932167dbc1830d53c71d0a9fdb` |
| `tools/task0032/command_foreground.py` | `6ad634782449d44222b09cfb2387cfc69ca147a472a2d7313fbf9655e428d0a9` |
| `tests/task0032-g1-manifest.py` | `5b2e9630f82bd2abe96e3438ecb1d60afd55c46ee1388f64a3850962f69871d0` |

Privater Erstlauf: `multi-review/heterogeneous-cadence-next/f-tools-host-first.log`, 556 B, SHA-256 `32e0aad8e317e779d093cec05193d332edddeec0e382801e8d7c4b8781ed6d13`. Kompakte Übergabe: `f-tools-implementation.json`, 5100 B, SHA-256 `11ce4b0bb9d875fefd7c473bb3d7e60059323a0ec7382ca128482cb9a72a33c7`. Diese Diagnosebelege bleiben außerhalb von Git; gepflegte Quellen und dieser kompakte Vertrag sind der wiederaufnehmbare Stand.

## Vor Ausführung festgelegter nächster Fall

Die vorhandene warme Vorbedingung bleibt unverändert: drei vorbereitete X-Profile mit je 144 Schritten, Maximum 5000, Beschleunigung 228570, festen Endpunkten 0/1000/1000/0 und Joinflags 7. Anfang XYZ=(1000,1000,1000), Prefix-Endpunkt=(1432,1000,1000). Das ist weiterhin deklarierte Vorgeschichte ohne gemessenen Host-Zulassungsnachweis. Eine zusätzliche Kaltstart-/Warmup-Abnahme ist nicht Bestandteil dieser Aufgabe.

| Generation | X absolut, Binary32-Bits | X-Schritte | F mm/min | Feed danach mm/s | unabhängiges Maximum |
|---|---|---:|---:|---:|---:|
| 1 | `0x411d14bb` | 64 | 1200 | 20 | 3047 |
| 2 | `0x412a8564` | 128 | 660 | 11 | 1676 |
| 3 | `0x414566b7` | 256 | 900 | 15 | 2285 |

Genau drei nummerierte 18-Byte-X+F-Kommandos, Endpunkte 1496/1624/1880 Schritte, Feedfolge 10→20→11→15 mm/s. Credit 127, Wirebeginn 65536, Frameperiode 14400 Takte, Empfangsdelay 640; festgelegter Drainhorizont 620 ms, Scope 690 ms und sechs Thermalpasses. Stabile Modes, Multiplier 100, Scale 0; kein E-/CMP-Auftrag, kein Stop/Pause/Fault/Kalibrierungswechsel. Nach einem Ergebnis keine Ankunftsphase oder Fallmenge nachjustieren.

Die drei unabhängig binär gerundeten Segmentzeiten liegen über 250000 Takten; Short-Queue-Pacing ist deshalb bei jedem Count inaktiv. Die Geometrie-Wurzelargumente sind `0x3e34a2c7`, `0x3f34a2c7`, `0x4034a2c7`; durch rationale Nachbar-Mittelpunkte eindeutig gerundete Ausgänge sind `0x3ed70a95`, `0x3f570a95`, `0x3fd70a95`. Vorhandene unveränderliche Publikationsbytes müssen diese Werte bestätigen; der bisherige Einpunkt-Wurzelbeleg deckt die drei neuen Eingänge nicht ab.

Beide freigegebenen Paare besitzen die getrennt ganzzahlig projizierten Endpunkte 1676→1675 und 1675→1676. Tatsächliche Lookahead-Reads und vollständige Tailtransaktionen entscheiden über Zulassung oder Count<3-Schutz. Alle vier Kombinationen sind vorher unabhängig abzuleiten; Schutzfälle dürfen nicht als kontinuierliche Übergänge ausgegeben werden. Mindestens ein ungleicher freigegebener Übergang bleibt erforderliche Abdeckung. Alle drei Publikationen und Tailabschlüsse müssen vor der ersten Zielaktivierung liegen.

Bei beiden zugelassenen Paaren ergeben sich unabhängig 448 logische Slots, 71 Periodenstores und 377 Wiederverwendungen ohne Store, bei genau einem geschützten Paar 77/371, bei beiden 83/365. Diese Zahlen sind Sollwerte, keine gemessenen Ergebnisse. Storefreiheit folgt aus dem vorher festgelegten Energie-/Cache-/Horizon-Vertrag, nicht allein aus gleichen Periodenbytes. Die Periode eines neuen logischen Arms muss auch ohne Store gegen tatsächlichen Energiezustand, Queue-Rückgabe und Timer-Commit gebunden werden.

## Umsetzung und Abnahmegrenze

Vorhandene `fixed_profile_slots`-Mathematik für explizite Segmentparameter teilen, keine zweite Energieengine und keinen Planner nachbauen. Der aktuelle Ein-Schritt-Consumer behält seine ausdrückliche Domain. Ein neuer, expliziter Slotvertrag identifiziert Arme durch Generation und Ordinal; gemeinsame Roh-Timerprüfung bindet TCNT-Latches, Queue-ABI-Rückgabe, OCR-Stores, Rest und Compare-Epoch. Für einen weiteren Slot desselben Owners gilt ebenfalls N=P+alter Anker. Der beobachtete Queue-Rückkehrpunkt belegt die verfügbare Anforderung, nicht einen erfundenen Store- oder Helperzeitpunkt. Bestehende Rohdaten reichen voraussichtlich ohne neuen Hook.

Alle 448 Slots und 447 inneren Ziel-X-Abstände müssen vollständig gebunden sein; 63+127+255 Profilabstände und zwei Grenzen getrennt auswerten. Plateauperioden 5252/9547/7003 gehören jeweils zu ihrem Profil. Keine Verkürzung unter die unabhängig geprüfte Periode. Gemessene Mehrabstände bleiben endliche Beobachtungen. Zusätzliche Kontrollen nur für konkrete neue Lücken: fehlender storeloser Slot, fehlender erforderlicher Store, falscher 1675→1676-Transfer, falsche Admission, vertauschte Ordinale und verkürzte physische Flanke. Bestehende Timer-/Guard-/Wrap-/Numerik-/Passivitätskontrollen weiterverwenden.

Die bereits qualifizierten lokalen Compare-Tail-Grenzen 115/106 Takte bei einem 128-Takte-Guard bleiben als vorhandener Teilnachweis erhalten. Keine Umdeutung zur Gesamt-ISR- oder Nested-Grenze. Allgemeine Deadline-, sustained-20k-, Thermal-, Stack-, E-Suffix-, Hardware- und Releasepflichten bleiben offen; keine Änderung allgemeiner Freigabeflags, kein Flashen.
