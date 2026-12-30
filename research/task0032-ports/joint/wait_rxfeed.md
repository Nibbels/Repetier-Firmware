# X44 · Vordergrund nach RETI beim zweiten ASCII-Block

**Die erste Öffnung nach RETI kostet im festen Fenster höchstens
208 Takte.** Bei bereits belegtem Bewegungsring genügen 199.
Die [Vordergrundbedingungen](wait_rxfront.md) für Arduino #2995
gelten ab dem ersten äußeren Schleifenkopf nach erfolgreichem G28.
Hinzu kommen die [Abwesenheit eines Temperaturticks](wait_rxtick.md)
und das [ausbleibende `featureTick`](wait_rxstop.md). Beide Bits müssen am Anfang
gelöscht sein und bis zur untersuchten Auswahl gelöscht bleiben.
Der [Prüfer](wait_rxfeed.py) beweist die Konsequenz aus diesen
Bedingungen. Die Zeitlage der Bits ist separat nachzuweisen.

## Wegfall dreier Ursachen

* **Watchdog.** Das gelinkte Bild hat nur zwei Aufrufe von
  `tryThermalWatchdogFeed`. `0x2ba12` gehört zur Temperaturverwaltung,
  `0x3b158` zum Autotune. Der [Graph ohne Temperaturtick](wait_rxgrant.md)
  schließt beide ohne Bedienaktion aus, noch vor der Einschränkung
  des Tastgrads. Daher entfällt die Sperre bei `0xef26`.
* **Periodische Aufgaben.** `0x9f5e` liest `0x04d1`. Bei null geht
  `0x9f64` nach `0x9f6e` und überspringt den einzigen Aufruf von
  `loopFeatures`. Damit entfallen `servicePrintFeatures` und die
  [Druckschutzentscheidung](wait_rxnull.md) bei `0x32fe2`. Auch
  `0xa710` entfällt. Im ASCII-Profil bleibt als einziger Weg dorthin
  die Leerlaufabschaltung bei `0x32dfc` über `disableAllSteppersNow`
  und den Sprung bei `0x7ece`.
* **DMS.** Der [aktive Zeiger](wait_rxascii.md) ist bei jeder
  Vordergrundfortsetzung null. `queuedMotionMoving` liefert deshalb
  bei `0x30ed4` null. Im Aufruf von `senseContextLocked` bei
  `0x9368` gehen alle Rückwege über `0x2065e` und liefern ebenfalls
  null. Auch die beiden übrigen Kanten zu `0x936c` setzen null
  voraus oder laden sie ausdrücklich. Bis `0x9384` ändert sich r24
  nicht. Das gilt auch bei Unterbrechung nach Wiederherstellung
  des Statusregisters. `CPSE` überspringt dort den Sprung zum
  Rechenweg. Damit ist die DMS-Verkettung ab `0x9d1e` unerreichbar.
  Die übrigen Messpfade bleiben im Graphen.

## Kosten am ersten offenen Befehl

Der Prüfer übernimmt die Rückwärtsrechnung von `wait_rxfront` und
die Druckschutzpreise aus `wait_rxnull`. Er behält die Eintrittsfolge
des M-Dispatchers und die durchlaufenen Vergleichsfolgen aller fünf
M-Befehle ausdrücklich bei. Er prüft für den gesamten ASCII-Graphen
einschließlich dieser Befehle 33.165 mögliche Adressen. Der Graph behält auch die
Fortsetzungen von Aufrufen ohne Rückkehr bei.

| Zusätzliche Einschränkung gegenüber `wait_rxnull` | F(1) | F(2) | F(3) | F(4) | F(5) | F(6) | F(7) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Nur Watchdog-Sperre entfällt | 274 | 275 | 316 | 317 | 321 | 323 | 325 |
| Dazu kein Feature-Tick und DMS-Pfadausschluss | 208 | 210 | 212 | 214 | 218 | 220 | 222 |
| Wie zuvor und bei M400 noch belegter Bewegungsring | 199 | 200 | 202 | 204 | 206 | 208 | 211 |

Die Funktionen verwenden die Konstanten `WATCHDOG`, `CURVE` und
`QUEUED` in dieser Reihenfolge. Die erste Zeile ist eine Gegenrechnung
mit allen übrigen bisherigen Preisen. In der zweiten bestimmt M400 bei
`0x9fe0` die erste Öffnung. In der dritten wird der Zweig mit leerer
Queue bei jeder betrachteten Prüfung in M400 ausgeschlossen. Hier
bestimmt die Planung bei `0x22b16` die erste Öffnung.

F(j+1) enthält den Pflichtbefehl nach RETI bei j verdrängten Öffnungen.
Die Zeiten der verdrängenden Dienste kommen hinzu. Ab einem beliebigen
Anschnitt im Vordergrund zusätzlich sechs Takte wie in
[wait_rxfront](wait_rxfront.md) ansetzen. Keine Hardwarefreigabe.

## Wiederholung

```sh
export PYTHONPATH=$PWD/research/task0032-ports
python3 -B -m unittest joint.wait_rxfeed_test joint.wait_rxnull_test joint.wait_rxgrant_test joint.wait_rxfront_test
python3 -B research/task0032-ports/joint/wait_rxfeed.py SOURCE 2995.zip observe4 | sha256sum
```

SHA-256 der Ergebniszeile einschließlich LF
`51101855d6569cb7d0fb137b0c2f6c7397e8fefe396720f2463919b636bcd479`.
