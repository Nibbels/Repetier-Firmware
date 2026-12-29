# X44 · Erster TX bei zunächst belegtem UART-Senderegister

Ist UDRIE0 schon an der ersten Öffnung `0xe7a4` gesetzt und wird UDRE0
**spätestens 462 CPU-Takte danach** sichtbar, entfallen für den ersten TX
alle offenen Paare bei `0xe802`, `0xe8f4` und `0xe8f6`. Im
[Ausgangsmodell](../solo_auto.md) betrifft das bei TX bis 84 breit 62
und bei fortgesetzter Fahrt 50 Paare. Die Mengen können sich mit anderen
Prüfungen überschneiden. Der [Prüfer](late.py) zählt nur die im jeweiligen
Eingang noch enthaltenen Paare und Phasen.

Es gelten die Betriebsbedingungen der [TX-Eintrittsprüfung](txready.md)
für die Bewegung, die E-Uhr mit I = 36, das PWM-Raster, die warmen
Dienstzeiten und den nominalen Empfangsabstand von 640 Takten.
Die erste Zeile lässt bereits wartende Dienste zu. Die beiden weiteren
Zeilen erfordern bei `0xe7a4` freie Flags von COMPB und Überlauf sowie
keinen RX-Rückstand. Ab der betrachteten TX-Auswahl gelten weiter die
Voraussetzungen der [ersten RX-Folge](../solo_tx_print.md).

| UDRE0 sichtbar bis Takt ab 0xe7a4 | Zusätzlich erledigte Stellen |
|---:|---|
| 462 | 0xe802, 0xe8f4, 0xe8f6 |
| 166 | 0x2ca4e |
| 145 | 0x31478, 0x3147c |

## Wo die 640 Takte beginnen

UDRE0 bezeichnet das freie UART-Datenregister. Es kann bereits frei sein,
während das Schieberegister noch sendet. Für die Rechnung zählt der erste
Zeitpunkt, an dem die CPU den freigegebenen TX auswählen kann. Solange
der Vordergrund unterbrochen ist, bleibt das Angebot bis zur Auswahl
bestehen. Der Aufruf darf zuvor keinen TX bedient haben.

Die einzige direkte Schreibstelle für UDR0 ist `0x29f3c` in Vektor 26.
Sie liegt 34 Takte nach Beginn der ersten Vektoranweisung bei
`0x29ef0`. Mit acht Takten für Eintritt und Sprung sind es die
[bekannten 42](../solo_tx_prices.md). Ab Ende des Schreibens bleiben
mindestens 32 Takte bis einschließlich RETI. Der neue Timer1 braucht vom
ersten Vektorbefehl bis `0xe7a4` mindestens 118 eigene Takte. Für diese
Untergrenze bleiben sein Eintritt und der wiederaufgenommene Befehl frei.

| Annahme zur erneuten Sichtbarkeit von UDRE0 | Spätestens ab 0xe7a4 | Genügt für 462 |
|---|---:|---|
| Innerhalb 640 Takten ab 0xe7a4 | 640 | nein |
| Innerhalb 640 Takten ab Ende der früheren UDR0-Schreibung | 640 − 32 − 118 = 490 | nein |
| Dasselbe bei tatsächlicher Fortschreibung des Z-Alters über 0xe6c2 | 640 − 32 − 157 = 451 | ja |
| Innerhalb 640 Takten ab erster Anweisung des früheren nichtleeren TX | 640 − 34 − 32 − 118 = 456 | ja |

Die letzte Zeile ist eine gesonderte zeitliche Bedingung, etwa bei schon
laufendem Zeichen und Übergabe des wartenden Bytes bis zum nächsten
Zeichenbeginn im nominalen Drahtmodell. Die 640 Takte ab Schreibende
allein belegen sie nicht. Die Grenzen für 166 und 145 erfordern weitere
Zeitinformation.

Nach abgeschlossener UART-Initialisierung darf es keine fremden
Registerzugriffe oder Neustarts geben. Das Wiedereinschalten bei
`0x2a040` oder `0x2a0c8` setzt ausschließlich UDRIE0. Es kann mit
leerem Datenregister erfolgen. Ein volles Register setzt dagegen eine
frühere Schreibung durch den TX-Dienst voraus. Nur der Dienst bei freiem
UDR0 und leerem Ring löscht UDRIE0. Im laufenden Betrieb ist daher
„UDRIE0 aus und Datenregister voll“ unerreichbar. Erst eine erneute
Auswahl von TX nach dem Einschalten kann das Register wieder füllen.

## Vor dem langen Timer1-Ausgang

Die Prüfung verfolgt im Befehlsgraphen jeden Aufrufkontext separat.
Fünf Ladestellen geben im unmittelbaren Rückweg nach `0xe8d0` zwingend
1.000, 1.280 oder 2.000 zurück. Die bei `0x2cf0c` geladene 1.000 im
verschachtelten Aufruf über `0x2d046` bleibt enthalten, weil der Aufrufer
noch addiert. Die Nullrückgabe bei `0x2ccb4` erzwingt nur beim Rückweg
nach `0x2d9c0` den Ausgang über `0x2d23a`. Der kurze Zweig bei
`0xe8f4` kann weiterhin einen TX enthalten. Für ihn besteht die erneute
RX-Rechnung mit einer Auswahl vor dem alten RETI und höchstens 109
eigenen Takten an allen betrachteten Paaren.

Auf den übrigen Wegen liegen vor `0xe8f4` mindestens 487 eigene
Timer1-Takte. Ohne die beiden Einschränkungen wären es 155, mit den fünf
Ladestellen allein 437. Die achte vorangehende garantierte Öffnung
liegt frühestens bei 479, die fünfzehnte frühestens bei 462. Bis zur
Verzweigung sind es von dort höchstens 25 eigene Takte. In diesem
Abschnitt gibt es keine E-Neufreigabe.

In diesen 15 Öffnungen können höchstens 14 vorrangige Dienste laufen.
Dazu zählen zwei A, je ein anstehender und ein neuer B und Überlauf
sowie höchstens drei ältere und fünf neue RX. Die Summe

`25 + 2 × 233 + 2 × 850 + 2 × 87 + 8 × 82 = 3.021`

bleibt unter 3.200 für das sechste neue Byte, 4.096 für einen zweiten
neuen B, 16.384 für einen zweiten neuen Überlauf und 4.940 für den
dritten A. Dieselbe Rechnung gilt mit 58 eigenen Takten bei drei
Aufrufkontexten von `0x2ca4e`. Die fünfzehnte vorherige Öffnung liegt
dort frühestens bei 252, 283 bzw. 285 Takten.

Im vierten Kontext von `0x2ca4e` genügen bei den freien Startflags
acht Öffnungen ab Takt 166. Für den gesamten Zugang ergeben sich
höchstens 988 eigene Takte. Mit 233 für A, gemeinsam 850 für B und
Überlauf und vier RX sind es 2.399, also vor dem zweiten A und fünften
RX. Bei `0x31478` und `0x3147c` sind es mindestens zehn Öffnungen ab
Takt 145. Bis dorthin passen in höchstens 1.124 eigene Takte zuzüglich
zweier A, eines B, eines Überlaufs und fünf RX höchstens neun Dienste.

## Timer3 vor dem ersten Angebot

Wo 15 Öffnungen zählen, ist TX spätestens an der ersten davon bereit.
Die Timer3-Vektoren 32 und 33 haben geringeren Vorrang. Ein früherer
Dienst endet vor dieser Öffnung. Bereits anstehende B, Überläufe und
RX sind in den 14 möglichen Verdrängungen enthalten.

Bei acht oder zehn Öffnungen kann vor dem ersten Angebot ein
Timer3-Dienst dazwischenliegen. Dann beginnt die Rechnung bei der
letzten solchen Auswahl. Dort sind B, Überlauf und RX frei, sonst hätten
sie Vorrang gehabt. Bis zum Ende des laufenden Dienstes kommen zu den
obigen Obergrenzen höchstens [111 Takte](../solo_timer_carry.md) hinzu.
Auch die erste nachfolgende A-Auswahl verschiebt sich mindestens um die
tatsächliche Dauer dieses Dienstes. Bei acht Öffnungen bleibt daher
für einen zweiten A nur das Fenster von höchstens 2.399 Takten ab Ende
des Dienstes. Ab seiner Auswahl sind es höchstens 2.510 Takte bis zur
achten Öffnung. Das fünfte neue RX kann frühestens bei 2.561 enden.
Bei zehn Öffnungen ergeben sich 3.048 Takte bis zur zehnten Öffnung,
vor dem sechsten neuen RX bei 3.201.

## Wiederholung

Im gleichen Verzeichnis und mit denselben Python-Abhängigkeiten wie
[txready.py](txready.py). Der Einzellauf verwendet den geprüften
`.rx`-Zwischenstand vor weiteren Verfeinerungen. Der gemeinsame Lauf
wertet die jeweils verbliebenen Masken aus.

```sh
python3 -B -m unittest joint.late_test
python3 -B joint/late.py "$SOURCE" "$ARDUINO" "$CHECKPOINT"
```

Alle Ergebnisse sind bedingt. Ein späterer TX desselben Timer1 und
andere Drahtzeiten bleiben gesondert zu prüfen. `releaseProof=False`.
