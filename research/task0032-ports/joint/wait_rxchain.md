# X44 · Rückstau von G28 bis zum letzten V2-Paket

**Ein einziges Vorgängerbyte reicht in den vier geprüften Verläufen,
um jedes UDR-Alter auf höchstens 957 Takte zu begrenzen.** Zwei
Vorgänger ergeben 948. Das gilt bei beliebigen Byteenden mit mindestens
640 Takten Abstand, sofern sie in den jeweiligen
[Entscheidungsintervallen](wait_rxwindow.md) liegen und die Hostbedingungen
einhalten. Eine andere Vektorfolge ist dadurch nicht geprüft.

Die [Auswertung](wait_rxchain.py) vergleicht die vier vollständigen
Fahrten auf [Arduino #2995 und #3000](wait_rxbuild.md). Alle 22.936
Intervalle je Programm sind gleich. Das gemeinsame Präfix ist in jeder
Fahrt enthalten. Die Grenzen gelten über Befehlsaufrufe, Heizdienste,
Anzeige, Timer1 und Rückkehr zur Hauptschleife hinweg.

## Die eine zu breite Einzelbetrachtung

Für Byte i bezeichne L die erste erlaubte Ankunft und H die beobachtete
RX-Auswahl. Die späteste Lesung im gleichen Ablauf liegt bei H + 33.
Nimmt man nur dieses Byte, ist die Differenz H + 33 − L beim 58. Zeichen
des zweiten ASCII-Blocks zu groß. Die Takte beziehen sich auf das
erste Ende dieses Blocks.

| Zeichen ab eins | L | Ende der Referenz | H | UDR0 |
|---|---:|---:|---:|---:|
| 57 | 35.636 | 35.840 | 36.115 | 36.148 |
| 58 | 35.636 | 36.480 | 36.930 | 36.963 |

Die isolierten 1.327 Takte würden beide Eingangsbytes am Anfang
desselben Intervalls erlauben. Das zweite kann frühestens bei
35.636 + 640 = 36.276 enden. Damit bleiben höchstens **687 Takte**
bis zur Lesung. Auf der ursprünglichen Zeitachse waren es 483.
Die Gleichheit der unteren Grenzen entsteht, weil zwischen den
beiden RX-Auswahlen keine garantiert freie Stelle für einen weiteren
Empfang lag. Der neue Timer1 wird bei 36.131 fällig. COMPB und der
Überlauf werden vor dem zweiten RX bedient.

Allgemein ersetzt der Prüfer L(i) durch das Maximum von L(i−j) + 640 j
für j von null bis zur gewählten Tiefe und i−j ≥ 0. Die Obergrenzen
für die ganze Fahrt benötigen dabei noch keine absolute Freigabezeit.
Die einzigen überlangen Einzelintervalle liegen bei Index 61 ab null.
Mit einem Vorgänger liegt das Maximum bei Index 2.742, mit zwei bei 47.
Die Rechnung benutzt die Auswahlzeiten und die vorangehenden negativen
Entscheidungen. Die noch zu prüfende tatsächliche Lesefrist ist keine
Voraussetzung für die Altersgrenze.

## Hostfenster und Pausen

Der Prüfer rekonstruiert die 68 ASCII- und 5.666 Binärbytes, die fünf
Startkredite und danach jede Freigabe aus der LF-Zeit des zugehörigen
ACK. Der erste Zeichenabschluss des nächsten Pakets liegt mindestens
1.280 Takte nach diesem LF. Für N238 kommt die gewählte Pause nach dem
späteren von Leitungsende und Kreditfreigabe hinzu. Bei weiteren
Wartezeiten darf kein Zeichen früher als im Referenzlauf enden.
Die zweite Spalte zählt Positionen mit mindestens einer zulässigen
Verzögerung. Sie sind über die Mindestabstände voneinander abhängig.

| Pause vor N238 | Veränderliche Byteenden | Betroffene V2-Pakete | Lesungen mit weiterem Byte | Zusätzlich früher möglich |
|---|---:|---:|---:|---:|
| 0 ms | 399 | 160 | 16 | 10 |
| 200 ms | 399 | 155 | 16 | 14 |
| 275 ms | 365 | 146 | 14 | 13 |
| 500 ms | 377 | 149 | 14 | 11 |

Die vierte Spalte zählt Gleichstände mit. Die letzte Spalte variiert
zusätzlich die Wartezeit ab den drei Schleifenmarken und vor N238.
Dabei bleiben die 640 Takte für ein Zeichen und der Kreditabstand
erhalten. Die größte Breite eines zulässigen Intervalls beträgt 453
Takte. In jedem der 259 Pakete liegt mindestens eine sofortige
RX-Auswahl. Eine ganze Paketverschiebung nach hinten erzwingt deshalb
die Prüfung eines neuen Verlaufs.

Die Höhen dieser Obergrenzen gelten für die Empfangsfrage.
Zusätzliche Pausen innerhalb eines Pakets erfüllen nicht automatisch
die [Bedingungen der Transportprüfung](wait_activehistory.md). Die
[verschobenen ASCII-Starts](wait_rxshift.md) sind getrennte Versuche.

## Wiederholung

Nach [beiden Programmläufen](wait_rxbuild.md) ab
`research/task0032-ports`. RUN enthält die vier Referenzspuren
`pause-*.json`. Die beiden Ausgaben sind getrennt erzeugt.

```sh
python3 -B -m unittest joint.wait_rxchain_test
python3 -B joint/wait_rxchain.py "$RUN" "$OUT2995" "$OUT3000" | sha256sum
```

SHA-256 der Ergebniszeile mit LF
`3530f144ab77593f096e9d7cc3e04323fa9409f7b5409e3b5752e81afb42eef2`.
Keine Freigabe für echte Hardware.
