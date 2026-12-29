# X44 · Leere Queue mit 1 bis 320 offenen Z-Schritten

**Die Heizfunktion sperrt schon vor dem Vergleich bei +40.** Damit
verfehlt Timer1 das untersuchte Paar `0xec26 × 0xe438`. In 6.899
vorbereiteten Abläufen je Programm bleiben alle vier N21-Bytes
erhalten. Die Ausführung endet nach dem erkannten Start des fünften
Bytes und vor seinem Abschluss.

Bei [321 offenen Schritten](wait_crossing.md) erreicht erst der zweite
Aufruf den Leerlauf. Bei 1 bis 320 erreicht ihn schon der erste.
Vorhalt null und zwei offene negative E-Schritte bleiben vorgegeben.
Die Zeitachse beginnt wie [bisher](wait_prior.md) bei −3.090 mit CR
von ACK16. Die Nullmarke bleibt fest. Der Regler beginnt dadurch
seinen Heizabschnitt früher.

| Offener Betrag | Gewinn beim ersten Timer1 | CLI | Zweiter Timer1 beginnt |
|---|---:|---:|---:|
| 1 bis 15 | 11 oder 12 | +28 oder +29 | +394 bis +397 |
| 16 bis 320 | 25 oder 26 | +14 oder +15 | +380 bis +383 |

Der kleinere Gewinn gilt bei Zähler null. Das Ziel hat jeweils
positives oder negatives Vorzeichen. Der zweite Aufruf erreicht
den Vordergrund bei `0xe456` oder `0xe414` und erzeugt einen Z-Puls.
In 3.120 Läufen kommt der zweite E-Puls vorher, in 3.779 danach.
Der [Prüfer](wait_below.py) kontrolliert beide Flanken jedes Pulses,
Ringinhalt, Empfangsstatus, die vier Leseabschlüsse und den Zustand
am fünften Start. Byte zwei wird bei +1.395 bis +1.504 gelesen.
Für Byte vier reicht die Spanne von +2.108 bis +2.341.

## Abdeckung

Die 13 vorzeichenbehafteten Abstände in `PROBE` laufen mit drei
Zählerständen, allen 80 Zeitlagen und zwei lokalen Annahmen für die
COMPB-Gleichzeitigkeit bei −1.280. Das ergibt 6.240 Läufe.
Die übrigen 627 Abstände laufen je einmal mit festem Zustand.
32 Kontrollen verschieben das Quittieren im Vektoreintritt um
weitere ein bis vier Takte. Das Raster ist keine Vollkombination.

Der unveränderte strenge Timer weist das gleichzeitige Setzen und
Quittieren desselben Flags zurück. Im lokalen Modell wird COMPB
entweder sofort gewählt und erst während des Eintritts quittiert
oder erst nach einem weiteren Befehl gewählt. Die physische Ordnung
bleibt offen. Die [Tests](wait_below_test.py) prüfen zusätzlich die
Zeitformel für beide Vorzeichen und alle 71 regulären Zählerwerte.

Mit [gebundenen Eingaben](../solo_auto.md#wiederholen) und aktiven
Assertions ab `research/task0032-ports` ausführen.

```sh
python3 -B -m unittest joint.wait_below_test
python3 -B joint/wait_below.py "$W/source" "$W/2995.zip" "$W/1431.zip" "$W/3000.zip" "$W/1436.zip"
```

Alle vier Berichte und 3.282 abgerufene Befehlsadressen stimmen
überein. SHA-256 der sortierten JSON-Zeile mit LF
`4728a94a5d09b72680104929280cae2fe6f4f238eb749f20655942ef17a77545`.

`conditional=True`, `prepared=True`, `simultaneousOrderProved=False`,
`runHistory=False`, `physicalAcceptance=False`, `releaseProof=False`.
