# Vom letzten RX-Block der Übernahme über die Heizfreigabe

**Der Rückstand darf schon im alten Timer1 beginnen.** Für eine freie
Heizprobe, A aus und keinen TX am Bezugspunkt reichen B bis 333 und
in der Überlaufgruppe bis 264 auf allen 16.384 Phasen, sofern der
nächste Timer1 erst ab 1.532 eintritt. Die B-Preise und die Lage des
nächsten Timer1 sind Bedingungen an den konkreten Lauf.

## Schnitt und Zeitbasis

Es gelten die [Bedingungen für die Übernahme](follow_arm.md) bis zur
letzten Öffnung, insbesondere kein früherer Verlust. P ist die letzte
Öffnung ohne anstehendes A, B oder O vor dem ersten Byteende x des
neuen Rückstands. P liegt im alten Timer1. Bis x gewinnen nach P
höchstens A, B und O, danach bei Rückstand auch RX. Der Vordergrund
setzt an der [Heizfreigabe](../../joint/grant_clock.md) bei `0xe438`
fort. Bis zur ersten Öffnung dauert es G, danach jeweils höchstens
zwei Takte bis zur siebten. Keine anderen Interrupts. Mindestens
640 Takte zwischen Byteenden. Alle Zeitangaben ab P in CPU-Takten.

Der [Prüfer](finish_arm.py) geht vom RETI durch die letzten Öffnungen
zurück. Die Spalten zählen die Übergänge vor der letzten Öffnung.
Die Rückkehr ist enthalten. Nur die tatsächlich dazwischen liegenden
Dienste sind hinzuzurechnen.

| Letzte Öffnung | 0 | 1 | 2 | 3 | 4 | 5 | 6 |
|---|---:|---:|---:|---:|---:|---:|---:|
| `0xe802` | 501 | 503 | 504 | 505 | 506 | 507 | 508 |
| `0xe8f8` | 107 | 109 | 110 | 111 | 112 | 113 | 114 |

Sei q die Dienstdauer an P, höchstens 84. Mit R = 501 oder 107
gilt bis zur Auswahl des k-ten RX für k = 1 bis 3 die Grenze

`q + R + G + 84 × (k − 1) + Summe der Konkurrenten einschließlich je 2`.

Vor der letzten benötigten Auswahl passen drei Konkurrenten und zwei
RX. Jeder verbraucht eine Öffnung, im Timer1 oder nach G. Wird schon
vor G gelesen, liegt auch dieses Präfix innerhalb derselben Grenze.
Die Tabelle gilt nur für den Block, der den Übergang erreicht. Endet
der Rückstand früher, gilt weiter die [vorherige Rechnung](follow_arm.md).
Nach P entsteht bis zum vierten Byte spätestens wieder eine Lücke, wenn
die dritte Rückkehr vor x + 1.920 liegt. Der Nachweis endet an dieser
Lücke. Ein ganz neuer Rückstand nach der Heizfreigabe ist separat zu prüfen.

## Nächster Timer1 ab 1.532

Für x ≥ 1 genügt mit TX eine erste Auswahl bis 1.247. Die erste
Lesung liegt dann bis 1.280, die dritte Auswahl bis 1.415 und die
dritte Rückkehr bis 1.497, wenn die Gesamtkosten aller Konkurrenten
schon bei RX1 angesetzt werden. Ohne TX darf q für diese Rechnung
entfallen. Bei einem vorigen RX gilt x ≥ q + 1 und q ≤ 82, sonst
ist q null. Damit bleibt die dritte Auswahl spätestens bei 1.497.
Die Schranken schließen Wiederholungen von B oder O aus.

| G | Leeres A | B bis ohne / mit O bei TX | B bis ohne / mit O ohne TX | Warme Phasen bei TX |
|---|---:|---|---|---:|
| 392 | aus | 268 / 181 | 352 / 265 | 12.076 |
| 392 | 145 | 121 / 34 | 205 / 118 | 11.152 |
| 516 | aus | 144 / 57 | 228 / 141 | 11.580 |
| 516 | 145 | offen | 81 / offen | 0 |
| 537 | aus | 123 / 36 | 207 / 120 | 11.160 |
| 537 | 145 | offen | 60 / offen | 0 |

Jede Zahl für B ist eine **hinreichende Preisgrenze** bei beliebigem
Ankunftszeitpunkt. Für die letzte Spalte verwendet der Prüfer stattdessen
die [warmen Kosten und das Raster](phase.md) ab P. Ein Flag wird nur
berechnet, sobald es eine Auswahl erreichen kann. Eine nachgewiesene
Lücke nach RX1 oder RX2 genügt. Die Anzahlen sind keine Häufigkeiten.
Ein offener Fall belegt keinen Verlust. Insbesondere kostet O allein
mit Fortsetzung 87. Bei G = 516 und leerem A liegt die Obergrenze mit TX schon
ohne B und O bei 84 + 501 + 516 + 147 + 33 = 1.281.

## Sofortiger weiterer Timer1, G bis 392

Ein regulärer Folgeaufruf auf demselben aktiven Platz erreicht seine
ersten vier Öffnungen nach höchstens 202, 203, 204 und 407 Takten
einschließlich Eintritt. Die zusätzliche Möglichkeit bei `0xe7ba`
wird ausgelassen. Vorher findet keine neue E-Buchung statt. Der
Prüfer lässt jeden Eintritt vor, zwischen und nach den Diensten zu.

| A | B und O frühestens | RX1 gelesen bis | RX3 ausgewählt / beendet bis | x ab bei TX |
|---|---:|---:|---|---:|
| aus | 1.348 | 1.212 | 1.347 / 1.429 | 1 |
| leer bis 145 | 1.694 | 1.359 | 1.693 / 1.775 | 80 |

Ohne TX reicht auch in der zweiten Zeile x ≥ q + 1. Der Eintritt
ersetzt ab seiner Position die Zwei-Takt-Abstände durch die jeweilige
Öffnungsgrenze. Der neue Timer1 sperrt sich selbst. Eine zweite
Neuauswahl kann daher nicht vor der letzten benötigten Öffnung liegen.

## Nachprüfung

Ab `research/task0032-ports` mit [denselben Eingaben](arm_current.md),
Diagnose auf 1f6acee1. Keine Gerätefreigabe oder Druckvorgeschichte.

```sh
python3 -B -m parallel.d.finish_arm "$SOURCE" 3002.zip 1438.zip
```

SHA-256 der sortierten JSON-Zeile mit LF
`af11e03463961f7622b24fad7e983a6961c3a696f9ceb517c7c88ae82e37e251`.
