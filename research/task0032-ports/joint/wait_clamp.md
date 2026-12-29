# X44 · Welche Gutschriften vor dem Z-Puls TOP 3.000 zulassen

**Nach einem weiteren negativen Z-Puls seit dem vorletzten X-Anker
dürfen beim Vergleich 16 höchstens 45.016 Takte gutgeschrieben sein.**
Je niedriger die Stufe, desto enger ist die Grenze. Ohne weiteren
Puls lässt das betrachtete stehende X-Ende schon zu viel Zeit
verstreichen. Der [Exaktfall mit 48.016](wait_cadence.md) braucht
diese zusätzliche Zeitrechnung nicht.

Der [Prüfer](wait_clamp.py) leitet die dort noch angenommenen
Schranken für die beiden letzten TCNT1-Proben aus den Kosten des
Wartewegs und der möglichen Einschübe ab. Er setzt keinen bestimmten
E-Pulszeitpunkt, keinen ACK-Inhalt und keine feste Sendephase voraus.

## Geltungsbereich

Null ist der Aufruf der [Heizfunktion](wait_prior.md). Die erste
Warteausführung liegt bei Vergleich 15 (−5.962) oder 16 (−2.961).
Die betrachtete Folge braucht bis einschließlich 16 jeweils einen
pulsfreien Aufruf mit TOP 3.000. Vergleich 17 trifft bei +40.
Ziel der Rechnung ist eine notwendige Bedingung für diese Folge.

* Es gelten die [Bedingungen der Z-Uhr](wait_cadence.md), die
  [Timer1-Auswahlregeln](wait_zbound.md) und die dort vorbereiteten
  Queue-, Motor- und Freigabewege. Jede betrachtete Warteausführung
  sieht bewegliche negative Korrektur mit Betrag über 320, keine
  fremde Zieländerung im Aufruf, keinen Sollrest und keine
  übersprungene Gutschrift. Der alte TOP-Wert am ersten Treffer
  beträgt mindestens 1.000. Der Zähler läuft mit einem Takt je
  CPU-Takt. Die Abschlusstests werden unten begründet.
* Am ersten betrachteten Treffer läuft oder wartet kein alter Timer1,
  COMPB oder Überlauf. Nur Timer1 erlaubt Einschübe und sperrt sich
  selbst. Er hat Vorrang vor A (COMPA), B (COMPB), Überlauf, RX und
  TX. Keine weiteren Quellen. Die Einschübe erhalten SREG, Register,
  Stack und die übrigen noch benötigten Eingaben. Die gelesenen Bits
  OCIE0A und OCF0A dürfen alle drei geprüften Kombinationen liefern.
* [Autonomes A](../advance/spacing.md) bei I = 36 kostet höchstens
  231 Takte. Nach jedem hier berechneten A müssen bis zur nächsten
  A-Auswahl mindestens 2.321 Takte ab RETI vergehen. Das gilt auch
  für einen angeschnittenen Dienst. Kein erneutes Scharfschalten,
  kein kürzerer Rest zwischen den Auswahlen.
* Das [warme Raster](wait_supply.md) hat B-Flags bei −5.376 und
  −1.280, jeweils 4.096 Takte auseinander. Nach dem ersten und vor
  dem zweiten B stehen Heizzähler und ADC-Probenzähler auf zwölf
  und sechs. Für beide Dienste gelten die Kostenannahmen aus
  [Dienstzählung](wait_counts.md) und [Zeichenvergleich](wait_shifts.md)
  mit höchstens 423 Takten für B. Der nächste Überlauf liegt bei
  +2.752. RX und TX erhalten jeweils bis zu 84 Takte. Die Kosten
  enthalten Eintritt und RETI. Die Dienstpreise sind Voraussetzungen
  für alle vier Bilder, die Ausführungsprüfung unten betrifft Timer1.
* Im Vordergrund ist auch nach RETI die nächste freie Auswahl nach
  höchstens 381 eigenen Takten möglich. Unten folgt zusätzlich eine
  Rechnung für 410. Ein angeschnittener fremder Dienst zählt ganz.

## Eigene Takte im verknüpften Programm

B₁₆ ist die gespeicherte Z-Zeitbasis nach der Gutschrift bei 16,
K das Intervall der aktiven Stufe. Bei B₁₆ unter 3.001 ist
B₁₆ ≤ K − 3.000 schon beim kleinsten K = 6.002 erfüllt.
Andernfalls hat auch ein vorausgehender pulsfreier Vergleich 15
mit TOP 3.000 eine nichtnegative Zeitbasis. Bei Sättigung ist die
Gutschrift ohnehin größer als jedes K.

Für die drei E-Pfade sei d = −2, 0 oder +2 nach der
[Öffnungstabelle](wait_zbound.md). Bei gleicher negativer Richtung
sei s = 1, beim Richtungsneustart s = 0. Ist die Frist bei der
zweiten Probe schon erreicht, sei f = 1, sonst f = 0.

| Stelle | Eigene Takte ab Timer1-Auswahl | Höchstens |
|---|---:|---:|
| Vorläufige TOP 61.000 bei regulärer Gutschrift | 160 | 160 |
| Erste Z-Probe bei `0x31128` | 290 + d | 292 |
| Letzte Öffnung bei `0xec26` | 432 + d + 3s | 437 |
| Fristprobe bei `0x31008` | 753 + d + 3s | 758 |
| Letzte Probe bei `0xe83c` | 928 + d + 6s + 7f | 943 |

Selbst eine neu sättigende Gutschrift braucht bis zur vorläufigen
TOP nur 163 eigene Takte. Vor der ersten Öffnung reicht daher
231 + 410 + 163 + 4 = 808 < 1.000. Ein wiederholter Treffer unter
der alten TOP scheidet aus. Bis zur ersten Z-Probe gibt es
höchstens sechs Öffnungen. Selbst sechs Dienste zum höchsten Preis
423 und ein Anschnitt reichen unter 61.000 für keinen neuen Treffer.
Bei einem Alter ab 51.017 ist daher jede Stufe fällig, auch nach
Ruherücksetzung oder Sättigung.

Ohne Puls bleibt das Alter an der ersten Probe positiv und kleiner
als 51.017. Die erste Stufenwahl bei `0x28404` kostet bei gleicher
Richtung drei weitere Takte. Das verschiebt genau die letzten fünf
Öffnungen. Bis zur zweiten Stufenwahl bleiben selbst mit elf
Einschüben zu je 423 Takten Alter, Vorzeichen und Sättigung im
gleichen Bereich unter der Ruhegrenze 102.034. Der Bremsweg für
höchstens 15 Restschritte entfällt beide Male. Beim Vergleich
`0x3108c` kostet der Rückfall auf die Probe plus eins sieben
zusätzliche Takte. Die beiden Entscheidungen für das Minimum bei
`0xe836` und das Maximum bei `0xe84c` brauchen jeweils mit und
ohne das nachfolgende MOVW gleich lange.

Nach der letzten Probe bleiben [höchstens 113 Takte](wait_deadline.md)
bis RETI. Die Anhebung um 128 lässt selbst mit vier Takten
Zählerreserve beide Abschlusstests frei. Der gesperrte Schluss ab
der letzten Öffnung hat höchstens 943 + 113 − 437 = **619** Takte.
Das Maximum ergibt sich auch direkt durch Subtraktion der Formeln
für jede Zeile der drei E-Pfade.

## Keine wiederholte Auswahl von A oder B im selben Timer1

Bis zur ersten Wiederholung sind höchstens ein Anschnitt und elf
Öffnungen zu bezahlen. Werden ein A, ein B und alle übrigen
Positionen zum seriellen Höchstpreis berechnet, kommen zusammen
höchstens **381 + 231 + 423 + 10 × 84 = 1.875** Takte hinzu.

Selbst einschließlich des letzten Einschubs reichen 437 + 1.875 =
**2.312** Takte ab Treffer nicht für ein zweites A. Auch ein
angeschnittenes A kann frühestens am Treffer zurückkehren. Ein
zweites B-Flag sowie der nächste Überlauf liegen bei beiden Aufrufen
später. Diese Rechnung gilt zunächst beim ersten Wartevergleich.

Falls 15 vorangeht, muss sein B bis 16 erledigt sein. Gewinnt B in
Timer1, ist es spätestens bei −5.962 + 2.312 vorbei. Andernfalls
liegt die vorletzte Öffnung P spätestens am Flag bei −5.376.
Ein bereits früher fälliges B könnte nur A unterliegen. An der
letzten Öffnung einen eigenen Takt danach kann A noch nicht erneut
gewinnen. Bei RETI ist B selbst auf dem kürzesten Weg fällig.

| Von P bis B oder dem zweiten A | Rechnung | Takte |
|---|---|---:|
| A an einer der letzten beiden Öffnungen | 1 + 231 + 84 + 619 + 381 | 1.316 |
| A erst im Vordergrund oder gar nicht | 1 + 2 × 84 + 619 + 2 × 381 + 231 | 1.781 |

Beide Werte bleiben unter 2.321. Damit endet B bis
−5.376 + 1.781 + 423 = **−3.172**. Timer1 selbst endet bis
−5.962 + 943 + 113 + 1.875 = **−3.031**. Somit gilt die
Rechnung beim Vergleich 16 auch nach einem Vergleich 15.

## Schranken für die Zählerproben

| Größte Vordergrundlücke | Verzögerung | Erste Probe | Fristprobe | Letzte Probe | RETI ab Treffer |
|---:|---:|---:|---:|---:|---:|
| 381 | 1.875 | 2.171 | 2.637 | 2.822 | 2.931 |
| 410 | 1.904 | 2.200 | 2.666 | 2.851 | 2.960 |

Alle drei Proben enthalten vier Takte Reserve. Für die zweite
Zeile genügt die Zeit bis **vor** einer ersten Wiederholung.
Dafür stehen höchstens zehn vorherige Öffnungen und der Anschnitt
zur Verfügung. Es bleiben 437 + 1.904 − 84 = 2.257 < 2.321.
Die volle Zeit bis zum Ende der Einschübe ist 2.341. Der alte
B-Dienst endet spätestens bei −3.114. Auch diese Rechnung bringt
Timer1 bei 16 vor null unter.

Die Fristprobe bleibt unter 2.999 und die letzte Probe unter
2.872. Der Rückfall auf die Fristprobe plus eins und die Anhebung
um 128 liefern daher beide weniger als 3.000. Für TOP 3.000 bleibt
nur **K − B₁₆ ≥ 3.000**. K ist (Stufe + 2) × 3.001.

| Stufe höchstens | K höchstens | B₁₆ höchstens |
|---|---:|---:|
| 15 | 51.017 | 48.017 |
| 14 | 48.016 | 45.016 |
| 13 | 45.015 | 42.015 |
| 0 | 6.002 | 3.002 |

Ohne Z-Flanke seit dem vorletzten X-Anker liefert die
[Gutschriftenrechnung](wait_cadence.md) auch mit 321 Takten alter
Schuld mindestens 48.018. Mit einer weiteren Flanke und dem dort
begrenzten Zielabfall bleibt höchstens Stufe 14. Kleinere
Zeitbasen, andere Besitzer oder stärkere Zieländerungen bleiben
offen. Die Rechnung liefert keine Druckhistorie.

## Nachprüfung

Mit aktiven Assertions und den [Referenzeingaben](../solo_auto.md#wiederholen)
ab `research/task0032-ports` ausführen.

```sh
python3 -B -m unittest joint.wait_clamp_test
python3 -B joint/wait_clamp.py "$W/source" "$W/2995.zip" "$W/1431.zip" "$W/3000.zip" "$W/1436.zip"
```

Der Lauf führt je Bild 1.446 vorbereitete Timer1-Aufrufe aus.
Für alle 15 negativen Folgestufen und den Neustart prüft er beide
Rückstände 322 und 400 mit allen drei E-Pfaden. Darunter sind 960
künftige Fristen, 384 Rückfälle und 96 Pulse genau an der ersten
Schwelle. Sechs weitere Pulsfälle prüfen Sättigung. Künstliche
Zählerversätze am Eintritt oder erst nach der ersten Probe testen
die Vergleiche getrennt, einschließlich 2.871, 2.872 und 2.873
an der letzten Probe. Sie stellen keine ausgeführten Fremddienste
dar. Die [Tests](wait_clamp_test.py) prüfen Belegungen, Übergabe,
Grenzwerte und Stufen separat.

Die vier Berichte und 729 abgerufenen Befehlsadressen stimmen
überein. SHA-256 der sortierten JSON-Zeile mit LF ist
`ed86b15662dc108c5c8f3d0fc5a3423606344fdcdbfaf7b999120d19e4a1d4fe`.

`conditional=True`, `prepared=True`, `runHistory=False`,
`physicalAcceptance=False`, `releaseProof=False`.
