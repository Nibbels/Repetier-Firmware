# Solo X44 · Vier Lesezugriffe der Bettkorrektur

**Die vier Befehle ab 0x82ce lesen entweder das statische Objekt bei 0x08f9 oder einen lokalen Puffer eines Aufrufers.** Die [Prüfung](solo_qual_bed.py) bindet beide Programme aus #2997 und #1433 und verfolgt die Argumente der Funktion bei 0x8216 einschließlich des Sprungs bei 0x1fcf2. Sie beginnt unmittelbar vor der Übernahme von r24 und r25 in Y.

Der [Rückwärtslauf über die Registerpaare](solo_qual_temperature.md) besucht 44 Kombinationen aus Befehlsadresse, Registerpaar und weitergereichtem Abstand. Die 29 Endpunkte teilen sich in vier Zuweisungen des statischen Objekts `Printer::zOffset` und 25 Berechnungen aus dem lokalen Rahmen auf. Das statische Objekt enthält 14 Bytes.

Die [Rahmenprüfung](solo_qual_offset.md) verlangt jeweils acht Bytes ab der berechneten Adresse. Die ersten vier werden über Y gelesen. Damit bleibt auch für die vier weiteren Bytes ab dem folgenden Feld Platz. Der Aufrufer kann vor der Übergabe drei oder 42 Bytes addieren. In der größten Verschiebung beginnt der Puffer bei Y+1 in einem Rahmen mit 53 Bytes. Die Prüfung deckt dort insgesamt 50 Bytes ab.

Drei Berechnungen benötigen eine gesonderte Prüfung. Bei 0x1faaa wird der Adresse in r8 und r9 die Konstante 94 hinzugefügt. Bei 0x255e8 wird vom zuvor gebildeten Abstand 20 der Wert 19 abgezogen. Bei 0x2eb90 wird der Abstand 29 um 28 verringert. Beide letzten Rechnungen erreichen das erste lokale Byte.

Die sechs Gegenproben verändern den Bezug von Y, das statische Objekt, die drei Sonderfälle und die größte Verschiebung. Beide Programme weisen sie ab. Es gelten die bisherigen Bedingungen für den Registererhalt der aufgerufenen Funktionen, ein korrektes Nullregister, gültige Objekte und intakte Registerablagen. Die Werte der Bettkorrektur bleiben außerhalb dieser Adressprüfung. `releaseProof=False`.

```sh
python3 -IB solo_qual_bed.py 2997.zip 1433.zip
```
