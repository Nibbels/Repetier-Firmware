# Gehaltener Schritt mit gebuchter Vorgeschichte

**Die 375 Primärschritte aus der [Flussrechnung](v1_flow.md) sind
mit einem durchgehend gehaltenen E-Schritt vereinbar.** Beide
Abläufe enden nach M400 bei genau 50 gerichteten Nettoflanken.
Die Aktivierung der E-Uhr und der Zeitpunkt der Deckung unterscheiden
sich deutlich. Die Flussfaktoren werden vor der echten Planung
gesetzt. Der tatsächliche zeitliche Verlauf einer DMS-Regelung
oder eines bestimmten Serverlaufs ist damit nicht vorgegeben.

[Prüfer](held.py) auf den beiden RF2000-X44-Bildern aus
[28e18589](revised.py), Diagnose nach fehlgeschlagenen Workflows.
Die [Zweiuhrrechnung](revised_mix.md) beginnt am ersten Timer1-Termin
mit Timer0-Phase null und I = 36, 16 MHz, Advance aktiv, ECMP null.
Beide Timer laufen einschließlich ihrer Verschachtelung. Ohne weitere
Last oder Empfang. Ab vorbereitetem Startpunkt des ersten Rechtecks
wird die erste Lage ab X33,17 Y1,27 Z0,20 mit der V1-Geometrie
ausgeführt. Maßgeblich sind die [Originalkoordinaten](../../joint/solo_host_job.py).
Die ersten elf XY-Linien buchen bei neutralem Fluss 48 Schritte.
Ab der zwölften gelten M221 33 % und DigitFlow 30 %. Darauf folgen
der erste Z-Wechsel und drei positive X-Linien. Die fünf letzten
Linien buchen 1, 0, 0, 0 und 1. Kein Neustart des E-Zustands.

* **Anschluss nach Leerung der ersten elf Linien.** Die letzte
  Rückflanke erfolgt bei 4.238.783. Nach Abschaltung der E-Uhr
  werden die nächsten fünf G1 geplant. Dieser Zeitaufwand bleibt
  ausgespart, die Timer setzen mit der gespeicherten Phase fort.
  Ab der 49. Grundbuchung im 789. Slot bleibt p = 1 bei h = 0,
  DIR rückwärts und abgeschalteter Uhr bis Slot 1.164. Auch der
  Vorhalt löst den Schritt unterwegs nicht aus. Die nächste
  Buchung schaltet ein. Bei der ersten steigenden Flanke sind seit
  der gehaltenen Buchung **2.658.573 Takte** vergangen, rund 166 ms.
  Die zweite Flanke deckt die 50. Buchung.
* **Alle 16 Linien vorgeplant.** Bereits bei der Übergabe zur
  zwölften Drucklinie sinkt der Vorhalt. Noch nach der 49. Buchung
  erfolgen Rückpulse, der letzte bei 4.443.813. Die 50. Buchung
  bleibt einzeln gegen DIR gehalten. Die Entleerung von M400 gibt
  die Richtung frei und der fehlende Vorwärtspuls erfolgt.

| G1-Planung | Buchung 49 | Buchung 50 | Netto vor M400 | Durch M400 |
|---|---:|---:|---:|---:|
| Mit Unterbrechung | 4.289.574 | 6.944.999 | 50 | 0 |
| Zusammen | 4.036.205 | 6.348.497 | 49 | +1 |

Beide Wege enthalten 714 X-, 374 Y- und 154 Z-Flanken. Die Summe
Motor + p − h stimmt an jeder äußeren ISR-Grenze. M400 wird
anschließend mit separat ausgeführten Vergleichen vom erreichten
Zustand aus geprüft. Die 166 ms sind ein Beispiel für die Zeit
bis zur ersten Flanke. Sie begrenzen weder einen Wartezustand
ohne Nachschub noch die Dauer von M400.

## Allgemeine Grenze für die V1-Geometrie

Für diese Geometrie, auch bei den übrigen Mengenfaktoren aus der
Flussrechnung, verbessert die [gekürzte Arbeit](revised_credit.md)
die Obergrenze auf **−46 ≤ q ≤ 6**, somit −46 ≤ p ≤ 52. Die vier
Slots je Buchung und der Vorhaltdeckel 46 sind unverändert. Bei
zusätzlich gesicherter Zeitbedienung reichen für sechs ausführbare
Vorwärtsschritte 19.585 + 5 × 6.922 = **54.195 Takte** ab Buchung.
Am stehenden Ende bleibt −6 ≤ q ≤ 1. Die Frist ab fortgesetzter
Entleerung beträgt bei gleichem Dienst höchstens 53.140 Takte.

Ab `research/task0032-ports` das Modul `parallel.b.held` mit aktiven
Assertions, Quellwurzel und beiden ZIPs gemäß [revised_check](revised_check.md)
ausführen. Keine Rohspuren erforderlich.
