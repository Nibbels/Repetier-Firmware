# CU057 · Heizplateaus und Kühlkonvergenz

## Übergabe an 0032 · 13.12.2026

1. **Frage.** Welche Beobachtung erlaubt einen Abbruch wegen unerreichter Temperatur, welche muss auch nach Ende des Warteauftrags aktiv bleiben? Dieser Zweig liefert Tests und Auswertung. Der Produktionseingriff an der Phasengrenze liegt ausschließlich in [PR 271](https://github.com/Nibbels/Repetier-Firmware/pull/271).
2. **Bezug.** Main `7da6d6ae07f4016262d8ae6557c503d7f2832fc2`, nur Koordinationsänderungen seit `4e5455469ca1c07b8d363f132a80808ae53b6054` mit #2852/#1288/#1808 grün. [Abbruchvertrag](../tasks/Task0032-cu057-heatwait.md) und [Sollwertwiederholung](../tasks/Task0032-thermal-repeat-target.md) bleiben verbindlich.
3. **Gesichert.** `cleanup/CU-057-convergence` mit Heiztest 64b4cbda, Kühltest c212769b, Messauswertung aee325ff, Test nach erfolgreichem M109 3daabf0e und Lastmodell cdcbd3bb. Host 186/192/186 Fälle grün. Lokale gemeinsame Prüfung mit dem Testmerge fa9ec81a von PR 271 ergibt 194/204/194 Fälle grün.
4. **Weiter.** Separate Vier-Board-Prüfung und Übernahme der Nachweise durch 0032. Keine neue Abschaltregel ableiten, bis die unten bezeichneten Last- und Fehlerfälle tragfähige Grenzen liefern. Kein Hardwareauftrag.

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

**Konkrete offene Nachweise für eine spätere Freigabe.** Zuerst vorhandene Daten mit bekannter Leistung und Temperatur unter Last suchen. Für die Allgemeinüberwachung sind bei gleichem Sollwert die maximale Tiefe, Dauer und Erholung echter Lastsprünge mit Bauteillüfter und Extrusion sowie die Unterscheidbarkeit von plausibel feststehenden Sensordaten entscheidend. Für Waits getrennt den Endanflug bei schwächeren Patronen und hohen Bettzielen einschließlich v2 sowie geregelte Abkühlung bei bekannter Umgebung auswerten. Vergleiche müssen langsame erfolgreiche Verläufe erhalten, echte unerfüllte Aufträge ohne falsches Ready beenden und der unabhängigen Fehlerabschaltung Vorrang lassen. Ein gesonderter Auftrag ist erst für fehlende physische Daten oder eine ausdrücklich gewünschte betriebliche Wartefrist erforderlich. Keine physische Messung durch diesen Worker.

Lokale Replay-Hashes für die drei Hostprofile mit beiden M116-Negativkontrollen und Mischprofilen. Einzelzweig 3daabf0e `fa06102d82ec3a35053b19944f360c2b8067be30e996c00e6d6445528e0d8fec`. Testbaum 239cc9ba aus fa9ec81a und 3daabf0e `b3694f86d024f2eae70fc83b10d0e212116a3d14948b1877b0c0621f1d131555`. Die gemeinsame lokale Ausführung ersetzt keine Integrationsprüfung. Der nachträgliche A53-Adapter wird getrennt ausgeführt.
