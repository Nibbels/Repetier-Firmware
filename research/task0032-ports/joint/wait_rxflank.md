# X44 · Die ersten wartenden Bytes 56 und 58

**Für 56 genügen 1.134 Takte bis UDR, für 58 genügen 1.268.**
Zeit null ist das M von M104 nach G28. Die Rechnung setzt das
[Profil der Zweierfolge](wait_rxpair.md), die [Z-Phase](wait_rxphase.md)
und eine leere Bewegungsqueue bis zur betrachteten Frist voraus.
Sie betrifft jeweils ein Byte, dessen Vorgänger vor dem Byteende
schon gelesen ist. Die Zweierfolge behandelt den anderen Fall.

## Gemeinsame Fälle

Bis zur Auswahl sind höchstens die 80 Takte des Überlaufs bei +36.177
und die [493 Takte der ADC-Veröffentlichung](wait_rxpublish.md)
bei +36.241 möglich. Der [Prüfer](wait_rxflank.py) rechnet beide voll.
Mit 73 für einen laufenden UART-Dienst und 33 bis UDR sind das 679.
Beginnt die Rechnung im Vordergrund, reichen weitere 6 + 212 + 204.
Erreicht der laufende Timer1 noch die RX-Auswahl, reichen nach den
[Timer1-Pfaden](wait_rxwarm.md) weitere 455. Es bleiben die Fälle mit
Rückkehr vor RX.

## Zeichen 56 bei +35.200

Der Leerlauf ab +32.999 erreicht seine letzte Zählerprobe nach höchstens
937 eigenen Takten. Die 115 Takte bis RETI, 214 für den Vordergrund
und elf Dienste zu 82 einschließlich Überhang bringen ihn spätestens
bei +35.167 zurück. Der frühere COMPB ist bereits erledigt.
Somit kann nur die Fortsetzung laufen. Bis zur ersten Auswahl nach
ihrer Rückkehr genügen 73 + 497 + 208 = 778. Der reguläre Nachfolger
wird erst 800 Takte nach dem Byteende fällig, Timer0 noch später.
Einschließlich UDR sind das 811 Takte.

## Zeichen 58 bei +36.480

Sind beide Timer0-Dienste erledigt, reichen selbst mit neuem Timer1
1.117 Takte. Sonst beginnt die Rechnung am frühesten Flag, dessen
Dienst beim Byteende noch nicht abgeschlossen ist. Ab diesem Flag
ist bis zum Byteende stets ein höher priorisierter Dienst anhängig
oder in Arbeit. Anschließend ist RX selbst fällig. Bis zu seiner Auswahl
kann keine Öffnung ungenutzt bleiben, auch kein weiterer UART-Dienst
beginnen. Insbesondere muss RX 57 schon vor dem Flag ausgewählt sein.
Für einen damals laufenden Dienst einschließlich RX 57 oder Überlauf
zählen wir vorsorglich 82 Takte.

Beginnt der bei +36.480 laufende Timer1 erst ab diesem Flag, stehen
von seinen mindestens zehn Öffnungen höchstens zwei für Timer0 zur
Verfügung. Damit erreicht er die RX-Auswahl selbst. Andernfalls läuft
derselbe Aufruf schon am Flag. Vom Flag an darf er vor der Rückkehr
höchstens zwei Öffnungen haben, beim allein offenen COMPB höchstens
eine. Jede Spalte erhält vorsorglich die volle Zahl an Verdrängungen.

| Frühestes offenes Flag | Vorlauf | Timer0 | Vordergrund | Alter Leerlauf bis RETI | Alte Fortsetzung bis RETI und frischer Leerlauf |
|---|---:|---:|---:|---:|---:|
| Überlauf | −303 | 573 | 212 | 603 | 499 + 172 |
| COMPB | −239 | 493 | 210 | 602 | 498 + 171 |

Bleibt der Überlauf offen, wird COMPB auch dann gezählt, wenn er schon
beendet ist. Ein alter Leerlauf ab +36.000 kann frühestens bei +39.001
einen weiteren regulären Vergleich auslösen. Die vierte Z-Fälligkeit
ist bei seiner Korrekturprüfung entweder erreicht oder schon behandelt.
Eine Flanke lässt mindestens 6.002 Takte Abstand, eine Sperre setzt
Stufe 15. Beides reicht über +37.759 hinaus. Nach der kurzen Fortsetzung
bleibt dagegen ein frischer Leerlauf erlaubt. Mit 82 und 33 ergibt sich
im teuersten Fall −303 + 82 + 573 + 212 + 499 + 172 + 33 = **1.268**.

## Nachprüfung

Ab `research/task0032-ports`, mit denselben Eingaben wie bei
[wait_rxwarm](wait_rxwarm.md) und aktiven Assertions.

```sh
python3 -B -m unittest joint.wait_rxflank_test
python3 -B joint/wait_rxflank.py "$SOURCE" "$ZIP2995" "$FIRMWARE" | sha256sum
```

SHA-256 der Ergebniszeile samt LF
`398350e29845aa1e6c0eecc7d5fb2379971925bdf35b0f148c861fe8c5739567`.
Die [Tests](wait_rxflank_test.py) prüfen auch falsche Zeitbezüge,
eine veränderte Öffnungszahl und einen unzulässigen Nachfolger.
Keine allgemeine Transport- oder Hardwarefreigabe.
