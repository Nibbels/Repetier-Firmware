# Solo X44 · Ein COMPA vor dem Abbau der E-Restmenge

**Vier weitere Adresspaare sind in allen 10.196 offenen Timerphasen abgedeckt.** Bei TX bis 84 sinkt die Zahl nach [Pausenanforderung und Stopp](solo_auto_uart_pause.md) im breiten Modell von 365 auf 361. Das entspricht 40.784 weiteren erledigten Kombinationen aus Paar und Phase.

| TX im alten Timer1 | Fortsetzung im Vordergrund | Einzige Auswahl vor der gesperrten Folge |
|---|---|---|
| 0xec24 | 0x13ace oder 0x28262 | Nach dem NOP, vor CLI bei 0xec26 |
| 0xec26 | 0x13acc oder 0x28260 | Nach dem IN, vor CLI im Vordergrund |

Der [Prüfer](solo_auto_uart_drain.py) lässt die alten Zeitgrenzen von 626 und 625 Takten bestehen. Er rechnet die folgenden Fälle getrennt durch.

- **Kein COMPA oder COMPA bis 164 Takte.** Die bisherigen Grenzen bis zur ersten Auswahl nach der gesperrten Folge bleiben bei 168 Takten für `finishExtrusion` und 164 Takten für `runCompletion`.
- **COMPA über 164 Takte.** Der Dienst darf bis zu 233 Takte kosten. Das begrenzt die Sperre ab CLI auf 98 beziehungsweise 95 Takte. Im Fall mit vorgeschaltetem IN dauert die erste Auswahl weiterhin einen Takt. Alle späteren Auswahlzeiten behalten ihre bisherigen Grenzen.

## Warum der lange Dienst die Sperre verkürzt

Wenn COMPA erst nach dem gesperrten Abschnitt stattfindet, muss OCIE0A bei den Tests in `drain()` gesetzt sein. Das folgt wie beim [unmittelbaren CLI](solo_tx_fg_drain.md) aus der vorausgesetzten ausbleibenden Wiederfreigabe im Vordergrund und der [frühesten Wiederfreigabe durch einen neuen Timer1](solo_tx_fg_disarm.py). Damit kosten die beiden Tests samt Abbau höchstens 75 Takte. Ein vor CLI eintretender neuer Timer1 kann hier wegen des leeren aktiven Zeigers vor der siebten Auswahl nicht zurückkehren. Die Rechnung behält seine vollen Zeiten.

Bei einem früheren COMPA zeigt die [Pfadprüfung](solo_tx_balance_cut.py), dass ein Dienst über 164 Takte durch 0xda26 gehen muss. Auch der Impulsweg hat diese Voraussetzung. Dafür müssen die Sperre bei 0x0a45, der Heizungsfehler bei 0x0809 und der Terminalstatus bei 0x0aa2 null sein. Das Intervall ab 0x0a3a muss ungleich null sein.

Ab den Tests bis zum Ende von COMPA bleiben diese Werte erhalten. Auf dem Weg vom NOP bis zum Ende des alten Timer1 sind keine weiteren Auswahlen möglich. Der Prüfer verfolgt ab 0xec26 alle 882 Befehlsadressen bis zum RETI oder dem jeweils ersten SEI. Nach jedem dieser vier SEI wäre eine weitere Auswahl vor RETI möglich. Solche Wege gehören nicht zur untersuchten Rückkehr mit nur einer Auswahl. Die einzige indirekte Schreibstelle im untersuchten Abschnitt betrifft das [letzte Byte eines Bewegungseintrags](solo_irq_objects.py). Die vier Bedingungen bleiben daher auch bis zur CLI im Vordergrund erhalten.

Ist OCIE0A jetzt aus und die E-Restmenge ungleich null, setzt 0x2eecc das Byte für den laufenden Abbau auf 1. Der zweite Aufruf von `startTimer()` sieht alle vier Bedingungen erfüllt. Der bisher mögliche Rücksprung bei 0x2ee0c entfällt. Jeder Ausgang führt über die Wiederfreigabe bei 0x2ee72, die außerhalb des Modells liegt. Somit bleibt bei ausgeschaltetem OCIE0A nur die Restmenge null. Dann braucht `drain()` höchstens 78 Takte. Mit dieser gemeinsamen Obergrenze prüft das Programm beide Aufrufer bis einschließlich des verzögerten Befehls nach der SREG-Wiederherstellung.

## Ergebnisse und Wiederholung

| Vordergrund | TX bis | Paare vorher | Paare danach | Kombinationen aus Paar und Phase danach |
|---|---:|---:|---:|---:|
| Breit | 84 | 365 | 361 | 2.750.424 |
| Breit | 74 | 342 | 338 | 2.582.192 |
| Fortgesetzte Fahrt | 84 | 280 | 276 | 2.169.890 |
| Fortgesetzte Fahrt | 74 | 263 | 259 | 2.044.488 |

Die Tabelle verwendet den Zwischenstand direkt nach der [Pausenprüfung](solo_auto_uart_pause.md) und sofort mögliches COMPA. In beiden Modellen entfallen dieselben vier Paare auch bei der zusätzlichen Z-Bedingung. Für COMPA frühestens ab Takt 1.450 oder 2.531 sind sie bereits abgedeckt.

```sh
python3 -B solo_auto_uart_drain.py 2995.zip /pfad/zu/1b16d032
```

Der kurze Lauf prüft das verknüpfte X44-Abbild, sechs veränderte Operanden und das Wiederzulassen des Rücksprungs bei 0x2ee0c als Gegenprobe. Für die Masken folgt auf `prepare(archive,root)` der Aufruf `refine(proof,case)` je Modell des [gespeicherten Zwischenstands](solo_auto_audit.py). Die bisherigen Bedingungen zu Registererhalt, gültigen Objekten, regulären Timer1-Aufrufen, E-Vergleich und erster RX-Folge bleiben bestehen. Die Klasse mit erneuter E-Freigabe bleibt offen. Es gilt `releaseProof=False`.
