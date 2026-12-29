# X44 · Beginn der Sensorauswahl nach dem Druck

[Der Prüfer](zmove_select.py) deckt für Arduino #2995 die folgenden
drei Paare im Z-Warten ab. Pro Modell sind es **30.588 Paar-Phasen**.
Das gilt bei TX bis 84 und 74, für die breite und die fortgesetzte
Fahrt, jeweils mit und ohne die zusätzliche Z-Schwelle 15.

| Alter Timer1 | Vordergrund | Vorher offene Phasen | Danach |
|---|---|---:|---:|
| `0xec24` | `0x24712` | 10.196 | 0 |
| `0xec26` | `0x24710` | 10.196 | 0 |
| `0xec26` | `0x24712` | 10.196 | 0 |

## Drei Aufrufer, nur ein unterbrechbarer Eintritt

Die Funktion `Printer::beginSenseOffsetSelection` beginnt bei
`0x24700`. Vor dem IN und der CLI liegen acht PUSH ohne weiteren
Einsprung. Im Vordergrundgraphen gibt es genau drei Aufrufer.

* Bei der Übernahme der Einstellungen führt der Ruf bei `0x1348e`
  stets über die CLI bei `0x1331e`. Bis zum Ruf sind alle fünf
  beteiligten Befehlsstellen durch die Sperre abgedeckt.
* Bei einem Druckstopp gilt dieselbe Eigenschaft für `0x277d0` nach
  der CLI bei `0x277a0`. Die Prüfung geht über alle 20 Stellen
  einschließlich des Zweigs bei `0x27806`. Auch ein noch laufender
  E-Nachlauf beim Stopp kann daher keinen der drei Eintritte erzeugen.
* Beim Druckabschluss ruft `0x28168` die Wartefunktion mit
  `AllOutputs` auf. Nur ein erfolgreicher Rückgabewert lässt bei
  `0x2816e` den Sprung zu `0x28172` zu. Bis zum Aufruf bei
  `0x281a0` prüfen vier Aufrufe die Zulässigkeit der Präsentation.
  Einschließlich aller zugehörigen Unterprogramme wird nur die
  Jobphase bei `0x2819a` geschrieben.

Die [Prüfung der E-Uhr](zmove.md) erfasst beim letzten erfolgreichen
Wartedurchgang den leeren Bewegungszustand, E-Saldo und Vorhalt null.
Der Interruptnachweis erhält diesen Zustand auch bei einem erneuten
Timer1. In der Sensorauswahl selbst gehören die Schreibzugriffe
den Sensorobjekten. Nach der äußeren Freigabe bei `0x24770` folgen
acht POP. Selbst bei verzögerter Freigabe endet die betrachtete Folge
von sieben Öffnungen vor der Rückkehr.

## Auswirkung auf die Rechnung

Ein anstehender COMPA bleibt zulässig. Solange sein Saldo null ist,
braucht er höchstens 162 Takte einschließlich Eintritt. Alle Preise und
Reihenfolgen für den übrigen Ablauf bleiben erhalten. Die
[Tests](zmove_select_test.py) stellen die drei ursprünglichen Masken
wieder her und prüfen die Präfixsuche gegen alle 210 Reihenfolgen.
Die Archivprüfung verwirft zusätzlich elf veränderte Operanden.

Für den kombinierten Lauf wiederholt `zmove_select.check` auch die
Prüfung der E-Uhr. Die [Parkprüfung](zmove_park.md) läuft getrennt.
Es gelten die bisherigen Bedingungen für Initialisierung, gültige
Objekte, Register, Queue und die erste Empfangsfolge.
`releaseProof=False`. In `research/task0032-ports` ausführen.

```sh
python3 -B joint/zmove_select.py "$W/source" "$W/2995.zip"
python3 -B joint/zmove_park.py "$W/source" "$W/2995.zip"
python3 -B -m unittest joint.zmove_test joint.zmove_park_test joint.zmove_select_test
```
