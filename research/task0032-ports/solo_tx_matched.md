# Solo X44 · Die 14 Sendefenster von N238 und N240

**Alle 14 beobachteten TX-Starts mit möglichem G1-Empfang bestehen die Zeitrechnung für die erste RX-Folge.** Der [Prüfer](solo_tx_matched.py) ordnet die 1.008 [zulässigen Bytezeiten](solo_tx_arrivals.md) diesen Starts zu. Er benutzt die im jeweiligen Lauf festgestellte Rückkehrstelle in Timer1, die des unterbrochenen Hauptprogramms und die Phase von Timer0. Er verschiebt das erste Byte innerhalb des Fensters bis zum ungünstigsten Zeitpunkt und lässt weitere Bytes mit mindestens 640 Takten Abstand zu.

Die Rechnung setzt die [Betriebsbedingungen in Timer1](solo_tx_inside.md) und für die frühen Rückgaben die [Bedingungen im Vordergrund](solo_tx_spacing.md) voraus. Sie lässt 84 Takte für TX, den frühestmöglichen Extruderdienst und die warmen COMPB-Zeiten zu. Die gemessenen COMPA-Zeitpunkte und tatsächlichen Dienstlängen verkürzen keine dieser Grenzen. Es darf bei TX-Auswahl kein älteres Byte warten. Keiner der 14 Fälle ermöglicht innerhalb der betrachteten Auswahlen eine zusätzliche E-Freigabe durch den Vordergrund.

| Fall | TX-Starts | Jeweils abgedeckte Phasen von 16.384 |
|---|---:|---:|
| Unabhängig von der Phase, darunter alle fünf Starts außerhalb der bisherigen 10.196 Phasen | 11 | 16.384 |
| Timer1 bei 0xe7a4, Hauptprogramm bei 0x3643a oder 0x710c | 2 | 15.044 |
| Timer1 bei 0x312c6, Hauptprogramm bei 0x29fda | 1 | 13.520 |

Bei 0xe7a4 gehen alle zulässigen frühen Rückgaben mit dem weiteren Verlauf im Hauptprogramm, einer erneuten Timer1-Auswahl und möglicher Restzeit ein. Bei 0x312c6 bleibt eine erneute Freigabe nach der ersten Öffnung zulässig, selbst wenn COMPA anfangs ausgeschaltet wäre. Für die 14 Stellen gemeinsam genügen die 13.520 Phasen mit B und Überlauf frühestens 701 Takte nach TX-Auswahl. Der Prüfer testet zusätzlich die konkrete Phase jedes einzelnen Starts.

Die Auswertung gilt bis zur ersten Empfangslücke bei unverändertem Zustand vor dem jeweiligen Start. Eine frühere Verschiebung des Datenstroms kann den Eintrittszustand ändern. Die Aussage umfasst deshalb weder beliebige weitere ACK-Verläufe noch alle 1.128 Starts. Für M400 gilt die [gesonderte Rechnung](solo_tx_drain.md). `releaseProof=False`.

Mit aktiven Assertions und denselben fünf Eingaben wie beim [Abgleich der Druckfahrten](solo_tx_arrivals.md#reproduktion) ausführen.

```sh
python3 -B "$R/solo_tx_matched.py" "$CURRENT" "$OBSERVER" "$ZIP" "$BIN" "$DIR"
```

## Sofortige Hostantwort und Abschlussbefehle

**Mit fünf ausstehenden Paketen bleibt es auch bei sofortiger Reaktion auf die letzte vollständige Bestätigung bei genau denselben 14 Fenstern.** Die 1.008 Zeitpunkte sind alternative Endzeiten des jeweils nächsten Bytes. Bei durchgehend 84 statt der beobachteten 61 oder 74 Takten für TX wären es 1.174 Zeitpunkte an denselben Stellen. Alle 14 Rechnungen oben enthalten bereits die 84 Takte.

Der [zusätzliche Prüfer](solo_tx_sender.py) rekonstruiert aus den Schreibzugriffen und der Leitungszeit das Ende jeder der 259 Bestätigungen je Lauf. Er prüft für jeden TX die abgeschlossene vorherige RX-Routine. Der ASCII-Vorlauf und der Beginn von N15 bleiben fest. Vom Beginn der V2-Übertragung an darf der Host seine freiwillige Verzögerung bis zum jeweils nächsten Byte ändern. Bis zur betrachteten TX-Auswahl bleiben der bisherige Empfang und die bisher gesendeten Bestätigungen erhalten. Ein Byte braucht 640 Takte. Der Prüfer zählt die gemeinsamen Anfänge der vier Fahrten jeweils einmal.

| Lage bei TX-Auswahl | Starts |
|---|---:|
| Fester ASCII-Vorlauf, darunter ein tatsächlicher Treffer bei Byte 56 | 16 |
| Nach dem Vorlauf, vor der Freigabe von N15 | 21 |
| Voriges Byte noch zu nah | 9 |
| Fünf offene Pakete vor dem nächsten G1 | 975 |
| Bestätigung bereits da, nächstes G1-Byte noch zu früh | 1 |
| Mögliche G1-Fenster | 14 |
| Fünf offene Pakete vor M400, M114 oder M104 S0 | 29 |
| Alle 5.734 Bytes bereits empfangen | 63 |
| Insgesamt | 1.128 |

Bei Takt 147.034.281 war die Bestätigung von N240 erst neun Takte alt. Auch bei sofortigem Start konnte das erste Byte von N245 erst 631 Takte nach der TX-Auswahl eintreffen. Über alle ausgeschlossenen V2-Fälle vor dem letzten Byte beträgt der kleinste Abstand zwischen dem Ende eines auf 84 Takte erweiterten TX und dem frühesten möglichen Byteende 199 Takte. Im Timer1 mit der letzten Queue-Rückgabe gab es in keiner der vier Fahrten einen verschachtelten TX. Der gesonderte Nachweis für M400 behandelt daher einen zusätzlichen möglichen Verlauf.

Als Gegenprobe lässt der Prüfer bei unveränderter Vorgeschichte einen sechsten Platz und wieder 640 Takte Reaktionszeit zu. Dann werden 1.019 statt 14 Starts möglich, mit insgesamt 73.467 Zeitpunkten bei den beobachteten TX-Längen. Ein sechster Platz ist durch die Rechnung mit fünf Plätzen nicht abgedeckt.

## Erste Extruderauswahl nach TX

Der [Prüfer](solo_tx_sender.py) verfolgt zusätzlich das erste COMPA nach jedem der 1.128 Starts. Bei gesetztem OCIE0A muss der im TX-Eintritt erfasste Vergleichszeitpunkt mit dem nächsten tatsächlich bedienten Flag übereinstimmen und im Timer0-Raster liegen. Der Zeitpunkt der Interruptauswahl darf später liegen. Beim Vergleich gemeinsamer Vorgeschichten endet das Beobachtungsfenster vor Takt 2.531. Spätere Abläufe können durch die Sendepause voneinander abweichen.

| OCIE0A bei TX-Auswahl | Starts | COMPA vor 1.125 | COMPA von 1.125 bis 2.530 | Kein COMPA vor 2.531 |
|---|---:|---:|---:|---:|
| An | 83 | 27 | 55 | 1 |
| Aus | 1.045 | 33 | 13 | 999 |

Die erste Auswahl lag bei aktiviertem Dienst frühestens nach 62 Takten, bei anfangs ausgeschaltetem nach 337. Die 33 frühen Auswahlen trotz abgeschaltetem Dienst zeigen die Bedeutung einer späteren Freigabe. Die [Ableitung aus dem Timerstand am letzten G1](solo_tx_drain.md#welche-timerstände-genügen) setzt dafür den gesonderten Ausschluss eines Neustarts voraus. Bei 55 der 83 aktiven Starts lag der letzte COMPA höchstens 1.345 Takte zurück. In allen 55 Fällen begann der nächste Dienst frühestens bei 1.125. Das ist eine Kontrolle an diesen Ankünften. Der autonome Mindestabstand setzt weiterhin ausbleibende Neufreigaben voraus.

Unter den 14 G1-Fenstern war der Extruderdienst zweimal aktiv. Bei TX-Auswahl in Takt 143.820.661 kam das Vergleichsflag nach 75 Takten und COMPA begann sofort. Bei Takt 143.821.188 kam das Flag nach 2.108 und der Dienst begann nach 2.109 Takten. An den zwölf übrigen Stellen blieb die Auswahl im Beobachtungsfenster aus. Die Rechnung für die G1-Fenster lässt vorsorglich weiterhin einen sofortigen Extruderdienst zu.

Die sechs Gegenproben verändern in einer Arbeitskopie des 200-ms-Laufs einzeln das Ende einer Bestätigung, den Zeitpunkt vor der Freigabe von N15, das Ende des vorigen RX-Dienstes, die Überlaufphase, den bei TX erfassten COMPA-Termin und den später bedienten Flagzeitpunkt. Jede Änderung muss die Prüfung scheitern lassen. Nach der Wiederherstellung muss die unveränderte Folge erneut bestehen.
