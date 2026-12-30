# X44 · Welche Timer1-Besuche tatsächlich einen X-Schritt enthalten

**Alle 23 Besuche offener Paare mit aktivem Bewegungszeiger gehören
in diesen vier Simulationen zu einem inneren X-Schritt mit langem
Vergleichszweig.** Bei keinem läuft TX an. Umgekehrt endet während
keines der 360 tatsächlich gewählten TX-Dienste an den 14 überwachten
Timer1-Stellen ein Empfangsbyte.

## Zuordnung zur Bewegung

Der [Prüfer](wait_activevisits.py) übernimmt die [geprüften Besuche](wait_visits.md)
und ordnet jede steigende [X-Flanke der Schicht](wait_margins.md)
genau einem Timer1-Aufruf zu. Sie muss strikt nach der Auswahl und
vor der Rückkehr liegen. Der aufgezeichnete PC nach dem X-SBI ist
`0x2d660`. Keine zwei dieser Flanken liegen im selben Aufruf.

Von den 9.174 Flanken je Lauf entfallen 256 auf die jeweiligen
Linienenden. Nur bei N56, N222 und N264 fehlen dort beide
interruptfähigen Rückgabestellen `0x2ca4e` und `0x28454`. Diese
Linien teilen den Platz mit ihrem Nachfolger. Auch sie bleiben
aus der Zählung der inneren Schritte heraus.

Bei den 8.918 inneren Schritten erscheinen in den 14 überwachten
Stellen vor X immer `0xe7a8` und `0x2d216`, danach `0xe8f4`.
Bei 2.488 Schritten endet die Folge hier. Bei 6.430 folgen
`0xe8f6` und `0xe802`. Diese Unterscheidung entspricht dem
[Vergleichszweig](wait_activepath.md). Gezählt werden nur
interruptfähige Besuche.

Die 23 Treffer verteilen sich auf drei Besuche vor X bei `0xe7a8`,
drei danach bei `0xe8f6` und 17 bei `0xe802`. Identische lokale
Beobachtungen in mehreren Läufen zusammengefasst bleiben neun
Besuche in sieben verschiedenen Timer1-Aufrufen. Die X-Nummer
beginnt für jede Linie bei eins. Die Abstände sind Simulationstakte.

| Pause in ms | Linie | X-Nummer | Vordergrund | Timer1-Stelle | Besuch relativ zu X | Bis nächste Timer1-Auswahl |
|---|---:|---:|---|---|---:|---:|
| alle | N18 | 30 | `0x93a8` | `0xe802` | +568 | 4.030 |
| alle | N147 | 2 | `0x93a8` | `0xe802` | +568 | 2.222 |
| 200, 275, 500 | N204 | 15 | `0x93aa` | `0xe7a8` | −687 | 3.349 |
| 200, 275, 500 | N204 | 15 | `0x93aa` | `0xe8f6` | +566 | 2.096 |
| 200, 275, 500 | N204 | 15 | `0x93aa` | `0xe802` | +568 | 2.094 |
| 200, 275, 500 | N213 | 28 | `0x93a8` | `0xe802` | +576 | 2.085 |
| 0 | N239 | 24 | `0x91de` | `0xe802` | +568 | 2.093 |
| 500 | N267 | 19 | `0x93a8` | `0xe802` | +568 | 2.422 |
| 275 | N270 | 12 | `0x93a8` | `0xe802` | +1.453 | 4.080 |

Die übrigen drei Besuche offener Paare bei 500 ms gehören zu einem
Timer1-Aufruf mit leerer Queue ohne X-Flanke.

## Wie früh der Timer1 wiederkommt

Von `0xe802` bis zur nächsten tatsächlichen Timer1-Auswahl bleiben
bei inneren Schritten mindestens **232 Takte**. Die folgenden
Zahlen beziehen sich auf die je 6.430 langen Zweige. Die Spalten
mit Schwellwert nennen jeweils alle Besuche darunter und davon
die mit eingeschaltetem TX-Interrupt.

| Pause | TX aktiviert | Unter 1.532 | Unter 1.123 | Unter 1.102 |
|---:|---:|---:|---:|---:|
| 0 ms | 188 | 285 / 10 | 38 / 4 | 38 / 4 |
| 200 ms | 189 | 278 / 13 | 40 / 4 | 40 / 4 |
| 275 ms | 170 | 282 / 11 | 39 / 4 | 39 / 4 |
| 500 ms | 175 | 280 / 11 | 38 / 4 | 38 / 4 |

Unter 1.123 Takten ist TX jeweils bei N15 Schritt 94 und 1.315,
N27 Schritt 11 und N47 Schritt 26 aktiviert. An keiner dieser
Stellen wird TX gewählt. Der Abstand zur tatsächlichen Auswahl
belegt keine Mindestfrist für einen geänderten Ablauf mit TX.

## Wirkliche TX-Auswahlen an den 14 Stellen

Alle 360 Auswahlen liegen in Aufrufen mit einem X-Schritt.
Sieben liegen bei `0xe7a8`, 345 bei `0x2d216` und acht bei
`0xe802`. Vor jeder Auswahl ist das letzte empfangene Byte bereits
gelesen. Für die nächste Spalte mit Zeitangabe zählt der Abstand
vom TX-RETI bis zum nächsten Byteende. Dienste nach dem letzten
Byteende gehen nicht in das Minimum ein.

| Pause | TX gewählt | Davon nach letztem Byteende | Mindestabstand in Takten |
|---:|---:|---:|---:|
| 0 ms | 93 | 0 | 1.293 |
| 200 ms | 93 | 1 | 273 |
| 275 ms | 85 | 2 | 1.687 |
| 500 ms | 89 | 2 | 1.687 |

Die beiden TX-Auswahlen bei `0xe802` je Lauf betreffen N19
Schritt 15 mit Vordergrund `0x8b6a` sowie N158 Schritt 25 mit
`0xf162`. Die vorigen TX-Auswahlen im selben Timer1 liegen 453
bzw. 640 Takte zurück. Dazwischen liegt jeweils keine COMPA-Auswahl.
Die [Rechnung mit spätem A](wait_activegap.md) greift hier deshalb
nicht. Die geprüften Fahrten belegen keine allgemeine Timer1- oder
A-Frist, keine Verkleinerung der allgemeinen Paarliste und keine
Hardwarefreigabe. Untersucht ist nur RF2000-X44 #2995.

## Nachprüfung

Ab `research/task0032-ports` mit aktiven Assertions und den
[Eingaben für die Besuche](wait_visits.md#wiederholen).

```sh
python3 -B joint/wait_activevisits.py "$out" "$PROGRESS"
python3 -B -m unittest joint.wait_activevisits_test
```

SHA-256 der sortierten JSON-Zeile mit LF
`282cef80217c9009f632959b8edb1bbb7e3fba29c74c77823108fc5572289c8c`.
