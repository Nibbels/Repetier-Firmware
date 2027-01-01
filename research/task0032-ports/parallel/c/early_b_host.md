# Früher COMPB ohne TX · Sendefenster zu Ds N58-Probe

**Der Fünferblock ist bei der gewählten Pause zulässig.**
[Ds vorbereiteter Ablauf](https://github.com/Nibbels/Repetier-Firmware/blob/9f3d6da98c4aab4f1c8666d1d4fc0e952f5fb9a4/research/task0032-ports/parallel/d/early_b.md)
bleibt im bisherigen Vorlauf wegen der abweichenden Z-Position
ausgeschlossen. Die Zeiten betreffen c48c392c und die damaligen
Bilder. Für As Teststand 1f6acee1 ist keine Zeit übertragen.

Im [gebundenen Native-Lauf](refill.md) erlauben die LF von
ACK53 bis ACK57 nach je 640 Takten die Starts N58 bis N62 bei
124.379.000, 124.491.914, 124.637.238, 124.759.491 und 124.857.586
oder später. Alle fünf Freigaben liegen vor dem ersten geänderten
Byte. Der unveränderte Präfix reicht für diese Zahlen. Eine weitere
Verschiebung von N58 auf **148.082.040** entspricht 23.703.040
Takten Zusatzpause. Bis dahin sind alle fünf Kredite vorhanden,
83 Byte passen in die 127 Byte des [Hostmodells](../../joint/solo_host_avr.py).
N62 endet 54.666 Takte nach Ds CALL bei 148.080.494, also erst nach
dem betrachteten Ausschnitt. Weder ACK58 noch eine sechste Freigabe
sind für die kritischen Bytes nötig.

**Ohne Zusatzpause** und mit bereits vor CALL beendetem N57
verlangt derselbe Start bei +1.546 das LF53 bei +906. Für N59
ohne Lücke müsste LF54 spätestens bei +5.386 enden. Früher geht es
wegen der sieben Antwortzeichen auch nicht. Ohne UDR-Schreiben ab
CALL reichen die beiden alten Hardwareplätze nur bis +1.280.
Diese Kombination ist damit ausgeschlossen.

| Index ab N58 von null | Byte in N59 ab eins | Feld ab null | Wert hex | Ende ab CALL |
|---:|---:|---|---:|---:|
| 18 | 12 | E[2] | 18 | 13.706 |
| 19 | 13 | E[3] | 3F | 14.346 |
| 20 | 14 | F[0] | 00 | 14.986 |
| 21 | 15 | F[1] | C0 | 15.626 |

Der erkannte Start von Index 21 bei +15.018 verdrängt im Modell
Index 20. Das liegt 29 bzw. 27 Takte vor der ersten Lesung.
Ds Gegenproben mit Pausen direkt vor Index 21 ändern den Draht
**innerhalb** von N59. Der reguläre Sender setzt dort keine Pause.

Für Start S von N58 relativ zu CALL beginnt N59 bei
b = max(S + 4.480, LF54 + 640), LF54 ebenfalls relativ zu CALL.
Das Ende von Index 18 liegt bei b + 7.680, der erkannte vierte
Start bei b + 8.992. Bei festgehaltener CLI +13.705 und x ≥ 1
ergeben sich die folgenden ganzzahligen Fenster für **b**.

| Lesung | Verdrängung | Gleichstand | Modell sicher ab | Strenge Frist ab |
|---:|---:|---:|---:|---:|
| 15.047 | 6.026–6.054 | 6.055 | 6.056 | 6.088 |
| 15.045 | 6.026–6.052 | 6.053 | 6.054 | 6.086 |

Die Verschiebung von S oder b kann die früheren RX-Dienste und den
ganzen CPU-Ablauf ändern. Die Tabelle ist ein notwendiger Drahtvergleich
bei Ds Zeiten. Der [Ausschluss für aligned](early_b.md) setzt eine
andere Restfolge voraus. [Prüfer](early_b_host.py) ab
`research/task0032-ports` mit aktiven Assertions als Modul
`parallel.c.early_b_host`, optional mit der Rohspur `146001721`.
