# X44 · TX am dritten NOP vor einer Fehlerabschaltung

**Bei freier E-Kapazität und einem fortgeschriebenen Z-Alter ab −7
Takten sind die beiden IN-Stellen vor der Abschaltung abgedeckt.**
Dafür muss TX beim ersten NOP noch nicht bereit gewesen sein.
Auch ein bei `0xe796` gesetztes Vergleichsflag ist zulässig.
An der jeweils unmittelbar folgenden CLI bleiben die bisherigen
Zeitfälle offen. Ohne die Zusatzbedingungen bleibt bei allen vier
Adressen die bisherige Vereinigung der Phasen erhalten.

Der [Prüfer](step_third_fault.py) verwendet die breite Klasse
von Arduino #2995, die ersten 10.196 gemeinsamen Phasen der
[Druckrechnung](../solo_tx_print.md), die [regulären Aufrufe](../solo_tx_spacing.md)
und die bisherigen [Fehlerpfade](faults.md). Die Prüfung reicht bis
zur ersten RX-Lücke. Sie setzt ein innerhalb des TX endendes
Zielbyte, erhaltene Vergleichsflags, kohärente Timerlesungen,
unveränderte Speicherbesitzer und die geprüften Interruptquellen
voraus. Der Eintritt eines neuen, bereits terminalen Timer1 außerhalb
der bisherigen Aufrufklasse bleibt getrennt.

## Wo die alte Rückkehr noch zählt

Der Lauf öffnet zuerst für jede Vordergrundadresse alle 10.196 Phasen.
Er verwendet die unveränderten Preise für jeden erneuten Timer1.
Je Adresse liefert nur eine Zeitkurve noch offene Fälle. Sie enthält
die Abschaltung, die einzige alte Öffnung am Schritt nach höchstens
175 Takten und keinen neuen Timer1 vor der siebten Auswahl.
COMPA muss bei dieser alten Öffnung gewinnen, spätestens bei TX + 175.
Die [gesperrten Aufschübe](step_third_z.md) erlauben die erste
Auswahl nach Rückkehr frühestens bei Takt 397.

An `0x11688` und `0x27810` folgt auf das alte RETI ein einziges IN.
Das IN liest SREG, ändert weder die Interruptfreigabe noch die
Timerregister und führt unmittelbar zur CLI. Der Prüfer kontrolliert
auch die Zugänge zum vorigen Befehl und die Wiederfreigabe von OCIE1A
über `0xe93e`, `0xe942`, `0xe944` und `0xe618` auf allen
Rückwegen des E-Aufschubs und des Z-Aufschubs bei gesetztem Flag.
Ein schon anstehender Vergleich gewinnt daher vor der CLI, selbst
wenn gleichzeitig RX wartet. Damit gehört dieser Fall zu den bereits
geprüften Zeitkurven mit neuem Eintritt. Beginnt der Vordergrund
direkt an der CLI, fehlt diese Gelegenheit.

## Obergrenze des Zählers

Vor dem jeweils letzten Befehl war eine Interruptauswahl möglich.
Er benötigt höchstens zwei Takte und ändert weder das Terminalbyte
noch die Restzeit. Ein unmittelbar vorausgegangener Timer1 hätte
für einen weiteren Aufruf vor 13 Takten einen positiven Rest
hinterlassen. Der [aktive Schritt](step_grant_entry.md) verlangt null.
Zur Sicherheit wird vor dem Eintritt und an beiden früheren NOPs je
ein beliebiger Dienst mit bis zu 1.567 Takten berechnet, auch ein
früherer TX ist zulässig. Zusammen mit zwei NOP und vier Takten
Unsicherheit ergibt sich bei TX höchstens

`4 + 1.567 + 2 + 196 + 2 + 2 × 1.567 = 4.905`.

Der vorläufige TOP von 61.000 liegt damit auch nach TX, dem Weg
zum Schritt, COMPA und dem Aufschub außer Reichweite. Ein bei
`0x2d278` freies Flag bleibt bis zur letzten Programmierung frei.
Der [Z-Aufschub bei gesetztem Flag](booking.md) behält dagegen
die vollen 364 Takte, da die kurze Programmierung hier nicht
vorausgesetzt wird.

## Untergrenze der Z-Probe

Wie in der [Prüfung der übrigen STEP-Adressen](step_peers.md)
erzwingt das Terminalbyte null bei `0xe884` den Weg über
`0xe8ae`. Damit kosten die eigenen Befehle ab dem ersten NOP
bis zum Schritt mindestens 169 Takte. Für alle noch offenen Fälle
mit einer Altersprüfung liegt die COMPA-Auswahl vor der Z-Probe.
Bei freiem Flag genügen schon ohne jeden früheren Dienst

`8 + 118 + 169 + 46 + 61 + 121 − 4 = 519`.

Die Wiederholung entfällt, wenn der Zähler mindestens
`512 − Alter` erreicht. Die [Altersfortschreibung](step_third_z.md)
liefert als hinreichende Bedingung `S ≥ P − 7`. P ist die letzte
gespeicherte Phase, S die Summe der seitdem tatsächlich gutgeschriebenen
Perioden. Ein früheres gesetztes Flag fällt bei den IN-Adressen unter
die erzwungene Timer1-Auswahl.

## Offene Phasen je Aufschub

| TX bis | Vordergrund | E regulär | E markiert | Z kurz | Z Flag | Z lang |
|---:|---|---:|---:|---:|---:|---:|
| 74 | `0x11688` | 60 | 0 | 0 | 0 | 856 |
| 84 | `0x11688` | 100 | 0 | 0 | 0 | 896 |
| 74 | `0x27810` | 724 | 0 | 322 | 0 | 1.184 |
| 84 | `0x27810` | 764 | 0 | 362 | 0 | 1.224 |
| 74 oder 84 | `0x1168a` und `0x27812` jeweils | 10.196 | 10.196 | 10.196 | 10.196 | 10.196 |

Die Spalten dürfen sich überlappen. Bei `0x11688` reichen für TX
bis 84 sogar 246 Takte ab STEP bis RETI. Ein weiterer Takt lässt
vier Phasen offen. Die [Gegenproben](step_third_fault_test.py)
vergleichen alle 210 Reihenfolgen mit der Präfixsuche und lassen
wieder eine übergangene Timer1-Auswahl am IN zu. Ab
`research/task0032-ports` ausführen.

```sh
python3 -B -m unittest joint.step_third_fault_test
```

Die Ergebnisse sind bedingte Zeitgrenzen für #2995.
`releaseProof=False`.
