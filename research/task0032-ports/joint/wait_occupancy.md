# X44 · Belegung der Bewegungsqueue vor N17

**Vor der Ausführung von N17 sind beim untersuchten V2-Auftrag
höchstens sechs der 40 Bewegungsplätze belegt.** Der vorbereitete
[Kontrollfall mit voller Queue](wait_preheat.md) kann bei diesem
Vorlauf den frühen Heizaufruf in `waitForFreeLine` nicht auslösen.
Die Aussage betrifft die Bewegungsqueue. Der Empfangsring, die
G-Code-Befehlsplätze und eine vorgemerkte Antwort haben eigene Grenzen.

## Ausgangspunkt und Voraussetzungen

Der [Prüfer](wait_occupancy.py) verwendet die tatsächlichen
[Auftragskonstruktoren](wait_job.py) mit 68 ASCII-Bytes und den
anschließenden 256 binären G1 ab N15. Er prüft die Quellstellen im
gebundenen Stand und die Paketfolge einschließlich der Prüfsummen.

* Das ASCII-M400 nach `G1 X9.4 F5880` schließt regulär ab.
  `finishMotion` muss die Wartebedingung für `AllOutputs` erfolgreich
  durchlaufen. Dazu gehören die leere Bewegungsqueue, die
  Z-Bedingung, fehlende Pause und Direktfahrt sowie der erfolgreiche
  E-Abbau. Ein bloßer Rücksprung aus M400 genügt bei verschachteltem
  Abbau, Maschinenfehler oder Befehlssperre nicht.
* M114 meldet die Position. M110 setzt die Zeilennummer im
  Eingabepfad. Beide fügen keinen Bewegungsplatz hinzu. Die
  nachfolgenden G1 werden in Reihenfolge höchstens einmal ausgeführt.
  Keine weiteren Produzenten, etwa Pausenaufträge, Referenzfahrten,
  Scans oder lokale Fahrbefehle. Keine Wiederholung oder Störung.
* Für die Obergrenze dürfen Timer1-Aufrufe beliebig viele bereits
  vorhandene Plätze abarbeiten. Der aktive Platz zählt mit.
  Die Schranke erfordert weder eine Mindestfrequenz des Timers
  noch ein bestimmtes Verhältnis von Hosttempo und Bewegung.

## Warum vier zusätzliche Plätze genügen

In `Printer.cpp` führt der gewöhnliche G1 genau eine Planung mit
Pfadoptimierung aus. `PrintLine::prepareQueueMove` in `Motion.cpp`
entscheidet über die Aufwärmphase vor der Veröffentlichung.
Nur bei einer in diesem Moment leeren Queue und abgelaufener
Relaxationszeit kommen vier Aufwärmplätze vor den eigentlichen
Bewegungsplatz. Ein Nullzug veröffentlicht keinen davon.
`MoveQueue::storeRepeat` kann eine gleiche Bewegung im letzten
Platz speichern. `extendLookahead` ändert die Planung ohne einen
weiteren Platz zu veröffentlichen.

Sei q die Belegung vor der Planung. Bei q > 0 genügt q + 1
als Obergrenze. Bei q = 0 sind es höchstens fünf. Sinkt die
Belegung während der Planung auf null, bleibt die schon getroffene
Entscheidung über die Aufwärmphase bestehen. Ausgehend von null
genügen somit nach k ≥ 1 Aufträgen höchstens **min(40, 4 + k)**
gleichzeitig belegte Plätze.

| G1 | X-Differenz in Schritten | Höchstens vor der Planung | Höchstens danach |
|---|---:|---:|---:|
| N15 | −1.402 | 0 | 5 |
| N16 | +31 | 5 | 6 |
| N17 | +30 | 6 | 7 |
| N18 | +31 | 7 | 8 |
| N19 | +30 | 8 | 9 |
| N20 | +31 | 9 | 10 |
| N21 | +30 | 10 | 11 |

N50 ist der 36. binäre G1. Erst **vor N51** lässt das Zählen allein
40 vorhandene Plätze zu. Weder ein tatsächlicher Vollstand noch ein
Warten bei N51 folgt daraus.

### Erneute Aufwärmphasen

Nach der Planung setzt `postponeRelaxation` den Zähler auf 70.
`onIdleTick` baut ihn im passenden Timer1-Leerlaufzweig ab.
Dafür muss unter anderem die Z-Wartebedingung frei sein. M400
allein legt den Zählerwert beim folgenden G1 nicht fest. Nach
vollständigem Leerlaufen und erneutem Ablauf der Frist können
wieder vier Aufwärmplätze entstehen.

Die Rechnung lässt den Zähler bei jedem Leerstand vorsorglich
als abgelaufen zu. So sind bis N21 kumulativ höchstens 28
Aufwärmplätze angesetzt. Bei der oberen Belegung von elf sind
kumulativ höchstens vier möglich. Frühere Aufwärmgruppen setzen
vor einer neuen Gruppe das vollständige Leerlaufen voraus.
Die [Tests](wait_occupancy_test.py) prüfen die ersten sieben
Schritte zusätzlich mit expliziten Platzfolgen.

## N17 eingereiht und N15 noch ausstehend

Betrachtet wird die Veröffentlichung des Bewegungsplatzes N17
vor jeder späteren Einreihung. Vorausgesetzt sind drei regulär
angenommene G1 mit den unveränderten absoluten
X-Zielen 30, 61 und 91 ab Startposition 1.432. Das setzt die
Kalibrierung und Koordinaten der Referenzfahrt voraus.

Die absoluten X-Differenzen 1.402, 31 und 30 unterscheiden sich.
Der Vergleich von `delta` in `storeRepeat` verhindert deshalb
beide Zusammenlegungen. Ein Aufwärmplatz hat zudem gesetzte Flags
und kann keine solche Bewegung aufnehmen. Solange N15 noch in
der Queue steht, stehen auch N16 und N17 hinter ihm. Keine der
beiden späteren Planungen kann dann eine leere Queue sehen.

* Vor der Aktivierung von N15 lässt das Zählen noch null bis vier
  seiner Aufwärmplätze zu. Zusammen sind das **drei bis sieben**
  Plätze. Die einzelnen Zeitlagen sind damit nicht nachgewiesen.
* Ist N15 schon aktiv oder hat die Bewegung bereits begonnen,
  sind alle vorangehenden Aufwärmplätze abgearbeitet. Bis zum
  Ausscheiden von N15 verbleiben **genau drei** Plätze, sofern
  weiterhin keine weitere Einreihung erfolgt.

Eine bereits gesendete Bestätigung belegt für sich noch keinen
veröffentlichten Bewegungsplatz. Die [Zeitrechnung zum letzten
X-Schritt](wait_creditflow.md) hat eigene Voraussetzungen.

## Wiederholen

Ab `research/task0032-ports` mit aktiven Assertions und dem
[Referenzquellstand](../solo_auto.md#wiederholen).

```sh
python3 -B joint/wait_occupancy.py "$W/source"
python3 -B -m unittest joint.wait_occupancy_test joint.wait_job_test
```

SHA-256 der sortierten JSON-Zeile mit LF
`7d98eeb90b925bc763b63238fe294d818366a8807d215b8349d28f61b6c39fff`.

Dies ist eine Quell- und Auftragsprüfung. `conditional=True`,
`fullObserved=False`, `runHistory=False`, `physicalAcceptance=False`,
`releaseProof=False`.
