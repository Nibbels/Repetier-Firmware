# Solo · Zwischen zwei möglichen Interruptannahmen

**Der größte gemessene Abstand beträgt 703 Takte.** Währenddessen bleibt der Prozessor für 488 Takte in Timer0 COMPB, für 213 Takte im unterbrochenen Timer1 und für zwei weitere Takte im Hauptprogramm. Das Maximum liegt in der 275-ms-Fahrt. Der längste zusammenhängende [Abschnitt ohne Hauptprogramm](solo_joint_cpu.md) derselben Fahrt dauert 6.412 Takte und enthält mehrere Möglichkeiten, einen Interrupt anzunehmen.

## Welche Zeit gemessen wird

Der [Beobachter](solo_joint_admit.py) prüft im AVR-Modell vor jeder Befehlsausführung, ob das globale I-Bit gesetzt ist und kein vorgeschriebener Folgebefehl aussteht. Ein Zeitpunkt zählt auch dann, wenn bereits ein Interrupt gewählt wird. Die empfangsspezifische Frage, ob ausgerechnet USART RX an die Reihe käme, berücksichtigt zusätzlich die Priorität der anderen anstehenden Dienste. Sie wird [getrennt beantwortet](solo_rx_windows.md). Der Abstand enthält die Ausführungszeit des Befehls am linken Rand oder die dort beginnende Interruptbedienung. Ein erstmals einen Takt später anstehendes Ereignis trifft frühestens nach dem um eins verminderten Abstand wieder auf eine solche Gelegenheit. Maskierung der einzelnen Quelle, Priorität und Ausführungszeit bis zum Registerzugriff kommen gegebenenfalls hinzu.

Die Messung beginnt nach Eintritt in die Hauptschleife. Vor der Pause verzweigt der Versuch in sechs vollständige Verläufe. Die beiden Zwischenwerte verschieben das Paket direkt beim Anstellen zum Versand. Das vollständige Ergebnis einschließlich aller Interrupts, Ein- und Ausgaben sowie Zeitstempel muss jeweils mit der schon geprüften Spur übereinstimmen. Im gemeinsamen Präfix werden die Zeitpunkte für jeden Verlauf mitgezählt. So ergeben sich über die sechs Verläufe 348.828.086 Gelegenheiten. Die Tabelle gibt den größten Abstand je Druckfolge an. Vor und nach dem Druck liegt das Maximum jeweils bei 675 Takten.

| Pause in Takten | Gelegenheiten im gesamten Lauf | Größter Abstand im Druck | Timer0 B darin | Timer1 darin | Hauptablauf darin |
|---:|---:|---:|---:|---:|---:|
| 0 | 57.490.720 | 594 | 592 | 2 | 0 |
| 1.986.084 | 57.822.238 | 661 | 488 | 173 | 0 |
| 3.200.000 | 57.848.194 | 593 | 592 | 1 | 0 |
| 3.690.019 | 57.997.874 | 593 | 592 | 1 | 0 |
| 4.400.000 | 58.226.428 | 703 | 488 | 213 | 2 |
| 8.000.000 | 59.442.632 | 593 | 592 | 1 | 0 |

## Gegenprüfung

Die [Auswertung](solo_joint_admit_check.py) gleicht jeden ausgewiesenen größten Abstand und die Maxima nach Art des gewählten Vektors mit der ursprünglichen Zeitspur ab. Keiner dieser Abschnitte darf eine weitere Interruptwahl enthalten. Bei den vier festen Pausen muss die Differenz zur Zahl der früher gemessenen RX-Gelegenheiten exakt der Summe der vorrangigen Auswahlen von Timer1, COMPA, COMPB und Überlauf entsprechen. Anfang, Ende und gewichtete Summe der Abstände müssen übereinstimmen. Vier Verfälschungen je Verlauf werden zurückgewiesen.

Der Abstand von 703 beginnt bei Takt 149.933.522 und endet bei 149.934.225. Der höchste gemessene Abstand nach Wahl von Timer1 ist 197, nach COMPA 391, nach Überlauf 294, nach RX 314, nach TX 289 und ohne Interruptwahl 457. Diese Werte betreffen ausschließlich die sechs betrachteten Druckabschnitte. Sie ersetzen weder den allgemeinen Fristnachweis noch die RX-Prüfung mit höher priorisierten Ankünften. Der Start vor der Hauptschleife ist ausgenommen.

## Wiederholung

[Die offiziellen Eingangsdaten und die RX-Verläufe](solo_rx_windows.md) einschließlich `rx/admission` und `rx/peaks` vorbereiten. `out/app` ist das aus dem offiziellen Archiv #2995 erstellte Verzeichnis. Das neue Zielverzeichnis darf noch nicht existieren. Aktive Assertions verwenden.

```sh
set -eu
pypy3 -B "$R/solo_joint_admit.py" "$FW" "$NEW" "$BOOT" "$OBJDUMP" "$out/app" "$ARDUINO" "$rx/global"
python3 -B "$R/solo_joint_admit_check.py" "$rx" "$rx/admission" "$rx/global"
```
