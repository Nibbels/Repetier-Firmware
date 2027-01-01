# Zweites Empfangsfenster nach verschobener Entnahme oder Pulszeit

**Ein TX, der das Ende des zweiten Bytes überdeckt, kann den
letzten alten E-Puls nicht mehr vor sich haben.** Auch das leere
Folge-A lässt sich für einen weiteren kurzen Rückstau ausschließen.
Der [Prüfer](follow_before.py) kombiniert zwei bedingte Nachweise
für `1f6acee1620b7bbcfa29eea233b76f39011e60a2` auf #3002 und
#1438. Keine neue Modellfahrt. Die fehlgeschlagene Arduino-CI
beschränkt den Befund auf die Diagnose.

## Zeitachse

Es gelten die [Bedingungen am Leerstand](before_current.md).
Die ursprüngliche A-Auswahl liegt bei **0 bis +401**. RX1 hat
entweder die Entnahme oder die Pulszeit verändert. In beiden
Fällen gewinnt RX1 vor der ursprünglichen A-Auswahl, bei
verschobener Entnahme spätestens bei −25. Bis zum zweiten Byte
liegt schon eine Empfangslücke vor.

Das erste neue Byte endet bei x ≥ −131, das zweite bei
y = x + 640 + δ mit δ ≥ 0. Bei TX-Auswahl s und 1 ≤ y − s ≤ TX-Dauer
gilt s ≥ 509 − 84 = **425**. Das alte A-Flag ist spätestens bei
+401 fällig und gewinnt vor TX. Der Puls kann erst nach RX1,
also frühestens bei x + 66 gewählt worden sein. Mit
[ungestörter autonomer Folge](arm_current.md), Intervall 36 und
ohne neue Buchung folgt ein leerer Dienst frühestens bei
x + 66 + 2.544 ≥ s + 1.971 − δ. Für eine letzte RX-Auswahl bei
s + L genügt daher **δ ≤ 1.970 − L**. Gleichstand ist ausgeschlossen.

## Grenzen ab TX-Auswahl

Bis TX kein neuer Timer1 seit dem letzten produktiven. TX kann im
Vordergrund oder in einer der 17 Öffnungen des alten Rückwegs
liegen. Von diesem Timer1 bleiben höchstens 36 + 28 + 249 = 313
eigene Takte. Für den Vordergrund wird die Heizfreigabe ab `0xe438`
mit höchstens 392 eigenen Takten bis zur nächsten Auswahl und vier
weiteren Öffnungen im Abstand bis zwei vorausgesetzt. Kürzere
Wege müssen dieselben Öffnungen bieten. Es gelten die [Kosten
für TX, RX und Überlauf](arm_current.md). Keine älteren B- oder
Überlaufflags bei TX, intaktes PWM-Raster, höchstens ein Überlauf,
keine anderen Quellen. Durchgehender Empfang, weitere Byteenden
frühestens alle 640 Takte. Zeiten in CPU-Takten.

| Nach TX | COMPB | RX2 gelesen bis | Letzte Auswahl bis | RETI bis | δ höchstens |
|---|---|---:|---:|---:|---:|
| Timer1 erst nach +1.379 | einmal bis 333 | 1.244 | RX4 bei 1.379 | 1.461 | 591 |
| Sofortiger regulärer Timer1 zulässig | keiner bis +1.164 | 1.113 | RX3 bei 1.164 | 1.246 | 806 |

Für die erste Zeile ergeben 84 + 313 + 392 + 333 + 85 + 4
höchstens 1.211 bis zur ersten Auswahl von RX. In der zweiten
Zeile ersetzen 204 Takte für den möglichen neuen Timer1 mit den
[ersten drei Öffnungen](arm_current.md) die 333 und zwei Takte.
Ein solcher Eintritt darf vor jedem der drei Dienste liegen.
Selbst wenn alle konkurrierenden Dienste gewinnen, reichen die
angegebenen Öffnungen. Eine Unterbrechung im alten Timer1 verbraucht
einen Teil der 313 eigenen Takte und lässt die Öffnungen im
Vordergrund frei. Zum Lesen kommen 33 hinzu, je weiterem RX bis
zur nächsten Auswahl 82 + 2. Spätestens vor dem vierten bzw.
dritten Byteende ab TX entsteht eine neue Lücke. Die Zahlen
bezeichnen Grenzen bei fortdauerndem Rückstau bis dorthin.

C muss die Drahtlage inklusive TX und δ, B den einzelnen Puls
und die ausbleibende Neubuchung, A den passenden Ablauf mit
Wiederaufnahme, Timer1 und PWM-Preis nachweisen. Der Preis 333
ist eine Voraussetzung. Andere Ankünfte, insbesondere ohne
überdeckenden TX, bleiben offen.

## Nachprüfung

Mit aktiven Assertions ab `research/task0032-ports`. Das Modul
`parallel.d.follow_before` nutzt die neu bestimmten Einzelwerte
aus `before_current` und `arm_current`. Die [Gegenprüfungen](follow_before_test.py)
zählen die Reihenfolgen mit unterschiedlichen Eintrittsstellen
und den ersten unzulässigen Gleichstand nach. SHA-256 der sortierten
JSON-Zeile mit LF
`11fb2ee2e43039470d668f6fe00775def63f1111f090876208860c38cf97cdf3`.
