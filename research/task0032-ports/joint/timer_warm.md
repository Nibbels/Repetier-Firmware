# X44 · Timer1 nach langer Berechnung der Z-Korrektur

Nach der [Advance-Prüfung](timer_phase.md) bleiben bei TX bis 84 für
`0x28454 × 0x277e4` fünf und für `0x28454 × 0x33266` vier Phasen offen.
Der [Prüfer](timer_warm.py) deckt beide Paare im breiten Modell ab.
Bei fortgesetzter Fahrt betrifft das noch das zweite Paar.
Andere Paare verlieren nur einen Teil ihrer offenen Phasen.

| Modell ohne zusätzliche COMPA-Frist | TX höchstens | Weitere Paare abgedeckt | Weitere Kombinationen aus Paar und Phase abgedeckt |
|---|---:|---:|---:|
| Breit | 84 | 2 | 489 |
| Fortgesetzte Fahrt | 84 | 1 | 447 |
| Breit | 74 | 0 | 414 |
| Fortgesetzte Fahrt | 74 | 0 | 374 |

Die Zahlen gelten für das reguläre Modell vor gesonderten Annahmen
über die Z-Kalibrierung. Die Zeilen überlappen sich.

## Wenn zwei andere Dienste vor dem nächsten Timer1 gewinnen

Betrachtet werden nur Reihenfolgen, bei denen der nächste Timer1 mit
positiver Restzeit beginnt. Zuvor haben seit dem alten RETI bereits
mindestens zwei andere Dienste gewonnen. Das ist bei einem anstehenden
Timer1 wegen seines Vorrangs unmöglich. Die beiden alten Flagtests waren
also frei. Für diesen Fall ergibt die Prüfung im verknüpften Graphen
folgende Obergrenzen in CPU-Takten bis einschließlich RETI.

| Rückkehr aus TX | Bisher | Ohne `0x31090` | Vorheriger Befehl mit eigener Auswahl |
|---|---:|---:|---|
| `0x28454`, Aufwärmeintrag | 550 | 543 | `0x31464`, CALL mit 5 Takten |
| `0xe7f6`, Restzeit | 505 | 498 | `0xe7f4`, NOP mit 1 Takt |
| `0xe802`, langer Auftrag | 499 | 492 | `0xe8f6`, RJMP mit 2 Takten |

Die Auswahl **vor** RETI zählt separat. Für die anderen Aufrufer von
`0x28454` bleiben schon bisher [höchstens 281 Takte](../solo_tx_dms_tail.md).
Auf bereits verkürzten Wegen einer anderen Prüfung wird nichts abgezogen.
Die Auswahlfolgen ohne neuen Timer1 und mit Restzeit null bleiben erhalten.

## Warum der Weg über `0x31090` hier ausscheidet

Dieser Weg liefert die erste TCNT1-Probe plus eins in 32 Bit. Die
[Vergleichsprüfung](../solo_tx_timer_compare.md) kontrolliert das
Auslesen, die Register und die Auswahl des neuen TOP. Von der ersten
Probe bei `0x31008` bis zur letzten bei `0xe83c` vergehen höchstens
201 Takte. Für die Leseposition kommen vorsichtshalber vier hinzu.
Ein Rücksetzen durch Vergleich hätte das Flag gesetzt.

- Ohne natürlichen Überlauf der 16-Bit-Uhr ist die Korrekturfrist
  höchstens die letzte Probe plus eins. Das Maximum mit der letzten
  Probe plus 128 ergibt genau Letztere plus 128. Vom Lesen bis RETI
  kosten alle vier Wege mit freien Flags 113 Takte. Timer1 wird
  spätestens 128 − 113 + 4 = 19 Takte nach RETI fällig. Schon der erste
  konkurrierende Dienst allein dauert länger. Der zweite kann somit
  keinen Vorrang mehr haben.
- Bei einem natürlichen Überlauf war die erste Probe mindestens
  65.536 − 205 = 65.331. Der zurückgegebene Wert liegt über 65.279.
  Ab 65.280 teilt die Firmware den Auftrag bei 32.768 auf.
  Kleinere Aufträge sind durch TOP bereits vollständig abgedeckt,
  ihre Restzeit ist null. Bei aufgeteilten Aufträgen ist TOP mindestens
  32.768. Seit der letzten Probe mit höchstens 205 Zählerständen
  müssen mehr als 25.000 Takte ab RETI bis zum nächsten Vergleich
  vergehen. Der Prüfer stellt für jede betroffene Reihenfolge sicher,
  dass selbst die obere Zeitgrenze ihrer Auswahl einschließlich aller
  konkurrierenden Dienste früher liegt.

Damit gelten für diese Reihenfolgen die rechten Zeitgrenzen der Tabelle.
Die ursprünglichen Annahmen zu Timerbetrieb, Flagbildung, überlauffreiem
Zuschlag von 128, Registererhalt und alleinigen Besitzern bleiben bestehen.
Die Aussage betrifft Arduino #2995 und endet an der ersten RX-Lücke.
`releaseProof=False`.

## Wiederholung

In der [Prüfumgebung](../solo_auto.md) mit aktiven Assertions ausführen.
Der Test öffnet für beide Paare erneut alle 10.196 Phasen und vergleicht
die Präfixsuche mit allen 210 Reihenfolgen. Er prüft zusätzlich sämtliche
65.536 ersten Zählerstände beim größten angesetzten Abstand, einschließlich
der beiden Nachbarn der Aufteilungsgrenze.

```sh
python3 -B joint/timer_warm.py "$W/source" "$W/2995.zip"
python3 -B -m unittest joint.timer_test joint.timer_phase_test joint.timer_warm_test
```
