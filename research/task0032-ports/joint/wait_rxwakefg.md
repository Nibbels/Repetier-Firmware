# X44 · Vordergrund während der Weckzeit von E0

**Bei belegtem Ring und abgeschlossenem Temperaturdienst genügen
243, 244 und 246 Takte Vordergrund für die ersten drei Öffnungen.**
Der periodische Dienst für Druckschutz und Standby darf laufen.
Auch bei unbestimmtem Füllstand reichen für drei Öffnungen 274 Takte.

## Wann die Grenzen gelten

Arduino #2995, [Weckphase von E0](wait_rxwakeup.md) und die
[Vordergrundbedingungen](wait_rxfront.md) für das normale G1-Profil.
Der aktive Zeiger bleibt bei jeder Vordergrundfortsetzung null.
E-Saldo und Vorhalt sind null, COMPA bleibt aus. Diese Bedingungen
gelten auch für eine am Anschnitt bereits begonnene Prüfung. Die
Timer1-Aufrufe dürfen den Zeiger innerhalb des Interrupts vorübergehend
setzen. Alle betrachteten Öffnungen müssen vor der ersten erfolgreichen
Aktivierung und vor dem nächsten Timer3-Umlauf liegen.

**Zusätzliche Voraussetzung für beide Zeilen** ist die vollständige
Rückkehr aus der Temperaturverwaltung zum Tick B26979 vor dem
betrachteten Abschnitt. Es darf kein weiterer Temperaturtick anstehen
oder hinzukommen. Das gelöschte Bit allein belegt keine Rückkehr.
Im [festen Raster](wait_rxwaiting.md) ist B26979 bei C + 373.466
fällig, der nächste Temperaturtick erst 391 COMPB später. Die
tatsächliche Rückkehrzeit erfordert einen gesonderten Nachweis.
Ein bereits beheiztes Hotend bleibt zulässig.

| Belegung bei der Standby-Abfrage | F(1) | F(2) | F(3) | F(4) | F(5) | F(6) | F(7) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Unbestimmt | 243 | 269 | 274 | 279 | 281 | 295 | 300 |
| Mindestens ein Eintrag | 243 | 244 | 246 | 247 | 249 | 251 | 253 |

Nach RETI liefert F(j+1) die eigenen Takte bei j verdrängten Öffnungen.
Bei beliebigem Anschnitt im Vordergrund kommen sechs Takte hinzu.
Alle unterbrechenden Dienste müssen zusätzlich berechnet werden.

## Wie sich die Grenzen ergeben

* Nach der [Temperaturverwaltung](wait_rxgrant.md) entfallen sowohl
  die positive Heizfreigabe bei `0xe438` als auch die
  [Watchdog-Sperre](wait_rxfeed.md) bei `0xef26`. Die neue Rechnung
  lässt `featureTick` und beide Ausgänge von `0x9f64` offen. Die
  DMS-Folge ab `0x9d1e` entfällt weiterhin. Der aktive Nullzeiger
  verhindert den dazu erforderlichen erfolgreichen Kontexttest
  vor `0x9384`, unabhängig vom Aufruf von `loopFeatures`.
* Die [Druckschutzprüfung](wait_rxnull.md) ab `0x32fe2` kostet ohne
  Einschränkung bis zu 300 Takte bis zur ersten Öffnung. Mit dem
  Nullzeiger sind es 274. Beide Ergebnisse reproduziert der
  [Prüfer](wait_rxwakefg.py), bevor er den leeren E-Saldo einsetzt.
  Auch der Pfad bei Überschreiten der Druckgrenze bleibt enthalten.
  Bei `0x1ec92` und `0x1ec94` lädt er den alten Saldo aus
  `0x0a35/0x0a36` in r28 und r29. Keiner der 35 Befehle in
  `resetClock` überschreibt die Register. `MOVW` bei `0x1eca4`
  liefert daher null in r24 und r25. Der unmittelbar folgende
  Aufruf bei `0x32ff4` kehrt über `0x16ae6` und `0x16b28` direkt
  zurück. Die Sperre wird um 31 Takte kürzer.
* Im Graphen mit 35.337 möglichen Adressen bestimmt ab der zweiten
  Öffnung die Standby-Abschaltung über `0xa710` die Grenze.
  Liefert die Ringabfrage bei `0x30d80` für den Aufruf bei `0x32bae`
  stets einen positiven Zähler, kehrt die Funktion mit Eins zurück.
  `0x32bb4` springt zu `0x32bb8`. Damit entfällt die Abschaltung
  über `0x32dfc`. Das gilt auch für eine früher begonnene Abfrage,
  die erst im Fenster fortgesetzt wird, sofern bereits bei ihrer
  Zählerlesung der Ring belegt war. In den verbleibenden 34.528
  Adressen bestimmt der Druckschutz alle sieben Grenzen. Beide
  Varianten der M400-Sperre aus der früheren Rechnung liefern
  dieselbe Gesamtkurve.

## Wiederholung

Ab `research/task0032-ports` mit aktiven Assertions und denselben
Eingaben wie [wait_rxfeed](wait_rxfeed.md).

```sh
python3 -B -m unittest joint.wait_rxwakefg_test joint.wait_rxfeed_test joint.wait_rxnull_test
python3 -B joint/wait_rxwakefg.py "$W/source" "$W/2995.zip" "$W/observe4" | sha256sum
```

SHA-256 der Ergebniszeile einschließlich LF
`bc4dffbad48d3dcda7975bc1568e0a36e7c56e82cb282cca7375bb6e78fd9f41`.
Keine Hardwarefreigabe.
