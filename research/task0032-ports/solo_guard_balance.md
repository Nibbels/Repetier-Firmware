# Solo X44 · E-Saldo und die letzte TX-Stelle

**Bei 0x30d86 müssen ein ECMP-Zusatzschritt und ein Z-Korrekturimpuls im selben Timer1-Durchlauf zusammentreffen, damit die bisherige Empfangsfrist noch verfehlt werden kann.** Ein ECMP-Verhältnis ungleich null allein ist unkritisch. Mit beiden Ereignissen ergeben zwei konkrete lokale Ausführungen am Vierer-Abbild eine erste UDR0-Lesung nach 1.314 bzw. 1.285 Takten. Die allgemeine Schranke von 1.280 Takten gilt im untersuchten lokalen Modell damit nicht.

Wie bei der [Z-Bereitschaft](solo_guard_wake.md) gelten die [Bedingungen der laufenden Queue](solo_guard.md) bis zur ersten Empfangslücke. 2.652 andere TX-Stellen sowie ein einzelner COMPA-Dienst sind dort bereits abgedeckt. Bei der letzten Stelle bleiben die [Achsbedingungen](solo_guard_axes.md) gültig. Insbesondere erledigt eine aktive X- oder Y-Hauptachse in jedem gültigen Slot einen rechnerischen Schritt. Für die Hauptschrittzahl N liegt der normierte Fehler vor dem Slot zwischen 0 und N−1. Nach Abzug von N ist er negativ. Das gilt auch bei Gleichstand mit E. Der Restfall benötigt E als alleinige Hauptachse und mindestens eine aktive XY-Achse ohne Schritt.

## Gemeinsamer Zustand beider Dienste

Der [Prüfer](solo_guard_balance.py) verfolgt den E-Saldo über 1.149 Kombinationen aus Timer1-Zustand und Auswahlposition. Der erste COMPA muss abschalten. Der fehlerfreie Abschaltpfad über 0x25bf4 lässt nur folgende Salden p zu.

- Bei p = 0 kostet der erste Dienst höchstens 145 Takte. Bei gleicher gespeicherter Richtung und Grundschrittrichtung g startet schon die erste Buchung den Timer.
- Bei p = ±1 kostet er höchstens 168 Takte. Die Richtung weicht vom Vorzeichen von p ab, Advance ist aktiv und die Ausgabe leert ihren Restbestand noch nicht zwangsweise. Für p = −g führt die erste Buchung auf null. Nur die Zusatzbuchung ermöglicht einen Neustart.

Der zweite Dienst sieht p + g oder p + 2g. Bei abweichender Richtung entfällt der Pulszweig und die Kosten sinken von 234 auf höchstens 186 Takte. Der Prüfer testet sechs Fälle und wendet die [beiden Prüfungen der Dienstreihenfolge](solo_guard_gap.py) auf jeden verbleibenden Pfad an.

| Doppeldienst bei 0x30d86 | Zusatz vor Byte zwei | Letzte Auswahl | Erste Lesung | Zweite Lesung | Dritte Lesung |
|---|---:|---:|---:|---:|---:|
| Ohne Zusatzbuchung | 0 | 1.402 | 1.268 | 1.351 | 1.435 |
| Ohne Z-Korrekturimpuls | 0 | 1.366 | 1.232 | 1.315 | 1.399 |
| Beliebige Kombination | 70 | 1.483 | 1.349 | 1.432 | 1.516 |

Alle Angaben in CPU-Takten ab TX-Auswahl. COMPB und Überlauf bleiben bis Takt 1.532 ausgeschlossen. Im allgemeinen Fall genügen damit 70 zusätzliche Takte vor Byte zwei, bei 16 MHz also 4,375 µs. Mit 69 Takten fällt die erste Lesung im längsten Rechenpfad auf dieselbe Grenze wie Byte drei. Diese Zusatzzeit ist keine Zusicherung über den Sender.

## Zwei lokale Gegenbeispiele

Der AVR-Interpreter beginnt bei 0x30ca2 vor dem Kapazitätstest. Er führt die E-Schrittrechnung und ab 0x30d86 die tatsächlichen TX-, COMPA- und RX-Vektoren mit den dazwischenliegenden Timer1-Befehlen aus. Die Schrittzahlen sind X = 1, Y = 1, Z = 0, E = 3. Bei ECMP = 1/128 und Rest = 127/128 wird der Zusatzschritt fällig. Die Z-Korrektur geht von −90 auf −91. Der erste COMPA wird während TX fällig. Für den zweiten prüft der Interpreter die Zeit ab dem neuen OCR0A-Wert bis zur nächsten Auswahl einschließlich eines weiteren Timer0-Takts.

| Anfangszustand | TX | Timer1 gesamt bis RX | COMPA 1 | COMPA 2 | RX bis UDR0 | Erste Lesung |
|---|---:|---:|---:|---:|---:|---:|
| p = −1, Advance aktiv, Zählung aus | 74 | 808 | 168 | 231 | 33 | 1.314 |
| p = 0, Advance aus, Zählung positiver E-Schritte aktiv | 74 | 802 | 145 | 231 | 33 | 1.285 |

Bei Byteenden 1, 641 und 1.281 liegen beide Lesungen hinter Byte drei. Startzustände und Interruptphasen sind Modellvorgaben. Die Ausführung beweist weder deren gemeinsame Erreichbarkeit ab Reset noch einen realen Byteverlust. Der Versuch gilt nur für das lokale X44-Bild mit vier Abfragen. `releaseProof=False`.

Im Verzeichnis der Prüfer mit demselben OBJDUMP und den Eingaben der Vorgänger ausführen.

```sh
python3 -B solo_guard_balance.py /pfad/zu/1b16d032 /pfad/zu/four
```
