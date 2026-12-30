# X44 · Beide direkten Sperren bei ausgeglichener Z-Korrektur

**Stimmen Ziel und Ist der Korrektur nach dem inneren X-Schritt überein,
darf Timer1 bereits bei der ersten Öffnung gewinnen.** Damit bestehen
beide direkten Sperren bis zur ersten abgebauten Empfangslücke für
alle vier Abschaltgründe. Das gilt auch außerhalb des
[V2-Auftrags](wait_activepair.md) und bei zwei positiven Heizleistungen.

## Was anstelle der Timer1-Frist nötig ist

Arduino #2995, die [Betriebsbedingungen der direkten Sperren](wait_activecut.md#geltungsbereich)
für TX bis 84 bei `0xe802`, D mindestens 3.000, intakte Register, Objekte,
Stapel und Uhren. Kein früherer Rückstand, erstes Byteende während TX,
mindestens 640 Takte zwischen den Byteenden. COMPB und Überlauf frühestens
bei 1.532, warme Dienste, E-Intervall 36 ohne Neufreigabe, kein weiterer
Störfall. Es gelten weiterhin die [CTC- und Flagbedingungen](wait_resume.md).
Beide Abschlussflags müssen frei bleiben, die Addition von 128 muss
ohne Überlauf und TOP rechtzeitig wirksam sein.

Der [Prüfer](wait_activesettled.py) bindet den Vergleich aller vier
Bytes bei `0x30f86` bis `0x30f8e` an den [Rückweg](wait_activereturn.md).
Gleichheit der Werte ab SRAM `0x046e` und `0x046a` erzwingt die
Nullrückgabe vor der Z-Probe. Das erlaubt auch eine bereits erreichte
Korrektur ungleich null. Ein ruhender Z-Motor allein reicht nicht.

Der alte Timer1 benötigt einschließlich RETI noch höchstens 217 Takte.
Der Auftrag bleibt D oder bei D ab 65.280 genau 32.768. Das Maximum mit
der letzten Probe plus 128 ist mindestens 3.000. Die Z-Zeitbasis ist
beliebig. Für den ersten folgenden Timer1 ist kein Mindestabstand ab
TX-Auswahl nötig.

## Volle Abschaltung

| Grund | CLI | F1 | Erster Platz | Timer1 | UDR0 bis | Dritte Rückkehr bis |
|---|---|---:|---:|---:|---:|---:|
| Einstellungen | `0x1168a` | 712 | 1.013 | 227 | 1.275 | 1.492 |
| Transport | `0x27812` | 718 | 1.019 | 149 | 1.202 | 1.421 |
| Diagnose | `0x27812` | 719 | 1.020 | 149 | 1.203 | 1.422 |
| HeatWait | `0x27812` | 795 | 1.096 | 149 | 1.279 | 1.498 |

F1 enthält den ersten Befehl nach SREG. Bei voller Abschaltung ist
COMPA gesperrt. Die [Terminalwerte 3, 5 und 6](wait_terminal.md)
sperren Timer1 beim folgenden Eintritt. Bei
[Terminalwert 7](wait_settings.py) schreibt der nächste Timer1
TOP 3.000. Schon der alte TOP ab 3.000 verhindert bis dahin eine
zweite Fälligkeit. Selbst bei sofortigem ersten Vergleich dauert das
gesamte Fenster weniger als 1.500 Takte, einschließlich des neuen
Schreibens und der Rückkehr. Dabei bleibt die Reserve von vier Takten
für die Zählerbeobachtung erhalten.

Im längsten Fall liegen die RX-Auswahlen bis 1.246, 1.329 und 1.416.
Für jede Auswahl ist ein schon eingeschobener Folge-Timer1 der
ungünstigere Fall. Die dritte Rückkehr liegt noch vor dem ersten
möglichen COMPB oder Überlauf und dem frühesten vierten Byteende.
Die Grenzwerte für den ersten Platz sind 1.017 bei den Einstellungen
und 1.096 bei der gemeinsamen Abschaltung. Ein Takt mehr genügt
beim frühestmöglichen Folgeaufruf in keiner der 10.196 Phasen.
Das betrifft die Obergrenze und belegt keinen Verlust im Druck.

## Ohne Z-Probe aus anderem Grund

Mit [bis zu 352 Takten Rest](wait_activereturn.md) gilt beim vollen
Transportstopp dieselbe Rechnung unter einer der folgenden Bedingungen.

| TX bis | Heizanforderung und weitere Bedingungen | F1 | Lesung bis |
|---:|---|---:|---:|
| 84 | Beide null | 653 | 1.272 |
| 84 | Bett null, gültige Fristen, ruhende Messung | 659 | 1.278 |
| 74 | Bett null, gültige Fristen | 665 | 1.274 |

Hier gelten die [Bedingungen am erreichten Widerruf](wait_stop.md)
und gegebenenfalls ein [freies Markerbit](../solo_tx_marker.py).
Bei der dritten Zeile reicht TX bis 84 allein nicht.

Für kurze Ausgänge mit höchstens 352 Takten Rest genügt entweder
der [reguläre Folgeweg](wait_activegap.md) mit seinen vier Öffnungen
oder einmalig eine geschlossene Rückkehr bis 227 Takte. Im zweiten
Fall reichen trotz eines COMPA bis 231 Takte höchstens 1.174 Takte
für zwei RX-Rückgaben. Ein anderer Folgeweg benötigt einen eigenen
Beleg. Offene Z-Proben bleiben bei den [gesonderten Fristen](wait_activepair.md).

## Nachprüfung

Mit den Eingaben des [Rückwegs](wait_activereturn.md) und aktiven
Assertions ab `research/task0032-ports`. Die [Gegenrechnung](wait_activesettled_test.py)
prüft die Grenzfälle phasenweise und variiert beide Timerpreise
über die unterschiedlichen Terminalwege.

```sh
python3 -B -m unittest joint.wait_activesettled_test
python3 -B joint/wait_activesettled.py "$W/source" "$W/2995.zip" | tail -1 | sha256sum
```

SHA-256 der letzten Zeile samt Kennung und LF
`5198dc223715c731c433e182f30834cb133c6b058f26a841bedbfc0af2db5a99`.
Keine bedingungslose Kürzung der Paarlisten und keine Hardwarefreigabe.
