# X44 · Der Halt nach X8100 bei freier Bearbeitung von B33626

Der [Prüfer](wait_rxforkwide.py) erhält für N238 bis N243 bei 275 ms
**1.279, 1.779 und 1.863 Takte** bis zu den drei Lesungen. Der
[frühere Nachweis](wait_rxfork33626.md) brauchte dafür die Rückkehr
von X8100 zwischen 49.000 und 51.200 und das Ende des Haltens vor
51.840. Beide Beobachtungen entfallen. Auch die ältere Haltgrenze
59.520 folgt jetzt aus den übrigen Bedingungen.

Alle Zeiten zählen ab dem ersten Byteende bei C + 27.547.637 auf
Arduino #2995. Für die 132 Byteenden im festen Abstand 640 gelten
noch vier Bedingungen aus der Interruptaufzeichnung.

| Ereignis | Voraussetzung in Takten | Aufgezeichnet |
|---|---:|---:|
| Ende des Abschaltens nach X8093 | vor 26.240 | 25.270 |
| Flag für X8103 | ab 59.240 | 59.830 |
| Rückkehr von X8106 | bis 75.520 | 74.284 |
| Flag für X8108 | 81.887 bis 82.900 | 82.519 |

## Früheste Rückkehr von X8106 bei vorheriger Meldung

B33626 kann bei 51.941 fällig werden. Der unbeschnittene
Interruptgraph liefert von Auswahl bis RETI mindestens 232 Takte für
B, 245 über den bei Zählerstand 391 erforderlichen Schreibzugriff bei
`0xe2e4`, 80 für den Überlauf und 66 für RX. Die Untergrenze für RX
lässt sogar den kurzen Fehlerpfad zu. Eine spätere erfolgreiche
Entnahme wird hier also nicht vorausgesetzt.

Angenommen, B33626 wäre schon vor der Auswahl von X8100 beendet.
Diese Auswahl läge frühestens bei 52.186. Für jeden Aufruf bis
X8106 prüft der Timer1-Graph sechs aufeinanderfolgende offene
Befehlsgrenzen von `0x2d676` bis `0x2d688`. Jeder Pfad zur
TCNT1-Probe bei `0x2d694` durchläuft sie. Bis zur ersten Grenze
vergehen ab Auswahl bei X8100 mindestens 668 eigene Takte, bei
X8101 bis X8106 mindestens 556.

Sei t die bisherige Untergrenze für die Auswahl. Der Prüfer zählt
höchstens je ein Byteende und ein B-Flag strikt zwischen t und der
frühesten ersten Grenze. Dienste, die vor der tatsächlichen Auswahl
bereits ausgeführt wurden, verlängern den Anlauf ab t. Ein neu
eingetroffenes Byte erzwingt mindestens eine RX-Bedienung. Selbst
bei voller FIFO bleibt mindestens ein älteres Byte zu bedienen.
Für B schließen die Dienstgrenzen ein Zusammenfallen zweier
Fälligkeiten aus. Bleibt einer dieser Dienste offen, kann er an
einer freien Grenze vor der Probe eintreten. TX hat dabei Nachrang.
Selbst nach Verwerfen der ersten Grenze wegen eines möglichen
Pflichtbefehls bleiben fünf. Sind sie alle besetzt, genügen schon
5 × 61 = 305 Takte für die höchstens 232 + 66 = 298 angerechneten
Takte. Jede Unterbrechung zählt nur einmal, da nach RETI genau
ein Befehl ausgeführt werden darf, bevor wieder eine Auswahl
möglich ist.

| Aufruf | t | Zuschlag vor der Probe | Frühestes nächstes Flag bzw. letzte Rückkehr |
|---|---:|---:|---:|
| X8100 | 52.186 | 66 | 55.813 |
| X8101 | 55.813 | 298 | 59.582 |
| X8102 | 59.582 | 232 | 63.307 |
| X8103 | 63.307 | 66 | 66.888 |
| X8104 | 66.888 | 66 | 70.493 |
| X8105 | 70.493 | 66 | 74.121 |
| X8106 | 74.121 | 66 | 75.559 |

Die ersten sechs Zeilen verwenden den
[Anker plus Periode abzüglich vier](wait_rxforkmovetime.md),
die letzte 1.372 eigene Takte bis RETI. **75.559 liegt 39 Takte
über der zulässigen Rückkehr.** B33626 kann daher vor dem Eintritt
in X8100 noch keinen Vordergrunddienst ausgelöst haben.

## Welche zwei Timer1 beim Halten möglich sind

P sei die Auswahl des positiven A-Pulses innerhalb von X8100.
Die TCNT0-Probe geht dem Timer1-Anker voraus. Bis zur Bereitschaft
genügen 192 Takte. Ist A dann fällig, kann vor seiner Auswahl noch
ein nicht verschachtelter Dienst mit höchstens 495 Takten laufen.
Hinzu kommen sechs Takte Anschnitt und höchstens 240 eigene Takte
bis zur Öffnung im laufenden Timer1. Damit liegt das Flag von X8101
frühestens 2.881 − 4 − 192 − 495 − 6 − 240 = **1.944** Takte nach P.

Das Halten kann ab P + 2.553 eingreifen. Es endet spätestens bei
P + 2.616 + 1.248 + 168 = P + 4.032. Von X8101 bis zur Rückkehr
von X8106 vergehen mindestens 18.952 Takte. Das Halten ist damit
spätestens bei 75.520 − 18.952 − 1.944 + 4.032 = **58.656** beendet.

Für Rang null beträgt die Wartezeit bis zur letzten zulässigen
Auswahl 1.246 Takte. Bei Überlappung mit dem Halten liegt P vor
dem Byteende. X8102 ist bis zum Ende der Wartezeit ausgeschlossen,
denn 4.032 + 1.246 < 1.944 + 3.471. Bei zwei Timer1 bleiben nur
**X8100 als laufender und X8101 als neuer Aufruf**.

Bis zur Rückkehr von X8100 kann der Vordergrund die neue Meldung
nicht bearbeiten. Danach sind bei wartendem RX im kritischen Fall
nur der Halt und ein weiterer Timer0-Dienst vor RX möglich.
Damit reichen die höchstens drei Vordergrundöffnungen nach RETI
nicht bis zum Einstieg in die Temperatur- oder Druckverwaltung.
Der Prüfer kontrolliert im verknüpften Programm für beide Aufrufe
die offene Folge LDS, AND, BREQ, STS, CALL ab `0x70d4` bzw.
`0x9f5e` in sämtlichen erreichbaren Interruptzuständen.
Ein vor der Meldung gelesener Nullwert führt am Aufruf vorbei.

Mit zwei Timer1 genügen hier 558 eigene Takte der engen Kurve.
Mit höchstens einem Timer1 gilt die breite Kurve mit 587 Takten.
Der Prüfer setzt das Maximum ausschließlich für Rang null und
einen weiteren Timer0-Dienst ein. Das betrifft die Byteindizes
80 bis 82 und 86 bis 88 ab null. Einschließlich TX, Halt, B und
Lesung ergibt sich höchstens 84 + 168 + 349 + 587 + 33 = **1.221**.

## Richtungswechsel und Geltungsbereich

Die gleiche Rechnung ab 59.240 ergibt für X8104 bis X8107
frühestens 62.821, 66.426, 70.054 und 73.707. Die TCNT0-Probe
von X8107 benötigt mindestens 1.683 weitere Takte. Nach der
Richtungswahl liegen bis zum nächsten A-Flag mindestens 2.761
Takte. Damit kann dieser Folgedienst frühestens bei 78.151
eintreten. Bei Index 120 liegt die letzte Auswahl von Rang null
bei 78.046. Für die späten Fälle mit höchstens einem Timer1
bleiben die geschlossenen Intervalle 75.520 bis 81.886 sowie
83.772 bis 85.576.

Die [Vordergrundkurven](wait_rxcruisefg.md), das reguläre G1-Profil
bei belegtem Ring, die Heizbedingungen, das Bewegungsprofil und die
Dienstgrenzen bleiben Voraussetzungen. Für die beiden Timerwörter
am Schleifenkopf gelten die bisherigen Zählerepochen. Der Prüfer
gibt späteren Erneuerungen keinen Zeitgewinn. Die maximale
beobachtete Lesezeit beträgt 572 Takte. Die analytische Aussage
gilt für die angegebene feste Zeitlage. Andere UART-Phasen, die
Lücken zwischen den Folgen und die Hardwareabnahme bleiben
gesondert zu prüfen.

## Reproduktion

Ab `research/task0032-ports` mit dem Quellstand zu Arduino #2995,
Originalarchiv, Empfangsspur und den beiden früheren Schnitten
27.544.678 und 27.547.078 samt Speicherabbildern.

```sh
python3 -B -m unittest joint.wait_rxforkwide_test joint.wait_rxfork33626_test
python3 -B -m joint.wait_rxforkwide source arduino2995.zip observe4 snapfg30c
```

Der Lauf prüft 1.200 Timer1-Fälle. SHA-256 der Standardausgabe
`WAIT_RXFORKWIDE` einschließlich LF ist
`9019ab4bca668ac7d4134c1a196189d5fa1bde56cdf3b61d4cbd1a3ff41567e5`.
