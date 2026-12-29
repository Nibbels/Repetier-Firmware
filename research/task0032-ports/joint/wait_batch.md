# X44 · Vom ersten binären G1 bis zur Heizfreigabe

**Bei regulären Antworten ohne weitere Ausgabe reichen die geprüften
Zeitbudgets aus, damit der Sendeinterrupt vor allen neun untersuchten
Heizfreigaben aus ist.** Der [gemeinsame Prüfer](wait_batch.py)
vergleicht elf Berichte für vier Programme. Die Voraussetzungen der
einzelnen Rechnungen müssen auf demselben Weg gelten. Insbesondere
kann eine neue Statusmeldung den Sender nach der Planung wieder
einschalten.

## Wo die Rechnungen zusammenpassen

| Abschnitt | Ergebnis unter den verlinkten Bedingungen |
|---|---|
| [M114, M110 und N15](wait_firstpump.md) | Die älteren Bytes sind mit 8.545 Takten Reserve entnommen. Auch nach später Verarbeitung von M110 verbleiben nach ACK15 höchstens sieben Softwarebytes. |
| [Aufteilung von N16 bis N21](wait_ackgap.md) und [regulärer Timer1](wait_directrx.md) | Für jede der 2.097.152 Aufteilungen pro Paket reichen die Auswahlstellen für sieben Entnahmen oder bis zum leeren Ring. Der Timer1 muss dabei seine erste Öffnung erreichen. |
| [Regler](wait_column.md) und [leere Bewegungsqueue](wait_powered.md) | Die neun Wege tragen die Grenze von sieben Bytes bis zum Eintritt in die Heizfreigabe. Die drei Bettwege tragen auch 14. Bei vorbereiteter Sendelage sind im Leerlauf Verluste möglich. Die 6.896 Hauptläufe und 2.560 Kontrollen mit vorherigem Timer1 je Bild haben unterschiedliche Vorläufe. |
| [Planer nach ACK17](wait_preheat.md) | 123 Planerfälle pro Bild. Bliebe bei anfangs höchstens 14 Bytes der TX bis zur Planerrückkehr aktiv, müssten ab G1 mindestens 345.332 Takte vergehen. Das unmittelbare N21 endet im geprüften Hostmodell nach spätestens 56.320 Takten. |
| [X-Schritte nach der letzten Ausgabe](wait_xdrain.md) | Bei höchstens 18 Softwarebytes reichen 20 vollständige X-Schritte ab Sendefreigabe oder letzter Einzelbyte-Veröffentlichung. Für einen Block von 18 auf einmal veröffentlichten Bytes genügen ab dessen Veröffentlichung 27. |

Die zwölf Heizkontrollen vergleichen die Takte vom Reglereintritt
bis zur ersten CLI mit den beiden passenden Reglerwegen und den
dazwischen geschriebenen Bytes. Bei festem Statusalter von 2.000 ms
erzeugt `busy: processing` mit CR und LF 18 zusätzliche Bytes. Bei
der ersten CLI warten im Modell noch zwei oder drei Softwarebytes.
Die Rechnung über X-Schritte deckt die einzeln ausgegebenen
Statusbytes der Größe nach ab. Genügend X-Schritte zwischen dem
letzten LF und der Heizfreigabe sind damit noch nicht belegt. Eine
volle Bewegungsqueue und eine verspätete ACK-Veröffentlichung
umgehen den langen Planerabschnitt.

## Unabhängige Grenzen

* Der [Z-Zielwechsel](wait_targetflow.md) liefert bei absichtlich
  später Veröffentlichung die Alter 36.007, 38.994 und 48.012.
  Bei zwei rechtzeitigen Veröffentlichungen mit Sense-Dienst
  dazwischen bleiben im engsten geprüften Fall 479.297 Takte.
  Der Vergleich mit den [beiden RX im produktiven Timer1](wait_overlap_rx.md)
  prüft die Zeitpunkte für die drei späten Fälle. Bei lückenloser
  Eingabe fehlen über alle 16 geprüften Ausgänge mindestens 48 Takte.
* Beim [alten COMPB](wait_oldpwm.md) bleiben bis zum Schnitt 132
  Takte. Ohne diesen Dienst im späteren Fenster ergeben die
  [Sendeabstände](wait_stall.md) für LF16 bei fünf COMPA und der
  geprüften Bettfreigabe ebenfalls 132 Takte Reserve. Die beiden
  Zahlen beziehen sich auf verschiedene Intervalle.

## Wiederholen

Ab `research/task0032-ports` mit aktiven Assertions, NumPy, NetworkX
3.4.2 und den [gebundenen Eingaben](../solo_auto.md#wiederholen).
W liegt außerhalb des Repositorys. Die beiden Quellstände und die
Archive sind in derselben Reihenfolge wie bei der Vorlaufprüfung
anzugeben.

```sh
set -eu
set -- "$W/source" "$W/observer" "$W/2995.zip" "$W/1431.zip" "$W/3000.zip" "$W/1436.zip"
python3 -B joint/wait_batch.py "$@" --cache "$W/batch"
python3 -B -m unittest joint.wait_batch_test
```

Ohne `--cache` entstehen alle Ergebnisse neu im Speicher. Mit
`--cache` lässt sich ein unterbrochener Lauf fortsetzen. Die
Einzelprüfungen laufen der Reihe nach, die Bildvergleiche nutzen
je nach Prüfer mehrere Prozesse. Auf der Standardfehlerausgabe
kennzeichnet `running` eine Neuberechnung und `verified` einen
wiederverwendeten Bericht. Der Prüfer gleicht die Quellstände und
Archive vor und nach dem Durchlauf ab. Für jeden Einzelbericht
prüft er den vollständigen SHA-256 einschließlich LF, die vier
Buildnummern und den Status.

`--fresh` berechnet auch bereits geprüfte Ergebnisse neu.
Ein abweichender Cacheeintrag stoppt den Lauf auch mit dieser Option.
Für einen unabhängigen Lauf eignet sich ein neuer Ordner. Der Prüfer
überschreibt keine Berichte. Wiederverwendung prüft den Datenstand,
eine Neuberechnung zusätzlich den aktuellen Prüfcode. Die
[Tests](wait_batch_test.py) vergleichen die Hashwerte mit den elf
Einzelberichten und prüfen unter anderem veränderte Eingaben und
gleichzeitiges Anlegen einer Berichtdatei.

SHA-256 der gemeinsamen sortierten JSON-Zeile mit LF
`4095074ff0a8985f6c6ef1a8b85ed5cfbc0458cd564cec47dcf7cba9328fc194`.

`conditional=True`, `unconditionalPairReduction=0`, `combinedJob=False`,
`runHistory=False`, `physicalAcceptance=False`, `releaseProof=False`.
