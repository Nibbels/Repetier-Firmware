# X44 · Start des zweiten ASCII-Blocks um eine Bytezeit variieren

**40.960 gelesene Bytes in 640 Zeitlagen, maximal 961 Takte bis UDR0.**
Das lässt im Modell 319 Takte Abstand zur ausgeschlossenen Grenze
von 1.280. Bei fester Zeitlage 0 bleiben es 948 Takte am 44. Zeichen.
Die größte beobachtete Verzögerung verschiebt sich auf das 25. Zeichen
bei Start +148. Ein früherer Timer1 und eine offene Z-Korrektur sind
im Vorlauf zugelassen.

## Was variiert wird

Der [Prüfer](wait_rxshift.py) verwendet den vollständigen Start und
G28 von Arduino #2995. Am Schleifenkopf bei 114.628.895 sind 13 Schritte
Korrektur angefordert und zwei verbucht. Die Queue ist leer. Vom
gleichen CPU-Zustand aus endet das erste Zeichen von M104 S210 nach
10.000 + δ Takten, δ von −320 bis +319 einschließlich. Es folgen
63 weitere Zeichen bis LF von N14, jeweils nach 640 Takten. Damit ist
jede Restklasse modulo 640 in diesem einen Fenster vertreten. Eine
Verschiebung um weitere 640 Takte wäre eine andere Vorgeschichte.

Die CPU läuft bis zum RETI des letzten RX. Der Prüfer fordert die
vollständige Bytefolge in der Hardware und im Ring, Schreibindex 68,
unveränderte Reihenfolge, leere Hardware-FIFO, keine COMPA, Terminal
und Verlustbits null. Bei 975 Lesungen ist nach vorsichtiger Zählung
einschließlich Gleichstand das nächste Byte schon fällig. Die
ursprüngliche Zeitlage wird vor und nach den parallelen Läufen wiederholt.
Sie stimmt bis zu diesem Schnitt bei den Lesungen, Vektorzeilen, der
ADC-Veröffentlichung und den Aufrufen mit allen vier
[gebundenen Fahrten](wait_actual.py) überein.

Die Zahl der Befehlsaufrufe beim letzten RETI ist zeitabhängig.
In 507 Fällen ist M104 bereits aufgerufen. In 133 ist erst G28 gezählt.
Bis zum Schnitt war in allen Fällen die Serie bei B25472 veröffentlicht.
Bei den 31 frühesten Starts bis einschließlich δ = −290 endet das erste
Byte vor oder mit dem RETI von B25463. Dort gilt die getrennte
[Rechnung ab schon beendetem B](wait_rxpoll.md) nicht. Die Simulation
beginnt vor diesem B.

## Längste Lesung

Ursprung ist das Byteende bei 114.654.403. Das Zeichen ist die 3 in
`F300`. Das folgende Byte endet bei +640.

| Ereignis | Beginn | Ende |
|---|---:|---:|
| Timer1 | −515 | +586 |
| TX im Timer1 | −79 | −5 |
| COMPB mit Fälligkeit +253 | +588 | +927 |
| RX des 25. Zeichens | +928 | +1.010 |
| RX des 26. Zeichens | +1.011 | +1.093 |

Die Entnahme aus UDR0 folgt 33 Takte nach der RX-Auswahl. Der
Überhang entsteht hier ohne gleichzeitigen TX beim Byteende.

## Variable Zwischenräume

Für jeden der 640 verschiedenen Auswahlverläufe berechnet der Prüfer
die [zulässigen Byteenden](wait_rxwindow.md) innerhalb des gleichen
Verschiebungsbereichs. Ein Abstand von mindestens 640 bedeutet, dass
die Verschiebung von einem Byte zum nächsten nur gleich bleiben oder
zunehmen darf. Die Anzahl der Folgen bis zum nächsten Versatz x ist
die Summe aller bisherigen Anzahlen für Versätze bis einschließlich x.
Die Klassen sind disjunkt, da die CPU für dieselben Eingaben genau eine
Folge von RX-Auswahlzeiten hat. Der Schnitt aller 64 Intervalle einer
Klasse muss exakt die getesteten konstanten Versätze zurückgeben.

So sind 9.617.010.888.116 ganzzahlige Folgen einschließlich der 640
Starts abgedeckt. Das ist eine Zählung innerhalb der geprüften
Auswahlverläufe. Bei einem Wechsel des Ablaufs zwischen zwei beliebig
verschobenen Bytes ist ein weiterer Nachweis nötig. Auch das jeweils
früheste zulässige Byteende liefert höchstens 961 Takte. Das Ergebnis
endet am letzten RX dieses Blocks und überträgt keinen verschobenen
Zustand auf N15 oder einen realen Server.

## Nachprüfung

Ab `research/task0032-ports` mit aktiven Assertions, Linux mit fork,
den [Eingaben der Referenz](wait_observe.py) und ihren vier
`pause-*.json`. Die [Tests](wait_rxshift_test.py) prüfen unter anderem
alle kleinen dreistelligen Intervallfolgen über fünf möglichen Werten.

```sh
python3 -B -m unittest joint.wait_rxshift_test
python3 -B joint/wait_rxshift.py "$FW2992" "$ZIP2992" "$BOOT" "$OBJDUMP" "$APP2995" "$ZIP2995" "$RUN" --jobs 4 | grep '^WAIT_RXSHIFT ' | sha256sum
```

SHA-256 der Ergebniszeile mit Kennung und LF
`e5a76a7336a1b7edd18c0c8658c5bc7334086825d1888a1e05cf9a2a71dd4e48`.
Keine Hardwarefreigabe.
