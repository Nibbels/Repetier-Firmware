# X44 · Die Sendephase bei gleichgerichteter Z-Korrektur

**Die bisherige Phase s = −486 trifft die falsche Öffnung.**
Beginnt der Timer1 bei +40 mit einer negativen Z-Folgestufe,
gewinnt der zweite TX bei +794 an `0xec20`. Der E-Pulsdienst
und der nächste RX passen dann noch in denselben Timer1. Byte
zwei wird bei +1.134 gelesen. Für die letzte Öffnung bei
`0xec26` wäre bei sonst gleicher Belegung s = **−483** nötig.
Der veränderte Timer1 davor lässt frühestens **−480** zu.

Der [Prüfer](wait_phaselevel.py) trennt die beiden Timer1-Aufrufe.
Beim geänderten Vorlauf erreicht der Prozessor genau am COMPB-Flag
eine freie Auswahl. Das bisherige Timermodell lehnt das gleichzeitige
Setzen und Löschen desselben Bits ab. Der zweite Aufruf beginnt
deshalb als eigene Gegenprobe mit der alten Sendephase. Aus den
beiden Teilen lässt sich kein durchgehender veränderter Lauf ableiten.

## Zeitbasis und Stufen

Es gelten die [Vorbereitung des Originals](wait_prior.md) und die
[Bedingungen für TOP 3.000](wait_clamp.md). Bezugspunkt null bleibt
der Heizaufruf des Originals. Timer1 trifft bei −2.961 und +40.
Ziel −400, angewandte Korrektur null, Schwelle 320, bereiter Motor
und belegte Queue bleiben erhalten. Die erste untersuchte
Z-Warteausführung ist Vergleich 16. B₁₆ bezeichnet die Zeitbasis
nach seiner Gutschrift. Die negative Stufe l von 0 bis 14 wird als
128 + l gespeichert. K = (l + 2) × 3.001.

| Probe | Vergleich 16 im Original | Vergleich 16 gleichgerichtet | Vergleich 17 gleichgerichtet, PL1 schon negativ |
|---|---:|---:|---:|
| Schrittprüfung bei `0x31128` | 319 | 319 | 446 |
| Fristprüfung bei `0x31008` | 782 | 785 | 1.465 |
| Letzte Probe bei `0xe83c` | 957 | 963 | 1.643 |

Bei 17 beginnt die erste Ladeinstruktion bei +485. Der Interpreter
liest TCNT1 einen Takt später bei +486, also 446 Takte nach
dem Treffer. Übernimmt 17 weitere 3.001 Takte, ist der Puls ab
B₁₆ + 3.001 + 446 ≥ K fällig. Vergleich 16 muss weiter TOP 3.000
liefern. Zusammen bleibt das geschlossene Intervall
**K − 3.447 ≤ B₁₆ ≤ K − 3.000**. Darin ist bei 16 auch die
spätere Fristprobe noch vor der Fälligkeit. Die letzte Anhebung
erreicht nur 963 + 128 = 1.091.

| Stufe l | K | Kleinstes B₁₆ | Größtes B₁₆ |
|---:|---:|---:|---:|
| 0 | 6.002 | 2.555 | 3.002 |
| 1 | 9.003 | 5.556 | 6.003 |
| 2 | 12.004 | 8.557 | 9.004 |
| 3 | 15.005 | 11.558 | 12.005 |
| 4 | 18.006 | 14.559 | 15.006 |
| 5 | 21.007 | 17.560 | 18.007 |
| 6 | 24.008 | 20.561 | 21.008 |
| 7 | 27.009 | 23.562 | 24.009 |
| 8 | 30.010 | 26.563 | 27.010 |
| 9 | 33.011 | 29.564 | 30.011 |
| 10 | 36.012 | 32.565 | 33.012 |
| 11 | 39.013 | 35.566 | 36.013 |
| 12 | 42.014 | 38.567 | 39.014 |
| 13 | 45.015 | 41.568 | 42.015 |
| 14 | 48.016 | 44.569 | 45.016 |

Eine Einheit darunter geht 17 bei `0x3119c` ohne Puls zurück.
Eine Einheit darüber setzt 16 TOP auf 2.999. Die Randwerte sind
lokale Modellbedingungen. Insbesondere benötigt die kleinste
Gutschrift eine vorzeichenbehaftete Ausgangsbasis von −446 vor
Vergleich 16. Ihre Vorgeschichte bleibt offen.

## Erster Teil ab −3.090

Vor Ausführungsbeginn werden nur Stufe und Zeitbasis geändert.
Bei unveränderter Gutschrift von 3.001 erhält der Prüfer den
gewünschten Wert B₁₆ durch Einsetzen von B₁₆ − 3.001. Die drei
zusätzlichen Takte derselben Richtung fallen vor den letzten fünf
Öffnungen an. Bei der zweiten Stufenwahl kommen drei weitere hinzu.

| Ereignis | Original | Negative Folgestufe |
|---|---:|---:|
| Timer1-Auswahl | −2.932 | −2.932 |
| Erste der letzten fünf Öffnungen | −2.504 | −2.501 |
| Letzte Öffnung | −2.500 | −2.497 |
| Ende RETI | −1.892 | −1.886 |
| Start des „o“ | −1.766 | −1.760 |
| Erster E-Pulsdienst | −1.733 | −1.727 |
| Vorgemerkter Start des „k“ | −1.126 | −1.120 |
| Frühester Start des Leerzeichens | −486 | −480 |

Im geänderten Vorlauf wartet die CPU bei −1.280 vor `0x2c17a`.
Das neue B-Flag wäre sofort zur Auswahl zugelassen. Der Prüfer
verlangt genau die Ablehnung dieses Vektorzugriffs durch
`NormalTimer`. Die Aussage über das Leerzeichen folgt bereits aus
dem gemessenen Start des „o“ und zwei Zeichenzeiten zu je 640.
Eine spätere Nachladung kann die untere Grenze nur erhöhen.

**Zusätzliche Zeitbedingung.** Wenn bis zur ursprünglichen CLI bei
+40 derselbe Vordergrund, ein A zu 231, ein B zu 333 und nur
normale RX und TX ausgeführt werden, lässt sich die alte Lage
auch unabhängig vom Gleichstand ausschließen. Zwischen −3.090 und
+40 stehen 3.130 Takte zur Verfügung. 706 + 40 eigene Takte und
1.046 für Timer1 lassen nach A und B genau 774 übrig. Es gibt
keine nichtnegativen ganzen r und t mit 82r + 74t = 774.
Im Original brauchen fünf RX und fünf TX zusammen 780. Bei diesen
Anzahlen dürfte B im geänderten Lauf nur 327 Takte kosten, damit
die Summe aufgeht. Das ist eine Rechengrenze. Eine andere
Ausführungsdauer von B wird hier nicht hergeleitet.

## Zweiter Teil am ursprünglichen Eintritt +40

Eine Kopie der unveränderten Ausführung hält unmittelbar vor der
Timer1-Auswahl bei `0xe438`. Dort werden allein Stufe und B₁₆
vorbereitet. Register, Stack, beide Leitungsfolgen, Timer und
übriger Speicher stammen aus dem Original. Die zehn Lagen x von
1 bis 10 bleiben unverändert. Byte zwei von N21 ist bei +794 + x
fertig. Der erste RX bei +205 und der erste TX bei +288 gehören
bereits zum zweiten Timer1.

| Ereignis | Original, PL1 negativ | Folgestufe, PL1 negativ | Folgestufe, PL1 muss wechseln |
|---|---:|---:|---:|
| Steigende Z-Flanke | +679 | +682 | +694 |
| Erste der letzten fünf Öffnungen | +790 | +793 | +805 |
| Letzte ohne die Einschübe dieser Gruppe | +794 | +797 | +809 |
| Zweite TX-Auswahl | +794 | +794 | +1.120 |
| E-Auswahl | +1.845 oder +1.847 | +869 | +888 |
| Lesen des zweiten N21-Bytes | +2.111 oder +2.113 | +1.134 | +838 |
| Ende Timer1 | +1.479 | +1.795 | +1.807 |

Bei bereits negativer PL1 liegt die erste der fünf Öffnungen
einen Takt vor der UDR-Freigabe. Die nächste bei `0xec20` nimmt
TX an. Nach 74 Takten und einem eigenen Befehl folgt A an
`0xec22`. Das E-Flag ist seit +832 gesetzt. Der RX gewinnt
danach bei +1.101 an `0xec24`. Die tatsächliche letzte Öffnung
liegt bei +1.184. Bei umgekehrter PL1 ist Byte zwei schon an der
ersten der fünf Stellen fertig und RX gewinnt vor TX. Diese
Variante ist eine vorbereitete Richtungskontrolle.

Wenn kein anderer Dienst die vorangehenden NOP besetzt und TX
durchgehend wählbar bleibt, muss UDR genau bei +797 frei werden,
damit der TX an der letzten Öffnung gewinnt. Nach der
[Zeichenrechnung](wait_series.md) wäre s = 797 − 2 × 640 = −483
nötig. Das gilt bei unveränderter Auswahl des Timer1 bei +40.
Eine abweichende Timer1-Auswahl oder eine andere Belegung der
Öffnungen ist gesondert zu prüfen. Es wurde keine neue Folge von
UART-Zeichen gesucht.

## Nachprüfung

Mit aktiven Assertions und den [Referenzeingaben](../solo_auto.md#wiederholen)
ab `research/task0032-ports` ausführen.

```sh
python3 -B -m unittest joint.wait_phaselevel_test
python3 -B joint/wait_phaselevel.py "$W/source" "$W/2995.zip" "$W/1431.zip" "$W/3000.zip" "$W/1436.zip"
```

Je Bild laufen sämtliche 15 × 448 Stufen und Gutschriften bei
x = 1, negativer PL1, unmittelbarer Auswahl nach OUT und Vorrang
der Lesung beim Gleichstand. Die übrigen 79 Kombinationen des
Originals verwenden auf allen 15 Stufen B₁₆ = K − 3.001. Das
ergibt je **7.905 getrennte Prüfungen pro Teil** und weitere
30 Kontrollen außerhalb der Grenzen. Hinzu kommen 80 unveränderte
vollständige Läufe. In 22 davon meldet das Modell wie zuvor
einen Verlust. Keiner der 7.905 vorbereiteten zweiten Teile verliert
bis zur geprüften Empfangslücke ein Byte. Es wird keine Häufigkeit
im Druck abgeschätzt.

Die [Tests](wait_phaselevel_test.py) prüfen die Intervalle,
Dienstbudgets und Zeiten unabhängig.
Die vier Berichte und 3.196 abgerufenen Befehlsadressen stimmen
überein. SHA-256 der sortierten JSON-Zeile mit LF ist
`10aed1b90371f46b7f0d5426b51e189609483186efbe4d320e4e28feefbb6d27`.

`conditional=True`, `prepared=True`, `continuousModifiedRun=False`,
`firstGapOnly=True`, `runHistory=False`, `physicalAcceptance=False`,
`releaseProof=False`.
