# X44 · Temperaturtick und letzter Warteeintrag vor der ersten Bewegung

**Die UDR0-Frist ist für Byteenden bis C + 470.654 einschließlich
abgedeckt.** Bei den vier gebundenen Sendefolgen sind das die 315
V2-Bytes N15 bis N28 und die ersten sieben Bytes von N29. Byte acht
endet 140 Takte vor dem ersten möglichen regulären Bewegungsvergleich.
Für diese Lesung ist der Übergang in die Bewegung zu prüfen.

Arduino #2995, C bei 120.474.342. Der [Prüfer](wait_rxwaiting.py)
übernimmt die [Timer1-Perioden](wait_rxperiods.md), die Bedingungen
zu ungestörtem Betrieb und die erste Entnahme im
[gebundenen Vorlauf bis Ende N19](wait_rxcredit.md). Die spätere
Ankunftsfolge darf beliebige Lücken ab 640 Takten haben, innerhalb
des geprüften Host-, Parser- und Bewegungsprofils. Kein Abbruch,
keine Bedienaktion, keine Verwerfung der Warteeinträge, ruhende
Tasten und X24 aus. Das Z-Ziel am unveränderten Ort bleibt beim
Nullversatz ausgeglichen. Der aktive Zeiger ist bei jeder
Vordergrundfortsetzung null. Der normale Temperaturdienst und
positive Heizanforderungen bleiben zulässig. Keine Übertragung
dieser Annahmen auf den aktiven X-Schritt.

## Überlappung der Rechnungen

Der bisherige Nachweis reicht bis zur Frist bei +373.465. Die neue
Rechnung setzt schon bei +367.000 an. Die letzten möglichen älteren
Timer0-Dienste sind bis dahin zurückgekehrt, ebenso die Fortsetzung
des dritten Warteeintrags. Eine bei +367.000 laufende Folge endet
vor +368.920. Der [erste mögliche Rückstand](wait_rxgap.md) bleibt
damit am Übergang abgedeckt, ohne eine leere UART vorauszusetzen.

Bei B26979 ab +373.466 kann der Temperaturzähler 391 erreichen.
Deshalb gilt für die gesamte zweite Rechnung die breitere
[Vordergrundkurve](wait_rxfront.md) für E-Saldo und Vorhalt null.
COMPA bleibt aus, die Heizungs- und Watchdogpfade bleiben im
Graphen. Bei bis zu vier verdrängten Auswahlen genügen für den
Vordergrund 392, 394, 396, 398 und 400 eigene Takte.

Von +367.000 bis +471.153 gibt es 25 COMPB und sechs Überläufe.
Keine ADC-Veröffentlichung und kein neuer Heizrahmen. Für B27000
gelten dieselben [beiden Nachladewege](wait_rxcomp.md) wie bei
B26937. Hier steht der alte PWM-Wert auf 238. Mit 354 Takten
bleibt der Aufruf unter dem Preis einer normalen Tastenabfrage von
355. Bei +393.882 kostet der Überlauf wegen des Bruchteils 85
Takte. Dieser größere Preis gilt vorsorglich für alle sechs.

## Höchstens ein Timer1 pro Empfangsfolge

Der vierte Warteeintrag ist ab +371.153 an der Reihe. Sein
Vorgänger ist bereits beendet. Bis zur Auswahl reichen 355 für
einen anderen Dienst und 392 + 6 für den Vordergrund. Von der
Auswahl bis RETI genügen 987 + 36 × 85 + 3 × (355 − 85) = 4.857.
Das liegt innerhalb der für die drei COMPB angesetzten 6.144 Takte.
Ein alter Timer1 kann die nächste Fälligkeit also nicht überdauern.
Die Zählerprobe samt Zuschlag liegt vor dem kleinsten TOP.
Die [Fortsetzungen](wait_rxlate.md) folgen bei **+403.922 und
+436.691**, der nächste reguläre Vergleich bei **+471.154**.

Die Lücke zwischen RETI und dem folgenden Flag ist größer als
1.919 Takte. Für jede ununterbrochene Anforderung zählen deshalb
entweder ein Anschnitt bis zur Auswahl oder Rückkehr und anschließend
Vordergrund, oder Vordergrund und ein frischer Timer1. Für null bis
vier Verdrängungen liefern die beiden verknüpften Timer1-Klassen
677, 682, 684, 976 und 978 Takte. Unterbrechungen kommen hinzu.

Damit endet ein COMPB einschließlich Auswahl bis 1.117 Takte nach
seinem Flag. Ein Überlauf mit einer Verdrängung endet bis 1.207.
Beide Grenzen sichern das Raster bereits beim ersten möglichen
Verstoß. Die Rechnung ist induktiv ab dem leeren Timerzustand
bei +367.000. Eine warme ADC-Wandlung bleibt möglich. Es konkurrieren
höchstens ein COMPB und ein Überlauf mit der betrachteten Folge.

| Lesung in derselben Folge | Höchstens ab erstem Byteende | Grenze |
|---|---:|---:|
| Erste | 1.231 | 1.279 |
| Zweite | 1.605 | 1.919 |
| Dritte | 1.689 | 1.919 |

Im ersten Fall sind es 74 + 684 + 355 + 85 + 33 Takte. Die dritte
Lesung liegt vor dem frühesten vierten Ende.

## Die letzten Takte vor dem nächsten Vergleich

Bis zum Byteende +469.874 genügt die volle Frist von 1.279 Takten.
Ab +468.792 lassen sich kürzere Grenzen anwenden. Der letzte COMPB
bei +467.674 endet bis +468.791. Überlauf und Timer1 sind dann
ebenfalls zurück. Bis einschließlich +471.153 kann keiner der drei
Dienste erneut beginnen.

1. Beim Byteende s ist der zweitletzte Vorgänger bereits gelesen.
   Sein Ende lag mindestens 1.280 Takte zurück. Für den letzten
   Vorgänger wird zusätzlich zu einem alten UART-Rest ein ganzer
   RX berechnet. Es reichen 74 + 394 + 82 + 33 = **583** Takte,
   also weniger als ein Byteabstand. Das gilt bis s = +470.570.
2. Ab +470.071 sind auch alle vor +468.792 angekommenen Bytes
   gelesen. Ein jüngerer Vorgänger ist nach Schritt 1 vor s gelesen,
   da er selbst spätestens bei +470.654 − 640 = +470.014 endete.
   Damit reichen 74 + 392 + 33 = **499** Takte. Für s = +470.654
   trifft die Lesung spätestens bei +471.153 ein.

In den vier Fahrten endet Byte sieben von N29 bei +470.374. Es ist
bis +470.873 gelesen. Einschließlich der 49 Takte bis RETI ist
der RX bis +470.922 abgeschlossen. Byte acht endet erst bei +471.014.
Bei anderen Sendezeiten darf noch ein UART-Rest im nächsten Fenster
liegen. Keine allgemeine Transport- oder Hardwarefreigabe.

Mit der unveränderten Ergebniszeile von `wait_rxperiods.py` samt LF
als `PERIODS` ab `research/task0032-ports` mit aktiven Assertions.

```sh
python3 -B -m unittest joint.wait_rxwaiting_test
python3 -B joint/wait_rxwaiting.py "$W/source" "$W/2995.zip" "$W/Csrc" "$W/observe4" "$PERIODS" | sha256sum
```

SHA-256 der Ergebniszeile samt LF
`5f3db020769f5eb157870df90522fa98548fbda90c7d203fd1da0d69361afc5f`.
