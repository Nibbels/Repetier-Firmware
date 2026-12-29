# X44 · Timer1 nach einem erneuten TX mit COMPA

Von den zehn verbleibenden Paaren bei fortgesetzter Fahrt deckt die
[Nachprüfung](later_again.py) alle ab, **wenn das Z-Ziel und die
ausgeführte Z-Korrektur bei den erreichten Vergleichen im alten Timer1
übereinstimmen**. Das gilt auch bei einem Pause-Kommando. Bei laufender
Korrektur genügt alternativ ein nachgewiesener Vorsprung des letzten
Timer1-Vergleichswerts. Beide Aussagen gelten bis zur ersten Empfangslücke.

Vorausgesetzt sind der [Vorlauf](later.md) `offeredWithANoB` einschließlich
der dortigen Bedingungen vor und nach TX und der verknüpfte Arduino-Build
#2995. Die folgenden Varianten gelten getrennt voneinander. Der Prüfer
belegt weder eine der Z-Bedingungen für den gesamten Druck noch die
tatsächliche Ankunft eines Bytes in einer der Kombinationen.

## Abkürzungen im alten Timer1

| Zusatzbedingung im alten Timer1 | Breit 84 | Breit 74 | Fortgesetzt 84 | Fortgesetzt 74 |
|---|---:|---:|---:|---:|
| Ausgangsstand nach dem Vorlauf | 25 | 23 | 10 | 9 |
| Keine Uhrabfrage bei `0x31008` | 7 | 5 | 1 | 1 |
| Dazu keine Pause und stabile Endschalterwerte | 3 | 2 | 0 | 0 |
| Z-Korrektur ausgeglichen | 3 | 1 | 0 | 0 |
| Z-Korrektur ausgeglichen und QueueTaskId null | 1 | 0 | 0 | 0 |

Die Zahlen sind Obergrenzen für noch offene Paare des
[bisherigen Nachlaufs](verification.md). Die Prüfung entfernt nur
vollständig abgedeckte Paare. Bei TX bis 84 bleibt in der letzten
Zeile `0x2d216 × 0x27812` stehen. Seine Behandlung erfolgt unabhängig
von den vier hier berechneten Rückwegen.

| Rückweg ab unterbrochener Stelle bis einschließlich RETI | `0xec26` | `0x28454` | `0xe7f6` | `0xe802` |
|---|---:|---:|---:|---:|
| `noClock` | 522 | 420 | 365 | 359 |
| `noClockNoPauseStablePins` | 415 | 420 | 365 | 359 |
| `settled` | 431 | 285 | 230 | 224 |
| `normal` | 273 | 285 | 230 | 224 |

Der Prüfer setzt ausschließlich Rückwege ohne weitere Auswahl bis
RETI neu an. Er wiederholt die [Aufteilung des aktiven Platzes](../solo_tx_slots.md)
und die [Prüfung der Timerwerte](../solo_tx_timer_compare.md). Für den neuen
Timer1 entfallen dabei alle gemeinsamen Einsparungen aus altem und neuem
Weg. Präfixsuche und unabhängige Reihenfolgensuche müssen dieselben
Fehlerbereiche liefern.

* Die Abfrage bei `0x31008` liest den Zähler für die Z-Frist. Die spätere
  Probe für den endgültigen Vergleichswert bleibt stets erhalten. Ohne
  die erste Abfrage bleibt bei Fahrt nur `0xec26 × 0xe438` offen.
* Auf dem Warteweg ab `0xec26` wurde bereits ein von null verschiedener
  Z-Rest mit freier Bewegungsrichtung festgestellt. Bis zur zweiten
  Prüfung sind Interrupts gesperrt. Beide Differenzen stammen aus
  denselben unveränderten vier Bytes je Wert. Daher haben beide Aufrufe
  der Begrenzungsprüfung dasselbe Vorzeichen. Sind die erreichten
  Endschalterwerte an I/O 6 und Datenadresse `0x0100` jeweils unverändert,
  kann auch die zweite Prüfung die Richtung nicht sperren. Ein Weg ohne
  die Uhrabfrage endet dann früher und kostet höchstens 415. Der getrennte
  Auftragsweg kostet ohne die Pausenkennungen 4 und 5 höchstens 395.
* Bei Übereinstimmung der beiden Z-Werte ab `0xec4c` führt der Zweig
  bei `0xec84` zum Auftrag. Beim Vergleich ab `0x30f66` führt dieselbe
  Übereinstimmung direkt zur Rückgabe null. Die Bedingung gilt jeweils
  nur bei tatsächlich erreichten Vergleichen nach dem betrachteten TX.
  Ein unveränderter Zielwert allein genügt dafür nicht.
* Bei QueueTaskId null an der erreichten Abfrage `0x31412` entfallen
  außerdem alle Sonderaufträge. Die gesonderten Aufrufe von
  `retireFront` außerhalb des Aufwärmwegs kosten weiterhin höchstens 281.

## Welcher Vorsprung bei laufender Korrektur ausreicht

Die Zeit bis zum nächsten COMPA allein gibt keinen Mindestabstand zum
nächsten Timer1 vor. Beispielsweise kann die Z-Frist über `0x31090`
die frühere Zählerprobe plus eins liefern. Greift anschließend die
Anhebung auf den aktuellen Zählerstand plus 128, sichern 113 Takte bis
RETI allein nur 15 Takte Rest. Für die zehn Paare berechnet
`margin` deshalb eine **zusätzliche hinreichende Bedingung**.

| Stelle | Größte benötigte Frist ab altem RETI | Mindestvorsprung bei der langen Probe |
|---|---:|---:|
| `0xe7f6`, `0xe802` | 605 | 722 |
| `0xec26`, `0x28454` | 689 | 806 |

Für die lange Probe bei `0xe83c` addiert der Prüfer zu jeder Frist
113 Takte bis RETI und vier Takte Reserve. Beim kurzen Auftrag über
`0xe8fa` reichen 92 Takte bis RETI und vier Reserve, also höchstens
785 Takte Vorsprung. Maßgeblich ist der wirklich geschriebene Wert
von OCR1A abzüglich der TCNT1-Probe, einschließlich einer möglichen
Verkürzung durch die Z-Frist. Bei tatsächlich geschriebenen 3.000
und geforderten 806 genügt zum Beispiel TCNT1 bis 2.194. Erforderlich
sind ein durchlaufender Timer mit einem Takt je CPU-Takt, beide
Flagprüfungen frei, kein unerkannter alter Treffer und kein Überlauf
oder weiterer Eingriff bis zum Vergleich.

Die gemeinsamen Phasen schließen COMPB und Überlauf bis einschließlich
1.531 aus. Die Untergrenze für COMPA liegt je Paar hinter der letzten
benötigten Auswahl. Bis dahin bleibt bei genügend spätem Timer1 nur RX.
Bei `0xec26 × 0xe438` und TX bis 84 fällt die dritte Auswahl spätestens
auf `84 + 625 + 524 + 2 × 82 = 1.397`. Das Lesen erfolgt bis 1.430,
die Rückkehr bis 1.479 und damit vor 1.920. Wegen des Vorrangs von
Timer1 muss dessen nächste Auswahl erst ab 1.398 möglich sein.
Ab dem tatsächlichen RETI genügen `524 + 2 × 82 + 1 = 689`, auch
wenn der alte Timer1 früher fertig wird.

Die verknüpften Rückwege und die unabhängigen Kontrollen lassen sich
aus dem Verzeichnis `task0032-ports` getrennt prüfen.

```sh
python3 -B joint/later_again.py "$W/source" "$W/2995.zip"
python3 -B -m unittest joint.later_again_test
```
