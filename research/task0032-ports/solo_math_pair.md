# Solo · Perioden und Wurzeln auf Arduino #2995 und nativ #1431

**Beide Bilder des RF2000-X44 bestehen die vollständige Rechnung für C27 und C28.** Auch alle 14 synthetischen Rampen stimmen überein. Für einen einzelnen berechneten Übergang der Bewegungsschlange gilt zusätzlich eine gemeinsame Obergrenze von 990 CPU-Takten vom ersten CALL bis zur Rückkehr des zweiten Helfers. Der Geltungsbereich ist unten eingegrenzt.

## Identität und Zahlenbereiche

[solo_math_pair.py](solo_math_pair.py) verwendet für beide Archive den Firmwarestand `1b16d0320fe91624862b47eaf07987b5c74c0f00`. Die [Prüfung der beiden Anwendungen](solo_compare.py) ordnet alle 530 abweichenden Bytes den Sprungverweisen und dem Konstruktor zu. Der Prüfer bindet die HEX-Dateien an den jeweiligen ELF-Text und kontrolliert 98.347 bzw. 98.341 disassemblierte Befehlszeilen. Die fünf Rechenroutinen mit 450 Befehlen und die drei Tabellen mit 225, 513 und 193 Einträgen liegen an denselben Adressen. Alle 2.768 Bytes stimmen überein.

Die Prüfung verfolgt auch die Verzweigungen und Überspringbefehle. C27 springt bei `0x2cba6` zum ausgelagerten Dividierer bei `0x3b27a`. Dieser ruft bei `0x3b29e` die Division bei `0x3c278` auf. C28 springt bei `0xddc6` zum schnellen Pfad bei `0xd2c0`. Das sind die einzigen direkten Sprünge oder Aufrufe außerhalb der jeweiligen Routine.

| Je Bild im AVR-Interpreter | Fälle | Takte min / Median / max | Stack mit Rücksprung |
|---|---:|---:|---:|
| C27, 0 bis 511 | 512 | 33 / 640 / 658 | 6 B |
| C27, 512 bis 8.191 | 7.680 | 69 / 113 / 118 | 3 B |
| C27, 8.192 bis 65.535 | 57.344 | 60 / 65 / 68 | 3 B |
| C28, schneller Pfad | 7.487 | 152 / 181 / 185 | 11 B |
| C28, Rückfall | 701 | 292 / 304 / 325 | 9 B |

C27 ergibt für d > 0 stets ⌈32.000.000 / d⌉ und für d = 0 die reservierte Null. Bei C28 prüft die aus den AVR-Befehlen erzeugte Hostrechnung je Bild für alle 2.147.483.648 nichtnegativen int32-Eingaben die Bedingung q² ≤ x < (q + 1)². Hinzu kommen 3.842 Vergleiche mit dem AVR-Interpreter. Die sieben [synthetischen Profile](math27.md) ergeben erneut je Richtung 8.884 Schritte, 572.167 Perioden- und 1.517.929 Wurzeltakte. Ihre höchsten gemeinsamen Helferkosten liegen bei 956 bzw. 944 Takten.

## Gemeinsame Grenze für einen berechneten Übergang

Die neue Rechnung verlangt eine positive berechnete Wurzel q = ⌊√x⌋ und einen Teiler d = p + q ohne uint16-Überlauf. p ist die stabile alte Rate. Für das Restdreieck in `queuedRestPeriod` gilt d = q. Ab d = 512 reichen 118 + 325 = 443 Takte für die beiden Helfer. Darunter gilt q ≤ d < 512, also x < 262.144. Der Prüfer bestimmt für jedes q den teuersten Wurzelaufruf in seinem gesamten ganzzahligen Bereich und prüft je einen Maximierer zusätzlich im AVR-Interpreter. Für jedes der 130.816 Paare aus d = 1 bis 511 und q = 1 bis d addiert er die tatsächliche Periodenzeit für genau diesen Teiler.

| Fall | Höchstens beide Helfer | Mit beiden CALLs und Zwischenbefehlen | Geprüftes Beispiel p, q, x |
|---|---:|---:|---|
| p ≤ q | 968 | 990 | 45, 126, 16.128 |
| p ≥ q | 965 | 987 | 109, 62, 3.968 |
| Restdreieck | 962 | 975 | 0, 171, 29.583 |

In `armQueuedEnergy` reicht der gemessene Ausschnitt von `0x2cea0` bis vor `0x2ce3e`. Beide CALLs kosten je fünf Takte. Das Übernehmen der Wurzel, der Rücksprung zur Addition, zwei Ladebefehle, Addition und Nulltest kosten zusammen zwölf. In `queuedRestPeriod` von `0x2cc20` bis vor `0x2cc2c` kommen zu den beiden CALLs drei Takte. Die Rückkehrbefehle der Helfer sind schon in den Helferkosten enthalten. Der Interpreter durchläuft die drei Beispiele auf beiden Bildern. Die gezielt eingesetzten Register- und Speicherwerte belegen die Rechnung für diesen Ausschnitt. Ihre Erreichbarkeit auf einer konkreten Druckfahrt bleibt offen.

## Wiederholung

Mit den [Eingaben der M400-Prüfung](solo_endpoint.md), Python ab 3.11 mit aktiven Assertions und einem C11-Compiler ausführen. Für die Arduino-Ausgabe einen neuen Pfad verwenden. Der zweite Aufruf kontrolliert die SHA-256 der vollständigen Ausgabe und wiederholt den Zahlenbereich auf dem nativen Bild. Die Methoden des [Prüfers für #2979](https://github.com/Nibbels/Repetier-Firmware/blob/0e71ea8a15103c89ce9c47b9260db9541e0947a2/tools/task0032-arithmetic-2979.py) einschließlich seines separat gebundenen Periodenprüfers werden über [joint_arithmetic.py](joint_arithmetic.py) geladen.

```sh
python3 -B "$R/solo_endpoint_audit.py" math "$CURRENT" "$OBS" "$ARDUINO" "$out/math.json"
python3 -B "$R/solo_math_pair.py" "$CURRENT" "$OBS" "$ARDUINO" "$NATIVE" "$out/math.json"
```

Arbeit vor und nach den Ausschnitten, andere Aufrufwege, Interrupts, Timerübergaben und elektrische Flankenabstände sind ausgenommen. Die Prüfung entscheidet weder die Pulsgruppierung noch die Gesamtzeit von Timer1. `releaseProof=False`.
