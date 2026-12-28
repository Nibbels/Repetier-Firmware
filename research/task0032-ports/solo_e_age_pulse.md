# Solo X44 · Wann auch der letzte E-Schritt folgt

**Die gebuchte Grundmenge einschließlich ECMP ist bei fortgesetzter Vorwärtsextrusion nach spätestens 32.917 CPU-Takten vollständig gedeckt** (2,058 ms bei 16 MHz), wenn bei der Buchung mindestens zwei Schritte zur Grundmenge fehlen oder DIR bereits passt. Ist die Schwelle schon erreicht, entfällt die Wartezeit. Für einen einzelnen fehlenden Schritt mit anderer oder unbekannter Richtung bleibt die [Halteentscheidung](solo_handoff.md) relevant.

Grundlage sind die [Buchungs- und Dienstbedingungen](solo_e_age.md) mit F = 19.585, B = 6.666, I = 36 und höchstens 40 Ticks alter Restwartezeit. Arduino #2997 hat für X44 dasselbe ELF wie #2995. Der [Prüfer](solo_e_age_pulse.py) berechnet die IRQ-Preise erneut für Arduino und prüft das Verhalten zusätzlich im nativen AVR-Bild #1433. Die Zeitgrenzen sind bedingt und beziehen sich auf Arduino.

## Beliebige feste Schwelle

Orientiere die Bewegung mit s = ±1. Ab einer Buchung oder Vorhaltänderung bei a sei v eine feste Schwelle mit sG ≥ v bis zu ihrem Erreichen. G ist das Ziel einschließlich Vorhalt und M die Nettosumme der E-Flanken. Es fehlen d = v − sM(a) > 0 Schritte. Änderungen des Ziels oberhalb der Schwelle sind erlaubt, auch Rücknahmen bis genau v. Für sM ≥ v gelten die folgenden Obergrenzen in CPU-Takten ab a.

| d | DIR passt | DIR anders oder unbekannt |
|---:|---:|---:|
| 1 | 12.663 | ohne weitere Bedingung unbeschränkt |
| 2 | 19.329 | 26.251 |
| 5 | 39.327 | 46.249 |
| 25 | 172.647 | 179.569 |
| 39 | 265.971 | 272.893 |

Solange mindestens zwei Schritte bis v fehlen, ist der Dienst auch bei falscher Richtung angefordert. Der erste Puls braucht höchstens F. Bei passender Richtung entfällt die Wartezeit für DIR von 42 × 64 + 4.234 Takten, der erste Puls braucht somit höchstens 12.663. Das gilt dann auch bei d = 1. Nach dem ersten Puls passt DIR bis zum Erreichen von v. Jeder Puls lässt den Vergleich für die volle Wartezeit aktiv. Neue Buchungen oder Vorhaltänderungen verschieben das aktive Vergleichsziel nicht. Deshalb kosten die übrigen d − 1 Pulse höchstens je B, einschließlich des letzten.

Für die [Grundmengengrenze](solo_e_age.md) setze v = b(a) vorwärts oder v = −b(a) − L rückwärts und behalte deren Fortsetzungsbedingung bei. Bis v − 1 gelten F + δB. Für d ≥ 2 hat bis dahin mindestens ein Puls die Richtung bestätigt, sofern v noch aussteht. Für d = 1 mit passendem DIR reicht schon die erste Tabellenzeile. Somit genügen **F + (δ + 1) B**, ohne ECMP also 26.251 Takte. Für das volle Ziel v = sG(a) mit fortbestehender Schwelle kommen höchstens h B hinzu, wobei h vorwärts der aktuelle Vorhalt und rückwärts sein Abstand zur Obergrenze L ist. Beispielsweise genügen mit ECMP bei h ≤ 34 insgesamt 259.561 Takte. Es gilt jeweils auch die kleinere direkte Grenze aus d und DIR.

## Gegenprobe mit einem verbleibenden Schritt

Zwei gleichgerichtete Grundbuchungen fordern bei zunächst anderer oder unbekannter Richtung einen Wechsel an. Nimmt eine Gegenbuchung einen Schritt **vor dem DIR-Schreiben** zurück, schaltet COMPA beim Rest von eins ohne Puls ab. Erfolgt die Rücknahme **nach dem DIR-Schreiben**, liefert COMPA den letzten Puls. Fehlt dauerhaft nur ein Schritt, startet ein kurzzeitiger zweiter Schritt allein also noch keine verlässliche Frist. Weitere Proben prüfen Aufhebung, Nachschub und explizite Entleerung.

Je Bild laufen 366 Folgen ab Vorhaltänderung, 80 Folgen ab Grundbuchung und 702 einzelne COMPA-Übergänge. Für jeden Einzelübergang prüft das Skript alle verbleibenden Schwellenabstände bis zum Betrag der offenen Schuld, ausgenommen den ungesicherten Einzelschritt. Bei 13.572 Kombinationen sinkt die Summe aus verbleibendem Abstand, noch nötigem DIR-Wechsel und alter gespeicherter Wartezeit (als Indikator) um genau eins je Dienst. Beide Bilder ergeben je 6.206 COMPA-Aufrufe, 4.972 STEP-Flankenpaare mit 31 Takten Pulsbreite und 396 DIR-Schreibzugriffe. Die Funktionsproben enthalten künstliche Randzustände, etwa Vorhalt bis 40. Zwischen Aufrufen läuft keine simulierte Uhr. Keine Hardwareprüfung. `releaseProof=False`.

## Wiederholung

Mit sauberem Checkout `22defc3618ba3445c4eafe324529fe8e9aa73f17`, Python ab 3.11, NetworkX 3.4.2, aktiven Assertions und den vollständigen CI-Archiven.

```sh
python3 -B "$R/solo_e_age_pulse.py" "$CURRENT" 2997.zip 1433.zip
```
