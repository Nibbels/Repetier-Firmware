# Historische SensibleViscosity-Messungen (30./31. Januar 2017)

**Task0043 – Forschungsnachweis, 2026-12-07.** Produktionsbasis [a78fad47](https://github.com/Nibbels/Repetier-Firmware/commit/a78fad47f986172037df5846e69403893e06f397). Keine Änderung an der Firmware, kein Hardwareversuch, keine Freigabe neuer Grenzwerte. Siehe [konsolidierte Forschungsakte](adaptive-sense-offset-research-consolidated.md), [Task0043](../../coordination/tasks/Task0043.md) und [vorherige Geschwindigkeits-/Spaltstudie](adaptive-sense-offset-velocity-gap.md).

## 1. Herkunft, unveränderte Originaldaten und Reproduktion

Der Eigentümer hat das Originalarchiv ausdrücklich zum Commit freigegeben. Es enthält sechs CSV-Dateien, sechs XLSX-Arbeitsmappen, sieben Bilddateien (historische Diagramme/Screenshots), eine kurze Quellcodenotiz und eine Thumbs.db. Das Archiv bleibt als byte-identische ZIP-Datei einschließlich seiner Dateinamen und Metadaten erhalten; nicht neu gepackt, nicht aus bereinigten Werten rekonstruiert.

| Datei | Zweck | Bytes | SHA-256 |
|---|---|---:|---|
| [abs viskosität mod.zip](research/historical-viscosity-2017/abs%20viskosit%C3%A4t%20mod.zip) | Original, unverändert | 624152 | `8c9c2f52f5d5f5ca96859ce6cb969fc9ffc1f3069fa695712e6974ff22e49b2a` |
| [historical_vf_clean.csv](research/historical-viscosity-2017/historical_vf_clean.csv) | Bereinigte, nachvollziehbare Messwerte | 114978 | `247ca34d2d2808b721c4ba409fb42f6f3ef936226193d5ca384e3521741a48b9` |
| [summary.json](research/historical-viscosity-2017/summary.json) | Messreiheninventar, Kennzahlen | 13568 | `f2ab3b24d41bb2a0c2968cf0f2858d9618e28488b60266e6ffaf2b56bdd7de80` |
| [viscosity_archive_analysis.py](research/historical-viscosity-2017/viscosity_archive_analysis.py) | Auswertung (Python-Standardbibliothek) | 10622 | `ddda775051e89c967796170176f02afc2e66e9e071a9f60d882467b80bed73e1` |

Git-Blob des Originalarchivs: `4bcbb168f6f57151f7c61aa5e4459558673b3ccf`. Alle vier Blob-IDs gegen lokale Dateien verifiziert. ZIP-Datei und Auswertungsartefakte sind getrennt. Der Python-Extraktor nimmt als Argumente Archivpfad und Ausgabeverzeichnis an; eine erneute lokale Ausführung erzeugte CSV und JSON byte-identisch. Nicht als Kalibrierung der aktuellen Firmware oder eines anderen Hotends verstehen.

Auswertung: CSV-Zeilen und XLSX-Zellen gelesen (OOXML, ohne Excel-Abhängigkeit); in 228test.xlsx die gespeicherten X-/Y-Kurvenwerte unabhängig gegen die referenzierten Tabellenzellen geprüft. Identische Geschwindigkeits-/Kraftfolgen werden als Kopien zusammengefasst, längere Fassungen nur bei exakt enthaltenen zusammenhängenden Zeitstempel-/Geschwindigkeits-/Kraftfolgen übernommen. Herkunft und Aliase in summary.json. Keine künstliche Interpolation fehlender Messpunkte. Bei identischer Wertereihe ist die Zusammenführung eine nachvollziehbare Dedup-Konvention, keine unabhängige Identifikation des damaligen physischen Experiments. CSV-Quelle allein: 27 Reihen, 1465 Punkte. Bereinigt: **33 unterschiedliche gespeicherte Reihen, 1930 Punkte**. Die frühe Zwischenzählung 1804 ist durch die längeren Tabellenfassungen überholt. Manche Anfahrpunkte fehlen im ursprünglichen CSV absichtlich (Düse noch nicht gefüllt); sie bleiben als historische Beobachtungen erhalten, sofern in einer längeren Fassung vorhanden, sind aber nicht automatisch für Kennlinienfits geeignet. Ein Messpunkt ist ein bereits gemittelter Kraftwert, keine einzelne ADC-Konversion. E-Achse: nominal angeforderte Filamentgeschwindigkeit in mm/s, nicht XY-Geschwindigkeit oder nachgewiesener Materialfluss. Temperaturmessung und Temperaturlabel getrennt; unbekannte Werte leer. Gemeldete und ggf. idle-korrigierte Digits bleiben getrennt.

Die früheren Online-Recherchen in [velocity-gap](adaptive-sense-offset-velocity-gap.md) sind jetzt durch die Originaldaten ergänzt. Nicht alle damaligen Forumskurven müssen in diesem Archiv enthalten sein. Keine weiteren historischen Daten erfunden.

## 2. Der tatsächlich zeitnahe Code und das hörbare Rattern

Zeitnaher Quellstand: [Einführungskommit e26fe193 vom 31.01.2017](https://github.com/Nibbels/Repetier-Firmware/commit/e26fe193051f38d8816257baac86273732a02cc6), nicht nur die spätere community_development-Implementierung. Die Logs passen u.a. zu Refill-Grenze 500, idle-korrigierten Digits und der Meldung zum gefüllten Hotend. Die genaue damals geflashte Binärdatei, EEPROM-Parameter und Mechanik sind unbekannt; der Commit belegt die zeitnahe Implementierung, nicht exakte Binäridentität jedes Logs.

- [RF.cpp 2229–2337](https://github.com/Nibbels/Repetier-Firmware/blob/e26fe193051f38d8816257baac86273732a02cc6/RF1000/Repetier/RF.cpp#L2229-L2337): nach Refill startet eine Geschwindigkeitstreppe mit 0,05 mm/s. Je Stufe werden vier getrennte E-only-Bewegungen mit je nominal e mm Strecke und e mm/s Sollgeschwindigkeit angefordert, nach jeder Bewegung DMS gelesen, vier Werte gemittelt. Nominal etwa eine Sekunde pro Teilbewegung, vier Sekunden pro Stufe. Die Prüfung des Testlimits geschieht nach dem Mittelwert; dieser alte Ablauf ist keine neue Sicherheitsvorlage. Refill überschreibt den ersten Messwert vor Halbierung; nicht aus dem historischen Refill-Algorithmus eine exakte Materialzustandsmessung ableiten.
- [motion.cpp 96–114](https://github.com/Nibbels/Repetier-Firmware/blob/e26fe193051f38d8816257baac86273732a02cc6/RF1000/Repetier/motion.cpp#L96-L114): prepareQueueMove(checkEndstop,false), anschließend waitUntilEndOfAllMoves. [Queue preparation](https://github.com/Nibbels/Repetier-Firmware/blob/e26fe193051f38d8816257baac86273732a02cc6/RF1000/Repetier/motion.cpp#L148-L179): Ende bei deaktivierter Pfadoptimierung fixiert, mögliche E-Multiplikation und Rundung. [safeSpeed](https://github.com/Nibbels/Repetier-Firmware/blob/e26fe193051f38d8816257baac86273732a02cc6/RF1000/Repetier/motion.cpp#L1146-L1184): E-only sichere Anfangs-/Endgeschwindigkeit begrenzt durch halben maxStartFeedrate und fullSpeed, keine zwingend vollständige Rampe auf jeder kleinen Stufe; bei höheren Raten Rampen möglich.
- [Commands.cpp 164–201](https://github.com/Nibbels/Repetier-Firmware/blob/e26fe193051f38d8816257baac86273732a02cc6/RF1000/Repetier/Commands.cpp#L164-L201): Queue zwischen Teilbewegungen leer, periodische Dienste weiter aktiv. [readStrainGauge](https://github.com/Nibbels/Repetier-Firmware/blob/e26fe193051f38d8816257baac86273732a02cc6/RF1000/Repetier/RF.cpp#L320-L338) liest I²C-Wert und ignoriert Statusbyte; keine heute vorhandene Single-Shot-Provenienz. Sample-Apertur relativ zum Bewegungsende unbekannt. Das Archiv enthält zudem eine Notiz zur damaligen maxFeedrate-Initialisierung ohne E-Komponente; der Einführungskommit ergänzt E. [Späteres Changelog](https://github.com/Nibbels/Repetier-Firmware/blob/49a60a97eefb5dbd5b5eeea4344f090979c2d070/changelog.txt#L1225-L1226) dokumentiert einen später reparierten E-only-Timingfehler seit 1.37s3. Nicht rückwirkend ungeprüft diesen Logs zuschreiben.
- 1897 Zeitintervalle innerhalb der 33 Reihen: **3,992 bis 4,073 s**, Median 4,005 s. Sehr gute Übereinstimmung mit vier nominalen Ein-Sekunden-Blöcken, keine Aussage über Mikrostep-Takt, Kurvenform des E-Antriebs, kurze Stopps, tatsächliche Filamentlieferung oder Messung während des letzten Schritts. Keine Audio-/STEP-Aufzeichnung.

Eigentümer erinnert sich an hörbares Rattern, möglicherweise nur Steppermotoren mit wechselnder Frequenz oder die Teilbewegungen/Queue; keine sichere Erinnerung an Schrittverlust, mechanisches Rattern oder pulsierende Schmelze. Die Segmentgrenzen und leere Queue sind ein Quellcodebefund, die Ursache des Geräusches nicht. Das Bild „Ketchup“ ist eine plausible Analogie für transienten Kraftaufbau, mögliche Fließgrenze, Scherhistorie/Relaxation; diese Phänomene sind für die konkrete Schmelze nicht nachgewiesen. Mögliche weitere Ursachen: elastische Filament-/Hotendkopplung, veränderte Temperatur im Schmelzkanal, Materialstandzeit, partielle Blockade, unterschiedliche effektive Förderrate. Keine chemische Diagnose aus der Kurve.

## 3. Standzeitversuch um 228 °C

Die acht benannten Kurven aus 228test.xlsx (gemeldete Digits, nicht nachträglich auf universellen Nullwert umgerechnet) zeigen im definierten Anfahrbereich zunächst einen lokalen Peak und danach ein Minimum trotz weiter steigender nomineller E-Geschwindigkeit.

| Label | Peak: E mm/s / Digits | Späteres Minimum: E mm/s / Digits | Abfall Digits | Nominal E bis Minimum mm | Nominal Zeit bis Minimum s |
|---|---:|---:|---:|---:|---:|
| Länger abgestanden | 0,75 / 7767 | 1,00 / 5238 | 2529 | 42,0 | 80 |
| 7 min abgestanden | 0,65 / 6730 | 1,00 / 5142 | 1588 | 42,0 | 80 |
| Direkter Folgetest auf 2 | 0,70 / 5184 | 0,85 / 4671 | 513 | 30,6 | 68 |
| 4 min abgestanden | 0,65 / 6434 | 0,95 / 4949 | 1485 | 38,0 | 76 |
| Folgetest auf 4 | 0,70 / 5206 | 0,80 / 4776 | 430 | 27,2 | 64 |
| 2 min abgestanden | 0,55 / 5692 | 1,00 / 4885 | 807 | 42,0 | 80 |
| Folgetest auf 6 | 0,70 / 4829 | 0,90 / 4698 | 131 | 34,2 | 72 |
| Folgetest auf 7 | 0,40 / 4805 | 0,55 / 4631 | 174 | 13,2 | 44 |

Peak-Suchbereich v <= 0,9 mm/s; späteres Minimum bis 1,3 mm/s. Nominalstrecke = 4 mal Summe der Geschwindigkeitsstufen bis einschließlich Minimum; ohne Refill und ohne Beleg der real geförderten Menge. Die historischen Stufen entsprechen nicht dem zukünftigen M3912-Protokoll. Kein pauschales „42 mm Filament spülen“ oder „80 s warten“ als Firmware-Regel ableiten. Streuung bei 0,75 mm/s: 4730–7767 Digits; bei 1,5 mm/s: 5857–6038 Digits. Die erheblich bessere Übereinstimmung späterer Werte und die Wiederholungsfolge sprechen für einen zustandsabhängigen Anlauf, beweisen aber nicht den Mechanismus.

Eigentümer erinnert sich außerdem an **ein ABS, das nach Standzeit in der heißen Düse zunehmend problematisch wurde und nach einer Pause verstopfte**. Nicht sicher, ob es exakt dieses Material/dieser Versuch war. Als eigene Hypothese/Prozessrisiko festgehalten; nicht mit allen ABS-Sorten oder dem Standzeitbuckel gleichsetzen. Mögliches Verpopeln/thermische Veränderung, aber keine chemische Messung; ein späterer Verstopfungszustand kann sich anders verhalten als vorübergehender hoher Anfahrwiderstand.

## 4. Temperatur- und als verstopft beschriftete Messreihen

Vergleich der Dateigruppen test_abs_esun_2.csv und test_abs_esun_nozzle_clogged.csv bei gleichem Temperaturlabel und gleicher nominaler E-Geschwindigkeit (nur gemeinsame Stützstellen >= 1 mm/s). Die Spalten sind berichtete Digits, Vergleichsgruppe / als verstopft beschriftete Gruppe. Das Dateilabel ist historische Evidenz, keine unabhängige Obduktion/Verstopfungsdiagnose.

| Temperatur °C | bei 1 mm/s | bei 2 mm/s | Mittelwert Differenz über gemeinsame Punkte | gemeinsame Punkte |
|---:|---:|---:|---:|---:|
| 230 | 4529 / 5082 | 6617 / 7223 | +443,97 | 39 |
| 240 | 3973 / 4342 | 5730 / 6602 | +854,23 | 43 |
| 250 | 3576 / 3686 | 4937 / 5291 | +428,09 | 44 |
| 255 | 3363 / 7698 | 4643 / 10512 | +4729,48 | 21 |
| 260 | 3158 / 5303 | 4344 / 7434 | +3011,54 | 26 |

Die Unterschiede reichen je nach Temperatur und Rate von moderat bis sehr groß. Die hohe Last der als verstopft beschrifteten 255-/260-°C-Kurven zeigt, warum „höhere Temperatur = kleinerer Kraftwert“ kein zuverlässiger Automatismus ist. Keine neue Temperaturregelung, keine Grenzwerte aus diesen historischen Zahlen ableiten. DMS-Kraft kann auch bei tatsächlicher Verstopfung mit Öffnung des Spalts abnehmen; umgekehrt kann Schlupf einen Kraftabfall vortäuschen. Die Kraftgrenze und unabhängige Schutzfunktion bleiben bindend.

## 5. Kompakte Kennlinie nach dem Anfahrzustand

Interpolationsdiagnose innerhalb derselben historischen Standzeitkurve: lineare Verbindung weniger ausgewählter Stützstellen, Fehler an den dazwischenliegenden, nicht als Knoten verwendeten Originalwerten; keine unabhängige Vorhersage eines anderen Laufs.

| Knotenabstand E mm/s | Gesamter Bereich 0,05–2,55: MAE / max Digits | späterer Bereich 1–2,5: MAE / max Digits |
|---:|---:|---:|
| 0,25 | 131,46 / 2178,8 | 53,27 / 198,4 |
| 0,50 | 260,56 / 2000,0 | 105,72 / 290,3 |
| 0,75 | 650,91 / 3344,8 | 167,46 / 454,47 |

Fehler sind keine geschätzte reale Firmware-/Gap-Genauigkeit. Sie zeigen, dass der Anfahrbuckel eine grobe Kennlinie stark verfälschen kann; nach ihm ist eine kleine Stützstellenzahl aussichtsreicher. Daten enthalten keine kontrollierten Auf-/Abwärtsrampen, keine tatsächliche Fördermengenmessung, keine Auslass-/Beadgeometrie, keinen unabhängigen lokalen Abstand. Für Knotenwahl später insbesondere Geschwindigkeits- und Kraftbereich des konkreten Druckauftrags berücksichtigen; nicht pauschal historische 1-mm/s-Grenze auf Flex oder heutigen Extruder übertragen.

## 6. Konsequenz für die heutige Forschung

M3912 soll normal seine Priming-Aufgabe erfüllen und nur geeignete Abschnitte zusätzlich als V-F-Beobachtungen nutzen. Der Startzustand ist nicht die stationäre Kennlinie; Kraftabfall bei steigendem Soll-E kann Purge/Relaxation/Schlupf/Temperaturänderung sein. Eine kontrollierte Wiederholung bei einer schon beobachteten niedrigen Rate (ohne Druck- oder Sicherheitsgrenze zu überschreiten) könnte bei ausreichendem Materialpfad echte Zustandsänderung erkennen, kann Schlupf aber nicht beweisbar ausschließen. Keine Queue-Leerung für jede ADC-Probe; aus real ausgeführter Bewegung, tatsächlichem E-Ausgabekonto, frischen ADC-Konversionen und Zeitfenstern ableiten. Gleiche Rate und Temperatur, unterschiedliche Zeit bzw. geförderte Menge getrennt untersuchen; eventuell erst ein stationäres Referenzfenster nach normalem Priming. Abbruch/Skip, Fault, limitierte Dwell-/Wegstrecke, Start/Stop, Advance-Schulden und bekannte Gültigkeitsbedingungen beachten. V-F-Referenz nur innerhalb beobachteter Bereiche verwenden, nicht als universal gültiges Materialgesetz oder direkte Z-Messung.

Die Originaldaten sind ein empirischer Anker für die bisher synthetischen Modelle. Der nächste konkrete Versuch ist eine *offline* nachweisbare Auswahl geeigneter stabiler Knoten und ein Purge-/Transientenmodell mit Gegenbeispielen; anschließend eine genaue Ist-Analyse der neuen E-/ADC-Provenienz und Ressourcen. Derzeit kein Produktionskandidat gewählt, DMS-Historienabbau weiterhin zurückgestellt, keine Hardwarefreigabe.
