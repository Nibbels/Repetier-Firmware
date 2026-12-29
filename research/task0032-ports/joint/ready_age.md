# X44 · Erster TX mit bereits wartenden Diensten

**Wenn TX am ersten NOP schon angeboten wird, können unter den
folgenden Bedingungen nur zwei der 14 offenen Timer1-Stellen übrig
bleiben.** Auch COMPB, Überlauf und RX dürfen dort bereits warten.
Hat in diesem Timer1 vor TX ein COMPA stattgefunden, sind bei
fortgesetzter Fahrt alle Paare bis zur ersten Empfangslücke abgedeckt.
Bei TX bis 84 bleibt im breiten Fall mit vorigem COMPA das
[bekannte Abschaltpaar](booking.md) bei `0x2d216 × 0x27812`.

Der [Prüfer](ready_age.py) verwendet die [Bedingungen am ersten NOP](txready.md)
für Arduino #2995, ersetzt aber die Forderung nach freien B-, O- und
RX-Flags durch eine der folgenden beiden Zeilen. Alle Alterswerte
beziehen sich auf die Öffnung bei `0xe7a4`. Ein nicht anstehender Dienst
erfüllt die jeweilige Altersbedingung. Die Werte verschiedener Zeilen
dürfen nicht unabhängig maximiert werden.

| Ältestes unbedientes RX-Byte | Ältestes anstehendes COMPB- oder Überlaufflag | Frühere RX-Dienste höchstens |
|---:|---:|---:|
| 691 Takte | 1.523 Takte | 5 |
| 968 Takte | 1.206 Takte | 6 |

Der erste TX muss tatsächlich in diesem Timer1 liegen. Ein früheres
RETI bleibt möglich. Vorausgesetzt sind vollständige Flag- und
Bytefolgen ohne zusammengefallene Ereignisse, gültige Puffer, die
durchgehende autonome E-Uhr mit I = 36, das warme Timer0-Raster
auch für ältere Ereignisse und mindestens 640 Takte Abstand der
Byteenden. Beim betrachteten TX ist der Empfänger ohne Rückstand,
das Zielbyte endet in diesem TX. Die [gemeinsamen 10.196 Phasen](../solo_tx_print.md)
gelten ab dessen Auswahl. Die Prüfung deckt keine früheren
Empfangsverluste ab und verlangt keine ausgeglichene Z-Korrektur.

## Wie viele frühere Auswahlen möglich sind

Der Kontrollfluss liefert für null bis zehn vorangegangene Dienste
höchstens 0, 1, 2, 203, 1.016, 1.027, 1.029, 1.030, 1.032, 1.034
und 1.035 eigene Timer1-Takte. Zusätzliche mögliche Öffnungen
zählen als TX-Ziele. Für die Obergrenze auf die verstrichene Zeit
werden nur Pflichtöffnungen benötigt. Jeder mögliche nächste Dienst
wird erst nach der Zeitprüfung des bisherigen Abschnitts zugelassen.

Mit den [PWM-Zeiten](pwmprice.md) kosten COMPA (A) 231, COMPB (B)
höchstens 837 und der Überlauf (O) 85. B zusammen mit O braucht nur
728 + 85. Für diese Kombination muss O genau 64 Takte vor B liegen.
Alle anderen Lagen sind mindestens 4.032 Takte auseinander. Dafür
prüft die Rechnung den gesamten Bereich ab dem ältesten zulässigen
Flag bis zur letzten betrachteten Auswahl.

* Im ersten Fall endet dieser Bereich spätestens bei
  `1.523 + 2.508 = 4.031`. Ein sechstes RX-Byte kann erst bei
  `5 × 640 − 691 = 2.509` enden. Ab dem ersten A-RETI genügen
  `1.032 + 837 + 5 × 82 = 2.279` Takte. Das ist weniger als der
  Mindestabstand 2.321 zum nächsten A.
* Im zweiten Fall beträgt die Summe `1.206 + 2.825 = 4.031`.
  Der siebte RX kann frühestens bei `6 × 640 − 968 = 2.872` anstehen.
  Ein zweites A ist frühestens nach acht Diensten möglich. Ein drittes
  passt in keine dieser Zeiten. Bis zu einer weiterhin offenen Stelle
  genügen mit acht bis zehn früheren Diensten höchstens 947 eigene
  Takte. Daher scheidet dort selbst ein zweites A mit
  `947 + 837 + 6 × 82 = 2.276 < 2.321` aus.

Mit fünf früheren RX und insgesamt mindestens acht Diensten müssen
genau A, B und O dazukommen. Bei acht Diensten bleiben als Ziele nur
`0xe7f4`, `0xec24` und `0x31464` mit höchstens 693 eigenen Takten.
Der TX endet spätestens bei `693 + 231 + 813 + 5 × 82 + 84 = 2.231`.
Das Zielbyte kann frühestens bei 2.232 enden. Auch mit sechs früheren
RX endet der TX spätestens bei `947 + 231 + 837 + 6 × 82 + 84 = 2.591`
und damit zu früh für das Zielbyte. Alle tieferen Stellen entfallen.

## Die zwei kurzen Einstiege

Bei `0xe7a8` bleiben zwei frühere Auswahlen, bei `0x2d216` drei.
Die vierte über `0xe7ba` setzt A voraus und lässt danach bis zum
Ziel keine weitere Auswahl zu. Hat A stattgefunden, verbleiben
höchstens zwei Wettbewerber. Die [getrennten Heizgrenzen](booking.md)
gelten weiter. Auch mit drei Wettbewerbern **vor** A bleiben
`179 + 231 + 837 + 2 × 82 + 2.560 + 1.567 + 691` unter 8.192.

Ohne A würden zwei bzw. drei RX allein die Zeitbedingung für das
Zielbyte verletzen. Also muss B oder O beteiligt sein. Nach einem O
muss das zugehörige B-Flag spätestens beim TX schon aufgetreten
sein, weil O allein im Funktionskörper mindestens 67 Takte dauert.
Auch ein schon vor dem NOP bedientes B nach einem älteren wartenden
O ist enthalten. Bei einem Alter bis h für beide Flags liegt das
vorausgegangene B-Flag frühestens bei −h. Vom NOP bis TX genügen
höchstens 921 bzw. 1.178 Takte. Das nächste B-Flag liegt somit
frühestens bei 3.175 − h bzw. 2.918 − h ab TX. Der frühere B-Dienst
benötigt mit einem wiederaufgenommenen Takt mindestens 233 Takte.
Das nächste B-Flag liegt daher spätestens bei 3.863. Beide Grenzen
sind einschließlich.

`firstReady.anyOrder` nennt pro Zeile das erlaubte Flagalter, beide
Untergrenzen, die Phasenzahl außerhalb der Vereinigung dieser
Intervalle und die noch offenen Paare und Paar-Phasen. Für den
breiten Abschaltfall bleibt der Zweig mit A separat berücksichtigt.
Die [Gegenproben](ready_age_test.py) verfolgen die Dienstreihenfolgen
und vergleichen die Intervalle mit allen 16.384 Phasen. Der Lauf ist
Teil der [gemeinsamen Prüfung](progress.py). `releaseProof=False`.
