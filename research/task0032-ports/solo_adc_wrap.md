# Solo X44 · Timer3 bei fortgesetzter X-Fahrt

**Die [Vordergrundrechnung](solo_adc_queue.md) benötigt keine zusätzliche Annahme mehr über die Zahl der TOV3-Aufrufe pro Momentaufnahme.** Alle 84.515 Rückkehradressen im planaren Fall bleiben abgedeckt. Bei regulärem Vorlauf darf auch COMPB die Uhr erneut lesen. Dann bleiben bis zur nächsten ADC-Abfrage mindestens **67 CPU-Takte**.

Für diese Aussage gelten die [Bedingungen des ADC-Rasters](solo_adc_grid.md) und die Bedingungen für die [fortgesetzte Fahrt](solo_adc_queue.md) einschließlich ungestörter Heizfreigaben, der Queue-Entscheidungen und des ausgerichteten Probenzählers. Timer3 läuft durchgehend im Normalmodus mit Vorteiler 256 und ohne fremde Schreibzugriffe. Der Vorlauf allein garantiert keine Ausrichtung der Zähler.

## Gemeinsame Grenze für Vordergrund und COMPB

Der [Prüfer](solo_adc_wrap.py) verfolgt jeden Veröffentlichungspfad bis 0xe102. Er durchläuft genau einmal den ersten TOV3-Test bei 0xde54. Ist das Bit gesetzt, führt der Aufruf bei 0xde56 auf jedem Rückweg über die Quittierung bei 0xd1fa. Dieselbe Routine quittiert auch bei den späteren Aufrufen 0xde74 und 0xde8a. Allen drei geht unmittelbar ein Test des Bits voraus. Das gilt für die im Vordergrund benutzte Routine ebenso wie für COMPB. Eine Quittierung kann deshalb keinen weiteren Aufruf begründen.

Schon die allgemeine, [vom ADC unabhängige Timer0-Frist](solo_timer_carry.md) begrenzt die Zeit vom B-Flag bis RETI auf weniger als 4.032 + 1.567 Takte. Das ist erheblich kürzer als der Abstand zweier Timer3-Überläufe von 65.536 × 256 Takten. Ab dem B-Flag gibt es daher höchstens ein altes Bit und einen neuen Überlauf. Bei Rückkehr eines alten Timer1 beginnt die betrachtete Vordergrundarbeit erst nach diesem Flag. Verbraucht sie beide, bleibt für COMPB kein Aufruf mehr.

Für den **regulären Vorlauf** genügen 64 unmittelbar vorhergehende, bis zum Flag abgeschlossene B-Dienste mit durchgehend warmem ADC und gültigem Timer0-Raster. Die [Abschätzung für Aussetzer](solo_steady_timer0.md) erlaubt in jedem Paar mindestens einen Erfolg, weil 4.032 + 1.567 + 1.792 kleiner als 8.192 ist. Unter 64 Diensten gab es somit mindestens 32 Erfolge und mindestens eine Veröffentlichung. Ein dabei zunächst gesetztes TOV3 wurde quittiert, andernfalls war es beim Test bereits frei. Von diesem Zeitpunkt bis zum Ende des aktuellen B vergehen höchstens 64 × 4.096 + 4.032 + 1.567 = 267.743 Takte. **Ein einziger Überlauf** genügt daher als gemeinsame Obergrenze für alle folgenden Aufrufe bis einschließlich B. Für diese Herleitung müssen im Vorlauf keine aussetzerfreien ADC-Proben vorausgesetzt werden.

## Kosten

Bei höchstens null, einem oder zwei Aufrufen kosten die Vordergrundabschnitte 456, 557 und 697 Takte. Die zugehörigen Preise der gesperrten Momentaufnahme sind 47, 187 und 327. Nach Rückkehr eines alten Timer1 beträgt der übrige Aufwand 111 + 681 + 236 + 206 = 1.234 Takte. Die Preise für B stammen aus vollständigen Pfaden mit dem [Normalstart des PWM-Zählers](solo_tx_grid.md). Ohne Veröffentlichung genügen 467 Takte. Mit Veröffentlichung gelten die Preise in der Tabelle.

| Einstieg | Aufrufe in B | Vordergrund höchstens | B höchstens | Summe ab Flag |
|---|---:|---:|---:|---:|
| Altes Bit möglich, B ohne Wiederholung | 0 | 697 | 584 | 2.515 |
| Altes Bit möglich, B ohne Wiederholung | 1 | 557 | 724 | 2.515 |
| Regulärer Vorlauf, Wiederholung in B erlaubt | 0 | 557 | 599 | 2.390 |
| Regulärer Vorlauf, Wiederholung in B erlaubt | 1 | 456 | 739 | 2.429 |

Bleibt der alte Timer1 aktiv, kostet die Auswahl höchstens 111 + 1.140 + 472 = 1.723 Takte. Ohne alten Timer1 genügen 111 + 236 + 1.006 + 206 = 1.559 Takte. Damit liegen im regulären Fall höchstens 1.723 + 739 = 2.462 Takte bis RETI. Die Grenze für die nächste Probe liegt bei 2.529. Auch die früheste weitere autonome A-Auswahl bleibt in allen Fällen außerhalb des Wartefensters.

Ohne Vorlauf bleibt es bei 14 Takten Reserve, sofern B wie bisher keine Wiederholung benötigt. Zwei Aufrufe in B einschließlich Wiederholung kosten im abstrakten Graphen bis zu 879 Takte. Dieser Einstieg ist nicht durch die Tabelle abgesichert. Für TX und RX gelten weiterhin die jeweiligen separaten Bedingungen. `releaseProof=False`.

Nach den vorigen ADC-Prüfungen mit denselben drei Argumenten wie [solo_adc_grid.py](solo_adc_grid.py) ausführen. Der Prüfer wiederholt die verknüpfte Queue-Prüfung, errechnet die drei Vordergrundpreise und verwendet alle 17.013 COMPB-Zustände von #2995.
