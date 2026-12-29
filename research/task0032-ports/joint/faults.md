# Solo X44 · Die zwölf Fehlerpaare vor dem ersten oder zweiten RX

[Der Prüfer](faults.py) deckt im Arduino-Bild #2995 **alle zwölf Sonderpaare**
des breiten [RX-Modells](../solo_auto.md) unter den unten genannten
Fahrbedingungen ab. Alle Fehlergründe und Heiztastgrade bleiben dabei
zugelassen. Für elf Paare gibt es keine zusätzliche Schranke für den
nächsten Timer. Bei `0xec26` mit `0x27810` genügt die erste Auswahl von
COMPA ab Takt 450, bei TX bis 74 ab Takt 440. Die Rechnung umfasst die
bisherigen 10.196 gemeinsamen Phasen und die erste Empfangsfolge.

## Welche Wege der alte Timer1 dabei nehmen darf

Die Bedingung jeder Zeile gilt nur beim angegebenen TX-Rückkehrort und
nur für erreichte Tests im selben Timer1-Aufruf. Die Zeiten umfassen
RETI. Die zweite Spalte ist die bisherige obere Grenze. Die dritte gibt
den größten zulässigen Rest beim ungünstigsten Fehler dieser Zeile an,
für TX bis 84 und COMPA ab 1.100. Die vierte folgt unmittelbar aus dem
erneut geprüften [Timer1-Graphen](../solo_tx_slots.md).

| Rückkehr | Bisher | Zulässig | Mit Bedingung | Bedingung |
|---|---:|---:|---:|---|
| `0xe7f6` | 505 | 367 | 230 | Z-Ziel und ausgeführte Korrektur beim Vergleich ab `0x30f86` gleich |
| `0xe802` | 499 | 367 | 224 | Derselbe Z-Vergleich |
| `0xec26` | 625 | 367 | 364 | Kein Warten über `0xecda`, QueueTask null. Ein gesperrter Eintrag bleibt erlaubt |
| `0x28454` | 550 | 367 | 281 | Rückgabe außerhalb des Aufwärmzweigs `0x31456 → 0x3145a` |
| `0x2d216` | 386 | 367 | 285 | Keine Z-Wiederholung über `0x2d27c` oder `0x2dc8c`. E-Aufschub bleibt erlaubt |

Bei `0xec26` mit `0x27812` ergibt sich für das erste Lesen höchstens
84 + 364 + 795 + 33 = 1.276. Die Grenze liegt bei 1.280. Für die
kürzeren Rückwege entfernt der Prüfer die bisherigen gemeinsamen
Abzüge für Rückkehr und erneuten Eintritt. So wird keine Einsparung
zweimal verwendet. Die Zweige ohne Abschaltung bleiben jeweils erhalten.

## Alternative Bedingungen für einzelne Fehler

Elf Vordergrundstellen beginnen unmittelbar mit CLI. Für die Zeit F1
von CLI bis einschließlich des Befehls nach der SREG-Wiederherstellung
gilt im Modell F1 ≤ 1.246 − TX − alter Rest. Bei `0x27810` liegt davor
ein IN. Dort lauten die Kosten bis zur zweiten Auswahl TX + alter Rest
+ 1 + 82 + F1. Die Auswahl muss spätestens in Takt 1.531 erfolgen. Ab
1.532 können vier weitere Timerphasen einen störenden COMPB erlauben.
Der Prüfer rechnet für jedes Paar beide Seiten der Grenze mit allen
210 Reihenfolgen und unabhängig über die Präfixe nach. Für diese
Grenzwerte genügt COMPA ab 1.100 bei beliebigem neuem Timer1. Die
genauen gemeinsamen Schranken je Paar stehen in der Ausgabe.

Für `0x27812` und das vorangehende IN teilen sich die fünf Aufrufer
in zwei Transport-, einen Diagnosespeicher- und zwei HeatWait-Pfade.
Das unmittelbar geladene Argument steuert die Verzweigungen vor dem
Abschalten. Die Tastgrade beziehen sich auf die beiden Anforderungsbytes
bei Eintritt in `0xdc98`. Zwischen den Kanalprüfungen wird kein
Tastgrad erhöht. Ein möglicher Heizfristfehler bleibt berücksichtigt.

| F1 in Takten | Beliebig | Hotend null | Bett null | Beide null |
|---|---:|---:|---:|---:|
| Einstellungen | 712 | 700 | 671 | 647 |
| Bewegung | 589 | 577 | 548 | 524 |
| Druckgrenze | 597 | 585 | 556 | 532 |
| Transport | 718 | 706 | 677 | 653 |
| Diagnosespeicher | 719 | 707 | 678 | 654 |
| HeatWait | 795 | 783 | 754 | 730 |

Bei der Druckgrenze sinkt F1 von 610 auf 597. Beide
[Reservierungen](../solo_auto_revoke.md) sind dort erloschen, der
[Sensorwiderruf](../solo_auto_scanentry.md) kostet höchstens 25 und
[OCIE0A ist gesperrt](../solo_tx_fg_inhibit.md). Ohne HeatWait genügen
die bisherigen Timer1-Reste bei zwei der zwölf Paare. Sind zugleich
beide Tastgrade null, genügen sie bei acht. Es bleiben `0xec26` und
`0x28454` jeweils mit `0x1168a` und `0x27812`. Eine leere Queue während
eines Temperaturwartens wird hier nicht unterstellt.

## Wiederholung

Vom Verzeichnis `research/task0032-ports` aus den vorhandenen
[RX-Zwischenspeicher](../solo_auto_cache.py) oder ein leeres
Verzeichnis und die zwei unveränderten Quellstände verwenden.

```sh
python3 -B joint/faults.py /pfad/1b16d032 /pfad/0e71ea8a /pfad/2995.zip /pfad/cache
```

Jede Zeile von `bounds` enthält Timer1- und Vordergrundadresse, bisherigen
Rest, zulässige F1, zulässigen Rest bei vollem Fehlerpreis, weiter offene
Phasen bei maximal verzögerten Timern und die minimalen A/T-Punkte bei
zulässiger F1. `operating` zeigt nur zusätzliche A/T-Bedingungen für die
Fahrwege der ersten Tabelle. Die zwölf Fälle bleiben ohne weitere
Voraussetzungen offen. Keine Aussage über die Häufigkeit, die
übrigen Timerphasen oder spätere Empfangsfolgen. `releaseProof=False`.
