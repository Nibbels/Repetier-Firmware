# Solo X44 · E-Kapazität bei zwei endlichen Druckfolgen

**Bei aktivem Advance scheidet der Aufschub über `0x2dcd4` für die beiden geprüften Geometrien aus.** Das gilt auch dann, wenn Timer0 bis zur letzten Buchung keinen Puls ausgibt. Die Aussage betrifft die Aufnahme der E-Schritte in den Speicher. Die Pulsfristen und die Entleerung bleiben getrennte Fragen.

| Druckfolge nach dem ersten M400 | X-Schritte | E-Grundbuchungen | q bei positiver E-Richtung | Offener Auftrag p |
|---|---:|---:|---:|---:|
| [Gemischte Blöcke](solo_block_geometry.md) | 6.392 | 734 | −151 bis 1.468 | −151 bis 1.619 |
| [Kurze Linien ab X9,4](solo_e_levels.md) | 9.174 | 896 | −151 bis 1.792 | −151 bis 1.943 |

Es gelten die 256 absoluten G1 von N15 bis N270 mit 152,38 X- und 280 E-Schritten/mm, Advance 20 ms, anfangs leerem E-Auftrag und Vorhalt null. Vorausgesetzt sind die [gemischten](solo_block_serial.md) bzw. [kurzen](solo_booking.md) Linienprofile einschließlich der Rundungsreste, je einmal ausgeführt, ohne weitere Buchungsquelle, Profilwechsel innerhalb einer Linie, Fehler oder Werkzeugwechsel. Bei geänderten Sendepausen genügt dieselbe Geometrie. Zusätzliche Ausführungen einer wiederholten Linie müssen mitgezählt werden. Die Rechnung erlaubt je Grundbuchung einen ECMP-Zusatz gleicher Richtung.

## Warum die Kapazität reicht

Sei l der Vorhalt und q = p − l. Die Veröffentlichung eines neuen Vorhalts addiert dessen Änderung zu p und lässt q gleich. Jeder Puls bewegt q um eins auf −l zu. Bei Vorhalt zwischen null und 16.383 liegt q nach k Grundbuchungen daher immer zwischen −16.383 − 2k und 2k, selbst mit wechselnder E-Richtung. Der gespeicherte Auftrag p = q + l passt einschließlich der 8.192. Buchung in ein vorzeichenbehaftetes 16-Bit-Wort.

Für die Vorwärtsrichtung prüft das Programm bei `0x2d2c8` auf q < 16.383. Rückwärts verzweigt es bei `0x2d420` für q < −32.765 zum möglichen Aufschub. Vor jeder der ersten 8.192 Buchungen ist k höchstens 8.191. Damit reichen beide Reserven. Ohne Advance kann schon ein einzelner offener Schritt den Aufschub auslösen.

Für die Tabelle genügt ein engerer Bereich. Bei beiden Geometrien beträgt der größte Verstärkungsfaktor 152. Sogar mit Geschwindigkeit 65.535 beträgt der obere Teil des Produkts höchstens 151. Die Rundung in `trackLead` erhöht diesen Wert nur bei strikt größerem altem Vorhalt und kann die Grenze daher nie überschreiten. Bei ausschließlich positiven Grundbuchungen kann q höchstens bis −151 sinken.

## Bindung an das Programm

Der [Prüfer](solo_e_reserve.py) liest die V2-Pakete und wiederholt die [Bildprüfung](solo_tx_phase.md) für RF2000-X44 aus #2995. Er gleicht sechs archivierte Quelldateien mit dem sauberen Stand `1b16d032` ab. Es gelten dieselben Voraussetzungen zu gültigen Objekten, Stack, Registern und [verschachtelten Interrupts](solo_adc_z.md) sowie durchgehender Besitz durch die Queue und den E-Timer.

- Die E-Phase beginnt bei null. Pro freigegebenem Slot wird ΔE abgezogen und bei negativem Ergebnis die Zahl der Primärschritte addiert. Nur dieser Übertrag erlaubt eine Grundbuchung. Zwischen geöffneter E-Rechnung und dem Herunterzählen der Restschritte liegen 2.906 Zustände ohne Zyklus. Jeder Weg passiert das Herunterzählen. Der ECMP-Zusatz setzt die Grundbuchung voraus. Beide Schreibfolgen bleiben unter Interruptsperre.
- Die Prüfung erfasst die direkten Schreibstellen, die Vorhaltänderung und die indirekte Pulsbuchung bei `0xda46` und `0xda48`. Sie testet die Vergleiche über alle 65.536 Wortwerte. Im Graphen mit 30.531 Zuständen führen nach Ausschluss der drei unvereinbaren Kanten keine Wege zum Aufschub. Jede einzeln wieder zugelassene Kante öffnet einen Weg im Graphen.
- Bei den ebenen G1 ist Bit 6 des Richtungsbytes gelöscht. `0x2d248` führt nach `0x2d24a` und schließt auch die beiden nominalen Z-Wiederholungen aus. Der Korrekturaufruf bei `0x2dbfe` bleibt erreichbar.

Damit entfällt für diese Bewegungen die Zusatzforderung von 1.145 Takten bis zum ersten COMPA aus der [Rechnung mit E-Aufschub](solo_tx_capacity.md). Unter deren übrigen Bedingungen gilt die Zeile ohne beide Aufschübe. Dort bleiben zehn Paare bei 10.196 Phasen offen. Die Bewegungsannahmen für die [Rückwege](solo_tx_slots.md), die tatsächlichen Interruptankünfte und die Zeit bis zur letzten E-Flanke sind separat zu prüfen. `releaseProof=False`.

```sh
python3 -B "$R/solo_e_reserve.py" "$CURRENT" "$ZIP"
```
