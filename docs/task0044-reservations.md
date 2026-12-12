# Task0044 – Vollabbruch und STEP-Abstände auf dem gemeinsamen Quellstand

Der [ausgewählte Stand für Advance](#auswahl-für-den-extrusionsvorhalt) ergänzt die Vorschau und ersetzt die früheren Rückpulsmessungen als Entscheidungshilfe. Die bisherigen Versuche bleiben als Vergleich erhalten.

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

[Der Hosttest](../tests/task0044-chords.py) ergänzt 1.000 mal 0,05 mm bei F3600 in exakt gleicher X/Y-Richtung, 0,002 mm E je G1, ohne Zulieferpause. Start (10, 10), Rest null. Im Gegensatz zur 3:4-Bahn runden die beiden Achsen genau gleichzeitig. Alle zwölf Stufen ergeben 512 Netto-E-Schritte. Die damals hohen Rückpulszahlen besonders bei L28 bis L31 und L40 führten zur unten beschriebenen Änderung. Die Testgrenzen sichern gegen eine weitere Verschlechterung. Eine kleinere Rückpulszahl allein beweist weder ausreichende Druckanpassung noch bessere Druckqualität.

Der [gelinkte Versuch](../tools/task0044/task0044-timed-admission.py) verwendet am warmen RF1000 je 1.000 Schritte X und Y als **Startposition**, 152,38 Schritte/mm, nummerierte 26-Byte-Rahmen und 20 vorgelegte G1. Er zählt auch beide Flanken auf PF6, kontrolliert die beiden Motorpositionen sowie die Zielkoordinaten, die physische E-Bilanz und den Stillstand. Die native CI enthält die kurze Funktionskontrolle über 35 G1 und den vollständigen Lauf über 1.000 G1 bei L30. Für den Langlauf gilt die in der neuen Hostkontrolle beobachtete Zahl von 18 Rückpulsen als Regressionsgrenze. Das ist kein mechanischer Grenzwert. Für den Langlauf auf einem vollständigen nativen Archiv je L0, L20, L24 bis L32 und L40 wiederholen, hier mit L30 als Beispiel.

```sh
python3 -B tools/task0044/task0044-timed-admission.py --artifacts "$native" --case diagonal --moves 1000 --prefill 20 --advance 30
```

Der [PR-Prüfeintrag](https://github.com/Nibbels/Repetier-Firmware/pull/265) trennt Host, gelinkte Zusatzversuche und CI. Bei 1.000 G1 müssen 5.387 X, 5.387 Y und netto 512 E erreicht sein. Für die E/DMS-Abnahme bleiben reale Versorgung, Verhalten der einzelnen Stufen und die Druckwirkung zu bewerten. Weder der Advance-Werkswert noch gespeicherte Einstellungen ändern sich durch die Prüfung.

## Auswahl für den Extrusionsvorhalt

[4b92d8d9](https://github.com/Nibbels/Repetier-Firmware/commit/4b92d8d9b9d5d8670be910420c60a38f9c526b41) ist die direkte Kontrolle mit dem gleichen Nachschub, 40 Bewegungsplätzen, zwei Kommandos, L20 und der späteren Restlängenlesung. Das Firmwareverzeichnis hat die Git-ID `916d6764f9c74292abec0f30762891ab63c1e4ad`. Der dort ergänzte 45°-Test zeigt auf genau dieser Bahn eine Häufung von Rückpulsen bei L28 bis L31 und L40. Beide Achsen runden gleichzeitig. Die auf fünf oder sechs Primärschritte verteilte gleiche Extrusionsvorgabe ergibt unterschiedliche Q16-Verstärkungen. Beim Absenken des Vorhalts kann bereits ein einzelner Wechsel über eine ganze Schrittgrenze einen negativen Auftrag erzeugen. Das passiert auch bei unveränderter positiver Nettoextrusion. Der Effekt hängt von Bahn, Ausgangsposition, Takt und L ab.

### Regel und Grenzen

1. Wie bisher ergibt das Produkt aus tatsächlicher Primärrate und Q16-Verstärkung den Sollvorhalt. Steigende Werte werden wie bisher abgerundet. Ganzzahlige Ziele, insbesondere null, werden exakt übernommen.
2. Bei fallendem, gebrochenem Ziel und positivem offenem E-Saldo wird ebenfalls abgerundet. Ein ausstehender positiver Schritt kann die Abnahme aufnehmen.
3. Ohne solchen positiven Saldo bleibt höchstens der Bruchteil bis zum nächsthöheren ganzen Schritt stehen. Das geht nur, wenn der bisherige Vorhalt bereits mindestens so hoch war. Damit ist der Fehler betragsmäßig kleiner als ein Schritt. Interne Skalen, Vorzeichenregeln, nominale Rundungsreste, Achsraten und Jerk bleiben unverändert. Es gibt keinen zusätzlichen Puffereintrag und keinen neuen Zustand.
4. Im [Quelltext](../Repetier/StepExecutor.cpp) steht die Multiplikation vor der Interruptsperre. In allen vier gelinkten AVR-Bildern von [Canonical #2838](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49012483520) liegt der Aufruf von `__umulhisi3` **innerhalb** der Sperre. Für die Maskendauer zählt der gelinkte Pfad einschließlich der Multiplikation. Die Freigabetests und die [gemeinsame Auswertung von Vorhalt und Saldo](../Repetier/ExtrusionOutput.h) bleiben geschützt. Die Änderung von `pendingSteps_` entspricht exakt der von `leadSteps_`. Die von SenseOffset verwendete Differenz bleibt gleich. Das ist keine neue DMS-Freigabe. Die Nullsetzung und das physische Abarbeiten der Restschritte bleiben eigenständig.

Für ein fallendes Ziel liegt das Ergebnis zwischen dem bisherigen Wert und dem abgerundeten Ziel. Daher kann auch am oberen Ende der zugelassenen Produkte niemals ein Vorhalt von 16.384 entstehen. Der [Hosttest](../tests/task0044-stream.inc) prüft 1.344 Kombinationen von altem Vorhalt, nominalem Saldo, Ziel und Bruchteil einschließlich der Grenzwerte und der anschließenden Freigabe auf null.

### Wirkung auf die Ankunftsgrenze

Sei F das abgerundete Ziel, L der veröffentlichte Vorhalt und h = L − F. Dann ist h entweder 0 oder 1. Ein positiver Sprung von L kann höchstens so groß wie der positive Sprung von F sein. Für jeden Wechsel gilt

```text
max(0, L_alt − L_neu) + h_neu
    = max(0, L_alt − F_neu)
    ≤ max(0, F_alt − F_neu) + h_alt
```

Über aufeinanderfolgende Aktualisierungen fällt die innere Summe der h-Terme weg. Ein beliebiger Fenstereinstieg kann also je zusammenhängendem Abschnitt höchstens **eine** zusätzliche negative Einheit einbringen. Auch bei gleichbleibendem abgerundetem Ziel kann ein positiver Auftrag diese Einheit freigeben. Die [Berechnung der E-Anforderungen](../tools/task0032/e-demand-window.py) deckt diesen Fall ausdrücklich ab. Bei einem isolierten Schritt sowie an einer fallenden Segmentgrenze wird der mögliche Übertrag ebenfalls berücksichtigt. Ein synthetischer Einzelschritt mit Verstärkung 1.310 und Beschleunigung 228.570 erhält so die obere Grenze 15 statt 14. Das ist eine rechnerische Obergrenze. Die zulässige physische Nachführung bleibt bei 0032 zu prüfen.

Die 247.730 Rechenkontrollen enthalten auch 4.096 Verläufe mit wechselnder Saldenrichtung. Das unabhängige Modell begrenzt den alten Vorhalt auf das zulässige ganzzahlige Intervall. Der [Flankentest](../tools/task0044/task0044-advance-attribution.py) prüft die tatsächlichen Änderungen im gelinkten Programm gegen dieses Modell. Die Sperrzeit und die E-Versorgung werden erneut am Bild ausgewertet. Für die globale Last wird keine Laufzeitgrenze aus den alten Bildern übertragen.

### Nachprüfung des E-Saldos

[Canonical #2838](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49012483520) auf [c21aeb18](https://github.com/Nibbels/Repetier-Firmware/commit/c21aeb18c41819dce95cd07ebb43245948988be7) fiel beim Mesh-Überlastfall aus. Der bisherige Vergleich verlangte den abgerundeten Vorhalt auch dann, wenn noch ein Bruchteil gehalten werden musste. Mit dem RF1000-ELF aus dem fehlgeschlagenen Lauf ist der Fehler lokal reproduzierbar. Die 13 gelinkten Task0044-Fälle bestanden separat in [Native #1274](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49012483807). Der Paarvergleich lehnte das fehlgeschlagene Canonical-Ergebnis ab. Der Lauf qualifiziert den Kandidaten nicht.

Die [Prüfung mit verschachtelten Interrupts](../tools/task0032/nested_e_linked.py) erfasst bei Eintritt in `setLeadSteps` den alten Vorhalt, den vorzeichenbehafteten Saldo und das 16-Bit-Argument in r25:r24. Sie verlangt gesperrte Interrupts und vollständige Speicherzugriffe. Der Saldo muss aus dem Eingangswert, den bisherigen Basis- und Korrekturschritten und den tatsächlich erfolgten E-Diensten rekonstruierbar sein. Das Argument und der veröffentlichte Wert müssen beide exakt dem unabhängig berechneten Ziel entsprechen. Ein aktivierter E-Timer kann den Saldo noch zwischen Basisschritt und Sperre ändern. Die [serielle Kontrolle](../tools/task0032/advance_chain_linked.py) kennt den Saldo dort ohne Unterbrechung aus dem Eingangswert und den Basisschritten.

Die vorbereiteten Profile prüfen zusätzlich die gesamte unveränderte Folge der abgerundeten Produkte aus Rate und Verstärkung. Bei den [Zeitfenstern](../tools/task0032/advance_arrival.py) kann ein mitgeführter Schritt auch bei konstantem abgerundetem Ziel frei werden. Die negative Variation berücksichtigt den möglichen Übertrag am Fensteranfang. Die Grenzen für Richtungswechsel berücksichtigen ihn an den jeweiligen Intervallgrenzen. Die Rechnung setzt am Kettenanfang Vorhalt null voraus. Die Regression enthält einen Wechsel von vier auf ein Ziel von rund 1,91 Schritten. Bei Saldo null bleiben zwei Schritte stehen, bei positivem Saldo folgt ein Schritt. Die falsche Alternative muss jeweils auch bei rechnerisch ausgeglichener Schrittbilanz durchfallen.

### Übergabe zum G1-Beobachter von 0032

Zusatzversuch auf dem [Testmerge 16f9e467](https://github.com/Nibbels/Repetier-Firmware/commit/16f9e4679ff217bba6a79c799e98587eb6f09d48), RF1000-ELF SHA-256 `d838bffcd091e414f579ce0e115721402c5fa6839e29b113ba55ae31a7aed4aa`. Die optionale vollständige [G1-Aufzeichnung](../tools/task0032/g1_stream_linked.py) für `x-quarter-96` hält im [Paarbeobachter](../tools/task0032/g1_queue_witness.py) bei `_old_tail_store` an. Dieser sieht nur die letzte veröffentlichte Generation als mögliches Schreibziel vor. Der neue Rückwärtslauf beginnt nach der Veröffentlichung des Nachfolgers. Die Abweichung bleibt im gemeinsamen Test sichtbar. Es gibt daraus keinen vollständigen G1-Bericht.

- G1 6 wurde im Takt 580.932 in Platz 4 veröffentlicht. Im Takt 584.345 schreibt `MoveQueue::extendLookahead` bei PC `0x38878` das erste Byte von `successorGain` nach `0x0cc9` in Platz 3, Generation 2. Die fünf Einträge sind −3, −2, −1, 2 und 6. Leseindex 0, Schreibindex 5, aktiv 0, reserviert 1. Unter Interruptsperre sind fünf Einträge vorhanden, vier erforderlich. Der erste Zugriff ist zulässig. Der alte Beobachter bricht genau dort ab.
- Die beiden X-Slots enthalten je einen Schritt. Aus Beschleunigung 228.570 und den Ratenobergrenzen 84 und 103 folgen ein Bremsbeitrag von 457.140 und eine maximale Austrittsenergie von 7.056. Das [gezielte Gegenbeispiel](../tests/task0044-grid-publication.py) rekonstruiert die neun erwarteten Bytes aus dieser Konstellation und verwirft neun Fehlerarten. Die weiteren Bytes sind hier Testvorgaben.
- Die [gekoppelte 0044-Prüfung](../tools/task0044/task0044-timed-admission.py) beobachtet separat die tatsächlichen Schreibzugriffe des Rückwärtslaufs. Vor jedem Byte prüft sie Sperre, Ringposition und die beiden geschützten Plätze. Sie berechnet das Minimum aller folgenden Geschwindigkeits- und Bremsgrenzen aus Geometrie, Wiederholungen und Beschleunigung. Die gespeicherten Austrittsenergien liefern keinen Sollwert. Die [Vier-Board-Kontrolle](../tools/task0044/task0044-linked.py) prüft zusätzlich die vollständigen Slot-Inhalte.
- Im RF1000-ELF desselben Testmerge bestanden auf 1.000 geraden G1 bei L20 alle 2.327 Aktualisierungen. Der längste Rückwärtslauf änderte 24 Übergänge. Sechs Aktualisierungen lagen genau am ersten erlaubten Platz hinter den beiden geschützten Einträgen, 78 überspannten das Ringende. Bei 1.000 diagonalen G1 mit L30 bestanden 251 Aktualisierungen, davon drei über das Ringende. Beide Läufe erreichten 40 belegte Plätze, 512 Netto-E-Schritte und Stillstand. Das sind Beobachtungen mit gekoppeltem G1-Nachschub und aktiven Bewegungstimern ohne UART-Leitungszeit, Heiz- und DMS-Dienste.
- 0032/0039 muss in der gemeinsamen Aufzeichnung die frühere Paarprüfung vor der Veröffentlichung erhalten und danach die Rückwärtstransaktionen samt Generation und Ringumlauf zuordnen. Wiederholungen teilen sich einen Platz. Für XE und die heterogene Kette sind außerdem die bisherigen Energieannahmen zu prüfen, insbesondere die Gleichsetzung der Austrittsenergie mit dem Quadrat der Paar-Endrate. Eine allgemeine Freigabe beliebiger Schreibzugriffe auf die Queue würde Fehler verdecken.

### Vergleich mit direkter Kontrolle

Produktionsbaum `2c8d81ba85ad017dccd5681a2e47e45c3c6e51f6`. Der folgende lokale Versuch verwendet den oben beschriebenen gekoppelten Aufbau und je 1.000 G1. Der angegebene SHA-256 des RF1000-ELF ist `237a3a712cdfae571d22958fa1b304a44521801c2c833dbcaa850ae185ac023a`. Die CI-Nachweise sind gesondert im [PR](https://github.com/Nibbels/Repetier-Firmware/pull/265) zu prüfen.

| Fall | Rückpulse vorher | Rückpulse mit neuer Rundung | Netto E | Mittlere Bahngeschwindigkeit vorher → nachher in mm/s |
|---|---:|---:|---:|---:|
| X gerade L20 | 4 | 6 | 512 | 12,93 → 12,87 |
| X gemischt L20 | 7 | 7 | 668 | 15,79 → 15,72 |
| 45° L0 | 0 | 0 | 512 | 13,72 → 13,71 |
| 45° L20 | 7 | 3 | 512 | 13,74 → 13,70 |
| 45° L24 | 7 | 4 | 512 | 13,74 → 13,69 |
| 45° L25 | 7 | 4 | 512 | 13,74 → 13,69 |
| 45° L26 | 8 | 4 | 512 | 13,74 → 13,69 |
| 45° L27 | 8 | 4 | 512 | 13,74 → 13,71 |
| 45° L28 | 145 | 8 | 512 | 13,71 → 13,69 |
| 45° L29 | 479 | 7 | 512 | 13,65 → 13,71 |
| 45° L30 | 513 | 7 | 512 | 13,66 → 13,71 |
| 45° L31 | 517 | 6 | 512 | 13,66 → 13,70 |
| 45° L32 | 8 | 5 | 512 | 13,74 → 13,70 |
| 45° L40 | 423 | 10 | 512 | 13,67 → 13,70 |

Die Q16-Änderung wirkt direkt auf E. Über die Rechenzeit des gelinkten Programms ändern sich auch die Zeitpunkte des nächsten G1. Auf der X-Geraden treten zwei Rückpulse mehr auf. Die Variation der Sollrate steigt dort von 30,09 auf 32,28 mm/s. Bei der Mischung steigt sie von 253,31 auf 259,42 mm/s. Die ausgeprägten Schwankungen der Schrittperioden auf der 45°-Bahn bleiben bestehen. Die Änderung reduziert dort vor allem die E-Richtungswechsel. Eine mechanische Verbesserung oder ein allgemeiner Geschwindigkeitsgewinn ist nicht belegt.

Bei den 126 gemischten Hostfolgen mit festen Ankunftsabständen sinkt die Summe der Rückpulse von 4.830 auf 479. 115 Folgen verbessern sich, elf bleiben gleich. Die 126 Fahrzeiten, Schrittbilanzen, Zahlen der Täler und berichteten Variationen bleiben identisch. Eine zusätzliche lokale Stichprobe mit 27 Ausschnitten aus 15 privaten Eingaben, vier festen Ankunftsabständen und L0, L20, L32, L40 zeigte in 432 Vergleichen gleiche X-, Y- und Netto-E-Bilanzen, Bewegungszeiten und Prüfsummen über die Timerperioden. Bei L20 sinkt die Summe der Rückpulse von 8.414 auf 190. Die Stichprobe ist außerhalb des Repositorys entstanden und ersetzt die reproduzierbaren synthetischen Kontrollen nicht.

Die einfache Rundung zum bisherigen Vorhalt allein erhöhte die Rückpulse der 3:4-Bahn L20 von zwei auf drei. Die gewählte Fassung mit positivem Saldo hält die bisherige Grenze von zwei ein. Sie verlangt 62 Byte mehr Flash je Board und kein zusätzliches statisches SRAM. Lokal bleiben nach beiden Pflichtreserven 7.384, 50, 90 und 4.886 Byte in der bisherigen Reihenfolge. Die getrennten UI-Änderungen von A sind darin nicht enthalten.

Die lokale bedingte Timer1-Analyse schließt auf allen vier gelinkten Bildern. Der grobe obere Wert für den Timer1-Rumpf bei angenommener Gruppe eins steigt bei jedem Board um 42 Takte. Das ist keine gemessene Verlängerung jedes Aufrufs. Die Oberwerte für den azyklischen maskierten Rumpf bleiben bei 2.154, 2.160, 2.160 und 2.135 Takten. Die lokalen Stackwerte für diesen Vektor bleiben bei 99 Byte einschließlich Rücksprungadresse. Daraus folgt keine Freigabe der gesamten Interruptverschachtelung.

Getrennter lokaler Vergleich mit den zwei UI-Patches von A, Produktionsbaum `eb7a3d47370931a9e9ffc13a4f0f727d5b486509`. Die vier nativen Bilder benötigen 245.710, 252.872, 252.832 und 248.202 Byte. Die zusätzlichen Spielräume nach beiden Reserven betragen 7.986, 824, 864 und 5.494 Byte. Die vier Formatprüfungen bestehen. Die Übernahme dieser unabhängigen Änderung liegt bei 0032.

## Qualifizierter PR-Kandidat

GitHub-Ereignis `pull_request` für [#265](https://github.com/Nibbels/Repetier-Firmware/pull/265). Kopf [bfc7d040](https://github.com/Nibbels/Repetier-Firmware/commit/bfc7d040f1b658a722c6388d581dc3c94038e516). Getesteter Merge `0d7024ef3d800199e56566bebc2dae73b7ef2d83` auf `e2a1b75b2bd776e4799c287cb45121d35152468e`. Produktionsbaum `2c8d81ba85ad017dccd5681a2e47e45c3c6e51f6`. Der Commit mit diesem Bericht ändert nur Dokumentation. Ein neuer Main-Stand braucht seine eigenen Prüfungen.

| Prüfung | Ergebnis | Endgültiges Archiv und SHA-256 |
|---|---|---|
| [Canonical #2839](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49018394752) | Hosttests, vier AVR-Bilder, A73, IRQ- und Transportanalyse, E-Ketten einschließlich Mesh und Zeitfenster bestanden | 16636622974 · `c88fc1b837f44444d69736313b2c162b88b8bd7e4deb86fa15dcb975ba31fc6d` |
| [Native #1275](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49018394751) | Vier native Builds, vier CMake-Abgleiche, 13 gelinkte 0044-Prüfungen und Paarvergleich bestanden | 16637077115 · `9d634a037066429aea78108511b645914810b766d751b0c5842f272941384825` |
| [Supplemental #1795](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49018394743) | Beide aktiven Prüfungen bestanden | Archivierte Kosten und aktuelle Compare-Phasenuhr |

Die beiden endgültigen Originalarchive wurden heruntergeladen und ihre Digests, Bilddateien, ELF- und Map-Hashes überprüft. Die 199 bereitgestellten Quelltexte je Board entsprechen dem getesteten Git-Baum einschließlich der erwarteten Arduino-Vorbereitung. Der erneut ausgeführte [Paarvergleich](../tools/task0039-compare-builds.py) erklärt sämtliche Binärunterschiede auf allen vier Boards und weist alle sechs Negativkontrollen ab. Die vier Canonical-ELF sind bytegleich mit den für die Fehlernachstellung aus #2838 verwendeten ELF. Der erfolgreiche Lauf umfasst je Board 48 E-Grenz- und Wiederholungsfälle, die Kettenprüfungen und den neuen Saldovergleich. Die Zeitfensterprüfung enthält 12.253 Rechenfälle für vorbereitete Queues.

### Ressourcen am Testmerge

Vergleich mit [Main 1ed95699](https://github.com/Nibbels/Repetier-Firmware/blob/41ba6fdcc71325902254d7e6e903ce6c53492601/coordination/tasks/Task0032-m3904-integration.md). Speicherwerte in Byte. Flash enthält 256 Byte Recovery-Padding, der Spielraum berücksichtigt zusätzlich die zweite Pflichtreserve. Statisches SRAM steigt je Board um 1.051 Byte, davon 1.040 für 16 zusätzliche Queue-Plätze. Die bedingte Stackrechnung in A73 zeigt unveränderte Vordergrundwerte und fünf zusätzliche IRQ-Bytes. Der ausgewiesene Rest ist an die Annahmen des Prüfers gebunden.

| Board | Flash | Änderung | Spielraum | Statisches SRAM | Stack Vordergrund / IRQ | Bedingter SRAM-Rest | Timer1-Obergrenze in Takten |
|---|---:|---:|---:|---:|---:|---:|---:|
| RF1000 | 246.312 | +4.392 | 7.384 | 5.457 | 1.710 / 139 | 886 | 13.010 |
| RF2000 | 253.646 | +4.390 | 50 | 5.600 | 1.685 / 140 | 767 | 13.332 |
| RF2000v2 | 253.606 | +4.390 | 90 | 5.620 | 1.685 / 140 | 747 | 13.332 |
| RF2000-X44 | 248.810 | +4.392 | 4.886 | 5.466 | 1.717 / 140 | 869 | 12.962 |

Die letzte Spalte gibt die bedingte Pfadobergrenze des gelinkten Timer1-Rumpfs für Gruppengröße eins ohne verschachtelte Interruptzeiten an. Sie ist keine gemessene Ausführungszeit pro G1. Die gemeinsame Last- und Stackabnahme durch 0032/0039 bleibt offen. Die UI-Kombination mit 824 bzw. 864 Byte Spielraum auf RF2000 bzw. v2 ist ein eigener lokaler Vergleich. Dieser PR enthält keine UI-Änderung.

### Messungen aus den endgültigen Native-Bildern

RF1000, 1.000 G1, 20 vorgelegt, Soll 60 mm/s. Die Sollrate bezieht sich auf die mittleren 80 % der X-Schritte. Die mittlere Bahngeschwindigkeit umfasst den simulierten Bewegungslauf. Die Messung schließt die reale UART- und Peripherielast aus. Die Zahl der Aktualisierungen erfasst geschriebene Übergänge, auch mehrfach über verschiedene G1.

| Bahn | Sollrate in mm/s | Mittel in mm/s | E zurück / netto | Aktualisierungen | Längster Rückwärtslauf | Genau an der Schutzgrenze / über Ringende |
|---|---:|---:|---:|---:|---:|---:|
| Gerade L20 | 13,39–15,19 | 12,87 | 6 / 512 | 2.327 | 24 | 6 / 78 |
| Gemischt L20 | 11,73–19,49 | 15,72 | 7 / 668 | 2.854 | 20 | 6 / 121 |
| 45° L30 | 14,02–19,84 | 13,71 | 7 / 512 | 251 | 2 | 0 / 3 |

Alle drei erreichen Stillstand ohne Leerlauf im Inneren der Folge. Die Diagonale behält 786 lokale Minima der Sollrate. Die drei HeatWait-Fälle und 34.848 Unterbrechungen der Hostprüfung bestehen. Die getrennte Aufzeichnung von 0032 für echte G1-Generationen bleibt wie [oben beschrieben](#übergabe-zum-g1-beobachter-von-0032) offen. Es gab keinen Druckerversuch.

### Versetzter Start auf der Diagonalen

Ein separater, verworfener Versuch erweiterte die Projektion des Advance-Faktors von einer Achse auf diagonal gleich gerundete Schritte. Dafür mussten die Beträge der beiden angeforderten Achswege um weniger als 0,00004 mm voneinander abweichen. Die übrigen Grenzen der Projektion blieben erhalten. Die Versuchsversion von MotionPlanner.cpp hatte die Git-Blob-ID `6b71879c5cc75cc44829e592c990802eae8da435`. Sie ist kein Bestandteil des Kandidaten.

Für die entscheidende Gegenprobe genügen im [ungebremst belieferten Hostmodell](../research/task0044-lookahead/trace_replay.py) 500 absolute G1-Befehle mit F3600 und E-Rest null. Start bei X = 10 und Y = 10 + d in mm. Für i von 1 bis 500 erhöhen sich beide Koordinaten gegenüber dem Start um 0,05 × i / √2 und E ist 0,002 × i. Bei d = 0 sinkt die nominelle Zeit im Versuch von 25.553.594 auf 7.122.916 Takte. Bei d = 0,001 steigen die Rückpulse jedoch von 2 auf 10 bei L20, von 4 auf 74 bei L32 und von 10 auf 201 bei L40. Damit ist die Verbesserung stark vom Anfang der Schrittrundung abhängig. Die schnellere Variante bleibt verworfen.

Der weitergehende Vergleich umfasst 220 Paare. Startversätze d in mm sind 0, 0,001, 0,002, 0,003, 0,005, 0,01, 0,1, 0,2, 0,5, 50 und 100. Jeweils L20, L24, L32 und L40. Neben der obigen Bahn wurden die auf drei Nachkommastellen gerundeten absoluten XY-Ziele, die mit 1,0005 oder 1,0015 skalierten Y-Zuwächse sowie die auf drei Nachkommastellen gerundeten Zuwächse mit E = 0,00198 × i auf fünf Nachkommastellen untersucht. Die Rückpulse steigen in 65 Paaren, sinken in 16 und bleiben in 139 gleich. Für künftige Optimierungen müssen neben dem ausgerichteten Start auch versetzte, gerundete und leicht geneigte Bahnen geprüft werden.
