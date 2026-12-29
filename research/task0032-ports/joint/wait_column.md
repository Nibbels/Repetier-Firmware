# X44 · Welche Antworten bis zur Heizfreigabe im Ring bleiben können

**Bei höchstens sieben veröffentlichten Softwarebytes zu Beginn von
`Extruder::manageTemperatures` ist der Sendeinterrupt vor allen neun
untersuchten positiven Heizfreigaben schon aus.** Das gilt für die
unten angegebenen Reglerwege und beide Vorlaufbudgets. Damit entfällt
für diese Aufrufe jede Kombination aus einer erreichten Vordergrundstelle
der Freigabe und einer verschachtelten TX-Stelle im unterbrechenden
Timer1. Weder Z-Wert noch E-Phase nach der Unterbrechung müssen dafür
bekannt sein. Die allgemeinen Paarzahlen bleiben bestehen.

## Ein oder zwei Antworten

Der [Prüfer](wait_column.py) beginnt am Eintritt `0x2b740` mit beliebiger
Belegung der beiden Sender-Hardwareregister. Im Software-Ring dürfen
beispielsweise sieben Bytes für `ok 17` mit CR und LF stehen. Kein
Nachfüllen bis zur betrachteten Stelle. Die getrennten Wege mit
[Hotend allein](wait_credit.md) und [beiden Reglern](wait_ack.md)
verwenden jeweils Erstwert, konstante Temperatur oder Steigung eins.
Die abgerufenen Befehle, Auswahlmöglichkeiten und eigenen Takte des
Vordergrunds müssen auch mit den eingeschobenen Diensten erhalten bleiben.

* Bei sieben Bytes ist UDRIE0 schon vor `0xe3de` aus. Bis zur CLI
  bei `0xe438` folgen 40 eigene Takte. Zusammen erreichen die neun Wege
  dort 27 verschiedene offene Befehlsgrenzen, darunter `0xe408`,
  `0xe430`, `0xe432`, `0xe434` und `0xe436`. Auch `0x1f412` und
  `0x1f414` am zweiten Sensor sind erst nach der ersten Freigabe
  erreichbar. Für den ersten Sensor kommt dieses Argument zu spät.
* Bei 14 Bytes für ACK16 und ACK17 sind alle drei **Bettfreigaben**
  bereits ab `0xe3de` abgedeckt. Bei der frühesten Bett-CLI verlangen
  die 14 Schreibvorgänge noch mindestens 1.810 fremde Auswahlen.
  Es gibt höchstens 177 bzw. 563. Bei den sechs **Hotendfreigaben**
  können mit 14 Intervallen schon alle Stellen verdeckt sein.
  Der allgemeine Ausschluss gelingt dort nicht.
* Beim [vorbereiteten Eintritt](wait_prior.md) in den ersten
  Hotendweg an `0x3ba38` nach 5.051 eigenen Takten sind LF von ACK16
  und ganz ACK17 noch im Ring, also acht Bytes. Von 14 dürften
  höchstens sechs entnommen sein. Dann bleiben 394 Stellen gegenüber
  höchstens 90 bzw. 296 Diensten. Das schließt diese Präparation
  unter beiden Budgets aus, unabhängig vom Zeitpunkt von LF15.
  Mit sieben Schreibvorgängen bleiben in der ersten Rechnung nur
  53 Stellen. Zusätzliche Ausgaben oder spätere Publikation sind
  eigens zu untersuchen.

## Vorlauf bis zur betrachteten Stelle

Die folgenden Budgets sind **Bedingungen**, keine Messung der Vorgeschichte.
Ein Präfix von t CPU-Takten beginnt an einer Vordergrundgrenze ohne
laufenden Dienst. Ein ausstehendes Flag ist zulässig. Käme nach dem
Präfix keine weitere Auswahl mehr, zählen trotzdem alle bis dahin
begonnenen Dienste mit ihrer ganzen Eigenzeit einschließlich Eintritt,
Sprung und RETI. Verschachtelte Arbeit zählt separat.

| Dienst | Höchstens so viele | Eigene Takte in `wait` | Eigene Takte in `mixed` |
|---|---:|---:|---:|
| Timer1 | 2 + ⌊t / 3.001⌋ | 1.046 | 1.570, einmal zusätzlich 146 |
| COMPA | 1 + ⌊t / 2.470⌋, in `mixed` einer mehr | 231 | 231 |
| COMPB | 2 + ⌊t / 4.096⌋ | 691 | 691 |
| Überlauf | 2 + ⌊t / 16.384⌋ | 85 | 85 |
| RX | 4 + ⌊t / 640⌋ | 82 | 82 |

* Timer1 braucht zwischen Flagereignissen mindestens 3.001 Takte,
  etwa bei beibehaltenem TOP 3.000 mit rechtzeitigem Abschluss.
  Zur ersten neuen Fälligkeit darf ein älteres Flag kommen. Die
  [pulsfreien Wartewege](wait_zbound.md) erreichen 1.042 Takte.
  `mixed` lässt die [längeren Aufrufe](wait_outlay.md) bis 1.570
  und einen bis 1.716 zu. Die Eigenzeiten allein beweisen weder
  die Mindestperiode noch die Häufigkeit des produktiven Wegs.
* Bei [autonomem E-Takt](../advance/spacing.md) mit I = 36 gilt
  die Trennung zwischen Auswahlen nach vollständigem Rücksetzen.
  Eine zusätzliche Unterbrechung dieser Folge ist in `mixed`
  möglich. Kurze Restwartezeiten oder weitere Neustarts müssen
  gesondert in die Anzahl passen.
* Für [warmes PWM](pwmprice.md) gelten rechtzeitige Fortschaltung
  im [festen Raster](wait_counts.md), freie Timer3-Proben und
  acht Takte für Eintritt mit Sprung. Je ein altes B- und
  Überlaufflag und ein neues am linken Rand sind eingerechnet.
  Beim Empfänger dürfen drei fertige Bytes warten. Weitere
  Abschlüsse folgen frühestens alle 640 Takte. Keine zusätzliche
  Quelle, kein Fristablauf, keine Wiederherstellung oder Störung.
* Bei n normalen Schreib-TX und eigener Vordergrundzeit F beginnt die
  Rechnung mit F + 74n. Addiere dazu die Tabellenarbeit für die
  bisherige Dauer und wiederhole mit unverändertem Grundbetrag bis
  zum ersten Fixpunkt. Wäre die Stelle dann noch nicht erreicht,
  hätte der Prozessor weniger als F eigene Takte verbraucht. Zusammen
  mit der erlaubten Arbeit wäre das weniger als die verstrichene
  Zeit. Damit begrenzt dieser Fixpunkt auch die Zahl der Auswahlen.

## Wie lange UDRE verdeckt sein kann

Es gelten die [Ring- und Registerbedingungen](wait_tx.md), gültige
Objekte und Stack, normaler Sender ohne Resend-Marker, ununterbrochener
UART-Betrieb und die [geprüften Schreiber](../solo_pair_audit_foreground.md).
Nur der Vordergrund darf neu veröffentlichen und UDRIE0 setzen.
Werden die letzten Bytes entnommen, bleibt bis zum nächsten leeren
TX noch eine Auswahl möglich. Dieser 61-Takt-Dienst löscht UDRIE0.
Soll das Bit am Ende gesetzt sein, darf er seit dem Start nicht
gelaufen sein. Ein leerer Software-Ring allein reicht als Beweis
des Löschens nicht.

Die vier Vektorwege werden auf jedem Bild im alten Timer1 ausgeführt
und Befehl für Befehl nachgerechnet. Das NOP bei `0xec24` dauert
einen Takt und endet mit der TX-Auswahl. Nach fünf Eintrittstakten und
drei für den JMP beginnt der Handler. STS an `0x29f3c` dauert von
+40 bis +42, RETI an `0x29f30` beim normalen Schreiben von +69
bis +74. Die wiederaufgenommene CLI bei `0xec26` beginnt erst dann.
Die längeren Varianten enden bei +78 bzw. +84 und werden nur als
Kontrolle ausgeführt. Kein wiederaufgenommener Befehl wird dem TX
zugeschlagen. Der [Auswahlzähler](wait_ack.py) rechnet den
unterbrochenen Vordergrundbefehl genau einmal, lässt die erste
Grenze, gesperrte Punkte und die erste Grenze nach SEI oder
SREG-Ausgabe weg.

Bis zum ersten freien UDR können höchstens die ersten 640 eigenen
Takte vergehen. Nach jedem Schreiben wird UDRE spätestens 640 Takte
nach STS wieder sichtbar. Davon gehören 32 bereits zum Rückweg des
TX. Jeder Schreib-TX kann daher höchstens ein geschlossenes Intervall
von **608 Vordergrundtakten** einschließlich der eigenen Auswahl
verdecken. Bei verschachteltem TX steht der Vordergrund ebenfalls
still. Die [Intervallrechnung](wait_ack.md) legt die n Intervalle
frei über die verbleibenden Punkte. Jeder unbedeckte Punkt erfordert
bei weiter freigegebenem TX einen eigenen höher priorisierten
Vektoreintritt direkt aus dem Vordergrund. Als Obergrenze zählen
sogar die verschachtelten Dienste der Tabelle mit.

## Zusätzliche Annahme aus dem Schiebemodell

Der zweite Wert je Tabellenfeld setzt wie [im gemeinsamen
Ausschnitt](wait_prior.py) für den nächsten freien UDR den späteren
Zeitpunkt aus Schreibende und bisheriger Freigabe plus 640 an.
UDRE war bei der Auswahl bereits gesetzt. Nach Abzug von 74
bleiben höchstens **566** eigene Takte. Ist das Register bei einem
RETI schon wieder frei, kann dieser Schreibdienst nur den eigenen
Auswahlpunkt verdecken. In diesem Fall müssen n − 1 Intervalle
und ein einzelner Punkt genügen.

Andernfalls bleiben alle n Übertragungen im durchgehenden Raster.
Die letzte Freigabe liegt spätestens bei 640 + 640n. Spätestens
nach 640 + 566n Vordergrundtakten sind alle n TX zurück und UDR
frei. Ab der nächsten offenen Vordergrundstelle muss jeder Punkt
bis zur betrachteten Grenze an einen höheren Dienst gehen. Das
Präfixbudget wird hier erneut ohne TX angesetzt. Im ersten
Hotendweg mit neun Schreibdiensten liegen nach 5.734 noch 39
Punkte in 63 eigenen Takten. `wait` erlaubt höchstens 37 Dienste.
Bei einer Freigabe bis RETI wären nach acht Intervallen mindestens
302 Punkte zu besetzen. Für `mixed` gelingt dieser Ausschluss
bei neun Schreibdiensten nicht.

| Bei CLI, maximaler Anfangsbestand für UDRIE0 aus | Eigene Takte | wait, 608 / Schiebemodell | mixed, 608 / Schiebemodell |
|---|---:|---:|---:|
| Hotend allein, Erstwert | 5.797 | 8 / 9 | 7 / 8 |
| Hotend allein, konstant | 6.328 | 8 / 9 | 8 / 9 |
| Hotend allein, Steigung | 7.643 | 11 / 12 | 10 / 11 |
| Hotend mit Bett, Erstwert | 6.304 | 8 / 9 | 8 / 9 |
| Hotend mit Bett, konstant | 6.827 | 9 / 10 | 9 / 10 |
| Hotend mit Bett, Steigung | 8.122 | 11 / 13 | 10 / 12 |
| Bett, Erstwert | 12.945 | 18 / 21 | 17 / 19 |
| Bett, konstant | 14.053 | 20 / 23 | 19 / 21 |
| Bett, Steigung | 16.571 | 24 / 27 | 23 / 25 |

Die Zahlen geben die Reichweite dieser Beweise an. Der jeweils
nächste Anfangsbestand belegt keine tatsächliche Unterbrechung.
Im Schiebemodell mit `wait` muss bei aktivem TX bis zur Hotend-CLI
mindestens zehnmal geschrieben worden sein. Von 14 Bytes bleiben
höchstens vier. Der [vorbereitete normale Fünf-Byte-Einstieg](wait_train.md)
entfällt damit unter diesen Bedingungen.

## Wiederholung

Mit den [Referenzeingaben](../solo_auto.md#wiederholen) unter
`research/task0032-ports` und aktiven Assertions ausführen.

```sh
python3 -B joint/wait_column.py "$W/source" "$W/2995.zip" "$W/1431.zip" "$W/3000.zip" "$W/1436.zip" --jobs 4
python3 -B -m unittest joint.wait_column_test joint.wait_ack_test joint.wait_chain_test joint.wait_tx_test
```

Auf Arduino #2995 und #3000 sowie Native #1431 und #1436 stimmen
3.230 abgerufene Befehlsadressen und die Ergebnisse überein.
SHA-256 der Ausgabe mit Zeilenumbruch
`458d82a707d691dd276d8b4d8baf814ac2ac78de9b642c01dd2937856b2065c1`.
Die [Tests](wait_column_test.py) prüfen auch feste Intervallenden,
die Gleichheit bei 37 Punkten und Unterbrechungen des Senderasters.
Keine Aussage über beliebige Reglerpfade, Häufigkeiten im Druck oder
Hardware. `conditional=True`, `runHistory=False`, `releaseProof=False`.
