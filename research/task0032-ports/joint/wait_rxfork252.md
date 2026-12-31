# X44 · Die Wartezeit ab N245 deckt auch N252

**Vor der ersten regulären Bewegung bleiben 6.171 Takte Abstand
zum Nachlauf von N252.** Bei 500 ms Pause kann der [Prüfer](wait_rxfork252.py)
die Uhrzeit der ersten Queue-Veröffentlichung aus der
[bisherigen Rechnung](wait_rxforkidlewait.md) weglassen.
Er verwendet dafür den bereits gebundenen Eingang zu N245.

## Rest der vier Warteeinträge

Bei +31.271.600 ab C = 120.474.342 ist der erste Warteeintrag
entnommen. Der aktive Zeiger ist null, fünf Plätze sind belegt.
Am Kopf stehen die drei übrigen Warteeinträge mit den Schwellen
2, 1 und 0. Es folgt bereits der erste reguläre X-Auftrag.
Der nächste Timer1 wird bei +31.305.423 fällig. Bis zur ersten
Aktivierung sind somit mindestens 3 × 100.001 weitere Takte
nötig. Jeder spätere Beginn kann die Aktivierung nur verschieben.

Die [Aufteilung in drei Vergleiche](wait_rxforkidle.md) erhält
die Zeit auch bei langen Warteabschnitten. In den sieben späteren
Eingangsbildern prüft der Code dieselbe Rechnung nochmals. Zum nächsten
Flag werden der gespeicherte Rest und 100.001 Takte je noch sichtbarem
Warteeintrag addiert. Ein schon entnommener Auftrag darf keinen
zweiten Beitrag liefern. Alle acht Eingänge ergeben +31.605.426.
Der Nachlauf endet bei +31.599.255.

## Empfang

Vom Schnitt vor N245 bis zum Nachlauf von N252 gibt es keine neue
Temperatur- oder Feature-Meldung. Der einzige verbliebene
Korrekturtermin B34562 trifft dieselbe Höhe −5. Die beiden
Heizfristen reichen über das Ende. Bei den geprüften Wartepfaden
und dem ruhigen G1-Vordergrund bleiben B und Überlauf innerhalb
von 1.268 und 1.349 Takten. Für die 176 Bytes gelten bei 504
Kombinationen höchstens **1.158, 1.286 und 1.369 Takte** bis zu
den ersten drei Lesungen ab demselben Byteende. Das größte
beobachtete Einzelalter ist 322.

Die Voraussetzungen für Arduino #2995, ordnungsgemäße
Queue-Entnahme, intakte Vergleiche und die [acht Eingänge](wait_rxforkfgspan.md)
bleiben notwendig. Insbesondere leitet die Rechnung den Zustand
bei N245 nicht aus dem Neustart bei N238 her.

```sh
python3 -B -m unittest joint.wait_rxfork252_test
python3 -B -m joint.wait_rxfork252 observe4 snapfg30c FORKFGSPAN.out FORKGRID.out FORKIDLE.out
```

SHA-256 von WAIT_RXFORK252 einschließlich LF
`fa585fb8690084d90ca2363c3a8a438bbb1de551ac2ff86a4a772eb42c3ea617`.
