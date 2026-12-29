# X44 · Timer1 vom letzten Advance-Aufruf bis zum nächsten Vergleich

**Nach der Freigabe am stehenden X-Ende bleiben 17 mögliche
Interruptauswahlen in 36 eigenen CPU-Takten.** Ab der ersten
dieser Stellen bis zur letzten TCNT1-Probe sind es höchstens
207 eigene Takte. Erst die Laufzeiten der tatsächlich gewählten
Dienste bestimmen zusammen mit diesen Grenzen den Abstand zum
nächsten Vergleich.

## Geltungsbereich

Der [Prüfer](wait_return.py) bindet den [stationären Rückweg](../solo_tx_last.md)
an den Aufruf von `updateAdvanceSteps(move,0)` bei `0x2d0a2` und an
die darin erfolgende Aktivierung von COMPA bei `0x2ee72`. Zwei andere
Kontexte derselben Schreibstelle werden durch die Rücksprungadressen
unterschieden. Es gelten die dort angegebenen Bedingungen für
den normalen planaren Queue-Abschluss. Der letzte X-Schritt und
die Freigabe gehören hier zum selben Timer1. Kein Stopp, Fehler,
erneuter Anlauf, Wiederholungsauftrag oder nahtloser Übergang.

Timer1 ist selbst gesperrt. Die anderen Interrupts erhalten die
benötigten Register, den Stack, die Uhr und die Objekte. Für die
Aufnahme nach SEI und RETI muss jeweils ein Befehl ausgeführt
sein. Bis zur TCNT1-Probe gilt das [reguläre CTC-Fenster](../solo_tx_final_gap.py)
mit temporärem TOP 61.000. Kein alter offener Vergleich, kein
Umlauf und keine verlorene Zählerphase. TCNT1 liegt an der
Probe höchstens bei 60.000. Die hier verwendeten Grenzen für
eigene Takte gelten auch bei leer werdender Queue.

## Befehlsfolge und Zähler

Im Graphen mit 38.254 Timer1-Zuständen liefert die stationäre
Einschränkung 4.476 Zustände. Die letzte X-Flanke bei `0x2d65e`
kann in drei Kontexten vorkommen. Für alle drei vergehen zum
Beginn der CLI bei `0x312c8` mindestens 291 eigene Takte.
Unmittelbar vor den beiden LDD bei `0x312c4` und `0x312c6` und
noch einmal vor der CLI besteht jeweils eine Auswahlmöglichkeit.
Die Abstände sind zweimal zwei Takte.

Von der CLI zur Zählerprobe des E-Starts vergehen höchstens 151,
bis zur Aktivierung höchstens 199 und bis zur nächsten Auswahl
höchstens 209 eigene Takte. SEI bei `0x31318` und der nachfolgende
POP liegen noch vor der ersten Möglichkeit bei `0x3131c`.
Von dort bis einschließlich der letzten Auswahl vor `0x28454`
liegen die Stellen bei folgenden eigenen Zeiten.

| Abschnitt | Takte seit erster Auswahl |
|---|---|
| Rückkehr aus der Vorhaltberechnung | 0, 2, 4, 6 |
| Aufruf von finishMove | 11, 12, 13 |
| Prüfung des Queue-Pfads | 18, 20, 22, 23, 25, 26, 28, 29 |
| Aufruf von retireFront und dessen CLI | 31, 36 |

Vom Lesen von TCNT0 bei der frischen Freigabe bis zur ersten
Stelle liegen mindestens 17 eigene Takte. Von dort bis einschließlich
RETI sind es mindestens 218. Bei Restwort null schon vor dem Start
ist das Flag nach [höchstens drei Timerticks](wait_span.md) fällig.
Damit muss es vor der Rückkehr bereits bedient worden sein oder
warten. Selbst 192 + 1 Takte liegen unter der Untergrenze 235.

Alle 112 Rückwege im Graphen enthalten diese Stellen. Bis RETI
bleiben die Interrupts anschließend gesperrt. Mit unverändertem
Rückgabewert 1.000 benutzt die Firmware den kurzen Timerpfad. Der
Zählerstand c bei `0xe8fa` ergibt TOP = max(1.000, c + 160).
Ab Beginn der Zählerlesung sind es bis einschließlich
RETI höchstens 115 Takte. Die LOW-Lesung verbraucht zwei CPU-Takte.
Der nächste Treffer liegt somit spätestens beim späteren von
zwei Zeitpunkten.

* 1.001 Takte nach Beginn der laufenden CTC-Periode.
* 163 Takte nach Beginn der Zählerlesung, einschließlich beider
  Abtastgrenzen und des Takts nach Gleichheit.

Schon vor dem Einschalten des E-Timers liegen ab dem ersten SEI
bei `0xe7a0` mindestens 391 eigene Takte. Damit bleiben ab jeder
nachfolgenden Richtungswahl höchstens 610 Takte für den ersten
Fall. Im zweiten Fall sind bei einer Auswahl nach RETI höchstens
163 Takte übrig. Bei Einschub vor der CLI kommen zu den 163 noch
höchstens 207 eigene Takte und die eingeschobenen Dienste hinzu.

## Kontrolle

[Referenzeingaben](../solo_auto.md#wiederholen) in Reihenfolge
2995, 1431, 3000, 1436. Der Lauf prüft die vier IRQ-Graphen
einschließlich der bestehenden [Queue-Prüfung](wait_live.md).
Die Berichte und 8.679 geprüfte Befehlsadressen stimmen überein.
Die sortierte JSON-Zeile mit LF hat SHA-256
`980199c61dd4572b5bb26a10465baa7823b8675c304e4b47691bbefc70d5da1e`.

```sh
python3 -B -m unittest joint.wait_return_test
python3 -B joint/wait_return.py "$W/source" "$W/2995.zip" "$W/1431.zip" "$W/3000.zip" "$W/1436.zip"
```

`conditional=True`, `runHistory=False`, `physicalAcceptance=False`,
`releaseProof=False`.
