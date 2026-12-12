# Task0044 – Vollabbruch und STEP-Abstände auf dem gemeinsamen Quellstand

## Abgleich vom 12. Dezember 2026

[27c172ed](https://github.com/Nibbels/Repetier-Firmware/commit/27c172ed51cadb55588386fe504c3a831613d0cd) enthält Main 9336c501. Die vier Konflikte betrafen Prüfinfrastruktur. Das EEPROM-Replay ruft die Advance-Persistenz und die Reservierung des früheren Digit-CMP-Feldes auf. Die Planer-Vorrichtung behält beide Flow-Layouts. Die Quellenbindungen der Nachschub- und E-Analyse beziehen sich auf die neuen PrintJob- und Queue-Fassungen. 24 Git-Blob- und 16 SHA-256-Bindungen wurden abgeglichen. Der [26er-Satz](task0044-queue-patch.md#reproduktion-und-offene-abnahme) und die sechs Ergänzungen task0044-advance, task0044-chords, task0032-g1-activity, eeprom-storage, task0034-terminal-stop und cu062-terminal-owner bestanden lokal.

[e7022bd1](https://github.com/Nibbels/Repetier-Firmware/commit/e7022bd1ba33858476b83639b34ad951f0e4605c) enthält zusätzlich Main 1ed95699 samt [M3904-Ausbau](z-offset/m3904-retirement.md). Bed-Mesh, CU034-Dispatch, serielles Protokoll und Task0032-Mesh-Kalibrierung bestanden lokal. Der Produktionsbaum ist identisch mit der [B2-Kombination ohne UI-Patches](task0044-mixed-supply.md#übergabe-an-0032), Git-Baum 707bc1957b18e090e0448b1386553ee295f4a954. Damit sind die beiden unabhängigen UI-Änderungen auch bei den Flash-Angaben klar zu unterscheiden. Die folgenden Tests liefen auf dem dazugehörigen lokal gebauten RF1000-ELF mit SHA-256 01b1dab3aea88b043f10e42500a2e23061b3d04402cde24794208afbeaf702e1. Die Vergleichsfassung mit UI hat den ELF-Hash 7c453849c89fb8ecd94bd424168a7c16c7f5c18752362d1695d5b5d9c3c2c6ca.

## Drei getrennte Abbrüche

Der [HeatWait-Test](../tools/task0044/task0044-heatwait.py) führt 20 nummerierte Binary-V2-G1 durch Parser, Dispatch und 40er-Planer. Ein weiteres G1 liegt bereits dekodiert vor. Bei L20 und laufendem Timer1 wartet der Test auf positive Austrittsenergie und Rate, eine teilweise ausgeführte Strecke und echten E-Vorhalt. Der Einstieg in den gelinkten Vordergrundfehler erfolgt zwischen zwei Interrupts mit freigegebenen Interrupts. Der Test setzt den bereits fehlgeschlagenen Heizwartefall voraus. Die Ursache des Heizfehlers wird hier nicht erzeugt.

| Ausführung beim Abbruch | Belegte Plätze | X-Flanken | E-Flanken |
|---|---:|---:|---:|
| Normaler Slot mit reserviertem Nachfolger, offene E-Anforderung und aktiver Compare A | 13 | 49 | 9 |
| Erste Hälfte eines gemeinsamen Slots vor der internen Wiederholung | 6 | 161 | 27 |
| Zweite Hälfte mit vorbereitetem Nachfolger | 6 | 177 | 32 |

Beide Bilder lieferten diese Werte. In der ersten Hälfte kann der gemeinsame Slot seine eigene Weiterfahrt reservieren. Beim regulären Übergang und in der zweiten Hälfte sind ein weiterer vorbereiteter Slot mit positiver Startrate, Restweg und ein positiver Ausgang des laufenden Slots erforderlich.

Der Test setzt gezielt eine vorbereitete DMS-Beobachtung mit Bestätigung und offener Lernfreigabe. Der echte Fehlerpfad widerrief sie einschließlich der noch frischen Z-Freigabe. Er leerte die Queue im Interruptschutz, nahm E-Vorhalt und E-Schuld zurück und sperrte den E-Ausgang. Auch die direkte erneute Übergabe des geparkten G1 und 10 ms nachlaufende Timerzeit erzeugten keine weitere X- oder E-Flanke. Genau ein weiterer Timer1-Eintritt schaltete seinen Compare ab. Zurückbleibende inaktive Rechenwerte der letzten Rate sind erlaubt. Die vorhandenen Prüfungen für reguläre Queue-Entnahme und Timer-Rückkehr bleiben streng.

## Was die zusätzlichen STEP-Wendepunkte bedeuten

Die [Flankenauswertung](../tools/task0044/task0044-step-variation.py) zerlegt jeden Abstand in die Wartezeit von der letzten Flanke bis zum Compare, Eintrittsverzug, eingeschobene Interruptzeit und Eigenzeit bis zur neuen Flanke. Der Vergleich benutzt den mittleren Wegabschnitt des [gemischten Laufs](task0044-mixed-supply.md) mit 1.000 G1 und 20 vorgelegten Befehlen. Er umfasst 7.947 X-Abstände. Das ältere RF1000-Bild vor B2 trägt SHA-256 e7ce0462dbaee9aa0a7a864f76d5aa5c0a63a10ee16fbe9af0acadd0d7e72332.

| Messgröße | Vor B2 | B2 |
|---|---:|---:|
| Täler der Sollrate | 89 | 54 |
| Maxima der STEP-Abstände | 993 | 1.670 |
| Davon bei konstanter Sollrate einschließlich beider Schultern | 359 | 1.364 |
| Davon nur mit unterschiedlichem Timer1-Eintrittsverzug | 231 | 805 |
| Davon mit höchstens vier Takten Spannweite | 215 | 739 |
| Größter beobachteter Eintrittsverzug in Takten | 136 | 132 |

Die Teilmengen sind geschachtelt. Vier Takte entsprechen bei 16 MHz einer Viertel-Mikrosekunde. Die größeren Schwankungen haben eine eigene Ursache. G1 408 wird bei 31 Plätzen auf 3.059 Schritte/s begrenzt. G1 409 bis 432 dürfen nach Überschreiten der 32er-Schwelle 9.142 anfordern. Bei G1 422 erreicht die Ausführung 8.363 Schritte/s. Die kurze Restqueue begrenzt G1 445 auf 670. Bei der schnellsten bzw. langsamsten Flankenfolge sind inzwischen 17 bzw. 10 Plätze belegt. Aufnahme und Ausführung liegen zeitlich auseinander.

Die Messungen sind gelinkte Diagnosen. Sie belegen weder konkurrierenden UART-, Heiz- und DMS-Betrieb noch die allgemeine Abschaltzeit, den Stackspielraum oder das Verhalten am Drucker. Die gemeinsame Qualifikation verbleibt bei 0032/0039.

## Ausgewählter Planer 2e4c6417

[2e4c6417](https://github.com/Nibbels/Repetier-Firmware/commit/2e4c641782d711b914c9d39f40cd0cdeed4b55af) hält die zwei Kommandoplätze, 40 Bewegungsplätze und den Werkswert L20. Der Firmwarebaum ist `bc9325fb73b4125ba378a9064aeb37f8b92c5846`. Der Eingriff betrifft gegenüber B2 nur die Aufnahme im Vordergrund. Vorschau, mechanische Grenzen, Jerk, Advance-Verstärkung, bereits vorbereitete Segmente und Interruptcode bleiben unverändert.

### Freigabe mit acht oder weniger freien Plätzen

Bei 32 belegten Plätzen muss eine bisher gültige Nachschubgrenze nicht schlagartig entfallen. Der Planer lässt bis zu einem Achtel zusätzlich zur geschätzten Rate zu. Die vorherige Stufe ab 27 Plätzen erlaubt ein Zweiunddreißigstel. Der größte Zwischenwert ist 31.250 + 3.906 = 35.156 und passt vor dem Minimum mit den übrigen Grenzen in 16 Bit. Der Zuschlag wird nicht in den Filter zurückgeschrieben. Ein aktives Fenster darf weiterlaufen, solange die gemessene Rate unter der tatsächlichen Obergrenze des Zugs liegt. Die Aufzeichnung startet in diesem Bereich kein neues Fenster aus dem Warten auf freie Plätze. Achswechsel, Zeitlücke, Zuglänge und Schrittbudget bleiben wirksam.

Drei Gegenproben begründen die Auswahl.

- Durchgehendes Nachregeln bis zum vollen Ring mit dem bisherigen kleinen Zuschlag kostete auf der Geraden Durchsatz und erhöhte im Mischlauf die E-Rückpulse auf 72. Mit einem Achtel ohne Prüfung des Bedarfs entstanden im gleichmäßig gespeisten 1,10-ms-Modell 92 statt 20 Täler.
- Eine Zwischenfassung übernahm unvollständige Messfenster. Der bestehende [Advance-Test](../tests/task0044-advance.py) fand 28 statt 24 Änderungen des Vorhalts auf der ideal nachgeschobenen Geraden. Der korrigierte Stand erreicht bei L20 wieder zwölf Schritte maximalen Vorhalt und genau 24 Änderungen. Alle 13 Advance-Einstellungen benötigen je 13.980.841 ideale Takte.
- Der [neue Grenztest](../tests/task0044-grid.cpp) schlägt am B2-Vorgänger beim Übergang von 31 auf 32 fehl. Er prüft jetzt die letzten acht Plätze für jede untersuchte Kapazität, die Rückkehr bei ausreichendem Nachschub und das Verwerfen unvollständiger Fenster. Der Lauf mit 24, 32, 40 und 48 Plätzen bestand mit 5.544, 7.656, 9.768 und 11.880 Bremsunterbrechungen.

### Messung am gelinkten RF1000

Lokales natives ELF SHA-256 `d3f83fdfb2b17549211d691915c5e1cd15ed8e830dbe0fc79dbfade1b68e21ce`. [Aufbau](task0044-timed-admission.md) mit 20 vorgelegten von 1.000 G1, 60 mm/s Vorgabe, L20, realem Parser, Timer1 und E-Timer im Interpreter. Die Gerade verwendet 0,05 mm, der Mischlauf jedes dreizehnte Mal 0,25 mm. Das Mittel umfasst die komplette Fahrt ab Freigabe bis zum Stillstand. Extrema, Variation und Täler beziehen sich auf die inneren 80 Prozent des Wegs. Auf beiden Folgen stimmen X und netto E mit dem Soll überein. Kein Zwischenleerlauf, keine offene E-Anforderung.

| Messgröße | Gerade B2 | Gerade neu | Gemischt B2 | Gemischt neu |
|---|---:|---:|---:|---:|
| Mittlere Geschwindigkeit in mm/s | 12,89 | 12,91 | 15,71 | 15,79 |
| Sollrate als mm/s | 11,41–47,91 | 13,45–15,26 | 4,40–54,88 | 11,73–20,05 |
| Aus einzelnen X-Flankenabständen in mm/s | 10,30–39,05 | 11,85–14,24 | 4,31–43,42 | 11,15–18,32 |
| Täler der Sollrate | 31 | 28 | 54 | 57 |
| Maxima der STEP-Abstände | 1.383 | 1.485 | 1.670 | 1.834 |
| Physische E-Rückpulse im Interpreter | 12 | 7 | 25 | 7 |
| X / netto E | 7.619 / 512 | 7.619 / 512 | 9.935 / 668 | 9.935 / 668 |

Im Mischlauf sinkt die Summe der absoluten Sollratenänderungen von 758,10 auf 256,14 mm/s. Die Zahl kleiner Umkehrpunkte bleibt relevant. Von 1.834 Abstandsmaxima liegen 1.702 auf konstanter Sollrate. Bei 978 ändert sich nur der Eintrittsverzug, bei 908 davon um höchstens vier Takte. Das größte gemessene Eintrittsdelta zum Compare betrug 100 Takte. Die nackten Maxima ergeben keine Aussage zur wahrgenommenen Laufruhe oder Druckqualität. Die beobachteten Vordergrundkosten des Mischlaufs sinken von 43.037.516 auf 42.891.123 Takte. Die mittlere Queue-Belegung vor der Aufnahme steigt von 24,43 auf 31,16.

Bei den 48 künstlichen Nachschüben in den vollen Ring waren es bei L20 insgesamt 2.250.843 Takte, maximal 49.569 je G1. In der isolierten Rückwärtsplanung mit J12 lagen die beobachteten Maxima auf allen vier Bildern bei 9.326 Takten, 82 Byte zusätzlichem Stack und 52 ununterbrochen gesperrten Takten. Diese lokalen Messwerte sind keine allgemeine Laufzeit- oder Stackobergrenze. Die drei HeatWait-Fälle wiederholten die oben angegebenen Flankenzahlen. Bei 10 ms Unterbrechung verfiel die alte Schätzung, bei angehaltener Uhr griff die Regelung nie.

### Flash und Prüfumfang

| Board | Flash inklusive Padding | Frei nach beiden Reserven | Statisches SRAM | Frei mit beiden UI-Patches |
|---|---:|---:|---:|---:|
| RF1000 | 246.356 | 7.340 | 5.457 | 7.942 |
| RF2000 | 253.690 | 6 | 5.600 | 780 |
| RF2000v2 | 253.650 | 46 | 5.620 | 820 |
| RF2000-X44 | 248.854 | 4.842 | 5.466 | 5.450 |

Lokale native Builds in Byte. Die letzte Spalte ist eine **separate** Vergleichskombination mit den beiden UI-Änderungen von Worker A, Produktionsbaum `26a56d1183e35a8b5d71b63f227db39b6b36fd1b`. Die erweiterte Feldprüfung bestand dort. Diese Patches gehören nicht zum Planer-Diff. Bei beiden RF2000 bringen sie 774 Byte zusätzlich. Ihre Integration ist mit 0032 zu koordinieren. Die frühere 832/872-Angabe gilt für B2 mit UI.

Der 26er-Satz und die sechs Ergänzungen bestanden erneut, ebenso die Werkseinstellungen und alle fünf eigenständigen 0044-Hostprogramme. Für die [Nachschubprüfung](../tests/task0044-refill.py) liefen 42 Zeitprofile und 126 Mischfolgen. Auf der Geraden mit Soll 40 mm/s sind im Innenbereich die gleichmäßige Folge und die Folge mit 32-ms-Lücken bei 40 Plätzen konstant. Drei 120-ms-Lücken führten wie erwartet zu drei vollständigen Entleerungen. Die Fehlerkontrolle mit fremdem Commit und unvollständigem Bildsatz wurde abgewiesen.

### Laufreihenfolge für 0032

Die automatische Hostsuche bleibt unverändert. [cc61a6c3](https://github.com/Nibbels/Repetier-Firmware/commit/cc61a6c36cde17a1808ad4dc1f6af8f1500b705c) trennt die sechs Programme mit ELF-Eingang und die Timerbibliothek vom Hostverzeichnis. Die [native Prüfung](../tools/task0044/run-linked.py) läuft nach den vier Builds und CMake auf den frischen Bildern desselben Checkouts. Sie prüft Commit, Boardmenge und Buildstatus sowie in den einzelnen Messungen die ELF- und HEX-Hashes. Sie erfasst die vier Vorschauprüfungen, die rollende Aufnahme, die lange Gerade und Mischfolge mit Flanken- und E-Zuordnung, HeatWait, L0 sowie die Lücken- und Uhrenkontrolle. Die Einzelprotokolle liegen unter task0044 im nativen Archiv. Die finale Integrationsprüfung muss die tatsächlichen Artefakte und ihre Quellen prüfen.

### Erster PR-Lauf und Korrektur

[PR #265](https://github.com/Nibbels/Repetier-Firmware/pull/265), Kopf `a82be4dc0b99dbdb43e9fae69b91bb6cc0f8c310`, Testmerge `94c1e8059065934ee97a5f94eec175af01a64e63` auf `7daea9f0`. [Canonical #2834](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49004375395) meldete zwei Hostfehler. Originalarchiv 16630131814, SHA-256 `4738159fe40e61bd5964db8c48728a04fd90b24f922bf4a8b33e5392d07bbd0c` verifiziert. Die vier Größen entsprachen den lokalen Werten. [Native #1270](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49004375498) bestand einschließlich der elf Bildprüfungen, anschließend wies der Paarvergleich den fehlerhaften Canonical-Lauf zurück. [Supplemental #1790](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49004375463) war erfolgreich. Damit bleibt dieser Stand unqualifiziert.

Beide Fehler traten lokal auf. Der unabhängige M360-Solltext nennt nun 40 Plätze. Die temporäre Treiberpause stellt auch die eingebundene Datei `task0044-stream.inc` bereit. Beide Replays bestanden anschließend vollständig, einschließlich der beiden Motorvarianten. Produktionsbaum `bc9325fb73b4125ba378a9064aeb37f8b92c5846` unverändert. Der [zusätzliche Profilvergleich](task0044-reference.md) läuft in der vorhandenen Rasterprüfung.

### Timer1-Stack und Schleifen

[Zweiter PR-Kopf 0299d786](https://github.com/Nibbels/Repetier-Firmware/commit/0299d786531ccca224ce1de7034e20b68ef7c2d4), Testmerge `b1420075c96548c85183ae23d24fe59ef1832392`. [Canonical #2835](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49006052208) bestand die vollständigen Hosttests. Der IRQ-Prüfer brach in der Timer1-Analyse bei einer direkten Änderung des Stackzeigers ab. Dadurch fehlten nachfolgend die A73- und IRQ-Berichte für den SenseOffset-Lauf und [Native #1271](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49006052207). [Supplemental #1791](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49006052223) bestand. Originalarchiv 16631072506, SHA-256 `300e3b57794762a7141983843298cf739e47880448f0a9fec544501bcd1529f6`. Keine gemeinsame Abnahme aus diesem Versuch.

In allen vier Disassemblierungen lag das direkte Schreiben von SPH und SPL im Rücksprung von `reserveQueuedExit`. Der Compiler legte sechs lokale Bytes auf dem Stack ab und gab sie mit einer kurz maskierten Sequenz frei. Das ist kein gemessener Stacküberlauf. Der Prüfvertrag gegen direkte Stackzeigerschreibzugriffe bleibt unverändert.

Der neue Stand liest die 32-Bit-Restlänge erst nach Berechnung des Bremsbeitrags der Wiederholung. Die Wiederholung liest nur bereits feststehende Werte des aktiven Zuges. In diesem Abschnitt bleibt die Restlänge unverändert. Die arithmetischen Grenzen, der reservierte Nachfolger und die Rückgabewerte bleiben gleich. Die beiden Prüfsummen in der E- und Kettenprüfung wurden auf diese Änderung begrenzt neu gebunden.

Der [Timer1-Nachweis](../tools/task0034/timer1_own_budget.py) prüft nun auch das Halten kurzer Plateaus und die fallende Grenze. Für die neu erreichte Schleife `high >> 5` verlangt er den tatsächlichen 32-Bit-Schiebeweg, einen unabhängigen Zähler mit Startwert fünf und genau die zugehörige Rückkante. Die Obergrenze von vier genommenen Rückkanten gilt pro Aufrufkontext. Die Kontrolle alternativer Eingänge und zusätzlicher Zählerschreibzugriffe bleibt wirksam.

Lokaler Produktionsbaum `916d6764f9c74292abec0f30762891ab63c1e4ad` mit unverändertem statischem SRAM. Die finalen nativen Flashgrößen inklusive Padding liegen in der obigen Boardreihenfolge bei 246.250, 253.584, 253.544 und 248.748 Byte. Das sind jeweils 106 Byte weniger. Nach beiden Reserven bleiben 7.446, 112, 152 und 4.948 Byte. Die früheren Messungen mit den beiden UI-Änderungen beziehen sich auf den vorherigen Baum. Für die tatsächlichen CI-Messungen und die abschließende Archivprüfung gilt der [Prüfeintrag in PR #265](https://github.com/Nibbels/Repetier-Firmware/pull/265).

### Nachschubnachweis und 45°-Kontrolle

Am [PR-Kopf c9d31851](https://github.com/Nibbels/Repetier-Firmware/commit/c9d318518195381b766416a5fc22f116ddc2cbf4), Testmerge `d73aeff11cc27a2c1e7fa9104af217817e284d47`, scheiterte [Canonical #2836](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49008634164) in `task0032-refill-arrival`. [Native #1272](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49008634269) bestand die Bildprüfungen und lehnte das fehlerhafte Canonical-Archiv beim Paarvergleich ab. [Supplemental #1792](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49008634465) bestand. Originalarchiv 16631612309, SHA-256 `c72a8c1490ea091e83d0cef62596781d996554be6a8b53cf113d44dea951d9ea`. Keine Übernahme als qualifizierter Stand.

Fehler lokal reproduziert. Von 16 Quellen änderte sich nur die oben geprüfte Restlängenlesung in StepExecutor.cpp. Zwischen den beiden Lesepositionen liegen weder Schritt noch Veröffentlichung. Der Nachweis für die nominale Ankunftsgrenze bleibt gültig. Nach Aktualisierung genau dieses Hashs bestanden lokal 168 Manifeste, je 21.504 Zeitfenster und Abbruchpräfixe sowie drei Gegenbeispiele. Keine Übernahme von Laufzeitnachweisen.

[Der Hosttest](../tests/task0044-chords.py) ergänzt 1.000 mal 0,05 mm bei F3600 in exakt gleicher X/Y-Richtung, 0,002 mm E je G1, ohne Zulieferpause. Start (10, 10), Rest null. Im Gegensatz zur 3:4-Bahn runden die beiden Achsen genau gleichzeitig. Alle zwölf Stufen ergeben 512 Netto-E-Schritte. Die hohen Rückpulszahlen besonders bei L28 bis L31 und L40 sind eine offene Qualitätsfrage. Die Testgrenzen sichern gegen eine weitere Verschlechterung. Eine kleinere Rückpulszahl allein beweist weder ausreichende Druckanpassung noch bessere Druckqualität.

Der [gelinkte Versuch](../tools/task0044/task0044-timed-admission.py) verwendet am warmen RF1000 je 1.000 Schritte X und Y als **Startposition**, 152,38 Schritte/mm, nummerierte 26-Byte-Rahmen und 20 vorgelegte G1. Er zählt auch beide Flanken auf PF6, kontrolliert die beiden Motorpositionen sowie die Zielkoordinaten, die physische E-Bilanz und den Stillstand. Die reguläre native CI führt 35 G1 bei L30 als zusätzliche Funktionskontrolle aus. Für den Langlauf auf einem vollständigen nativen Archiv je L0, L20, L24 bis L32 und L40 wiederholen, hier mit L30 als Beispiel.

```sh
python3 -B tools/task0044/task0044-timed-admission.py --artifacts "$native" --case diagonal --moves 1000 --prefill 20 --advance 30
```

Der [PR-Prüfeintrag](https://github.com/Nibbels/Repetier-Firmware/pull/265) trennt Host, gelinkte Zusatzversuche und CI. Bei 1.000 G1 müssen 5.387 X, 5.387 Y und netto 512 E erreicht sein. Für die E/DMS-Abnahme bleiben reale Versorgung, Verhalten der einzelnen Stufen und die Druckwirkung zu bewerten. Weder der Advance-Werkswert noch gespeicherte Einstellungen ändern sich durch die Prüfung.
