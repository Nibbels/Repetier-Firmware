# X44 · Leere Queue und ein früher E-Puls bei Heizfreigabe

**Bei Kanal 0 und bisher ausgeschalteter Bettanforderung bleibt
das erste Byte im FIFO-Modell für sämtliche TX-Positionen lesbar.**
Das gilt bei einer noch offenen Z-Korrektur im Leerlauf unter den
folgenden Bedingungen. Am Paar `0xec26 × 0xe438` genügen bis zur
ersten Lesung 1.311 Takte. Der früheste vierte Start liegt bei
1.313. Die strengere Frist vor Abschluss des dritten Bytes gilt
bei der längsten TX-Variante erst ab x = 32.

## Voraussetzungen

Es gelten die [Leerlaufbedingungen](wait_vacant.md) mit intakter
Z-Zeitbasis, freien Endtests, Motor bereit, Vorhalt null und
Termin in der Zukunft. Die Queue ist leer, der aktive Zeiger null,
die Kompensation aktiv und der Rest nach der Z-Probe ungleich null.
Der reguläre Weg ergibt TOP 3.000 vor einer möglichen Verkürzung.
Bei Auswahl von TX sind TCNT1 ≤ 1.523 und Z-Basis + TCNT1 ≤ 4.525.
Die alte Rückkehr, der Termin und der nächste Timer1 ab 1.473
unterliegen denselben Voraussetzungen wie dort.

Der Empfänger beginnt leer. x liegt zwischen eins und der TX-Dauer,
Byteabschlüsse folgen frühestens nach 640 Takten. Die 10.196
gemeinsamen Timer0-Phasen halten COMPB und Überlauf bis 1.532 fern.
Höchstens ein COMPA mit 231 Takten darf bis zur ersten RX-Lücke
gewinnen. I = 36, keine Neufreigabe in der Folge. Die [Heizprobe](wait_grant.md)
bleibt frei. Es gelten die Register- und Speicherbedingungen der
[positiven Heizfreigabe](grant_clock.md), insbesondere ein gültiger
Vergleich ohne Ablauf und die bisherige Abgrenzung des Fehlerzweigs
bei `0xdc16`. Es geht um den Hotend-Kanal der X44-Variante.

## Zwei kürzere Zeitabschnitte

Der [Prüfer](wait_hotonly.py) setzt für den Kanalwert null die
beiden tatsächlich erreichten Sprungziele in der Funktion zur
Fristprüfung und beim Schreiben von OCR3A. Der Parameter kommt
bei `0xe404` in r17. Die beiden Aufrufe bei `0xe516` und `0xe538`
übergeben ihn in r24. Beim ersten gilt die Übernahme ab `0xe4c6`,
beim zweiten die direkte Kopie vor dem Aufruf. Bei Bettanforderung
null entfällt zudem der Bettzweig bei `0xdbfa`. Für eine bisher
inaktive Hotend-Anforderung dürfen auch der Test bei `0xdbd8` und
die beiden Tests von r9 nach dem Lesen von `requestedDuty[0]`
festgelegt werden. Der erfolgreiche Weg bis `0xe414` schließt den
Sprung nach der SREG-Wiederherstellung ein.

| Alte Hotend-Anforderung | Bett beliebig | Bett aus |
|---|---:|---:|
| Beliebig | 381 | 368 |
| Null | 334 | 321 |

Der [vorbereitete Regler](wait_prior.md) erreicht 368 tatsächlich.
Der Graph lässt die ADC-Belegung und die spätere Reservierungsprüfung
frei. Ohne jede der zusätzlichen Kanalbedingungen liefert dieselbe
Rechnung 394. Die frühere 392 verwendet zusätzliche Voraussetzungen.

Beim alten Timer1 ist die Zeit seit der letzten Z-Flanke an der
Terminprobe höchstens 4.525 + 84 + 610 + 4. Der Neustart bei
102.034 entfällt, auch falls die Zeitbasis nach einer Flanke
negativ war. Im Graphen ist damit bei `0x28410` der kürzere Weg
zulässig. Beträgt der Rest mindestens 16, entfällt zusätzlich die
Bremsrechnung bei `0x2842e`.

| Weg | Ziel null | Rest positiv | Rest negativ |
|---|---:|---:|---:|
| Leere Queue, Leerlauf | 570 | 587 | 593 |
| Leerlauf, Betrag ab 16 | 563 | 580 | 586 |
| Tatsächliches Z-Warten, Betrag ab 16 | entfällt | 605 | 611 |

Die dritte Zeile nutzt den [Warteweg](wait_early.md) mit unveränderter
Richtung bei beiden Grenztests, Ziel ungleich null und derselben
gespeicherten Korrektur. Dafür ist der Rückweg ab `0xecd6` nach
`0xecda` maßgeblich. Die Belegung wird dort nicht abgefragt.
Die Rechnung unten verwendet diesen Fall nur bei zuvor inaktivem
Hotend. Die Verlustkontrolle mit aktiver Anforderung bleibt erhalten.

## Lesung und Reserve

Ab TX bis zur ersten Lesung genügen TX + alter Rest + Heizweg +
231 für den Puls + 2 für POP + 33 für RX. Die dritte RX-Auswahl
kostet gegenüber der ersten höchstens weitere 168 Takte, wenn
der Puls bereits vollständig eingerechnet ist. Sie liegt in allen
angegebenen Fällen vor 1.473. Die [Tests](wait_hotonly_test.py)
variieren auch die Position des Pulses zwischen den Lesungen.

| Bedingungen bei Kanal 0 | TX | RX1 bis | Streng ab x | FIFO ab x |
|---|---:|---:|---:|---:|
| Leerlauf, Bett aus | 74 | 1.301 | 22 | 1 |
| Leerlauf, Bett aus | 84 | 1.311 | 32 | 1 |
| Leerlauf, Bett beliebig | 84 | 1.324 | 45 | 13 |
| Leerlauf, Betrag ab 16, Bett beliebig | 74 | 1.307 | 28 | 1 |
| Leerlauf, Hotend zuvor aus, Bett beliebig | 84 | 1.277 | 1 | 1 |
| Z-Warten, beide zuvor aus | 74 | 1.272 | 1 | 1 |
| Z-Warten, Hotend zuvor aus, Bett beliebig | 84 | 1.295 | 16 | 1 |

Ab x = 1 gilt die FIFO-Grenze in der ersten Zeile mit zwölf Takten
Reserve und in der zweiten mit zwei. Ein fehlender Nachweis bei
kleinerem x in anderen Zeilen sagt nichts über einen wirklichen
Verlust aus. Die Rechnung endet an der ersten RX-Lücke.

Mit [gebundenen Eingaben](../solo_auto.md#wiederholen) und aktiven
Assertions ab `research/task0032-ports` ausführen.

```sh
python3 -B -m unittest joint.wait_hotonly_test
python3 -B joint/wait_hotonly.py "$W/source" "$W/2995.zip" "$W/1431.zip" "$W/3000.zip" "$W/1436.zip"
```

Die vier Programme stimmen an 8.679 IRQ- und 2.128 Regleradressen
überein. SHA-256 der sortierten JSON-Zeile mit LF
`42fb6887d9043ab4f364be67929f174916eb00b9ca3f021ac62df21ac9888c7e`.

`conditional=True`, `firstGapOnly=True`, `runHistory=False`,
`physicalAcceptance=False`, `releaseProof=False`.
