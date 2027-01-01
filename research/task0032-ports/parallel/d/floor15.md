# X44 auf 1f6acee1 ab 15 Timer0-Ticks

Bei **15 bis 254 Ticks für jedes wirksame E-Intervall und jeden
positiven Alt- oder Folgerest** reichen auf Arduino #3002 und Native
#1438 die folgenden Obergrenzen. Die Rechnung umfasst reguläre und
[frühe Timer1-Rückwege](wrap_early.md). Alle Werte sind CPU-Takte.

| Ziel | Obergrenze | Strikte Frist | Abstand |
|---|---:|---:|---:|
| Sichtbares B bis OCR0B ohne laufenden B | 3.946 | 4.032 | 86 |
| Sichtbares B bis OCR0B mit laufendem B | 3.935 | 4.032 | 97 |
| Timer0-Überlauf bis Quittung | 15.063 | 16.384 | 1.321 |

Vorausgesetzt sind die [gemeinsamen Timer0-Bedingungen](timer_floor.md)
und die [COMPB-Bedingungen für höchstens eine TOV3-Quittung](b_once.md).
P = 992 gilt für B einschließlich Eintritt, L = 632 für B ohne
ADC-Veröffentlichung. Höchstens einer von fünf aufeinanderfolgenden B
kann eine Probe veröffentlichen. Erforderlich sind die dort geprüften
Timer3-, PWM- und ADC-Zugriffe und eine gültige Vorgeschichte. Das
schließt die zur Bewertung eines angeschnittenen B herangezogenen
früheren B ein. Die engeren angenommenen Warmkosten 850 und 467
werden hier nicht benötigt.

Der Nachweis bestimmt keine EEPROM-Werte und belegt keine konkrete
Druckvorgeschichte, UART-Verlustfreiheit oder physische Heizreaktion.
Der fehlgeschlagene Linked-Schritt von #3002 bleibt offen.
`releaseProof=False`.

## Wann ein Rest den kurzen Wartepfad erlaubt

[Der Prüfer](floor15.py) bindet HAL.cpp, ExtrusionOutput.h und
PhysicalEClock.h aus dem Arduino-Archiv sowie die verknüpften
COMPA-Pfade beider Bilder. Für `cooldownRemaining_` bei `0x0a3e`
bis `0x0a41` prüft er alle 28 direkten Bytespeicher. Indirekte
Fremdschreibzugriffe bleiben wie im Basisnachweis ausgeschlossen.

- Bei `0xd9e2` oder `0x1ec72` schreibt der Reset eine Wartezeit.
  Zuvor löscht er OCIE0A. Beim nächsten Start lässt der Zweig
  ab `0x2edac` das alte Vergleichsziel mit Abstand 0 oder 1
  bestehen. Dann kann noch die ganze Wartezeit ausstehen.
  Andernfalls zieht der Start bei `0x2edf0` den gewählten Teil ab.
- Die Restverarbeitung bei `0xd980` und der Schritt bei `0xdaa4`
  ziehen jeweils höchstens 254 ab. Im genannten Bereich bleibt null.
  Die Gruppen bei `0xda6e` und `0xdad8` schreiben direkt null.
  Der Richtungswechsel verwendet 40 Ticks. Ohne weiteren Start kann
  kein zweiter positiver Rest im laufenden A entstehen.

Jeder Freigabeschreibzugriff im Fenster trägt bereits eine zusätzliche
Auswahl von A. Diese zählt auch bei Übernahme eines alten Ziels zum
Schreibzugriff. Die übrigen Auswahlen heißen frei. Beim Schnitt kann
die erste freie Auswahl noch einen positiven Rest vorfinden.
Nach einem späteren Start wird der Rest spätestens von der dort
bereits bezahlten Auswahl verbraucht oder A wieder abgeschaltet.
Ab der zweiten freien Auswahl bleiben für eine autonome Fortsetzung
deshalb Schritt und Richtungswechsel.

Der Graph der 224 COMPA-Befehle ergibt vor der TCNT0-Probe mindestens
101, 175 und 119 Takte für Warten, Schritt und Richtungswechsel.
Die isolierte Achtfachschleife nach STEP geht mit allen acht Durchläufen
ein. Bis RETI benötigt selbst der kürzeste entspannte Weg mindestens
113 Rumpftakte ohne Eintritt. Die [bereits geprüften Endstücke](wrap18.md)
ab der Probe kosten höchstens 48 Takte.

- Der erste freie Abstand ist mindestens 101 + 16 × 64 + 1 = **1.126**.
  Ab RETI bleiben mindestens 1.025 − 48 = **977**.
- Ab der zweiten freien Auswahl beträgt der Abstand mindestens
  **1.200**. Schritt, Richtungswechsel und ein Neustart mit eingepreister
  Auswahl liefern mindestens 175 + 1.025, 119 + 41 × 64 + 1 und
  113 + 1.126. Beim Neustart muss der vorherige A zuerst enden.

Damit genügen `a = 2 + floor((H + 262 − 1126) / 1200)` freie A.
Die Horizonte H = 8.063 und 15.263 ergeben sieben bzw. dreizehn.
Eine zusätzliche Rundung auf das Timer0-Raster entfällt.

## Direkter B und der einzige Durchgang mit nur einem B

Die [gemeinsame Rechnung](timer_floor.py) schließt ein viertes freies A
vor der direkten Zielauswahl aus. Ohne eingepreiste Auswahl bleiben
höchstens 2.813 Takte zwischen den freien Diensten, nötig wären
3 × 977 = 2.931. Mit einer solchen Auswahl sind es höchstens 3.017
gegenüber mindestens 2 × 977 + 1.126 = 3.080. Drei freie A ergeben
3.946 bis zum Schreiben.

Für den Vorgängerfall wartet das Ziel beim Ende des Vorgängers bereits.
Der Schnitt liegt ein B-Raster früher. Ohne vollständigen neuen
Timer1-Durchgang gilt wie bei sieben freien A in der Grundrechnung
die Obergrenze 3.378. Die erste Timer1-Öffnung hat drei Stellen ohne
erneute A-Freigabe. Mit nur einem verdrängenden B ist ein Durchgang
daher ausschließlich als A, B, A möglich. Wegen L + 2 = 634 < 977
muss dieser B veröffentlichen. P + 2 = 994 lässt den Fall offen.

**Der ältere angeschnittene B.** Am Schnitt darf noch der B vor dem
verdrängenden B laufen. Er und sein eigener Vorgänger können beide
keine Probe veröffentlichen. Also konnte der ältere B bei seiner
eigenen Wartezeit keinen Durchgang mit A, B, A vorfinden. Für seine
Auswahl gelten höchstens max(3.946, 3.378) − 112 = 3.834 Takte.
Die 112 werden aus der aufgebauten Kostensumme entfernt. Aus einer
bloß eingehaltenen Schreibfrist ließe sich dieser Abzug nicht ableiten.
Beim Schnitt sind mindestens 4.096 − 3.834 = 262 Takte verbraucht.
Es bleiben höchstens 632 − 262 = 370. Ein weiterer niedrigerer Dienst
kann nicht gleichzeitig laufen. Ohne älteren B genügen 111.

**Altes Endstück und frischer Durchgang.** Der einzige neu ausgewählte
B liegt in der frischen Öffnung. Im alten Timer1 können keine drei
freien A auftreten. Nach Abzug der freien Dienste steht bis zum dritten
höchstens Fragment(3) = 1.785 zur Verfügung, weniger als 2 × 977.
Das ergibt höchstens vier offene Befehle im Endstück einschließlich
Anschnitt und einer zusätzlichen A-Freigabe. Das zweite A der Folge
A, B, A ist frei. Zwischen den beiden A fehlt ein Freigabeschreibzugriff.
Nach seinem RETI bleibt das Ziel durchgehend anstehend. Bis zu zwei
weiteren freien A wären wieder 2 × 977 nötig. Die drei Stellen der
Öffnung, ein weiteres freies A und eine eingepreiste Auswahl kosten
im Präfix höchstens Präfix(5) = 1.481. Somit genügen diese fünf Stellen.

Mit 13 offenen Vordergrundbefehlen bzw. zwölf beim ersten Wechsel
in die Sperre und höchstens zwei frühen Rückwegen ergibt sich

`6 + 992 + 370 + 112 − 4096 + 7×236 + 1384 + 400 + 1481 + max(1230+404,1022+612) = 3935`.

Das bleibt 32 Takte unter 8.063 − 4.096. Eine unabhängige Kontrolle
betrachtet die erste verfehlte **Auswahl** bei 3.920 und H = 8.128.
Damit sind beim älteren B mindestens 176 Takte verbraucht. Er schließt
einen A-Anschnitt aus, also reichen sieben freie A und 4.021 Takte.
Ohne älteren B dürfen acht freie A auftreten. Dann reichen 3.916.

## Überlauf

Bei vier verdrängenden B darf nur einer eine ADC-Veröffentlichung
enthalten. Daher kosten m vollständige neue Durchgänge mindestens
`max(0, 2m − 1)` B. Es bleibt bei höchstens zwei Durchgängen.
Die [gemeinsame Aufteilung](wrap18.md) der höchstens 23 offenen
Befehle bleibt gültig. Für frühe Rückwege nach dem ersten Wechsel
wird die Zahl der noch verfügbaren B neu eingesetzt.

| m | B übrig | frühe Rückwege höchstens | Regulär | Erster Wechsel |
|---:|---:|---:|---:|---:|
| 0 | 4 | 3 | 10.665 | 10.765 |
| 1 | 3 | 3 | 13.090 | 13.190 |
| 2 | 1 | 3 | 14.962 | 15.063 |

Bei zwei Durchgängen kann jetzt **ein B übrig bleiben**. Das erlaubt
drei frühe Rückwege und erhöht die reguläre Grenze um 101. Die
bereits bestehende Sperre und das durchgehende Timer1-Fragment bleiben
darunter. Zum verkürzten Horizont von 15.263 verbleiben 200 Takte.

## Wiederholung

Ab `research/task0032-ports`, Python ab 3.11 mit aktiven Assertions,
NetworkX 3.4.2 und SOURCE auf `1f6acee1620b7bbcfa29eea233b76f39011e60a2`.

```sh
python3 -B -m parallel.d.floor15 "$SOURCE" 3002.zip 1438.zip
python3 -B -m unittest parallel.d.floor15_test parallel.d.timer_floor_test
```
