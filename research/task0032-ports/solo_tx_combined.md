# Solo X44 · Gemeinsame RX-Prüfung nach der Rückkehr aus TX

**418 Adresspaare bleiben im breiten Fall offen, 313 bei fortgesetzter Fahrt.** Das sind 62 bzw. 41 weniger als nach der [Stoppprüfung](solo_tx_fg_stop.md). Ein offenes Paar bezeichnet eine Rückkehrstelle im alten Timer1 und eine Stelle des unterbrochenen Vordergrunds, für die mindestens eine der 10.196 gemeinsamen Phasen noch keinen hinreichenden Zeitnachweis hat. Die Zahl misst keine Ausfallrate.

## Ein gemeinsamer Ausgangszustand

Der [Prüfer](solo_tx_combined.py) führt alle Schritte auf demselben RF2000-X44 aus #2995 aus. Er reicht für jedes Paar genau die noch offenen Phasen weiter. Bei mehreren möglichen Wegen muss jede Alternative die betreffende Phase abdecken. Die ursprünglichen Eingangsprüfungen bleiben aktiv. Die Reihenfolge in der Tabelle gilt für die gemeinsame Ausführung. Einzelprüfungen im selben Verzeichnis beginnen teilweise direkt nach der Stoppprüfung.

| Nachweis | Breit | Breit, TX frei | Fahrt | Fahrt, TX frei |
|---|---:|---:|---:|---:|
| Bisher | 480 | 440 | 354 | 322 |
| [Widerruf der Kraftmessung](solo_tx_strain_revoke.md) | 469 | 429 | 343 | 311 |
| [Wiederholung wegen Z oder E](solo_tx_strain_retry.md) | 461 | 421 | 335 | 303 |
| [Zeit seit der Heizfreigabe](solo_tx_heat_clock.md) | 455 | 415 | 335 | 303 |
| [Timer3 für Vordergrund und COMPB](solo_tx_heat_shared.md) | 453 | 412 | 333 | 300 |
| [Beide Heizanforderungen null](solo_tx_heat_off.md) | 438 | 399 | 330 | 298 |
| [Watchdog und Leistungsmaske](solo_tx_watchdog.md) | 434 | 395 | 329 | 298 |
| [Zulassung der Z-Direktfahrt](solo_tx_scan_arm.md) | 418 | 379 | 313 | 282 |

Für den normalen TX gelten höchstens 84 eigene Takte, bei freiem Marker 74. Bei der Kraftmessung bleiben in beiden Klassen 55 bzw. 51 Paare offen. Die beiden Z-Wartestellen 0xec26 und 0xec24 betreffen im breiten Modell 95 und 54 Paare. Bei fortgesetzter Fahrt sind es 83 und 46.

| Klasse | TX bis | Timer1-Stellen | Vordergrundstellen | Offene Kombinationen aus Paar und Phase |
|---|---:|---:|---:|---:|
| Breit | 84 | 14 | 112 | 3.176.099 |
| Breit | 74 | 14 | 102 | 2.905.437 |
| Fortgesetzte Fahrt | 84 | 12 | 96 | 2.486.086 |
| Fortgesetzte Fahrt | 74 | 12 | 86 | 2.258.761 |

## Erste COMPA-Auswahl und zusätzlich benötigte Timer1-Abstände

Die [bisherige Fristrechnung](solo_tx_selection.md) beginnt hier mit den verbleibenden Paaren der fortgesetzten Fahrt. Für den einfachen Nachweis muss die letzte erforderliche Auswahl vor der frühesten Möglichkeit für COMPB oder Überlauf bei Takt 1.532 liegen. Die individuelle Timer1-Frist liegt jeweils einen Takt später als diese letzte Auswahl. Alle Zeiten zählen ab der TX-Auswahl.

| TX bis | COMPA frühestens | Ohne zusätzliche Timer1-Frist noch offen | Davon mit Frist abgedeckt | Weiter offen | Größte verwendete Frist |
|---:|---:|---:|---:|---:|---:|
| 84 | 1 | 313 | 258 | 55 | 1.532 |
| 84 | 1.339 | 30 | 28 | 2 | 1.323 |
| 84 | 1.397 | 22 | 21 | 1 | 1.397 |
| 84 | 1.398 | 22 | 22 | 0 | 1.398 |
| 74 | 1 | 282 | 231 | 51 | 1.523 |
| 74 | 1.329 | 30 | 28 | 2 | 1.313 |
| 74 | 1.387 | 22 | 21 | 1 | 1.387 |
| 74 | 1.388 | 22 | 22 | 0 | 1.388 |

Bei COMPA ab 1.398 und TX bis 84 genügen für 291 Paare die bisherigen Timer1-Bedingungen. Die zusätzlichen 22 Fristen gibt der Prüfer als `COMBINED_T1` aus. Bei einem Takt weniger bleibt in dieser Rechnung 0xec26 mit 0xe438 offen. Für die spätere Auswahl wird erneut mit den allgemeinen Vordergrundzeiten je Klasse gerechnet, soweit ein kürzerer Verlauf nur für eine einzelne Verzweigung nachgewiesen wurde.

Die Ziele sind eine erste Empfangslücke vor Takt 2.560 und rechtzeitige Lesezugriffe innerhalb von sieben Auswahlen. Für die fortgesetzte Fahrt gelten insbesondere regulärer ADC-Vorlauf, zweiter Widerruf, laufende Queue, keine erneute E-Freigabe im Vordergrund und der autonome Abstand bei I = 36. Jeder neue Timer1 muss bei vollständiger Ausführung in die geprüfte Klasse fallen. Die tatsächliche Einhaltung der Zeitbedingungen, andere Fehlerbehandlungen, aktive Direktfahrten und die anschließenden RX-Folgen bleiben offen. `releaseProof=False`.

## Wiederholung

Mit aktiven Assertions und denselben drei Eingaben wie die Stoppprüfung ausführen. Die zwölf Prüffälle enthalten auch die früheren Grenzen bei COMPA ab 1.450 und 2.531 Takten.

```sh
python3 -B solo_tx_combined.py /pfad/zu/1b16d032 /pfad/zu/0e71ea8a /pfad/zu/2995.zip
```
