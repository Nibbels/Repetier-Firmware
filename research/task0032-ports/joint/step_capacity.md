# X44 · Aufschub bei belegter E-Ausgabe

Bei `0x2d216 × 0xe438` braucht die alte, markierte Rückkehr wegen
E-Kapazität **höchstens 255 Takte**. Für den neuen Timer1 entfallen
außerdem zwei Takte bis zur ersten Öffnung. Die erste Lesung nach einem
Extruderpuls liegt damit bei fortgesetzter Fahrt spätestens bei
`84 + 255 + 516 + 158 + 231 + 1 + 33 = 1.278`. Die Aussage gilt für
den [ersten wartenden TX](ready_age.md) ohne vorherigen COMPA in diesem
Timer1 auf Arduino #2995. Vorausgesetzt sind die [Zählergrenze](step_clock.md),
die [Bedingungen für den Aufschub](step_retry.md), die normale
Extrusionsbilanz und die geprüften aktiven Timer und Puffer bis zur
ersten RX-Lücke. Andere Empfangsfolgen bleiben offen.

## Neun Wege bis zur Rückgabe von 512

Der [Prüfer](step_capacity.py) misst vom Anfang der CLI bei
`0x2d216` bis einschließlich RETI. Jede Zeile zeigt die Obergrenzen
bei Restzeit null und mit gesetzter Markierung. Die beiden
Richtungen beziehen sich auf die angeforderte E-Bewegung.

| Nominales Z | Ohne Advance | Advance vorwärts | Advance rückwärts |
|---|---:|---:|---:|
| Keine Z-Bewegung | 204 / 218 | 217 / 231 | 219 / 233 |
| Z-Bewegung, noch kein Schritt fällig | 226 / 240 | 239 / 253 | 241 / 255 |
| Z-Schritt fällig | 256 / – | 269 / – | 271 / – |

Der längste Weg benötigt einen fälligen nominalen Z-Schritt. Dort
hätte ein sichtbarer Vergleich bei `0x2d278` schon den Z-Aufschub
bewirkt. Bei freiem Flag verhindert der vorläufige TOP von 61.000
einen weiteren Vergleich vor dem kurzen TOP-Schreiben. Das neue
Minimum von Zähler plus 160 reicht über beide Flagtests hinaus.
Der markierte E-Weg kann damit nur aus einer der ersten beiden Zeilen
kommen. Die drei Zeilen sparen am Anfang des E-Wegs 52, 30 bzw. null
Takte gegenüber dem längsten Z-Test.

Ohne Advance muss der ausstehende Saldo ungleich null sein. Mit
Advance wird vom Saldo der Vorhalt abgezogen. Für die Differenz q
gelten −32.767 bis 16.384, für den Vorhalt 0 bis 16.383. Beim
Vorwärtsaufschub ist q mindestens 16.383, beim Rückwärtsaufschub
höchstens −32.766. Der Betrag des ausstehenden Saldos ist dann in
beiden Fällen mindestens 16.383. Der Prüfer schließt diese Zustände
weiterhin ein. Die [Tests](step_capacity_test.py) prüfen alle
49.152 Werte für q in beiden Richtungen.

## Ein weiterer Treffer vor der ersten Öffnung

Bei gesetzter Markierung musste der alte Vergleich bereits spätestens
beim Schreiben von 61.000 stattgefunden haben. Danach liegen bis zur
nächsten Zählerprobe bei `0xe8fa` mindestens 143 eigene Takte bis TX,
drei verdrängende Dienste zu je mindestens 66 Takten, 61 für TX, 64
bis zur Rückgabe der 512 und weitere 48 bis zur Probe. Mit vier
Takten Unsicherheit ist der neue TOP mindestens
`143 + 3 × 66 + 61 + 64 + 48 + 160 − 4 = 670`.

Nach der Probe bleiben 106 Takte bis RETI. Der wartende Timer1 hat
an der ersten Öffnung Vorrang. Selbst mit 537 Takten für die
Heizfreigabe und 162 für den markierten Eintritt bleiben ab dem
ersten neuen Vergleich bis zum Test bei `0xe796` höchstens
`106 + 537 + 162 + 4 − 160 = 649` Takte. Das liegt unter 670.
Der Prüfer wiederholt alle Wege bis zum ersten NOP. Der kürzere
Zweig trifft dort im selben Zustand ein und spart für alle sieben
Öffnungen zwei Takte. Der [bisherige Abzug für die Vektorzeit](timer.md)
bleibt davon unabhängig.

Im Verzeichnis `research/task0032-ports` nach den verknüpften
Vorgängerprüfungen ausführen. `releaseProof=False`.

```sh
python3 -B joint/step_capacity.py "$W/source" "$W/2995.zip"
python3 -B -m unittest joint.step_capacity_test
```
