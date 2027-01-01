# Weitere RX-Bytes während der direkten Übernahme

Die [erste Lücke](arm_current.md) darf sich im selben Timer1 beliebig
oft wiederholen. **Bis zur letzten Öffnung** bleibt der Empfang auch
bei kontinuierlichen 640 Takten Abstand geschützt, wenn die einmalige
lange Sperre bei der Initialisierung die unten genannte Bedingung
erfüllt. Der letzte gesperrte Rückweg und die folgende Heizfreigabe
sind hier offen.

Vorausgesetzt ist die direkte Übernahme eines regulären Bewegungsauftrags
mit erfolgreicher Motorfreigabe, gültiger Rate und ohne Fehlerpfad über
`0x2cf08`. Kein Aufwärmeintrag. Vorhalt vor und nach der Initialisierung
null, damit kein Wiederanlauf von E. Die [Bedingungen](arm_current.md)
für Preise, Flagreihenfolge und Eigentümer gelten fortlaufend.
Kein Timer3-Interrupt. Warmes [PWM-Raster](../../solo_tx_grid.md)
mit [Dienstgrenzen](../../joint/pwmprice.md) einschließlich ADC.
Alle Zahlen sind CPU-Takte.

## Vom Ende eines Rückstands zum nächsten

Sei x das nächste Byteende nach einem RX-RETI ohne Rückstand. Wähle
die letzte Öffnung P **vor** x, bei der kein A, B oder Überlauf O
ansteht. Mindestens die Auswahl dieses vorherigen RX ist geeignet.
An P beginnen höchstens 84 Takte RX oder TX. Bis x gewinnen an
weiteren Öffnungen nur A, B oder O, sonst wäre P später. Ab x
hat RX Vorrang vor TX. Ist bei einem RX-RETI das nächste Byte schon
fertig, wird im selben Block weitergerechnet.

Der [Prüfer](follow_arm.py) zählt ab jeder solchen Öffnung im laufenden
Timer1 die nächsten bis zu sechs Übergänge. Er lässt Schleifen über
offene Befehle zu. Ohne Öffnung gibt es keine Schleife.

| Eigene Takte bis zu weiteren Öffnungen | 1 | 2 | 3 | 4 | 5 | 6 |
|---|---:|---:|---:|---:|---:|---:|
| Alle | 313 | 318 | 319 | 321 | 323 | 325 |
| Ohne Übergang von `0x2c7de` bis `0x2c87e` | 86 | 88 | 90 | 92 | 97 | 99 |

Ab P reichen selbst 84 + 145 + 85 + 837 + 325 + 3 × 82 = 1.722
bis zum dritten RX-RETI. Vor dem vierten Byte bei x + 1.920 gibt
es damit wieder eine Lücke, sofern die Öffnungen nicht vorher enden.
Die Abschätzung gilt bis zur ersten Wiederholung eines höheren Dienstes.
A schaltet leer ab, B und O brauchen ab P mindestens 4.097 bzw. 16.385
bis zur Wiederholung. Treffen beide im Fenster ein, gehört B in Zeile
null des Rasters. Das erlaubt statt 837 + 85 höchstens 728 + 85.

| Bis RX1 ab P | Lesung bis |
|---|---:|
| A aus, B bis 837 | 1.272 |
| A bis 145, B ohne Synchronisierung bis 691 | 1.272 |
| A bis 145, B bis 837, ohne langen Übergang | 1.189 |
| Gegenprobe mit A bis 145, B bis 837 und langem Übergang | 1.418 |

Mit A aus reichen 84 + 837 + 318 + 33. Bei leerem A und kurzem B
reichen 84 + 145 + 691 + 319 + 33. In beiden Fällen liegt RX1 vor
x + 1.280. Für RX2 und RX3 genügt auch die volle Rechnung bis 1.722.
Nur wenn der lange Übergang **bis RX1** durchlaufen wird, muss A
oder die Synchronisierung fernbleiben, oder x muss für die Gegenprobe
frühestens bei P + 139 liegen. Eine offene Rechnung zeigt keinen Verlust.

Enden die Öffnungen früher, gilt dieselbe Abschätzung für jedes
Teilfenster bis zur letzten Öffnung. Ein dort noch ungelesenes Byte
kann danach überfällig werden. Die Rückkehr ab `0xe802` oder `0xe8f8`
braucht noch bis zu 501 bzw. 107 eigene Takte. Für diese Zeit und
die anschließenden Dienste darf der Rückstand nicht auf null gesetzt
werden. Keine Aussage über die Druckvorgeschichte oder den Softwarering.

Ab `research/task0032-ports` mit [denselben Eingaben](arm_current.md)
und aktiven Assertions. Diagnose auf 1f6acee1, keine Freigabe.

```sh
python3 -B -m parallel.d.follow_arm "$SOURCE" 3002.zip 1438.zip
```

SHA-256 der sortierten Ergebniszeile mit LF
`b0bd91a7674adf2364f3512b8a59396357f425267bb150c7204958934c38b89c`.
Für die erneute Bestimmung der B-Preise siehe [Heizzeiten](irq_current.md).
