# Solo X44 · Welche Timer1-Eintritte bleiben nach dem Schreiben von OCR1A möglich?

**Ein sofortiger regulärer Folgeeintritt mit Restzeit null scheidet unter den bisherigen Vergleichsbedingungen aus.** Von den [26 Paaren mit zusätzlicher Timer1-Bedingung](solo_tx_timer_window.md) bleiben bei Restzeit null zwölf offen. Mit positiver Restzeit bleiben alle 26 offen. Die Aussagen gelten bei fortgesetzter Fahrt, TX bis 84 und COMPA ab 1.403 Takten oder bei freiem Marker mit TX bis 74 und COMPA ab 1.393 Takten.

## Restzeit und Mindestabstand

Der [Prüfer](solo_tx_timer_compare.py) verfolgt alle gesperrten Wege von der letzten TCNT1-Probe bei 0xe83c bis einschließlich RETI. Bei beiden freien Flagtests sind es höchstens 113 Takte. Das gilt bei gespeicherter Differenz und auch bei gespeicherter Null. Der geschriebene OCR1A-Wert ist mindestens der Zählerstand plus 128. Damit verbleiben mindestens 15 Takte ab RETI. Bei erst im zweiten Test gesetztem OCF1A kostet der Weg höchstens 106 Takte, bei zwei gesetzten Tests 108. In beiden Fällen speichert die Firmware den Sollwert plus eins und ein sofortiger Folgeeintritt bleibt möglich.

Diese Rechnung benötigt wie [bisher](solo_tx_spacing.md) den überlauffreien Zählerzuschlag, den Ausschluss eines verspäteten alten Vergleichs, den Sollwert unter 0xffffffff, den Erhalt der Restzeit und die reguläre Eintrittsklasse. Ein Vergleich bei kleinerem OCR1A als dem Sollwert hinterlässt auch bei freien Flags eine positive Restzeit.

| Stelle | Insgesamt offen | Bei Restzeit null | Bei positiver Restzeit | Hinreichender Abstand ab RETI |
|---|---:|---:|---:|---:|
| 0xec26 | 12 | 8 | 12 | 689 |
| 0x28454 | 8 | 0 | 8 | 689 |
| 0xe7f6 | 4 | 2 | 4 | 605 |
| 0xe802 | 2 | 2 | 2 | 605 |

Der Sollwert von 3.000 allein garantiert keinen langen Abstand. Der Zweig bei 0x31090 liefert als Korrekturfrist den früheren Zählerstand plus eins. Wenn der Zähler bis zur abschließenden Probe weiterläuft und dort höchstens 2.871 beträgt, hebt die Firmware diese Frist auf den letzten Stand plus 128 an. OCR1A bleibt dann kleiner als 3.000, die Restzeit positiv. Das ist eine Folgerung für diesen Zweig. Ob die betreffende Kombination im Betrieb vorkommt, bleibt offen.

Die Spalten für die Restzeit dürfen sich überschneiden. Der Abstand ergibt sich je Paar aus der früheren Grenze ab TX-Auswahl abzüglich des TX-Preises und der [eigenen Rückkehrzeit](solo_tx_timer_state.md). Bei früherem RETI liegen die nötigen RX-Auswahlen ebenfalls früher. Die Tabelle gibt das Maximum je Stelle an.

## Prüfkriterium am letzten Zählerstand

Bei freien Flags genügt auf dem langen Weg ein Vorsprung von OCR1A gegenüber dem letzten TCNT1 um 802 bzw. 718 Takte. Die folgenden Grenzen sind hinreichend. Der tatsächliche Zählerstand und die Korrekturfrist sind damit noch nicht nachgewiesen.

- **Z-Warteweg bei 0xec26.** Der Sollwert ist 3.000. Bei Restzeit null deckt OCR1A den Sollwert, daher genügt TCNT1 bis 2.198. Auch ohne vorab bekannte Restzeit genügt dieser Zählerstand, wenn keine frühere Korrekturfrist den Vorsprung unter 802 verkürzt.
- **Aufwärmeintrag bei 0x28454.** Der Aufruf mit Rückkehr zu 0x31468 liefert 100.000. Kein 16-Bit-OCR1A deckt diesen Sollwert. Ohne frühere Korrekturfrist bewirkt die Aufteilung einen Vergleichswert von mindestens 32.768. Dann genügt TCNT1 bis 31.966. Alle übrigen Aufrufe sind bereits mit höchstens 281 Takten abgedeckt.
- **Bei 0xe7f6** wird die bisherige positive Restzeit um eins vermindert. Daraus allein folgt keine Untergrenze von 3.000. Der tatsächliche OCR1A-Vorsprung muss für das Kriterium 718 Takte erreichen.
- **Bei 0xe802** führt jeder für TX offene Zugang über den Vergleich ab 0xe8e8 mit Ergebnis mindestens 3.000. Bei Restzeit null genügt TCNT1 bis 2.282.

## Zwei kürzere Rückwege

Ergibt die Berechnung der Korrekturfrist null, betragen die eigenen Obergrenzen auf den vier langen Wegen in Tabellenreihenfolge 492, 409, 364 und 358 Takte. Der Prüfer verfolgt die drei Rückgaben aus der Fristberechnung. Zwei ergeben mindestens den eingelesenen Zähler plus eins, die dritte liefert null. Mit der Nullrückgabe bleiben nur die Paare von 0xec26 mit 0xe436 und 0xe438 offen.

Die andere Verzweigung bei 0xec26 führt über den Queue-Test bei 0xebf0. Vor der ersten weiteren Auswahl erreichen nur die Sollwerte 1.000 und 2.000 den kurzen Vergleichsweg. Bis zur Zählerprobe sind es höchstens 416 bzw. 258 Takte, anschließend höchstens 106. Damit ist der 2.000er-Weg vollständig abgedeckt. Bei 1.000 bleiben sechs Paare offen. Sind beide Flags frei, bleiben davon dieselben zwei Paare wie bei der Nullrückgabe. Hier beträgt der Nachlauf bis RETI höchstens 92 Takte und der Zählerzuschlag 160. Es bleiben mindestens 68 Takte. TCNT1 bis 219 würde bei OCR1A ab 1.000 für die 689 Takte reichen.

Zur Wiederholung aus diesem Verzeichnis mit aktiven Assertions die drei Eingaben des Vorgängers verwenden. Der Prüfer bestätigt keine allgemeine Freigabe. `releaseProof=False`.

```sh
python3 -B solo_tx_timer_compare.py /pfad/zum/quellstand /pfad/zum/beobachter /pfad/zu/2995.zip
```
