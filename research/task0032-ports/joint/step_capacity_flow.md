# X44 · Aufnahmereserve bei gemeinsamer XYZ- und E-Bewegung

**Mit Advance genügt bei I = 36 selbst ohne garantierte Achsenflanke
ein Verhältnis von acht Primärschritten je E-Grundbuchung**, wenn das
ECMP-Verhältnis auf höchstens 419.431 von 2²³ begrenzt ist. Mit einer
der geprüften Achsenstellen je Schritt genügen sieben. Damit entfällt
der [E-Aufschub](step_capacity.md) auch bei gleichzeitig fälligem
nominalem Z-Schritt. Alle anderen Aufschübe sind getrennt zu prüfen.

Für den offenen Saldo p, den Vorhalt l zwischen null und L und
q = p − l gilt **−L − U ≤ q ≤ U**. Bei L ≤ 16.383 passen die nächsten
zwei Schritte in beide Richtungen. Die Verhältnisse gelten jeweils
für jede einzelne Linie mit Grundbuchungen, nach Quantisierung.

| Bedingung pro ausgeführtem Primärschritt | Primärschritte je E mindestens | ECMP höchstens in 2⁻²³ | U |
|---|---:|---:|---:|
| Achsenstelle | 7 | 419.431 | 5 |
| Achsenstelle | 14 | 8.388.608 | 5 |
| Nur Slot ausgeführt | 8 | 419.431 | 6 |
| Nur Slot ausgeführt | 16 | 8.388.608 | 5 |

## Gültigkeit

Der [Prüfer](step_capacity_flow.py) setzt die E-Bilanz und die
[Betriebsbedingungen von H1](../advance/interval.md) für Arduino #2995
voraus. Die [bisherige Beschränkung auf X](../solo_e_density.md)
entfällt. Erforderlich sind die dort geprüfte ununterbrochene
E-Ausgabe mit Advance ab ausgeglichener Bilanz, gültige Timer und
Objekte, zugelassene Interruptquellen, intakte Schritte und
normalisierter fortlaufender ECMP-Rest. I bleibt 36, der alte Rest
beträgt höchstens 40 Timer0-Ticks. Kein Fehler, Abbruch, Überfahren,
Bremsen wegen Druckstopp, Pause, Sperren der Ausgabe, Wechsel auf
Direktfahrt oder Fremdzugriff auf die Bilanz. Die aktive E-Achse
bleibt bis zum Linienende gesetzt. Die Primärschritte und die E-Phase
werden in der Reihenfolge des [geprüften Queue-Pfads](../solo_e_reserve.md)
ausgeführt. E-freie Linien und Verzögerungen dürfen beliebig lang sein.

## Wie viel Arbeit pro Buchungsfenster unvermeidlich ist

Die kürzesten vollständigen Wege von Timer1 kosten einschließlich
RETI, ohne Eintritt und fremde Dienste, mindestens folgende Takte.
Der Graph lässt die Entscheidungen für X, Y und Z unabhängig offen.
In der oberen Tabellenhälfte genügt je Slot eine der ersten vier
Stellen. Sie darf zwischen Schritten wechseln.

| Erreichte Stelle | Innen | Auch am Linienende |
|---|---:|---:|
| X-Flanke bei `0x2d65e` | 993 | 939 |
| Y-Flanke bei `0x2d79e` | 989 | 935 |
| Z-Flanke bei `0x2db20` | 1.051 | 997 |
| Primäre Z-Zählerprobe bei `0x2d938` | 996 | 942 |
| Dekrement bei `0x2d94a` | 855 | 801 |

Sei H gleich 989 oder 855. Bei N Primärschritten und e absoluten
E-Grundbuchungen liegen die Buchungen in den Slots ⌊jN/e⌋ ab null.
Zwischen zwei Buchungen liegen bei N/e ≥ n mindestens n Slots,
einschließlich des ersten Buchungsslots. Der Abstand zum Linienende
erfüllt dieselbe Bedingung. Ein Linienende kostet gegenüber H
höchstens 54 Takte weniger. In einem Fenster von k Buchungen bleiben
also mindestens W = max(0, (k − 1)(nH − 54) − H) Takte eigener
Timer1-Arbeit. Der Abzug eines ganzen Slots vermeidet jede Annahme
über die Lage der ersten Buchung im Slot.

Die [Zeitgrenzen bis zum ersten und nächsten Puls](../solo_booking.md)
bleiben F = 19.585 und B = 6.666 Takte. Für x = q oder x = −q − L kann
nur eine Buchung die Schwelle von x ≤ 1 auf x ≥ 2 überschreiten.
Solange x ≥ 2 bleibt, bedient die E-Ausgabe dieselbe Richtung. Ab
dieser ersten Buchung bis zur letzten im betrachteten Fenster gilt
bei m Pulsen für die verstrichene Zeit t daher t ≤ F + mB.

**Jeder dieser m Pulse belegt denselben Prozessor wie Timer1.**
Der kürzeste Weg durch COMPA zur steigenden E-Flanke braucht 105
Takte, danach bis vor RETI weitere 77. Sieben weitere Durchläufe der
Pulsschleife kosten 21, RETI fünf. COMPA unterbricht keine der beiden
gesperrten Buchungen mitten in der Transaktion. Damit liegen alle
m Dienste vollständig im Fenster und es gilt t ≥ W + 208m.
Zusammen folgt m ≥ max(0, ⌈(W − F) / 6.458⌉). Die Zahl 6.458 ist
der Koeffizient für eigene Arbeit. Die reale Dienstfrist bleibt B.

Mit ECMP-Obergrenze ρ ist die gerichtete Summe höchstens k + ⌈kρ⌉.
Der Prüfer maximiert daher
`1 + k + ceil(kρ) − max(0, ceil((W − F)/6458))` über alle k.
Mit T = nH − 54 und Δ = T − 6.458(1 + ρ) ist der Ausdruck strikt
kleiner als 2 + (T + H + F − kΔ) / 6.458. In allen vier Zeilen ist
Δ positiv. Sobald diese Grenze höchstens eins über dem bisherigen
Maximum liegt, können spätere Fenster es nicht mehr erhöhen.

## Wechselnde Dichte und Vorzeichen

`weighted(lines, repeat=True)` prüft eine wiederholte Folge auch dann,
wenn eine einzelne Linie die Tabellendichte verfehlt. Jede Eingabe
enthält H, N, die signierte E-Schrittzahl und das maximale Verhältnis
in Einheiten von 2⁻²³. Pro Buchung wird der genaue Slotabstand zur
nächsten Buchung verrechnet, einschließlich Linienende. In der
betrachteten Richtung zählt je Buchung 1 + ρ, dagegen −1. Ein
gemeinsamer Restzuschlag von höchstens 1 − 2⁻²³ genügt pro Fenster.
Der Prüfer behält an jeder Buchung nur das größte noch wirksame
Fenster und den Vergleich mit einem Neustart. Ist der Überschuss einer
vollen Periode positiv, lehnt er die Wiederholung ab. Andernfalls kann
man ganze Perioden ohne Verringerung des Maximums entfernen. Zwei
Durchläufe erfassen damit auch jeden Wechsel am Periodenende.
Für einmalige Folgen genügt ein Durchlauf. Vor einer Übernahme muss
die errechnete Schranke die Aufnahmereserve tatsächlich einhalten.

Für die beiden [256-G1-Muster](../solo_e_reserve.md) als periodisch
wiederholte **ganzzahlige Slotfolgen** gilt ohne Flankenbedingung
−L ≤ q ≤ 6 bei 896 Grundbuchungen und −L ≤ q ≤ 7 bei 734.
Bei 28 Primärschritten mit vier E vorwärts an Achsenstellen, zwölf
mit zwölf E rückwärts und 320 mit acht E vorwärts ohne weitere
Flankenbedingung gilt periodisch −L − 16 ≤ q ≤ 6. Diese letzte Folge
ist ein Rechenbeispiel. Die Prüfung belegt keine tatsächlich so
erreichten Druckbewegungen und setzt die gesamte Geometrie, auch
nach Änderungen von Fluss und Kalibrierung, voraus.

## Wiederholung

Die [Tests](step_capacity_flow_test.py) rechnen je 100.000
Fenstergrößen, 216 gemischte endliche und 216 periodische Folgen
mit direkter Fenstersuche nach. Für zwei zu dichte Folgen muss die
Periodenprüfung scheitern. Im Verzeichnis `research/task0032-ports`
mit den [Referenzeingaben](../solo_auto.md#wiederholen) ausführen.

```sh
python3 -B joint/step_capacity_flow.py "$W/source" "$W/2995.zip"
python3 -B -m unittest joint.step_capacity_flow_test
```

Der Befund setzt Advance voraus. Bei abgeschaltetem Advance kann
bereits ein offener Schritt die nächste Buchung verzögern. Die
Zeitprüfung der UART-Folge und die physische Abnahme sind separate
Aufgaben. `releaseProof=False`.
