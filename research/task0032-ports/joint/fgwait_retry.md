# X44 · Frühe Schrittrückkehr vor dem Abschalten

[Die Prüfung der Motoraufrufe](fgwait_motors.md) lässt bei sofort
möglichem COMPA noch `0xe7a8 × 0xa710` offen. Der [Ergänzungslauf](fgwait_retry.py)
deckt auch diese 10.196 Phasen ab. Damit sind alle sieben bisherigen
Paare am Abschalten der Extrudermotoren geklärt. Die Summe liegt bei
TX bis 84 bei 51.162 Paar-Phasen, mit Z-Schwelle ab 15 bei 51.134.
Bei TX bis 74 sind es 51.122 und 51.094. Die Zahlen gelten je Modell
für die breite und die fortgesetzte Fahrt.

Am Aufrufer `0x7ece` sind Soll und Ist der Korrektur null. Die
[Prüfung der frühen Rückkehr](../solo_tx_retry.md) unterscheidet
Restzeit null, positive Restzeit und positive Restzeit mit Markierung.
Wenn das Ziel dem Istwert entspricht, sind es ab `0x2d216` bis RETI
höchstens 337, 337 und 332 eigene Takte. Der Weg über `0x30fb0`
scheidet beim Vergleich bei `0x30f8e` aus. Die Rechnung belässt den
Vordergrund bei 214 und COMPA bei 231 Takten.

Vom TX bei `0xe7a8` bis `0x2d216` bleiben die Präfixe 175 und 177
erhalten. Ohne den Aufschub eines Schrittes kann kein früher
Rückweg durch die ersten sieben Auswahlen entstehen. Der Prüfer
addiert 337 und vier Takte Ausgleich für den bisherigen gemeinsamen
Abzug beim Neueintritt. Die beiden Grenzen lauten 516 und 518 Takte.
Auf beiden Scanwegen bleiben es 561 und 563. Dort gelten dieselben
Verkürzungen für die E-Schuld null und der gesonderte Ablehnungsweg
wie bei den vier Wartepaaren.

Für die isolierte Wiederholung in der [Prüfumgebung](../solo_auto.md)
die folgenden Befehle mit aktiven Assertions verwenden.

```sh
python3 -B joint/fgwait_retry.py "$W/source" "$W/2995.zip"
python3 -B -m unittest joint.fgwait_motors_test joint.fgwait_retry_test
```

Der [Grenztest](fgwait_retry_test.py) erhöht beide Rückkehrzeiten
beim unveränderten Vordergrund um drei und dann vier Takte. Bei
drei bleiben alle Phasen abgedeckt. Bei vier öffnet die Rechnung alle
10.196. Das ist eine Grenze des Modells. Die Prüfung umfasst die erste
RX-Folge des verknüpften Arduino-Bildes #2995 unter den bisherigen
Objekt- und Interruptbedingungen. `releaseProof=False`.
