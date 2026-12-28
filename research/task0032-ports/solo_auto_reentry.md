# Solo X44 · Welche Timer1-Kosten zusammen auftreten können

Im unveränderten Build #2995 sind bei TX bis 74 die Paare
`0xec24 × 0x24788` und `0xec24 × 0x2715c` zusätzlich abgedeckt.
Je Vordergrundklasse sind das 2 × 10.196 Kombinationen aus Paar und
Timerphase. Bei TX bis 84 ergibt dieser Schritt allein keinen weiteren
Abschluss. Die Zahlen beziehen sich auf die Prüfung nach
[Z-Korrektur und Kraftmessung](solo_tx_dms_zstage.py).

## Getrennte Pfade im Vordergrund

[solo_auto_paths.py](solo_auto_paths.py) berechnet an jedem Graphzustand
die bislang unübertroffenen Kostenreihen bis zu den sieben nächsten
Öffnungen. Wenn jede Komponente einer Reihe durch dieselbe andere Reihe
abgedeckt ist, kann die kleinere entfallen. Spätere Öffnungen erlauben
in der [bisherigen Rechnung](solo_tx_chain.py) nur mehr konkurrierende
Arbeit. Zwei Reihen, die jeweils an verschiedenen Stellen später sind,
bleiben getrennt. Bei mehr als 64 Alternativen an einer Stelle nimmt der
Prüfer vorsichtshalber das Maximum jeder Spalte. Eine Phase bleibt offen,
sobald mindestens eine Alternative sie offenlässt.

Von den 319 für die Prüfung relevanten Vordergrundadressen haben 87
zwischen zwei und sechs verschiedene Reihen. Zum Beispiel erreicht
`0x92a4` die dritte Öffnung spätestens nach 355 Takten und die vierte
nach 457. Der Pfad mit 457 Takten erreicht die dritte aber schon nach
vier Takten. Die spaltenweisen Maxima stimmen an allen 319 Adressen mit
der alten Rechnung überein. Das Trennen allein ändert bei diesem Stand
keine der zwölf verbleibenden Masken.

## Zusammenhang zwischen alter Rückkehr und neuem Eintritt

[solo_auto_reentry.py](solo_auto_reentry.py) verwendet die bisherigen
Voraussetzungen aus [Warteweg](solo_tx_cmp_wait.md),
[Vergleichsabstand](solo_tx_spacing.md) und
[erneutem Eintritt](solo_tx_reentry_clock.md). Insbesondere läuft der
Zähler regulär mit einem Schritt pro Takt. Der Zuschlag zum Zählerstand
läuft nicht über. Ein älterer Vergleich wird spätestens beim zweiten
Flagtest sichtbar. Die bisherigen Annahmen zu Timerzugriffen,
Z-Zeitbasis, Queue und regulärem Druckbetrieb gelten weiter.

Ab CLI bei `0xec26` beträgt die Grenze L bis RETI 625 Takte. Für
`0xec24` kommt vor der CLI ein NOP mit einer eigenen Auswahl hinzu.
Die nachfolgende Rechnung beginnt in beiden Fällen an der CLI.
Unter der gesonderten Annahme `queueWaitSteps_ >= 15` gilt L = 618,
wie in [solo_auto_uart.py](solo_auto_uart.py) geprüft.

- Steht das Vergleichsflag beim zweiten Test an, kosten die alten Wege
  höchstens L − 5 Takte. Dazu gehören beide möglichen früheren Flagwerte.
  Bei freiem Flag gelten mindestens 13 Takte bis zum nächsten Vergleich.
- Kostet der alte Weg mindestens L − 2 Takte, muss er über `0x31090`
  laufen. Die Korrekturfrist ist dann die erste TCNT1-Probe plus eins
  in 32 Bit. Die erste Probe bei `0x31008` beginnt spätestens nach 320
  Takten. Ab der letzten Probe bei `0xe83c` sind es höchstens 113 Takte
  bis einschließlich RETI. Selbst mit zwei Takten Abzug für das Lesen
  liegen mindestens 188 Takte zwischen den Proben, im Fall L = 618
  mindestens 181.
- Ist die erste Probe mindestens 2.999, bleibt der Sollwert von 3.000
  beim Minimum mit der Korrekturfrist erhalten. Andernfalls kann der
  Zähler in der verbleibenden Zeit nicht überlaufen. Ein Rücksetzen
  durch Vergleich hätte das Flag gesetzt. Die abschließende Maximalwahl
  mit der letzten Probe plus 128 ergibt somit in beiden Fällen einen
  TOP von mindestens 316, im Fall L = 618 mindestens 309.
- Wenn vor dem neuen Eintritt keine Auswahl im Vordergrund lag und
  dessen erste Öffnung höchstens 111 Takte kostet, liegen vom auslösenden
  Vergleich bis zum Test bei `0xe796` höchstens 111 + 204 − 13 = 302 Takte.
  Der neue temporäre TOP ist 61.000. Ein zweiter Vergleich entfällt in
  diesem Fall und der Einstieg wird zwei Takte kürzer.
- Nur der negative Weg mit Softwaregrenze kann die vollen L erreichen.
  Dann sind `0x31044` und `0x28412` zwingend. Wie in der bisherigen
  Eintrittsprüfung entfällt damit die Sättigung beim nächsten Timer1,
  was weitere drei Takte spart.

Für den ersten neuen Eintritt kostet die positive Restzeit bis zur ersten
Auswahl höchstens 204 Takte, die Restzeit null höchstens 172. Mit N als
der jeweiligen Grenze und ohne frühere Vordergrundauswahl ergibt sich
für 13 bis 111 Takte Vordergrundarbeit die gemeinsame Schranke

`max(L − 3 + N, L − 1 + N − 2, L + N − 5) = L + N − 3`.

Unter 13 Takten ist nur der Weg mit gesetztem Flag und positiver Restzeit
möglich. Dort gilt L + N − 5. Mit früherer Vordergrundauswahl oder über
111 Takten bleibt L + N − 1. Der Abzug gilt ab dem neuen Eintritt. Alle
früheren Auswahlen behalten ihre alten Grenzen. Der Prüfer berechnet
jeweils die ganze gemeinsame Schranke neu, ohne den bisherigen Abzug
von einem Takt doppelt anzusetzen.

## Stand nach dem Abgleich

Ohne zusätzliche COMPA-Grenze ergibt sich folgende Anzahl offener Paare.
Die vorletzte Spalte enthält die Schnittmenge der offenen Masken nach
beiden Prüfungen. Die letzte Spalte verwendet zusätzlich die gesonderte
Annahme zur Z-Warteschwelle.

| Vordergrund | TX bis | Ausgang | Nach Prüfung der Reset-Pfade | Mit gemeinsamer Timer1-Grenze | Zusätzlich Z-Schwelle ≥ 15 |
|---|---:|---:|---:|---:|---:|
| Breit | 84 | 380 | 374 | 374 | 368 |
| Breit | 74 | 351 | 348 | 346 | 340 |
| Fortgesetzte Fahrt | 84 | 295 | 289 | 289 | 283 |
| Fortgesetzte Fahrt | 74 | 272 | 269 | 267 | 261 |

Bei TX bis 84 und Z-Schwelle ab 15 schließt die gemeinsame Grenze
gegenüber der alleinigen Verkürzung auf 618 Takte zusätzlich
`0xec24 × 0x1a0fc`. Bei COMPA ab 1.450 oder ab 2.531 ändert sich
in keiner der acht Klassen die Anzahl offener Paare durch diese Kopplung.
Die Klassen überlappen sich. Ihre Anzahlen dürfen nicht addiert werden.
Die Ergebnisse sind weder eine Verlustmessung noch eine Freigabe.
`releaseProof=False`.

## Gegenproben und Wiederholung

```sh
python3 -B -m unittest solo_auto_paths_test solo_auto_reentry_test
```

Der erste Test vergleicht 200 kleine Graphen mit einer vollständigen
Vorwärtsaufzählung. Der zweite zählt alte Kosten und neue Testausgänge
für die ersten 129 möglichen Vordergrundgrenzen getrennt auf. Für die
Prüfung am Build werden der verifizierte Quellstand, das Archiv und die
Fälle des vollständigen Prüflaufs benötigt. Die folgende Reihenfolge
verwendet je Fall die vom Vorgänger gelieferte Argumentliste.

```python
import solo_auto_reentry as reentry
import solo_auto_uart as uart

link = reentry.Audit()
checks = uart.prepare(archive, root, observe=link)
for case in cases:
    rest = uart.settle(checks.curves, case)
    current = (*case[:3], rest, *case[4:])
    regular = link.refine(current)
    conditional = link.refine(current, z15=True)
```
