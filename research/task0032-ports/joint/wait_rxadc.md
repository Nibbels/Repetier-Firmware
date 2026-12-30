# X44 · Die Zweierfolge beim Abschluss der ADC-Serie

**Von den drei [offenen zweiten Bytes](wait_rxarm.md) bleibt nur
Position 58.** Dieser Fall braucht eine bereits laufende Fortsetzung
von `stepperWait`, eine fällige Z-Korrektur und drei belegte Öffnungen
im selben Aufruf. Ob diese Bedingungen gemeinsam eintreten können,
ist offen. Eine tatsächlich ausgegebene Flanke folgt daraus noch nicht.

Der [Prüfer](wait_rxadc.py) verwendet Arduino #2995, die feste Phase
und das engere Profil der [Rückstaurechnung](wait_rxbusy.md). Der
[Temperaturtick](wait_rxtick.md) und die [Aufrufprüfung](wait_rxgrant.md)
schließen die positive Heizsperre im ganzen betrachteten Block aus.
Die Vordergrundzeiten [ohne diese Sperre](wait_rxfront.md) für
eine bis vier Öffnungen betragen 300, 301, 316 und 317 Takte.
Die Rücknahme der Heizleistung bleibt enthalten.

## Bezug zum ersten wartenden Byte

Sei s das erste Byteende einer ununterbrochenen Zweierfolge. Das
nächste Zeichen endet bei s + 640. Die erste Auswahl von RX ist
frühestens bei s + 607 möglich, da dessen UDR-Lesung bei oder nach
s + 640 liegen muss. Die Tabelle nennt die beiden Fälligkeiten
relativ zu s und die größte Zeit bis UDR0 ab dem **zweiten** Byteende.

| Position ab eins | Überlauf | COMPB B25472 | Ergebnis im engeren Profil |
|---|---:|---:|---|
| 57 | +977 | +1.041 | höchstens 1.279 |
| 58 | +337 | +401 | höchstens 1.279 außer bei der unten beschriebenen Fortsetzung |
| 59 | −303 | −239 | höchstens 1.278 |

Bei 57 liegt selbst die erste der drei Belegungen später als die
erste garantierte Öffnung eines alten Timer1, sofern dieser eine
erreicht. Es gilt die [Rechnung ohne belegte Stelle im alten Timer1](wait_rxcarry.md).
Bei 58 kann eine erste Überschreitung nur nach einer Rückkehr
mit drei belegten Stellen auftreten. Für höchstens zwei genügen
1.279 Takte. Ohne alten Restauftrag reichen sie auch für drei.

## Warum der Preis für drei Stellen sinkt

Der volle Fortsetzungsgraph liefert zunächst 932 eigene Takte
bis RETI. Entfernt man alle Wege über die Flanke bei `0x311e8`,
bleiben 818. Für die Wege mit Flanke gilt eine andere Einschränkung.
Die [Z-Uhr](wait_rxepoch.md) übernimmt nach der Flanke die negative
Zählerprobe. Bis zur neuen Probe bei `0x31008` gibt es keine weitere
Periodenbuchung und nur drei mögliche Unterbrechungen.

Schon die vollständigen 1.153 eigenen Takte des Aufrufs plus dreimal
1.567 fremde Takte ergeben 5.854. Die kürzeste Z-Frist beträgt 6.002.
Ein gesetztes Vergleichsflag beendet die erneute Fristberechnung
vorzeitig. Andernfalls ist das Alter zu klein, um bei `0x3108c`
zur Ausweichrechnung zu verzweigen. Auch der Nulltest bei `0x31076`
kann sie wegen der positiven Frist nicht erreichen. Ohne `0x31090`
genügen **925** eigene Takte bis RETI bei höchstens drei Belegungen.
Für diese Schranke wird keine Richtung des DIR-Pins vorausgesetzt.

## Die beiden älteren Timer0-Flags bei 59

Ist bis s mindestens ein Timer0-Dienst abgeschlossen, können ab s
höchstens zwei Stellen durch den verbleibenden Dienst und den
ersten RX belegt sein. Dafür reichen 1.184 Takte. Andernfalls ist
bereits seit dem Überlauf bei s − 303 durchgehend ein Dienst fällig
oder in Arbeit. Die vorangehende RX-Auswahl muss vor dem Überlauf
gelegen haben. Eine UART-Restzeit von 82 Takten deckt auch den Fall,
dass erst nach diesem Überlauf das vorherige Byte gelesen wurde.

Beide Timer0-Dienste und den ersten RX vollständig anrechnen. Die
erste Indexstelle von `at59Both` behandelt die Auswahl innerhalb
des alten Timer1. Die folgenden vier verteilen höchstens drei
Verdrängungen auf die Rückkehr aus dem alten Timer1, Vordergrund und
einen frischen Timer1. Der größte Wert entsteht, wenn alle drei
im alten Aufruf liegen.

`−303 + 82 + 925 + 300 + 202 + 80 + 517 + 82 + 33 − 640 = 1.278`

Mit 932 statt 925 ergäbe sich 1.285. Eine Rückkehr nach 927 Takten
würde schon die ausgeschlossene Grenze von 1.280 erreichen.

## Verbleibende Bedingung bei 58

Ohne den Zeitpunkt der Z-Fälligkeit bei `0x3119e` genügen bis zur
ersten folgenden Öffnung höchstens 253 eigene Takte der Fortsetzung.
Mit höchstens 73 Resttakten sind das 326, noch vor dem Überlauf
bei +337. Damit kann dieser Weg keine drei belegten Stellen liefern.
Der offene Fall verlangt also die bestandene Zeitprüfung. Danach kann
die Endschalterprüfung den Impuls weiterhin verhindern. Den konkreten
Zählerstand, die Heizungs- und ADC-Zeitlage sowie die Unterbrechungsstelle
im Vordergrund für diese Fortsetzung gemeinsam prüfen.

## Nachprüfung

Ab `research/task0032-ports`, aktive Assertions und dieselben
Werkzeuge und Eingaben wie bei der Timer1-Rechnung.

```sh
python3 -B -m unittest joint.wait_rxadc_test
python3 -B joint/wait_rxadc.py "$SOURCE" "$ZIP2995" | sha256sum
```

Die [Tests](wait_rxadc_test.py) prüfen auch Aufteilungen mit weniger
Belegungen und die Grenzwerte der Rückkehr. SHA-256 der Ergebniszeile
einschließlich Kennung und LF
`833eb2f6526b0bb93da83a4f433302f6fa5b74b93c08aa800921cf6f7d2f72ac`.
Keine Freigabe für einen Hardwareversuch.
