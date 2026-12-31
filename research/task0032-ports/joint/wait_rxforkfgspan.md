# X44 · Die 124 weiteren Empfangsfenster nach dem Wiederanlauf

Für die späteren Einzelpakete ab N239, N244 beziehungsweise N245
liefert der [Prüfer](wait_rxforkfgspan.py) bis N273 **123 enge
Vordergrundgrenzen und einen Fall mit Temperaturverwaltung**.
Die [ersten vier Folgen](wait_rxforkfg.md) sind getrennt erfasst.

| Pause in ms | Pakete | Eng | Mit Temperaturdienst | Kleinste Belegung | Vorlauf in Takten |
|---:|---|---:|---:|---:|---:|
| 0 | N239–273 | 34 | 1 | 38 | 80–3.715 |
| 200 | N244–273 | 30 | 0 | 14 | 200–4.420 |
| 275 | N244–273 | 30 | 0 | 3 | 374–12.364 |
| 500 | N245–273 | 29 | 0 | 5 | 316–12.156 |

Der Vorlauf ist der Abstand zum ersten Byteende im jeweiligen
Fenster. Die [Aufzeichnung](wait_rxforkfgboot.md) liefert dafür
105 offene Grenzen nach Timer1, acht nach COMPA und elf äußere
Schleifenköpfe. Im ganzen Fenster ab dem Schnitt bis 1.919 Takte
nach dem letzten Byteende bleibt der Ring in der Aufzeichnung
belegt. Die Zeitwerte beziehen sich auf C = 120.474.342 und
Arduino #2995.

## Was an jedem Eingang geprüft wird

Gewählt wird der letzte erfasste offene Vordergrund vor dem ersten
Byteende. Er muss hinter dem vorigen Nachlauf liegen. Die alte
Empfangsfolge muss vollständig gelesen sein. Die gemeldeten
Endzeiten der vorigen Interrupts, die kommenden Timertermine,
X-Pulse, ausgegebene E-Schritte, Ringposition und Belegung
werden mit der separaten [Aufzeichnung](wait_actual.py)
und der [Bewegungsauswertung](wait_rxforkx.md) abgeglichen.
Die V2-Bytes einschließlich M400, M114 und M104 S0 werden
gegen die Paketfolge geprüft. Im beobachteten Ablauf erfolgt
der Dispatch des ersten dieser drei Befehle in allen vier
Fahrten erst hinter dem Nachlauf von N273. Die Fortführung
des G1-Profils setzt diese Reihenfolge voraus.

**Fünf Eingänge enthalten bereits ausstehende Timer0-Dienste.**
Das Feld `active0` enthält den ursprünglichen Flagtermin der
freigegebenen Quelle, auch wenn dieser vor dem Schnitt liegt.
Ein gesperrtes COMPA-Flag zählt nicht dazu.

| Pause in ms | Paket | Schnitt | COMPB | Überlauf |
|---:|---|---:|---:|---:|
| 200 | N257 | 27.673.369 | 27.673.306 | 27.673.242 |
| 200 | N269 | 28.660.581 | 28.660.442 | – |
| 275 | N259 | 28.574.590 | 28.574.426 | – |
| 275 | N266 | 29.008.606 | 29.008.602 | – |
| 500 | N265 | 32.453.393 | 32.453.338 | – |

## Drei besondere Vordergrundzustände

- **N247 bei 0 ms.** Am Schleifenkopf +24.083.320 ist TOV3 noch
  gesetzt. Bis zum Ende des Fensters gibt es keinen Temperatur-
  oder Feature-Termin. Der [ruhige Aufrufgraph](wait_rxforkfgquiet.py)
  schließt die beiden Aufrufe bei `0xe478` und `0x1f46a` sowie
  `0xde4e` und `0xd13e` aus. Damit kann keine Synchronisierung im
  Vordergrund andauern. Auf den [Veröffentlichungstermin
  B32768](wait_rxforkgrid.md) folgt die Quittierung +24.085.592
  vor dem Schnitt +24.099.773. Dort sind TOV3 und das Compare-A-Flag
  frei. Die enge Grenze ist wieder verwendbar.
- **N250 bei 0 ms.** Nach B32844 stehen am Schnitt +24.398.233
  beide Meldungen. Hinter dem Nachlauf +24.414.206 ist nur noch
  das Feature-Bit gesetzt. Deshalb gilt für das gesamte Fenster
  die [Zeile mit Bettanforderung null](wait_rxcruisefg.md).
- **N269 bei 275 ms.** Nach B34017 sind beide Meldungen bei
  +29.226.964 noch gesetzt, hinter dem Nachlauf +29.223.596.
  Wie bei [B33626](wait_rxforkfg.md) erlaubt dieser zusätzliche
  Endzustand die enge Grenze. Bei fehlendem Endzustand ist wieder
  die breite Zeile erforderlich.

Die Preise für eine bis sieben Öffnungen sind 170, 171, 173,
175, 177, 179 und 203 Takte beziehungsweise 368, 370, 372, 374,
376, 378 und 380 Takte. Für beliebigen Anschnitt kommen sechs
Takte dazu. Es gelten weiterhin die Bedingungen der ersten Folgen
und des [Timer0-Kalenders](wait_rxforkgrid.md). Der Prüfer
bindet die Zustände und Vordergrundkosten der Aufzeichnungen.
Die kombinierte Schranke für Timer1, COMPA, Timer0, TX und
RX sowie die Hardwareabnahme bleiben getrennte Aufgaben.

## Wiederholung

```sh
python3 -B -m unittest joint.wait_rxforkfgspan_test
python3 -B -m joint.wait_rxforkfgspan "$NEW" "$W/observe4" "$FORKFG" "$FORKGRID" "$FORKX"
```

SHA-256 von `WAIT_RXFORKFGSPAN` einschließlich LF
`c1980a6550cdfdea3092e18a186d4c36cd67390ef9e377ee308d0281317fa296`.
