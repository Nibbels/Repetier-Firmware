# X44 · Timerkosten nach der Auswahl von TX

Der [Prüfer](timer.py) setzt auf den verifizierten X44-Fällen von
[solo_auto_run](../solo_auto.md) mit den gemeinsamen Heizkosten auf.
Die Tabelle zeigt den isolierten Beitrag auf Arduino #2995 vor weiteren
Filtern und ohne zusätzliche Mindestfrist für COMPA.

| Fall | Offene Paare vorher | Danach | Offene Kombinationen aus Paar und Timerphase danach |
|---|---:|---:|---:|
| Breit, TX bis 84 | 328 | 320 | 2.457.143 |
| Fortgesetzte Fahrt, TX bis 84 | 259 | 253 | 2.002.394 |
| Breit, TX bis 74 | 310 | 307 | 2.370.394 |
| Fortgesetzte Fahrt, TX bis 74 | 247 | 244 | 1.948.099 |

Die Zeilen überlappen sich. Die Rechnung endet an der ersten RX-Lücke.
Die Annahmen zu Timerbetrieb, gültigen Objekten, Stacks, Registererhalt,
Wartezuständen und Betriebsarten bleiben bestehen. Die getrennte
[Z15-Bedingung](../solo_auto_zlimit.md) ist für diese vier Zeilen
entbehrlich. `releaseProof=False`.

## Wann die zwei Takte entfallen

Für den wachen ATmega2560 kosten das Sichern der Rücksprungadresse und
der Vektorsprung ab Auswahl zusammen höchstens 5 + 3 Takte. Das ist der
Ansatz aus `tools/task0033/isr-candidates.py`. Der gröbere Ansatz in
`tools/task0034/lease_response_bound.py` rechnet dafür 10 und zusätzlich
bis zu fünf Takte für einen bereits laufenden Befehl. Der Prüfer bindet
beide Dateien an den Quellstand und überprüft die sechs JMP-Ziele in
den Flashbytes. Er setzt einen laufenden CPU-Takt ohne Aufweck- oder
Flashwartezeit voraus.

Die gemeinsame Rechnung enthält den laufenden Befehl bereits im alten
Timer1, im Vordergrund oder im wiederaufgenommenen Dienst. Diese Zeit
bleibt vollständig enthalten. RETI kostet weiter fünf Takte. TX bis 84
oder 74, RX bis 82 und die Lesegrenze 33 enthalten schon den kürzeren
Eintritt. Hier entfällt kein weiterer Takt.

- COMPA und Überlauf enthalten in `solo_pair.linked` jeweils den Ansatz
  von 10. Die bisherigen 233 und 87 sinken auf 231 und 85.
- Die drei Tabellen für COMPB nehmen je Phase ein Maximum vollständiger
  Pfade des gebundenen Beobachters `task0032-wait-events.py`. Jeder
  Pfad beginnt bei 10. Alle vier Kosten jeder Variante sinken um zwei.
- Die Tabellen von `solo_tx_fresh.envelope`, `solo_tx_null.fresh` und
  `solo_tx_spacing.pending_entry` enthalten ebenfalls je 10. Vom ersten
  neuen Timer1 an entfallen einmal zwei Takte. Die Auswahl dieses
  Timer1 liegt noch vor dem Abzug. Spätere Wiedereintritte behalten
  vorsichtshalber ihren vollen Ansatz. Ohne neuen Timer1 entfällt
  dieser Abzug.

## Z-Warten und Vorrang von Timer1

[Die lokale Prüfung](timer_wait.py) verwendet die
[bisherige Schranke](../solo_auto_reentry.md) L = 625 ab `0xec26`
oder bedingt 618. Der NOP bei `0xec24` behält seine eigene Auswahl.
Über L − 7 ist `0x31090` zwingend. Für positive Restzeit und freie Flags
ergibt sich wie im [Wartebeweis](../solo_auto_wait.md) exakt die letzte
Zählerprobe plus 128 als TOP. Bei gesetztem Flag wartet Timer1 bereits.

Alle vier Wege mit freien Flags von `0xe83c` bis einschließlich RETI
kosten genau 113 Takte. Selbst mit vier Takten für Leseposition und
Sichtbarkeit steht Timer1 spätestens 128 − 113 + 4 = 19 Takte nach
RETI an. Er hat Vorrang vor COMPA, COMPB, Überlauf und RX. Allein
deren erste zehn Befehle und RETI dauern jeweils länger als 19 Takte.

| Vordergrund | Grenze bis zur ersten und zweiten Öffnung | Wirkung auf die Reihenfolge |
|---|---|---|
| `0xd854` | 103, 108 | Die erste Öffnung liegt frühestens nach 93 Takten. |
| `0x2715c` | 106, 108 | Bereits der erste Aufruf unter CLI kostet über 19 Takte. |
| `0x1f40e` | Bisherige Heizvarianten | Nach einem konkurrierenden Dienst ist Timer1 spätestens vor dem zweiten an der Reihe. |

Bei `0xd854` kann der zweite Widerruf das Byte 3 nicht mehr vorfinden.
Bei `0x2715c` schließen sich die beiden langen Speicherpfade im
Widerruf durch die [Drucksensor-Invariante](../solo_auto_scanentry.md)
aus. Die verkürzten Vordergrundzeiten gelten auch ab dem jeweils
vorhergehenden IN. Dort kann ein anderer Dienst vor der CLI gewinnen.

Widerspricht die Dienstfolge dem Vorrang, ist auf diesem positiven
Restzeitpfad höchstens L − 7 möglich. Ab dem neuen Eintritt hatte die
vorherige Rechnung schon einen der sieben Takte abgezogen. Bei
Restzeit null bleibt die ursprüngliche Timergrenze erhalten.

## Wiederholung

Im Verzeichnis `research/task0032-ports` mit aktiver Prüfungsumgebung
läuft `python3 -B -m unittest joint.timer_test`. Für die Rechnung am
Build werden die regulären oder gesondert berechneten Z15-Fälle nach den
bisherigen Prüfungen und die zugehörigen Vordergrundprofile verwendet.

```python
from joint import timer
import solo_auto_frontier as frontier

proof = timer.prepare(archive, root, observer)
masks, report = frontier.summarize(case, split, verify=True, evaluate=proof.rectangles)
```

Der Lauf mit `verify=True` vergleicht die Präfixsuche mit allen 210
Permutationen. `proof.timelines(case,key,split)` liefert je Variante die
vier COMPB-Kosten, sieben eigenen Zeiten, die Lage der Timer1-Auswahl,
die zulässigen COMPA-Positionen und beide Preise für COMPA und Überlauf.
