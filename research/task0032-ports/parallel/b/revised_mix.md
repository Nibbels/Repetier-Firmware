# Richtungswechsel nach Beschränkung der ECMP auf positive XY-Fahrten

**Die erste stationäre E-Buchung nach dem Rückzug bleibt mit Advance
auch bei maximalem Rest gehalten.** Das erste folgende X kann unmittelbar
zwei Schritte buchen. Von einem zusätzlichen Schritt bei E allein
auszugehen würde die Richtung und den Zustand des Timers falsch
vorhersagen.

Stand `28e18589`, RF2000-X44. **Nur Diagnose.** Die Läufe
[Arduino #3001](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53155858556)
und [Native #1437](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53155858572)
sind fehlgeschlagen, beim Hosttest `task0032-refill-arrival` bzw.
beim Bildvergleich. [Archiv- und Bildprüfung](revised.py) für genau
diese Eingaben. Die lokalen Befunde auf beiden verknüpften Programmen
ersetzen keine grüne CI oder gemeinsame Zeitprüfung.

Der [Prüfer](revised_mix.py) verwendet die [sieben G1](density.md)
und das [Modell mit Timer1 und COMPA](density_mix.md). Er plant vor
Beginn aller Timer, kontrolliert Geometrie, Raten und Anschluss und
führt die Vektoren mit Verschachtelung aus. I = 36 bei 16 MHz, DIR
anfangs rückwärts, kein offener Auftrag, keine Last durch UART, ADC,
PWM oder andere Dienste. Der zweite Block ändert nur die absoluten
E-Ziele der letzten X- und Y-Linie auf 3/8 und 5/8 mm. Dadurch ergeben
sich je 70 E auf 76 Primärschritte, vMax 7.339 und 7.540, Q16-Faktor
je 1.207 bei 20 ms Advance. Die gemeinsame Übergaberate bleibt 987.

## Nahe am Übertrag

Der vorbereitete Rest 2.097.130 lässt nach 35 XY-Grundbuchungen mit
je 419.431 ECMP-Einheiten genau 2²³ − 1 übrig. Über alle 70 negativen
und 70 positiven E-Buchungen ohne XY bleibt dieser Wert erhalten.
Die Tabelle zeigt **p / h / DIR / OCIE0A** nach der jeweiligen
produktiven Timer1-Rückkehr mit Advance, Timer0-Phase 39 in CPU-Takten.

| Grenzstelle | Siebenerblock | Dichter Schluss |
|---|---|---|
| Letztes Y vor Rückzug | −4 / 0 / − / an | −4 / 0 / − / an |
| Letzter Rückzugsschritt | 0 / 0 / − / an | 0 / 0 / − / an |
| Ende Leerfahrt | 0 / 0 / − / aus | 0 / 0 / − / aus |
| Erster Wiedervorschub | +1 / 0 / − / aus | +1 / 0 / − / aus |
| Letzter Wiedervorschub | 0 / 0 / + / an | 0 / 0 / + / an |
| X Anfang | +4 / 3 / + / an | +13 / 12 / + / an |
| X Ende | 0 / 5 / − / an | −2 / 19 / − / an |
| Y Anfang | +1 / 5 / − / aus | +4 / 22 / + / an |
| Y Ende | −4 / 0 / − / an | −12 / 0 / − / an |

Zwischen letzter negativer und erster positiver Grundbuchung vergehen
450.066 CPU-Takte mit und 450.704 ohne Advance. In beiden Fällen
ist zuvor das Restzeitwort null. Ohne Advance wird DIR bereits für
+1 gewählt. Die erste X-Buchung hebt die Grundsumme einschließlich
ECMP von 36 auf 38, der Rest fällt auf 419.430. In beiden Advance-
Fällen ist bis zur Rückkehr dieses Timer1 bereits ein Puls erfolgt.
Nach dem letzten Y fehlen noch vier bzw. zwölf Rückpulse.

## Fortgesetzter Dienst und Gegenproben

Alle Zeilen gelten auf beiden Bildern. Anteil 419.431 / 2²³ außer
beim synthetischen Belastungsfall mit Anteil eins. Die zweite Zahl
in der COMPA-Spalte zählt die in Timer1 verschachtelten Aufrufe.

| Block | Advance | Phase | Anfangsrest | COMPA, verschachtelt | Pulse, netto | Retry |
|---|---|---:|---:|---:|---:|---:|
| Sieben | an | 39 | 2.097.130 | 547, 307 | 289, +73 | 0 |
| Sieben | an | 39 | 6.291.476 | 549, 309 | 290, +74 | 0 |
| Sieben | an | 0 und 39 | 0 | 547, 308 | 289, +73 | 0 |
| Sieben | aus | 39 | 2.097.130 | 426, 260 | 213, +73 | 0 |
| Sieben, Anteil eins | aus | 0 | 0 | 493, 280 | 280, +140 | 0 |
| Dicht | an | 39 | 2.097.130 | 760, 366 | 502, +184 | 0 |
| Dicht | aus | 39 | 2.097.130 | 640, 365 | 324, +184 | 0 |
| Dicht, Anteil eins | aus | 0 | 0 | 767, 369 | 490, +350 | 3 |

Die [frühere Gegenprobe](density_mix.md) mit 6.291.476 Rest dreht DIR
jetzt ebenfalls erst nach der ersten stationären Buchung. Im dichten
Belastungsfall erreicht die Ausführung den Retry-Pfad `0x2dc6e` einmal
auf X und zweimal auf Y. Dabei bleiben Fehlerakkumulatoren, Restweg und
Buchungszahl gleich und XYZ pulst nicht. Beide Blöcke beenden alle
482 Primärschritte. Die 210 bzw. 315 Grundbuchungen passen zur
Bresenham-Folge. Nach jeder äußeren ISR gilt p − h = gebuchte Menge
einschließlich ECMP minus gerichtete Pulse. Die Wartefunktion von
M400 läuft hier erst nach Ausgleich und Abschaltung. Die
[Dienstgrenzen](revised_credit.md) sind getrennt zu prüfen.

Ab `research/task0032-ports` unter Python 3.12 mit aktiven Assertions
das Modul `parallel.b.revised_mix` mit der Quellwurzel `28e18589` und
den ZIP-Archiven #3001 und #1437 ausführen. Für die drei dichten
Profile den Aufruf mit zusätzlichem Argument `dense` wiederholen.
Der Vergleich umfasst die 14 Zustände vor und nach den ersten und
letzten produktiven Aufrufen, Zeitstempel, Rest und Motorsumme.
