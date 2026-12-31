# X44 · Die Queue bleibt von N271 bis hinter N273 belegt

**M400 darf in den letzten drei Empfangsfenstern bereits beginnen.**
Für Arduino #2995 verhindert die vorhandene Arbeit im Bewegungsring
bis einschließlich des Nachlaufs von N273 den Aufruf von
`ExtrusionOutput::drain()`. Auch die beiden Lücken zwischen den
Paketen sind für diese Aussage erfasst. Der [Prüfer](wait_rxforkm400.py)
benutzt dafür keinen künftigen Dispatchzeitpunkt.

| Pause | Belegt vor N271 | Dauer bis Ende N273 mit Nachlauf | Mindestdauer der inneren Linien | Höchstens entnommen | Mindestens noch belegt |
|---:|---:|---:|---:|---:|---:|
| 0 ms | 39 | 234.537 | 1.169.552 | 8 | 31 |
| 200 ms | 20 | 194.894 | 569.232 | 7 | 13 |
| 275 ms | 22 | 181.009 | 632.480 | 6 | 16 |
| 500 ms | 21 | 178.689 | 601.392 | 6 | 15 |

Alle Zeitangaben sind CPU-Takte. Der [Eingang](wait_rxforkfgspan.md)
liegt vor dem ersten Byteende von N271. Genau 5.700 Bytes sind dort
angekommen und gelesen. Der Prüfer bindet die Ringzeiger, die
Belegung und den Zustand der Wartefunktion an das vollständige
[Speicherabbild](wait_rxforkfgboot.md). Es läuft noch kein M400.

## Zwei Rechnungen für die Belegung

1. Der Kopf darf sofort entnommen werden. Der letzte schon belegte
   Platz und alle neuen Veröffentlichungen tragen keine Zeit bei.
   Für jeden dazwischenliegenden vollständigen X-Auftrag mit E-Anteil
   prüft der Code Richtung, Länge, verbliebene Schritte, Raten und
   Reserve. Bei 30 oder 31 Schritten zählen nur 29 oder 30
   [innere Abstände](../solo_booking_scope.md) zu mindestens
   1.072 Takten. Auch gleiche Zeiten lassen eine Entnahme zu.
   Die Summe über die aufeinanderfolgenden Plätze ergibt die Tabelle.
2. Getrennt davon werden für jedes der zwölf [Einzelfenster](wait_rxforklater.md)
   alle möglichen Timer1-Schritte bis zur ersten ausgeschlossenen
   Auswahl abgezogen. Selbst eine Wiederholung oder ein erst
   begonnener Schritt darf dabei einen ganzen Platz verbrauchen.
   Hierfür genügen die gebundenen Bewegungswege von
   [0](wait_rxforkmovezero.md), [200 und 275](wait_rxforkmoremove.md)
   sowie [500 ms](wait_rxforkidleflat.md).

Die erste Rechnung setzt geordnete Entnahme, Erhalt der gebuchten
Wegstrecke, intakte Zeitanker, höchstens 14.939 Schritte/s, reguläre
Einzelpulse und fortgesetzte Bewegung voraus. Ein Abbruch oder eine
fremde Freigabe von Plätzen würde sie verletzen.

## Warten mit belegter Queue

Der M400-Zweig bei `0xb346` ruft `0x9f90` mit AllOutputs und ohne
Abbruch bei Pause auf. Bei normaler Befehlsannahme, ohne Pause,
Terminalzustand oder verschachtelte Entleerung, führt der positive
Zähler bei `0x9fe6` über `0x9fec` und `0xa094` zum Löschen der
Entleerungsanforderung bei `0xa006`. Der Pfad gibt die Interrupts
wieder frei, ruft die Aktivitäts- und periodische Bedienung auf
und springt zurück zu `0x9fcc`. Die 62 lokalen Befehlsadressen
gehören alle zum [geprüften Aufrufgraphen](wait_rxnextfg.md).
Weder der Aufruf bei `0xa046` noch die Rückkehr bei `0xa088`
sind erreichbar. Die Gegenprobe mit leerer Queue lässt beide zu.

Damit können M114 und M104 S0 in dieser Zeit nicht an M400
vorbeiziehen. Die [Sperre der Wartefunktion](wait_rxmotionfg.md)
ist mit 19, 21, 23, 24, 26, 31 und 33 eigenen Takten bereits
in der engen Vordergrundkurve enthalten. Für die zwölf Fenster
gibt es keine neue Temperatur- oder Feature-Meldung. Die übrigen
Voraussetzungen des Vordergrunds und der einzelnen Eintrittszustände
bleiben bestehen. Die frühere Aufzeichnung prüft den späteren
M400-Aufruf weiterhin als Vergleich. Der Schluss über die Queue
allein liefert keine Schranke für die Bedienung in den beiden
Lücken oder für eine geänderte Hostfolge.

## Wiederholung

`reports` enthält FORKFGSPAN, FORKMOREMOVE, FORKIDLEFLAT und
FORKMOVEZERO als gleichnamige Dateien mit Endung `.out`.

```sh
python3 -B -m unittest joint.wait_rxforkm400_test
python3 -B -m joint.wait_rxforkm400 source 2995.zip reports snapfg30c
```

SHA-256 von WAIT_RXFORKM400 einschließlich LF
`f2e50a3a6821920292d8787c7e7a00d32b2c3229e2e1a37f976c010ddd60ecff`.
