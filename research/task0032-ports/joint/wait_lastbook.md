# X44 · Welche E-Buchung vor dem Z-Warten noch möglich ist

**Auf einer regulären X-Primärlinie bucht der letzte Schritt weder
E-Grundmenge noch ECMP.** Die [bisherige Grenze von sieben X je E](wait_forward.md)
lässt sich für den untersuchten stehenden Abschluss bei I = 36
auf **drei X je E** senken. Auch dann kann nach Freigabe des
Vorhalts kein Vorwärtspuls mehr folgen, solange kein neuer
Auftrag und keine Entleerung dazwischenkommen.

## Die letzte Buchung

Die E-Phase beginnt bei null. Bei N Primärschritten und e absoluten
E-Grundbuchungen ist der Rest vor den letzten m Schritten
`(m × e) mod N`. Die Zahl der noch folgenden Buchungen ist
`floor(m × e / N)`. Das folgt aus dem [verlinkten Fortschreiben
der Phase](../solo_e_reserve.md) mit Subtraktion von e und Addition
von N ausschließlich bei negativem Ergebnis.

* Für e kleiner als N ist der Rest vor dem letzten Slot bereits e.
  Die Subtraktion ergibt null. Auch ein großer ECMP-Rest löst
  ohne Grundbuchung keinen Zusatz aus.
* Bei 2e mindestens N kann der vorletzte Slot buchen, bei 3e = N
  erfolgt die letzte Buchung im drittletzten Slot.
* Bei e = N bucht sogar der letzte Slot. In der geprüften X/E-Geometrie
  gewinnt dann **E** die Wahl der Primärachse. Der Zeitanker für
  eine X-Primärlinie gilt hier nicht.

## Saldo im letzten X-Abschnitt

Vorausgesetzt sind die [Dienst- und Geometriebedingungen](step_capacity_clip.md)
der X-Zeile bei I = 36 mit Advance ab ausgeglichener Bilanz.
X bleibt die einzige nominelle Raumachse. Jede Linie hat mindestens
zwei X-Schritte. Die Grundbuchungen gehen vorwärts, der ECMP-Rest
wird fortgeführt. Es gelten weiterhin die [Energie-, Vorhalt- und
Besitzgrenzen](wait_end.md) einschließlich Faktor höchstens 152,
die [letzte Periode](wait_forward.md) mit der dort geprüften Last
und der [intakte primäre Anker](../solo_booking_scope.md).
Nach der letzten inneren Vorhaltänderung U ist nur noch die
Freigabe auf null zulässig. Keine Pause, Rücksetzung, Störung,
Sperre, Entleerung oder Neuaktivierung. Die Dienstpreise von
Arduino #2995 bleiben Voraussetzung der Übertragung.

Für q = gebuchte Grundmenge einschließlich ECMP minus Nettoflanken
gilt im gesamten Vorlauf die jeweilige Obergrenze aus der
[Arbeitsrechnung](step_capacity_clip.md). Ein höherer Vorhalt
erhöht den offenen Saldo q + h, ändert aber q selbst nicht.

| X je E mindestens | ECMP höchstens in 2⁻²³ | q im Vorlauf höchstens | q am späten Schnitt höchstens |
|---|---:|---:|---:|
| 3 | 1.684.808 | 11 | 1 |
| 5 | 8.388.608 | 12 | 1 |

T ist der letzte Nominalvergleich für X. Der [gesuchte E-Puls](wait_limit.md)
liegt frühestens bei T − 824. Ab U bleiben mindestens 27.787 Takte
bis T. Der Schnitt liegt bei T − 7.753 oder, bei einem laufenden
COMPA, unmittelbar nach dessen Rückkehr bis T − 7.491.

Angenommen, q wäre dort noch mindestens zwei. Solange das gilt,
kann COMPA vorwärts bedienen. Die erste Flanke benötigt höchstens
19.585, jede weitere 6.666 Takte. Für eine Dauer t zählen wir
mindestens `max(0, ceil((t − 19.585) / 6.666))` Pulse. Ein Puls
genau am Schnitt zählt nicht.

1. Nennen wir die letzte X-Flanke X₀ und die sechzehn Flanken
   davor X₁ bis X₁₆. Liegt die Schwelle bereits seit X₁₆ an,
   beginnt die Rechnung dort am SBI mit der Obergrenze aus dem Vorlauf. Ihre eigene
   E-Buchung war bereits vor dem SBI. Es bleiben 16 Slots.
2. Andernfalls beginnt die letzte ununterbrochene Folge mit
   einer Buchung aus q höchstens eins. Jetzt zählt auch die
   Buchung am ersten betrachteten X-Schritt. Alle kürzeren
   Folgen einschließlich des Starts aus dem Stand sind so erfasst.

Der [Prüfer](wait_lastbook.py) zerlegt den Abschnitt in ganze
Linien und das Reststück der ältesten Linie. Jeder Linienwechsel
kostet null. Der letzte Abstand kostet mindestens 47.338 Takte.
Für die übrigen inneren Abstände in Entfernung j zählt die
[untere Dauer aus der Energie](wait_end.md). Von der Summe
gehen 7.753 Takte ab. Pro Teilstück mit m verbliebenen Slots
genügen bei Dichte r höchstens `floor(m / r)` Buchungen. Bei
zusammen k Buchungen kommt einmal die aufgerundete ECMP-Summe
hinzu. Das deckt auch einen Übertrag bei der ersten Buchung ab.

| Buchungsgrenze k bei drei X je E | Dauer bis T mindestens | Pulse bis zum Schnitt mindestens | q am Schnitt höchstens |
|---:|---:|---:|---:|
| 0 | 106.769 | 12 | −1 |
| 1 | 112.753 | 13 | 0 |
| 2 | 113.201 | 13 | 1 |
| 3 | 120.527 | 14 | 1 |
| 4 | 122.069 | 15 | 1 |
| 5 | 135.090 | 17 | 1 |

Damit widersprechen alle 1.597 Aufteilungen des langen Falls
der Annahme. Auch die 2.567 kürzeren Aufteilungen mit möglicher
neuer Buchung scheiden aus. Bei nur 15 statt 16 Abständen
bleibt für das größere Verhältnis im ersten Tabellenfall die
Grenze zwei. Das zeigt eine Grenze der Rechnung.

Bei q = 1 am Schnitt gibt es zwei Möglichkeiten. War q bereits
bei U eins, reichen bei passender Richtung oder positivem Vorhalt
19.585 Takte ab U. Sonst bleibt der einzelne Gegenschritt bei
Vorhalt null stehen. War q bei U größer, hat ein Vorwärtspuls q
auf eins gebracht. Die Richtung passt und der nächste Puls kommt
binnen 6.666 Takten, spätestens bei T − 825. Ein Rückpuls kann
q bei nichtnegativem Vorhalt höchstens auf null erhöhen.

Die [Rückwärtsrechnung](wait_settle.md) setzt positive Buchungen
für ihre obere Rückstandsgrenze mit null an. Daher bleiben ihr
Ergebnis und die [48 Takte Abstand](wait_limit.md) vor Freigabe
unter ihren übrigen Voraussetzungen gültig. Für spätere Pulse
gelten zusätzlich die [Bedingungen der Warteaufrufe](wait_anchor.md).
Eine neue Aktivierung nach dem untersuchten Abschluss braucht
eine neue Prüfung.

## Verlinkte Gegenproben

Je X44-Bild laufen 480 vorbereitete Folgen mit 30 X, einem bis 30 E,
Vorhaltfaktor null oder 152, einem oder zwei Queue-Einträgen
und vier ECMP-Resten bei Verhältnis 419.431. Die fünf Timer1-Aufrufe
je Folge enthalten die letzten drei X-Schritte, einen reinen
Z-Zwischenaufruf und anschließend das Warten bei `0xec26` und
`0xecda`. Die erste und zweite Grundbuchung können ebenso wie die
dritte den Übertrag auslösen. Zwischen den Aufrufen läuft keine
gemeinsame Peripheriezeit. Die gesondert ausgeführten E-Dienste
prüfen die Funktion.

* Bei 30 X und 10 E mit Vorhaltfaktor 152 kann die Buchung mit
  Zusatz im drittletzten Slot liegen. Im Beispiel bleiben nach
  Freigabe zwei Rückschritte.
* Bei 30 X und 16 E liegt die Buchung mit Zusatz im Beispiel
  im vorletzten Slot. Es bleibt ein Rückschritt.
* Alle 16 letzten Grundbuchungen und die vier letzten Überträge
  betreffen 30 X und 30 E. Bei Vorhaltfaktor null und Übertrag
  im letzten Slot bleiben zwei Vorwärtsschritte. COMPA gibt
  beide aus, sowohl mit leerer als auch mit belegter Restqueue.

Diese Gegenproben schließen eine Verallgemeinerung des X-Ergebnisses
auf jede Primärachse aus. Sie belegen keine Druckhistorie oder
UART-Zeitlage. Es gelten die [gebundenen Eingaben](../solo_auto.md#wiederholen).

```sh
python3 -B -m unittest joint.wait_lastbook_test
python3 -B joint/wait_lastbook.py "$W/source" "$W/2995.zip" "$W/1431.zip" "$W/3000.zip" "$W/1436.zip" --graph
```

Die [Tests](wait_lastbook_test.py) prüfen alle 16-Bit-Masken der
Linienwechsel, die E-Phase und die Grenzfälle der Saldenrechnung.
`--graph` wiederholt zusätzlich die Arbeitsrechnung für Arduino
#2995. Die vier Programme stimmen in den beobachteten Übergängen
und an 2.182 abgerufenen Befehlsadressen überein. Die sortierte
JSON-Zeile mit LF und `--graph` hat SHA-256
`11655603d271c70b2c0843e2f5193a8396e4f3d7355d997de80a16d4ed232a55`.

`conditional=True`, `prepared=True`, `runHistory=False`,
`physicalAcceptance=False`, `releaseProof=False`.
