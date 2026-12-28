# Solo X44 · Drucksensor nach Wiederholung wegen Z

**Bei der Veröffentlichung eines Druckwerts benötigt die Sperre ab
0x92aa nach einer Schrittwiederholung wegen Z höchstens 286 statt
297 eigene Takte.** Damit entfallen nach der [Verzweigung des
Drucksensors](solo_tx_dms_publish.md) zwei weitere Adresspaare. Für
die Wiederholung wegen E bleibt die unveränderte Vordergrundzeit
angesetzt. Beide Arten der Wiederholung sind zulässig.

## Erneute Prüfung während der Veröffentlichung

Der [Prüfer](solo_tx_dms_zstage.py) nutzt die [geprüfte Trennung
der Wiederholungen](solo_tx_strain_retry.md). Beide Z-Wege erfordern
Bit 6 im Richtungsbyte des aktiven Eintrags bei 0x2d246. Das bezeichnet
eine nominale Z-Bewegung. Eine reine Korrektur des Druckbetts genügt
dafür nicht. Bis RETI bleiben der aktive Zeiger und das Bit erhalten.

Die beiden betroffenen Paare beginnen im Vordergrund bei 0x92aa
oder einen Takt davor bei 0x92a8. Bei Restzeit null genügen die
bisherigen mindestens 13 Takte bis zum nächsten Timer1, damit dieser
die Sperre nicht vorwegnehmen kann. Mit positiver Restzeit bleibt der
sofortige Eintritt möglich. Dann liegen alle sieben betrachteten
Öffnungen vor seiner Rückkehr. Ein anderer Interrupt vor dem CLI
muss den unterbrochenen Registerzustand wiederherstellen und lässt
den Prozessor zunächst den unterbrochenen Befehl ausführen.

Erreicht der Aufruf bei 0x97c0 die Prüfung des aktiven Eintrags,
liefert sie bei gesetztem Bit 6 null. Damit führt 0x1ee36 nach
0x1edf6. Auch alle früheren Ablehnungen liefern null. Der
Ergebnistest 0x97c6 führt daher zum Widerruf über 0x97c8. Bis zur
ersten Öffnung beim Eintritt in `millis` verbleiben höchstens
288 Takte. Das genügt für alle 16 bisher offenen Phasen des Paars
0x2d216 mit 0x92aa. Bei 0xe7a8 mit 0x92a8 bleibt eine von zehn
Phasen offen.

## Der erste Widerruf verbraucht die frische Z-Stufe

Die [erste Prüfung im Drucksensor](solo_tx_strain_revoke.md) ist bei
0x91ec entweder über den Widerruf bei 0x91e6 gelaufen oder hat einen
aktiven Eintrag ohne nominales Z festgestellt. Die frühere
Wiederholungsprüfung zeigt, dass im zweiten Fall auch beliebig viele
vollständige Timer1-Aufrufe bis zum Auftreten eines aktiven Eintrags mit
nominalem Z mindestens einen Widerruf erfordern. Dies gilt auch bei
nahtlosem Wechsel des Eintrags.

Jeder dieser Widerrufe liest bei 0x1ebec die Stufe aus 0x043c.
Der Wert 3 wird auf 2 gesetzt, jeder andere bleibt unverändert.
Der Prüfer kontrolliert die Fortsetzung nach 0x1ebe4, die Schreiber
in Timer1 und den sechs übrigen Vektoren sowie 1.230 Adressen des
Vordergrunds ab 0x91ec bis zur Sperre. In diesem Abschnitt kann kein
neuer Wert 3 entstehen. Der erneute Widerruf überspringt bei 0x1ebf2
die zwei Befehle zum Zurücksetzen. Das spart netto zwei Takte.

| Beginn im Vordergrund | F1 | F2 | F3 | F4 | F5 | F6 | F7 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0x92a8 | 1 | 287 | 288 | 303 | 308 | 323 | 329 |
| 0x92aa | 286 | 287 | 302 | 307 | 322 | 328 | 333 |

Beide Zeilen zählen eigene Takte bis zur jeweiligen Öffnung.
Die Rechnung übernimmt die [gekoppelte Zeit für den nächsten
Timer1](solo_tx_reentry_clock.md) und die bisherigen Phasengrenzen
unverändert. Für E genügen ab 0x2d216 höchstens 285 Takte bis
einschließlich RETI. Ab 0xe7a8 kommen 175 bzw. 177 Takte hinzu.

| Klasse | TX bis | Paare offen | Davon Drucksensor | Kombinationen aus Paar und Phase |
|---|---:|---:|---:|---:|
| Breit | 84 | 380 | 50 | 2.943.940 |
| Breit | 74 | 351 | 50 | 2.704.571 |
| Fortgesetzte Fahrt | 84 | 295 | 50 | 2.363.406 |
| Fortgesetzte Fahrt | 74 | 272 | 50 | 2.166.867 |

Die acht Vergleichsfälle mit erstem COMPA ab 1.450 oder 2.531 Takten
bleiben unverändert. Fünf Gegenproben verändern den Stufentest, das
Rücksetzen, den Aufrufparameter oder den Ergebnistest. Es gelten
die bisherigen Annahmen zu intakten Objekten, Registern, aktiven
Einträgen und alleinigen Schreibern auf #2995 bis zur ersten
Empfangslücke. `releaseProof=False`.

```sh
python3 -B solo_tx_dms_zstage.py /pfad/zu/1b16d032 /pfad/zu/0e71ea8a /pfad/zu/2995.zip
```
