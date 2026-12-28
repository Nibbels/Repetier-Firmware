# Solo X44 · UART bis zur ersten Empfangslücke am letzten G1

**Bei der Übergabe des letzten ebenen G1 an M400 sind 10.380 Timerphasen abgedeckt, einschließlich einer möglichen erneuten E-Freigabe durch M400.** Das Ergebnis gilt für den wartenden Vordergrund an den elf geprüften Stellen. Im beliebigen warmen Vordergrund bleiben bei einem möglichen Timer3-Überlauf zunächst 14 Paare übrig. Ohne Synchronisierung und mit freiem TX-Marker sind auch diese abgedeckt.

Der [Prüfer](solo_tx_drain.py) verwendet die drei Eingaben und aktiven Assertions von [solo_tx_prefix.py](solo_tx_prefix.md). Er wiederholt die vorherigen Prüfungen. Die neue Rechnung gilt für den [stationären G1-Abschluss](solo_tx_last.md) im selben Timer1, bei der Rückgabe genau eines verbliebenen Queue-Eintrags. Die Queue bleibt danach leer. Für die Z-Korrektur, die Motorfreigabe und das Speichern von Restzeiten gelten die [Leerlaufbedingungen](solo_adc_idle.md) und die dortigen Besitz- und Registerbedingungen. Eine etwaige Skip-Markierung bleibt bis zum nächsten relevanten Lesen erhalten. Keine Nachlieferung, Pause, Abschaltung oder fremde Übernahme der Extrusion im betrachteten Fenster.

Wie bei der [Rechnung im laufenden Timer1](solo_tx_inside.md) endet das erste Byte während des verschachtelten TX ohne älteren Rückstand. Die Bytezeit beträgt nominell 640 Takte. Für die Timer0-Dienste gelten die bisher geprüften Betriebsbedingungen einschließlich I = 36, des vollständigen autonomen Abstands und der vier warmen COMPB-Zeiten. Das erste B- und das erste Überlaufflag liegen jeweils frühestens 1.486 Takte nach TX-Auswahl. Die Prüfung endet an der ersten freien Empfangslücke.

## Warum der Vordergrund nur sieben Sendestellen betrifft

An 520 der 527 TX-Stellen hat der alte Timer1 vor RETI mindestens sieben weitere Öffnungen. Für diese Stellen verwendet der Prüfer die bisherigen Zeitgrenzen mit den möglichen E-Neufreigaben des alten Timer1. Die Schnittmenge der zulässigen Phasen ist genau die oben angegebene Menge. Der Vordergrund kommt in der ersten Folge hier nicht mehr zum Zuge.

Für die sieben übrigen Stellen gilt die [genaue Reihe bis RETI](solo_tx_last.md). Zu diesem Zeitpunkt hat der stationäre Abschluss den Vorhalt bereits auf null gesetzt. Der alte Timer1 schaltet den Extruderdienst ab diesen Stellen nicht mehr neu frei. Beim nächsten Eintritt sind der aktive Zeiger und die Queue leer. Der Prüfer berechnet die ersten fünf Öffnungen erneut mit den Leerlaufentscheidungen.

| Flagtests des alten Timer1 | Ab 0x28454 bis RETI | Erste fünf Öffnungen des nächsten Timer1 |
|---|---:|---|
| Beide frei | 263 | 172, 173, 174, 239, 240 |
| Nur erster gesetzt | 265 | 172, 173, 174, 239, 240 |
| Nur zweiter gesetzt | 275 | 204, 205, 206, 224, 225 |
| Beide gesetzt | 277 | 162, 163, 164, 182, 183 |

Bei jeder Auswahl zählt der Prüfer die bis dahin zulässigen Vordergrundbefehle und die gesperrten Abschnitte. Er probiert den Eintritt des nächsten Timer1 nach jeder dieser Fortsetzungen. Ein weiterer Rückweg aus diesem neuen Timer1 vor der fünften Öffnung entfällt.

## Wenn M400 die E-Ausgabe erneut startet

Der [Vordergrundprüfer](solo_tx_wait.md) erfasst die elf möglichen Eintrittsstellen vor dem Aufruf bei 0xa046. Der erste COMPA eines Paares muss die E-Ausgabe abschalten. Der Neustart setzt bei Vorhalt null einen Saldo entgegen der bisherigen Richtung voraus. Daher genügen die [Leerlaufpreise](solo_adc_idle.md) von 170 und 202 Takten. Die für diese Schlussfolgerung nötigen Werte bleiben erhalten. Die beiden indirekten Schreiber vor dem Löschen des Zeigers betreffen die Queue. Die weiteren indirekten Zugriffe gehen in die Leerlaufplanung. Ein einzelner COMPA darf 233 Takte benötigen.

Die Summe bis zur n-ten RX-Auswahl umfasst TX bis 84, die Kosten der ersten n plus ein oder zwei Öffnungen, die angesetzten COMPA-Dienste und 82 je vorausgegangenem RX. Auch bei einer erst später wirksamen Neufreigabe zählt der Prüfer beide Dienste bereits vollständig. Es ergeben sich für alle sieben mal elf Paare folgende Obergrenzen in CPU-Takten.

| Dienste | RX1 ausgewählt | RX1 gelesen | RX2 ausgewählt | RX3 ausgewählt | RX3 beendet |
|---|---:|---:|---:|---:|---:|
| Höchstens ein COMPA | 1.127 | 1.160 | 1.211 | 1.311 | 1.393 |
| Zwei COMPA | 1.245 | 1.278 | 1.345 | 1.432 | 1.514 |

Die längste Auswahlzeit bleibt kleiner als 1.486. Damit kann weder B noch der Überlauf eine dieser Auswahlen gewinnen. Beide dürfen während des letzten RX fällig werden. Dessen Abschluss erfolgt spätestens bei 1.514 und damit vor dem vierten möglichen Byte bei 1.920. Eine frühere Lücke beendet die Prüfung schon vorher. Die erste Lesung bei höchstens **1.278** hat zwei Takte Abstand zur strikten Grenze 1.280. Für die zweite und dritte Lesung gelten 1.920 und 2.560. Diese Rechnung ist keine Aussage über spätere Empfangsfolgen.

## Andere Vordergrundstellen

Von 48 möglichen Vorgängern der [sechs Freigabeaufrufe](solo_adc_rearm.md#wer-tatsächlich-freigeben-kann) bleiben im regulären Betrieb elf übrig. Das setzt voraus, dass Kalibrierungswechsel, Pause, Druckstopp und Abschlussrückzug ausgeschlossen sind. Zusätzlich gelten die [Fehler- und Stoppausschlüsse für den Vordergrund](solo_adc_queue.md), insbesondere bei 0xdc16. Außerhalb dieser elf Stellen entfällt damit eine E-Neufreigabe für die ersten sieben Öffnungen. Die gemeinsame Rechnung darf insbesondere die Abkürzung für eine belegte Queue nicht benutzen. Von den übrigen 84.504 Vordergrundstellen mit je sieben frühen Sendestellen bleiben in der warmen Rechnung folgende Fälle übrig.

| Zulässige Synchronisierungen je Momentaufnahme | TX höchstens | B und Überlauf frühestens | Offene Paare |
|---:|---:|---:|---:|
| 1 | 84 | 1.486 | 14 |
| 1 | 84 | 1.532 | 5 |
| 0 | 84 | 1.486 | 2 |
| 0 | 74 | 1.486 | 0 |

Die beiden Paare ohne Synchronisierung betreffen 0x2ca4e mit 0xf08c oder 0x2b4f8. Für 74 Takte muss der [Marker](solo_tx_marker.md) frei sein. Die Zusatzannahmen dieser Tabelle betreffen nur die übrigen Adressen. Die elf Stellen der M400-Freigabe benötigen keine solche Verschärfung. `releaseProof=False`.

## Alle Vordergrundadressen bei späterem Extruderdienst

**Auch mit einer möglichen Synchronisierung reicht es für alle 84.515 Vordergrundstellen, wenn bei den noch offenen Paaren der erste Extruderdienst spät genug beginnen kann.** Die elf möglichen Freigabestellen behalten die obige direkte Rechnung, ohne eine spätere Auswahl zu fordern.

Für die übrigen Paare setzt der Prüfer bei 0xe436 und 0xe438 den [regulären Vorlauf der Heizfreigabe](solo_tx_heater.md) voraus. Dazu gehören die letzten 64 abgeschlossenen warmen COMPB-Dienste und bei positiver Leistung des ersten Heizkanals dessen gültiger Vergleich. Eine belegte Queue wird weiterhin nicht unterstellt. Für die offenen Paare verfolgt der Prüfer bis zu sieben Auswahlen, einschließlich der Rückkehr aus dem alten Timer1 und eines möglichen neuen Timer1 mit leerer Queue. Er wertet die zulässigen Dienstfolgen mit den vier COMPB-Zeiten getrennt aus.

| B und Überlauf frühestens | Gemeinsame Phasen | TX höchstens | Früheste zugelassene COMPA-Auswahl | Offene Phasen einen Takt früher |
|---:|---:|---:|---:|---:|
| 1.486 | 10.380 | 84 | 1.125 | 80 |
| 1.486 | 10.380 | 74 | 1.115 | 40 |
| 1.532 | 10.196 | 84 | 1.084 | 10.196 |
| 1.532 | 10.196 | 74 | 1.074 | 10.196 |

Die Zeiten zählen ab TX-Auswahl. In jeder Gegenprobe bleibt genau das Paar 0x28454 mit 0xe438 offen. Zu prüfen bleibt jeweils, ob die reale erste COMPA-Auswahl die verwendete Untergrenze einhält. Die Gegenprobe beschreibt die Grenze der Abschätzung. Sie weist keinen Überlauf nach.

## Welche Timerstände genügen

**Von den 14 Paaren brauchen unter den genannten warmen Bedingungen noch fünf eine Zusatzbedingung.** Bei freiem TX-Marker sind es drei. Die [Aufteilung nach der ersten Extruderauswahl](solo_tx_drain_phase.py) führt für jedes Paar alle erlaubten Fortsetzungen bis zu sieben Öffnungen getrennt weiter. In den neun übrigen Fällen darf COMPA schon bei der ersten Öffnung beginnen.

| Rückkehr aus TX | Rückkehr ins Hauptprogramm | COMPA frühestens bei TX bis 84 | Mit freiem Marker und TX bis 74 | Ausreichender Abstand des Timervergleichs in Zählschritten |
|---|---|---:|---:|---:|
| 0x2ca4e | 0xf08c oder 0x2b4f8 | 90 | frei | 2 bei TX bis 84 |
| 0x2ca4e | 0xe438 | 90 | 80 | 2 |
| 0x28454 | 0xe436 | 363 | 353 | 6 |
| 0x28454 | 0xe438 | 1.084, in 80 Phasen 1.125 | 1.074, in 40 Phasen 1.115 | 17, in den Sonderfällen 18 |

Die COMPA-Grenzen zählen CPU-Takte seit TX-Auswahl. Die letzte Spalte verwendet Timer0 mit Vorteiler 64. Die Sonderfälle liegen außerhalb der gemeinsam betrachteten 10.196 Phasen, aber innerhalb der 10.380. Jede einzelne Grenze hat eine Gegenprobe einen Takt früher.

**Für die fünf Paare kann der Zustand bei TX-Auswahl die Zeitbedingung auf drei Arten belegen.**

- Ist OCIE0A aus, bleibt der Dienst in dieser ersten Folge gesperrt. Weder der alte Rest des stationären Abschlusses noch der leere Folgeaufruf oder die fünf hier betrachteten Rückkehrpaare können ihn innerhalb der sieben Öffnungen freigeben. Die elf Warteadressen mit möglichem Neustart sind gesondert geprüft.
- Ist OCIE0A an, muss bei TX-Auswahl das höher priorisierte Vergleichsflag frei sein. Bei unverändertem Vergleich ohne zurückbehaltene alte Gleichheit sei d die vorzeichenlose 8-Bit-Differenz OCR0A minus TCNT0 **zum selben Zeitpunkt**. Das nächste Flag folgt nach 64 × d plus den 1 bis 64 Takten bis zur nächsten Timerflanke. Der Prüfer gleicht die Formel für alle 4.194.304 Zustände mit dem Timer des Beobachters ab. Bei 0x28454 mit 0xe438 und TX bis 84 reichen in 815 Phasen bereits 16 Zählschritte, in 9.485 Phasen 17 und in 80 Phasen 18.
- Ist seit der letzten COMPA-Auswahl keine Neufreigabe erfolgt und gilt der volle [autonome Abstand](solo_tx_rearm.md) von 2.470 Takten, darf die letzte Auswahl höchstens 2.470 minus der jeweiligen Grenze zurückliegen. Im engsten Fall sind das 1.345 Takte. Nach einer Neufreigabe entfällt diese Begründung.

Die Schranken beschreiben hinreichende Eintrittszustände. Sie belegen weder ein generelles Zeitlimit für den Extruder noch, dass jedes Druckprofil genau diese Zustände erreicht. Die Registerwerte werden im Modell geprüft. Die Firmware enthält keine zusätzliche Abfrage.
