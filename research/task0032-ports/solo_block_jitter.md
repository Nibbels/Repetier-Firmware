# RF2000 Solo · Verschobene Buchungen und offener E-Saldo

**Unter den unten genannten Bedingungen bleibt der Saldo in allen 28 Blockfolgen zwischen −2 und +4.** Die Rechnung verschiebt jede Grundbuchung, jede mögliche Vorhaltänderung und die erste Entleerungsanforderung um bis zu 640 CPU-Takte in beide Richtungen. Sie erhält die Reihenfolge. Die 640 Takte entsprechen einer Bytezeit bei 250.000 Baud und 16 MHz. Sie sind eine gewählte Vergleichsgröße. Der tatsächliche zeitliche Versatz der Firmware ist damit nicht begrenzt.

Die Tabelle zeigt Obergrenzen in CPU-Takten von der Anforderung eines Motorschritts bis zum Puls oder zur Rücknahme. Die 14 Fahrten mit F5880 umfassen je Programm die ursprüngliche Blockfolge, die 400-ms-Kontrolle und fünf Änderungen der ersten beiden Pausen. Die [aufgezeichneten Verläufe](solo_block_supply.md) bleiben unverändert.

| Zulässige Verschiebung je Zeitpunkt | F5880 auf #2995 | F5880 mit halbiertem Zuschlag | Alle Vorschübe und Pausen | Ab Entleerungsanforderung bis zum letzten Puls |
|---:|---:|---:|---:|---:|
| 0 | 122.139 | 149.500 | 215.224 | 25.196 |
| ±64 | 122.267 | 149.628 | 215.352 | 25.196 |
| ±640 | 135.231 | 150.780 | 216.504 | 25.196 |

Die größte Grenze betrifft jeweils F7260. Bei der unveränderten ursprünglichen F5880-Folge steigt der Wert von 106.745 auf 135.231 Takte. Das ist mehr als der Abstand zwischen frühestem Anfang und spätestem Ende derselben Forderung zusätzlich erlauben würde. Andere Reihenfolgen von E-Dienst und Vorhaltberechnung können andere offene Forderungen erzeugen. Die Rechnung liefert eine Obermenge. Sie belegt keine tatsächlich so lange Wartezeit.

## Voraussetzungen

Die [Rechnung](solo_block_jitter.py) behält die 734 positiven Grundbuchungen je Auftrag und alle Produkte aus Schrittrate und Verstärkung bei. Zwischen zwei Veröffentlichungen darf Timer0 den Extruder früher oder später bedienen. Der Vorhalt wird an jeder Stelle für jeden möglichen Saldo neu berechnet. Der gesperrte Zugriff und die zugehörige Buchung sind gegenüber dem E-Dienst atomar. Wie bei der [Rechnung mit festen Zeiten](solo_gain.md#wenn-der-e-dienst-zu-anderen-zeiten-läuft) liegt der Modellzeitpunkt 22 Takte nach Eintritt in die Vorhaltübergabe, auch bei unverändertem Ziel.

Es gelten die [bedingten Fristen des E-Dienstes](solo_booking.md) mit ununterbrochener Zuständigkeit, Advance und I = 36. Nach Bedienbarkeit stehen bis zum ersten Puls höchstens 19.585 Takte zur Verfügung, danach 6.666 Takte je Folgepuls. Bei einer wirksamen Änderung beginnt die erste Frist neu, außer vor und nach der Änderung bleiben wenigstens zwei Schritte desselben Vorzeichens offen. Eine unveränderte Anforderung verlängert keine Frist. Ein einzelner Gegenschritt darf bis zu weiterer Arbeit, Rücknahme oder Entleerung offenbleiben. Nach dem Eintritt in die Entleerung mit Vorhalt null und ohne weitere Buchung gilt für den ersten Puls eine Frist von 18.530 Takten.

## Zeitrechnung über alle Intervallgrenzen

Seien t und b zwei aufeinanderfolgende geplante Zeitpunkte, J die erlaubte Verschiebung und D der späteste absolute Termin des ersten bedienbaren Pulses. Die Zeitpunkte müssen auch nach Verschiebung streng geordnet sein. Der Dienst arbeitet im links geschlossenen, rechts offenen Intervall.

- Bei neuer Frist ist D höchstens t + J + 19.585. Bei übernommener Frist bleibt der absolute Grenzwert erhalten. Dadurch addieren sich die Verschiebungen bei unveränderten Zielen nicht auf.
- Null Pulse sind bei bedienbarem Auftrag möglich, wenn D mindestens b − J beträgt. Ein bereits ausgeführter Richtungswechsel ohne Puls bleibt dabei möglich.
- Für n positive oder negative Pulse muss die Mindestdauer in das längste Intervall b − t + 2J passen. Sie beträgt 2.304 × (n − 1) Takte zuzüglich 2.560 Takten bei nötigem Richtungswechsel. Eine vorherige Abkühlzeit wird zugunsten der Obermenge weggelassen.
- Der letzte dieser Pulse liegt spätestens bei min(b + J, D + (n − 1) × 6.666). Bleibt danach Bedarf, muss der daraus berechnete Folgetermin mindestens b − J erreichen. Ist alles erledigt, entfällt diese Bedingung.
- Beim Zusammenführen gleicher Zustände aus Vorhalt, Saldo und Richtung bleibt der späteste Termin erhalten. Für jede noch offene Motorposition bleibt der früheste Beginn erhalten. Pulse entfernen die nächstgelegenen Positionen, Rücknahmen die entferntesten. Bei einem Vorzeichenwechsel beginnen alle neu offenen Positionen mit der neuen Buchung. Die jeweils ungünstigsten Werte müssen nicht gemeinsam erreichbar sein.

Die Motorposition relativ zur Grundextrusion liegt über alle Rechnungen zwischen −1 und +42. Darin ist der Vorhalt enthalten. Zum Beginn der Entleerung bleiben zwischen −2 und null Schritte offen. Die letzte Spalte der Tabelle gilt ab diesem Eintritt, unabhängig von dessen zeitlicher Verschiebung.

## Gegenprüfung und Reichweite

Bei J = 0 vergleicht der Prüfer nach jeder Veröffentlichung die Zustände und spätesten Fristen mit der [getrennten Aufzählung absoluter Fristen](solo_gain_feedback.py). Bei jeder der drei Einstellungen muss der aufgezeichnete Zustand vor jeder Buchung und vor der Entleerung enthalten sein. Das gilt auch für das Alter jeder offenen Position. Die beobachteten Extremwerte, zurückgenommenen Schritte und letzten E-Flanken werden gesondert abgeglichen.

Die [kleinen Zeitraster](solo_block_jitter_test.py) prüfen alle streng geordneten Verschiebungen um −1, 0 und +1 Takt an jeweils sechs Zeitpunkten in fünf Folgen. Dabei werden 3.159 Zeitfolgen und 130.707 Nachfolgezustände mit einzeln geführten Fristen und Motorpositionen abgeglichen. Zusätzliche Fälle prüfen die Mindestabstände, einen reinen Richtungswechsel, die Restfrist nach einem Puls und den Fall ohne Restforderung.

Die Eingaben enthalten weder frei veränderliche Raten und Produkte noch Änderungen der Geometrie, ECMP, Werkzeugwechsel oder Störungen der Zuständigkeit. Es bleibt nachzuweisen, unter welchen realen Nachschub- und Interruptbedingungen die Zeitintervalle und Dienstfristen gemeinsam gelten. Daraus folgt keine mechanische Toleranz oder Druckfreigabe.

## Wiederholung

Zuerst die [Blockfolgen mit ihren Kontrollen](solo_block_supply.md#wiederholung) vollständig prüfen. Der Zeitvergleich gleicht die Eingangsdateien je Serie mit den dort gebundenen Prüfsummen ab.

```sh
set -eu
python3 -B "$R/solo_block_jitter_test.py"
for mode in reference half
do
    python3 -B "$R/solo_block_jitter.py" "$OBJDUMP" "$g/$mode" "$mode" "$g/$mode-block" "$g/$mode-gap" "$g/$mode-supply" "$out/booking.json"
done
```
