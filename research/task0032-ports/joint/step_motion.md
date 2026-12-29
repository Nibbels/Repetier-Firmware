# X44 · Heizfreigabe nach STEP auch bei späterem TX

**Für das Paar `0x2d216 × 0xe438` genügt die E-Aufnahmereserve
zusammen mit einem fortgeschriebenen Z-Alter ab 114 Takten.**
Die Grenze gilt auch für ein späteres TX-Angebot im Timer1 und
erlaubt ein gesetztes Vergleichsflag. Es ist keine zusätzliche
Verzögerung von COMPA (A) oder der Byteenden erforderlich.

Der [Lauf](step_motion.py) nutzt die Bedingungen für ein
[beliebiges TX-Angebot mit warmem Vorlauf](step_any.md) auf Arduino
#2995. Zusätzlich ist der aktive Schritt aufnahmefähig, wenn er eine
E-Buchung anfordert. Der Z-Alterstest bezieht sich auf den tatsächlich
gelesenen Wert an `0x2dc5e`, auch nach früheren Korrekturschritten.
Für den ersten schon angebotenen TX gibt es [schwächere
Bedingungen](step_coverage.md). Alle Aussagen enden an der ersten
RX-Lücke und betreffen die 10.196 gemeinsamen Phasen.

| TX bis | Modell | Warmer Vorlauf | Dazu E-Reserve und Z-Alter ab 114 | Dazu freier Vergleich an drei Stellen |
|---|---|---:|---:|---:|
| 84 | Breit | 261 | 253 | 250 |
| 84 | Fortgesetzte Fahrt | 200 | 196 | 193 |
| 74 | Breit | 254 | 246 | 243 |
| 74 | Fortgesetzte Fahrt | 195 | 191 | 188 |

Bei fortgesetzter Fahrt mit TX bis 84 bleiben in der letzten Spalte
1.635.857 Paar-Phasen, im breiten Modell 2.046.285. In dieser Spalte
sind bei fortgesetzter Fahrt alle Fälle mit TX an der dritten Öffnung
oder am Schritt abgedeckt. Bei anderen Timer1-Stellen verwendet der
Prüfer unverändert die vorherige Abschätzung.

## Warum der gesetzte Vergleich bei STEP erlaubt bleibt

1. Bis zur ersten Zählerprobe vergehen mindestens acht Takte
   Vektoreintritt, 118 bis zum ersten NOP, 169 bis zum Schritt,
   46 vom Schritt bis zur Probe und 61 für TX. Nach vier Takten
   Abzug bleiben 398. Bei freiem Vergleich erreicht die Summe aus
   Probe und Alter damit mindestens 512. Die [Altersprüfung](step_third_z.md)
   sperrt beide Wiederholungen über die alte Z-Frist. Ein
   abschließend freier Vergleich im Aufruf der letzten Z-Flanke
   ergibt unter den dort genannten Bedingungen bereits 129 Takte
   Alter ab dem nächsten Aufruf.
2. Die [drei früheren Öffnungen](step_third_clock.md) vor der CLI
   erlauben dieselbe Abstandsprüfung wie vor dem IN in
   [der allgemeinen Rechnung](step_any.md). Bis TX am Schritt liegen
   höchstens eine A-Auswahl, eine B-Auswahl und drei andere Dienste
   zwischen der letzten Auswahl vor IN und TX. Auch das zusätzliche
   A bei `0xe7ba` ist enthalten. Die [beiden Lesezugriffe auf den
   aktiven Slot](../solo_tx_slots.py) müssen denselben Zeiger liefern.
   So entfällt der lange Eintritt über `0xebea → 0xec0e`. Die
   [Pfadprüfung](later.py) ergibt einschließlich des zusätzlichen
   Zweigs 179 eigene Takte und vier Öffnungen ab dem ersten NOP.
   Für TCNT1 genügen `4 + 2 + 196 + 179 + 231 + 837 + 3 × 111 = 1.782`.
3. Ein gesetztes Vergleichsflag führt daher zur kurzen Programmierung
   mit Markierung und positiver Restzeit. Timer1 muss bei der ersten
   Gelegenheit vor einem anderen Dienst gewinnen. Die Prüfung dieses
   [Rückwegs](step_retry.md) vergleicht wieder alle 210 Reihenfolgen
   und verwendet keine Verkürzung aus den drei belegten NOPs.
   Selbst die lange Freigabe mit 537 Takten bleibt abgedeckt.
   Beim IN `0xe436` müsste Timer1 schon direkt vor CLI gewinnen.
   Keine der offenen Kurven erfüllt diese Bedingung.

## Was an der dritten Öffnung anders ist

Hier kann der E-Dienst noch vor der Z-Probe liegen, wodurch sich
die Lesung verzögert. Die Rechnung prüft die drei IN-Stellen vor
Freigabe und Abschaltungen auch mit der markierten Rückkehr. Bei
der Kraftmessung reicht die E-Bedingung. Im breiten Modell sind
zusätzlich zwei [IN-Stellen vor Fehlerabschaltungen](step_third_fault.md)
abgedeckt. Die beiden folgenden CLI-Stellen bleiben dort offen.

Für die letzte Spalte muss in den verbleibenden drei Fällen
`0xe7a8` mit `0xe438`, `0xf08c` und `0x2b4f8` das Flag bei `0xe796`
frei sein. Die [Bedingungen zur rechtzeitigen Flagbildung](step_third_clock.md)
bleiben erforderlich. Ohne Vorgabe an die zwei früheren Dienste kann
der B vor IN jede PWM-Zeile haben. Als hinreichende Grenze für den
vorherigen TOP gilt daher **1.039** statt 930. Denn bis zur ersten
Öffnung genügen `837 + 1 + 196 + 4 = 1.038`. Ohne B unmittelbar vor IN
und ohne A, das die bisherige Rechnung ohnehin abdeckt, bleiben 312.
Die Untergrenze 932 aus einem [regulären inneren Schritt](step_prior_top.md)
allein reicht für 1.039 nicht aus.

## Wiederholen

Ab `research/task0032-ports` mit den [Referenzeingaben](../solo_auto.md#wiederholen)
und aktiven Assertions ausführen. Die [Gegenproben](step_motion_test.py)
prüfen beide Seiten der Alters- und TOP-Grenze, die drei IN/CLI-Paare
und den markierten Rückweg mit beiden TX-Preisen.

```sh
python3 -B joint/step_motion.py "$W/source" "$W/observer" "$W/2995.zip" "$W/1431.zip" \
    "$W/cache" "$W/pruefung.json" --jobs 5 --report "$W/alter.json"
```

Ein und fünf Prozesse lieferten den Bericht mit SHA-256
`306508646a6aa87415a54cea7652210055522db1efea41c6da712360ee2d05cd`.
Keine Aussage über die Häufigkeit der Fälle oder die physische
Abnahme. `releaseProof=False`.
