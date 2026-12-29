# X44 · Vom Z-Test zur Übernahme des Queue-Eintrags

**Ab `0xec26` erreicht der laufende Timer1 die zweite
Interruptauswahl nach höchstens 171 eigenen Takten.** Ab `0xec24`
sind es 170. Die sieben Grenzen gelten für Arduino #2995 bei einem
beliebigen verschachtelten TX an einer der beiden Stellen. Die
Zeitrechnung beginnt mit der Wiederaufnahme nach TX. Der Dienst
selbst und weitere eingeschobene Dienste werden separat berechnet.

| Wiederaufnahme | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---:|---:|---:|---:|---:|---:|---:|
| NOP `0xec24` | 1 | 170 | 172 | 174 | 176 | 179 | 181 |
| CLI `0xec26` | 169 | 171 | 173 | 175 | 178 | 180 | 182 |

## Wann der Z-Test direkt zur Queue führt

Es gelten die [Bedingungen für den Bewegungspfad](../solo_tx_slots.md).
Die Queue ist an der Belegungsprüfung gefüllt. Der nächste Eintrag
hat bei `0x31412` die QueueTaskId null und bei `0x31420` das
[Sperrbit 7](faultflags.md) gelöscht. Für das Aufwärmbit bleiben
beide Möglichkeiten erhalten. Die bisherigen Anforderungen an
Speicherbesitz, Registererhalt und Stack gelten weiter.

Maßgeblich sind die tatsächlich gelesenen Werte im gesperrten
Abschnitt **nach** TX. Ein früherer Z-Schritt kann die Differenz
bereits verändert haben. Erreicht der Timer1 den Test bei `0xec48`,
genügt eine der folgenden vier Zeilen. Die vorzeichenbehaftete
32-Bit-Differenz `pending = target − applied` muss ohne Überlauf
berechenbar und größer als −2.147.483.648 sein. Der Grenzwert
`queueWaitSteps_` ist das gelesene vorzeichenlose 16-Bit-Wort.
Frühere Abzweigungen direkt zur Queue bleiben zugelassen.

| Fall | Erste Öffnung ab CLI | Zweite Öffnung ab CLI |
|---|---:|---:|
| Differenz null, auch bei abgeschalteter Korrektur | 139 | 141 |
| Korrektur aktiv, Ziel null und Differenz ungleich null | 146 | 148 |
| Korrektur aktiv, Ziel ungleich null und positive Differenz bis zum Grenzwert | 163 | 165 |
| Korrektur aktiv, Ziel ungleich null und negative Differenz mit Betrag bis zum Grenzwert | 169 | 171 |

Der [Prüfer](zqueue_entry.py) ergänzt die
[Kontrolle der Z-Operanden](../solo_auto_uart.py) um die Ladefolge,
die Subtraktion mit Übertrag und die Verzweigungen. Die vier
Differenzbytes stehen ab `0xec7c` in r20 bis r23. Bei null führt
`0xec86` sofort zur Queue. Bei aktiver Korrektur prüft die ODER-Folge
ab `0xec8c` noch die ursprünglichen vier Zielbytes.
Ist das Ziel null, führt `0xec94` ebenfalls dorthin.

Für `RMath::absolute` entscheidet bei `0xeca2` Bit 7 von r23.
Die positive Differenz bleibt in r12 bis r15 erhalten. Bei negativem
Vorzeichen löscht die Firmware beide Registerpaare und subtrahiert
die vier Differenzbytes von null. Der Prüfer schließt den kleinsten
32-Bit-Wert aus, weil dessen Betrag vorzeichenbehaftet nicht
darstellbar ist. Ab `0xecb4` ergänzt die Firmware den Grenzwert
um zwei Nullbytes. Der vorzeichenbehaftete Sprung bei `0xecc0`
zum Endschaltertest erfordert einen **kleineren** Grenzwert als
den Betrag. Bei Gleichheit führt der Weg über `0xecc2` zur Queue.

## Auswahllagen im verknüpften Programm

Der Lauf prüft die Zugänge und Übergänge von `0xec24` bis `0xecc2`
sowie die [erneute Prüfung des aktiven Zeigers](../solo_tx_z.md).
Nach der Freigabe bei `0x31452` muss zunächst der Ladebefehl
`0x31454` ausgeführt werden. Die erste Auswahl ab CLI liegt somit
bei `0x31456`, die zweite bei `0x31458` oder `0x3145a`. Der NOP
bei `0xec24` erlaubt bereits vor CLI eine Auswahl.

Der Prüfer zählt auf jedem Weg bis zur siebten Pflichtöffnung.
Eine frühere Rückkehr lässt die Prüfung scheitern. Die vier getrennten
Rechnungen müssen in jeder Spalte dasselbe Maximum wie die gemeinsame
Rechnung ergeben. Als Gegenprobe bleibt auch der Endschaltertest
zulässig, wenn der tatsächlich erreichte Test bei `0xecd6` nach
`0xecd8` führt. Die ersten beiden Öffnungen ab CLI liegen dann wie
bei der [allgemeinen Übernahme](../solo_tx_slots.md) nach spätestens
230 und 232 eigenen Takten.

Ab `research/task0032-ports` mit aktiven Assertions und den
[Referenzeingaben](../solo_auto.md#wiederholen) ausführen.

```sh
python3 -B joint/zqueue_entry.py "$W/source" "$W/2995.zip"
python3 -B -m unittest joint.zqueue_entry_test
```

Die [Tests](zqueue_entry_test.py) prüfen alle 65.536 Grenzwerte
in beiden Richtungen, Überträge beim Bilden des Betrags und die
Pfadzählung gegen eine vollständige Aufzählung in einem Testgraphen.
Die Rechnung allein belegt weder das Eintreten der Bedingungen im
Druck noch eine allgemeine Empfangsgarantie. `releaseProof=False`.
