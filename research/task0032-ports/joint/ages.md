# X44 · Welche COMPA-Vorgeschichte genügt bei ebener Fahrt?

**Eine einzige bekannte Zeit seit dem letzten autonomen E-Dienst kann
die übrigen Paarprüfungen für die ebene Fahrt abdecken.** Für TX bis
84 und festes Intervall 36 braucht es dann keine zusätzliche Frist für
den nächsten Timer1. Die [Bedingungen für ebene Fahrt](plane.md)
und die [autonome E-Uhr](../advance/spacing.md) bleiben erforderlich.
Die erste Zahl je Feld ist das maximale Alter seit der Auswahl des
letzten E-Dienstes, die zweite das maximale Alter seit Ende seines
RETI, jeweils bei der TX-Auswahl in CPU-Takten. Eine Zeitangabe genügt.

| Fahrt | Zusatzbedingung | Nächstes A ab TX frühestens | Warten | E-Schritt | Richtungswechsel |
|---|---|---:|---:|---:|---:|
| Breit | Keine | 1.160 | 1.310 / 1.162 | 1.384 / 1.161 | 1.584 / 1.417 |
| Breit | E-Reserve | 1.156 | 1.314 / 1.166 | 1.388 / 1.165 | 1.588 / 1.421 |
| Breit | Freie Probe | 371 | 2.099 / 1.951 | 2.173 / 1.950 | 2.373 / 2.206 |
| Breit | Beides | 368 | 2.102 / 1.954 | 2.176 / 1.953 | 2.376 / 2.209 |
| Fortgesetzt | Keine | 1.143 | 1.327 / 1.179 | 1.401 / 1.178 | 1.601 / 1.434 |
| Fortgesetzt | E-Reserve | 1.088 | 1.382 / 1.234 | 1.456 / 1.233 | 1.656 / 1.489 |
| Fortgesetzt | Freie Probe | 260 | 2.210 / 2.062 | 2.284 / 2.061 | 2.484 / 2.317 |
| Fortgesetzt | Beides | Keine Zusatzfrist | – | – | – |

Beispiel für die erste Zeile mit unbekannter Dienstart. Seit dem
vorigen RETI dürfen höchstens 1.161 Takte vergangen sein. Der kürzeste
geprüfte Abstand von RETI zur nächsten möglichen COMPA-Auswahl beträgt
2.321 Takte. Damit bleiben mindestens 1.160. Alle zwischenzeitlichen
Dienste zählen mit. Die Rechnung setzt einen vollen Wartewert bzw.
das reguläre Schritt- oder Richtungsintervall und eine gültige
Vergleichsprogrammierung voraus. Beim Zeitstempel ab RETI gilt die
zusätzliche Annahme eines ungestörten Wegs ab der letzten Zählerprobe.
Keine Übertragung über Reset, verkürzten Rest, Freigabe mit altem Flag
oder Intervallwechsel.

[Der Prüfer](ages.py) bildet aus den einzelnen Kurven aller noch
offenen Paare erneut die gemeinsame Grenze. Für jeden Wechsel der
Timer1-Frist nimmt er das Maximum aller nötigen COMPA-Fristen und
entfernt unveränderte Stufen. Die resultierende Kurve muss mit der
unabhängig aus den Phasenmasken berechneten Kurve übereinstimmen.
Für TX bis 74 und bis 84 gibt es 16 Profile. Beide verknüpften
Referenzprogramme durchlaufen je 84 Proben und zehn Gegenproben.
Die Alterskontrolle vergleicht jeden wirksamen Grenzwert auch mit
dem um einen Takt älteren Fall. Der tatsächliche zeitliche Verlauf
ist weiterhin eine eigene Frage.
