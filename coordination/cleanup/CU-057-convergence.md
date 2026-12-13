# CU057 · Heizplateaus und Kühlkonvergenz

## Übergabe an 0032 · 13.12.2026

1. **Frage.** Welche Beobachtung erlaubt einen Abbruch wegen unerreichter Temperatur, welche muss auch nach Ende des Warteauftrags aktiv bleiben? Dieser Zweig liefert Tests und Auswertung. Der Produktionseingriff an der Phasengrenze liegt ausschließlich in [PR 271](https://github.com/Nibbels/Repetier-Firmware/pull/271).
2. **Qualifiziert.** [Erste Prüfung auf allen vier Boards](#vier-board-nachweis-des-ersten-testmerges) auf 2100d516, Basis bbf6d699. #2858/#1294/#1814 grün und alle Produktionsbilder pro Buildweg bytegleich. [Abbruchvertrag](../tasks/Task0032-cu057-heatwait.md) und [Sollwertwiederholung](../tasks/Task0032-thermal-repeat-target.md) bleiben verbindlich.
3. **Gesichert.** Heiztest 64b4cbda, Kühltest c212769b, Messauswertung aee325ff, sofort erfolgreiches M109 3daabf0e und Lastmodell cdcbd3bb. Auf fb391c03 ergänzt 4d5edc97 einen wirklich wartenden M109-Aufruf. Lokal 187/193/187 Fälle, mit PR 271 zusammen 199/211/199.
4. **Weiter.** [Gemeinsame Testdatei abgleichen](#abgleich-für-0032), aktuelle Prüfläufe in [PR 273](https://github.com/Nibbels/Repetier-Firmware/pull/273) beachten. Nur 0032 integriert. Für neue Abschaltgrenzen fehlen Last- und Fehlerfälle. Kein Hardwareauftrag.

## A · Heizplateaus

**Empfehlung.** Die Frage, ob ein Auftrag seine Zieltemperatur erreicht, gehört zu den tatsächlich wartenden Aufrufern. Nur ein frischer Treffer darf Erfolg liefern. Bei einem künftig begründet festgestellten Misserfolg bleibt der vorhandene operative HeatWait-Abbruch zuständig, bei Pause der bestehende Restore-Empfänger. Die Sicherheitsüberwachung muss unabhängig von Waits auch bei Vorheizen und nach bereits erfülltem M109 laufen. Eine mögliche Erweiterung dieser Überwachung braucht eine eigene Bewertung. Ein Stillstand unter Last identifiziert seine Ursache nicht.

Der [Quellcode-Replay](../../tests/cu057-convergence.inc) führt echte Umrechnung, Regler, Freigaben, Fault-Bestätigung und die jeweiligen Wait-Pfade aus. Die ADC-Folge ist vorgegeben. Die Terminal-Schnittstelle ist hier modelliert, die eigentlichen Host- und Bewegungssperren prüfen die separaten Terminal- und UART-Tests. Die alten und neuen Plateau-Befunde charakterisieren den heutigen Stand. Bei einer beschlossenen Änderung muss ein gezieltes Fehlerorakel an ihre Stelle treten.

| Synthetischer Verlauf | Beobachtung |
|---|---|
| 3 °C unter Soll, frische konstante Werte, kein Wait | Nach 600 s Hold und 254/255 angefordert. Die Beobachtung endet hier. |
| Dieselbe Abweichung im Hotend-Wait | M109 nach 300,1 s operativ abgebrochen, keine erfundene Thermalursache. Die Pause-Wartefunktion erreicht bei derselben Abweichung ihre eigene 4-°C-Toleranz nach einem frischen Dienst. |
| Zuerst 250 °C mit erfolgreichem M109, dann 247,070/247,080 °C | Auch 600 s nach dem Einbruch noch Hold und 254/255. Erst der anschließende zusätzliche Sprung auf ca. 228 °C im Test erzeugt bestätigtes HoldFailure. Ein reiner Wait-Wächter hätte diesen Verlauf nie gesehen. |
| Bett 3 °C unter Soll, 20 s unverändert, dann ein ADC-Schritt je 10 s | M190 und M116 erreichen nach 70 s das 2-°C-Band. Bei M116 bleibt das Hotend gleichzeitig frisch bereit. |
| Bisherige Kontrollen | 12 °C Untertemperatur in Hold bei 255/255. Bei Bett, Pause und M116 nach 300,1 s noch wartend, Testabbruch bei 300,2 s. Langsame reguläre Bettkurve nach 436/462 s erfolgreich. |

254/255 beschreibt die Softwareanforderung. Sie ist kein elektrischer Leistungsnachweis. Ein Vergleich nur auf exakt 255 würde den Nachweis nach erfolgreichem M109 verpassen. R05 und die PWM-Erzeugung sind unverändert.

### Messgrundlage ohne Bauteillüfter

[Messdaten](../../docs/thermal-evidence/2026-12-12-aqua-vulcano/README.md) und [Auswertung](../../docs/thermal-evidence/2026-12-12-aqua-vulcano/convergence.py) verwenden 820 tatsächliche M105-Empfangswerte. Zuerst je gleichbleibendem Ziel die erste Meldung im 19-°C-Band suchen, danach die erste im jeweiligen Toleranzband. Das sind beobachtete Zeitdifferenzen, keine exakten ADC- oder Phasenzeiten. Die 4-°C-Spalte für das Bett dient nur dem Vergleich. Die Pause stellt Hotends wieder her.

| Heizkreis | Bis ±4 °C | Bis ±2 °C | Vollständige Fenster vor ±2 °C | Kleinster Anstieg |
|---|---:|---:|---:|---:|
| Aqua Hotend 250 °C | 11,035 s | 13,041 s | 1 | 15,8 °C |
| Vulcano Hotend 250 °C | 14,039 s | 18,048 s | 6 | 9,4 °C |
| Aqua Bett 100 °C | 31,110 s | 36,129 s | 22 | 5,3 °C |
| Vulcano Bett 100 °C | 32,150 s | 37,169 s | 22 | 5,3 °C |

Fenster beginnen bei jeder tatsächlichen Meldung im betrachteten Abschnitt und enden bei der ersten Meldung ab 12 s. Keine Interpolation, keine Auswahl nach Duty. Die 51 Fenster überlappen und dauern 12,027–13,044 s. Aquas Zwischenziel 122 °C wurde nach nur vier Meldungen ersetzt. Nur vier vollständige Aufheizverläufe, unbekannte Heizpatronenleistung, keine Extrusion, kein Zuschalten des Bauteillüfters und kein großes v2-Bett. Die Stellung des Hotendkühlers ist unbekannt.

### Lastwechsel als Gegenprobe

Der [A53-Adapter](../../docs/thermal-evidence/2026-12-12-aqua-vulcano/airflow.cjs) verwendet das [vorhandene Lastmodell](../../tools/task0034/thermal-pid-airflow.cjs). Der historische Parser scheitert an den jetzt leeren ersten Arraydimensionen. Nur die vier Deklarationsnamen werden für diesen Parser im Speicher rekonstruiert. Beide Läufe mit 4/8 Teilschritten ergeben 12 030/12 390 simulierte Verläufe. Das Modell nimmt im Lastabschnitt einen Leistungsbedarf am Sollpunkt von 85 % bzw. 115 % der verfügbaren Heizleistung an. Das sind keine Lüfterprozente.

- Hotend J0, Sensor 3, 200 °C, 167/173 trainierte Modelle. Mittlerer absoluter Fehler über die letzten 20 s mit Last bei 85 % jeweils 0,051 °C, bei Überlast 22,057/22,129 °C. Am Ende des Entlastungsabschnitts wieder 0,050 °C.
- Bett J2, Sensor 4, 90 °C, jeweils 67 Modelle. Über die letzten 30 s bei 85 % 0,070/0,071 °C, bei Überlast jeweils 8,208 °C und am Ende nach Entlastung 0,058 °C.

A53 ist ein synthetisches PID-Modell ohne den vollständigen heutigen Full/Hold-Abbruch. Die Erholung nach Lastende ist daher keine Behauptung, dass die Firmware einen solchen Verlauf bis zum Ende zulässt. Ein Defizit kann allein aus unzureichender Heizleistung entstehen. Bei einem trotz mehrfach erneuerter Messungen gleichbleibenden Wert ist die tatsächliche Blocktemperatur unbekannt. M105 allein trennt das nicht zuverlässig von einer Messstörung. Die [Quellenstudie](../tasks/Task0032-cu057-heater-comparison.md) stützt diese Trennung der Aufgaben.

## B · Kühlkonvergenz

**Empfehlung.** Für ein niedrigeres aktives Ziel bleibt die frische Zielerreichung maßgeblich. Eine geringe Abkühlrate ist kein Nachweis eines Heizfehlers. Die bestehende operative M109-Grenze bleibt vorerst bestehen. Für passives Kühlen unterhalb der aktiven Zielgrenze bleibt die explizite Bedingung von höchstens 33 °C erhalten. Bei wärmerer Umgebung kann dieser Punkt unerreichbar sein.

Der späte Vulcano-Abschnitt enthält 203 zusammenhängende Meldungen über 225,619 s mit ausgeschalteten Zielen und gemeldeter Duty null. Die davor fehlenden 407,366 s bleiben offen. In 193 überlappenden Fenstern von 12,007–13,058 s sank das Bett von insgesamt 62,7 auf 55,2 °C, je Fenster um 0,3–0,6 °C. Alle 193 unterschreiten 1 °C. Beim Hotend mit insgesamt 57,3 auf 38,9 °C waren es 94/193, Spanne 0,4–1,8 °C. Aktive Abkühlung auf ein tieferes geregeltes Ziel oder ein Durchgang bis 33 °C sind damit nicht gemessen.

Im [aktiven Gegenbeispiel](../../tests/cu057-convergence.inc) sinkt der Rohwert bei 12 °C Übertemperatur alle acht Sekunden um eins. M190 und M116 erreichen mit null Duty am kühlenden Kanal nach 328/368 s das 2-°C-Band. Beim identischen synthetischen Eingang am Hotend greift der bisherige M109-Abbruch nach 300,1 s trotz fortgesetzter Annäherung. Das ist ein Vergleich der Aufrufer, keine gemessene Hotendkurve. Bei konstanter Übertemperatur um 3 °C bleibt das Ergebnis für M109 ebenfalls HeatWait und für den Pause-Wait Reached. Der vorhandene 35-°C-Fall ohne laufende relative Phase bleibt erhalten.

## Entscheidungsgrenze und nächster Nachweis

| Vergleichsidee | Heizen | Kühlen |
|---|---|---|
| Pro Fenster mindestens 1 °C näher am Bereitschaftsband, beim Erreichen sofort fertig | Würde den 70-s-Bettfall bereits vor dem ersten Fortschritt verwerfen. | Verwirft die langsame Bettkurve und alle 193 späten Bettfenster als zu langsam. |
| Aus Anfangsabstand bis zum Band abgeleitete Frist bei derselben unterstellten Mindestrate | Bei 3 °C Abweichung bis ±2 °C nur 12 s für den erfolgreichen 70-s-Fall. | Bei 12 °C Abweichung nur 120 s für einen 328/368-s-Verlauf. |
| Pauschaler Abbruch nach fünf Minuten | Verwirft das gesunde langsame Bett. | Verwirft das fortschreitende Bett. |

Die beiden ersten Zahlen sind Gegenproben mit der bestehenden Full-Rate, keine vorgeschlagenen Grenzen. Ohne Untergrenze der zulässigen Annäherung lässt sich aus einem endlichen konstanten Anfangsstück keine sichere Trennung von Stillstand und späterer Erholung ableiten. Kein automatischer Erfolg wegen geringer Steigung und keine Ersatzdiagnose als Sensorfehler.

### Messauftrag für spätere Grenzwerte

Die Zuständigkeit lässt sich aus den Aufrufern entscheiden. Für eine belastbare Abschaltgrenze fehlt der Vergleich zwischen noch erfolgreicher Erholung und einem wirklich unerfüllbaren Ziel. Die Suche im versionierten Messbestand auf fb391c03 ergab keine zweite passende Zeitreihe unter Drucklast. Ein weiterer allgemeiner Firmwarevergleich würde diese Lücke offenlassen.

| Fragestellung | Benötigter, zeitlich zuordenbarer Nachweis | Entscheidung damit |
|---|---|---|
| Nach erfolgreichem Aufheizen | Unabhängige Referenztemperatur, tatsächliche Leistung, Ziel, Istwert und Stellgröße, Bauteillüfter und Durchsatz bei gleichem Soll. Leerlauf, Lastbeginn und Erholung unterscheiden. | Wie tief und wie lange gerät ein intaktes System unter Last ins Defizit? Welche Fehlverläufe sind überhaupt an den Firmware-Eingängen unterscheidbar? |
| Heizauftrag | Dokumentierte 20–30-W-Patronen, beide vorhandenen Hotends sowie hohe Bettziele einschließlich v2. Letzten Anstieg bis zum ersten frischen Treffer pro Warteart beobachten. | Ist eine untere Fortschrittsgrenze außerhalb der jeweiligen Toleranz über alle unterstützten Varianten belegbar? |
| Kühlauftrag | Niedrigeres aktives Ziel getrennt von ausgeschaltetem oder passivem Ziel. Umgebung, Luftstrom, wieder einsetzende Regelung und Verlauf bis zum Bereitschaftsband beziehungsweise 33 °C. | Welche Ziele sind erreichbar? Ein thermisch gesunder, unerfüllter Auftrag braucht eine betriebliche Behandlung. |

Wenn die Eingaben zweier Ursachen über den fraglichen Zeitraum gleich sind, kann ein Wächter allein daraus keine eindeutige Sensordiagnose stellen. Für eine Betriebsfrist wäre dann eine ausdrückliche Entscheidung über zulässige Fehlabbrüche erforderlich. Kein neuer Zeitwert, keine Änderung der Abbruchklasse, kein freigegebener Hardwareversuch. Die Verantwortung für die Entscheidung bleibt bei 0032 mit dem Owner.

Lokale Replay-Hashes für die drei Hostprofile mit beiden M116-Negativkontrollen und Mischprofilen. Einzelzweig 3daabf0e `fa06102d82ec3a35053b19944f360c2b8067be30e996c00e6d6445528e0d8fec`. Testbaum 239cc9ba aus fa9ec81a und 3daabf0e `b3694f86d024f2eae70fc83b10d0e212116a3d14948b1877b0c0621f1d131555`. Die gemeinsame lokale Ausführung ersetzt keine Integrationsprüfung. Der nachträgliche A53-Adapter wird getrennt ausgeführt.

## Vier-Board-Nachweis des ersten Testmerges

[PR 273](https://github.com/Nibbels/Repetier-Firmware/pull/273), Ereignis pull_request auf bbf6d699, Head `4e748722755e205e01e2b9de4c773819b35a87a6`, geprüfter Merge `2100d5163a375340cf822f4ad5e98bf50ffa3a42`. Alle drei Läufe erfolgreich. 186/192/186 Fälle auf RF1000, RF2000 Dual und RF2000 Single einschließlich der bisherigen Charakterisierung des Eintrittsfehlers auf dieser Basis. [PR 271](https://github.com/Nibbels/Repetier-Firmware/pull/271) ersetzt diese Charakterisierung durch die Regression. Beim Zusammenführen beide Erweiterungen der gemeinsamen Testdatei behalten.

| Lauf | Artefakt | Geprüfte ZIP, SHA-256 |
|---|---:|---|
| [Firmware 2858](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49055251081) | 16652904893 | `2a880e99fef013dc4119c555245667a97c8477fd97f2d16896c4cc80cfd5f372` |
| [Native 1294](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49055251117) | 16652729927 | `58cb59df55e255e34600c7ef7067d53140fe966aacddf2ae49115c90466f974c` |
| [Simulation 1814, Kosten](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49055251127) | 16651276883 | `438345be4f4866ab43bbabd51317006abbfd18a2e83c764ffa599a1d28073ffd` |
| [Simulation 1814, Phasen](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49055251127) | 16650833912 | `863aa6fb75add6df0c8a785d34d20f05777d043084bc568e6ecf171b95a6a4fd` |

SHA-256, CRC, Ereignisbindungen und Quelldateien geprüft. Je Board 198 Quellen, A73-Fingerabdruck einschließlich Wrapper, elf IRQ-Quellhashes und zehn Bild-/Map-Hashes. Recovery bei 0x20000, untere und obere Mindestreserve je 256 B und 36 Bootfälle pro Board. CMake-Bilddaten abgeglichen, drei gelinkte RF1000-HeatWait-Abbrüche geprüft. Erneuter Vergleich der endgültigen ZIPs löst alle Differenzen auf, sechs Negativkontrollen, Bericht SHA-256 `4e06ac7be537c71417abd31ad496b27351f77122d136723951bbd4c31c11284a`. Beide Zusatzläufe mit 12/2 Quellhashes geprüft.

Gegenüber Main `bbf6d6997d64aa18b4d17cad9f939bacbf1824d0` (#2856/#1292/#1812) sind ELF, HEX und EEP pro Buildweg und Board bytegleich. Flash 245364/252872/252832/247856 B, globales SRAM 5457/5600/5620/5466 B und bedingt freies SRAM 886/766/746/869 B auf RF1000, RF2000, RF2000v2 und RF2000-X44. Geprüfte Masken-, Lease-, kumulative Vordergrund-/Timer1-, UART- und E-Grenzen unverändert. Kein zusätzlicher Archivbedarf für diese Zwischenbilder. Keine allgemeine Zeit-, Hardware- oder Releasequalifikation.

## Abgleich für 0032

Auf 76b5cc19 und dem ersten Head 4e748722 ist die gemeinsame Datei tests/temperature-control-replay.py wie im [Abgleich von 0032](https://github.com/Nibbels/Repetier-Firmware/blob/f1340d5eb70f97b4bd6449479ffa15aa93ce99c6/coordination/cleanup/CU-062-window.md) Blob `7b816588718822867f7745e34414202bbf644404` mit 198/210/198 Fällen. [4d5edc97](https://github.com/Nibbels/Repetier-Firmware/commit/4d5edc970fbe237edcf6599014a640035882955a) ergänzt den blockierenden M109-Fall. In der gemeinsamen Python-Datei ändert sich nur die Szenarioliste. Der erwartete kombinierte Blob ist jetzt `84fee7065883f69934d88c32633d5c2d3957a395`.

Der zusätzliche Test behält den bereits passenden Start bei und prüft getrennt einen Start mit 245 °C. Der Aufruf wartet bei etwa 247 °C weiter und erreicht erst im fünften Dienst nach Zeitüberlauf das Ziel. Beim folgenden erneuten Defizit ergibt sich in beiden Fällen dieselbe hohe Anforderung. Isoliert 187/193/187 Hostfälle mit Thermal-Log SHA-256 `d655defd831539ac8697aae22bac4e1b72d8bd6a42e7f2117f3be4389c6bc875`. Gemeinsam mit dem Regel- und Teststand aus PR 271 auf fb391c03 199/211/199 Fälle, Log `470a13f5304f92d7686aae2bd1db36823fe305c993d397762e0d0f04c27bea31`. Die gemeinsame Ausführung ist ein lokaler Quelltest. Die aktualisierten PR-Prüfungen stehen getrennt in den PRs. Ausschließlich 0032 integriert, prüft die übrigen CU-Kombinationen und qualifiziert den tatsächlichen Main.
