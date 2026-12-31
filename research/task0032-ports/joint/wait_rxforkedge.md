# X44 · Richtungswechsel bei N243 ohne Neustart der Empfangsuhr

Für 275 ms, 132 Bytes und die **enge** Vordergrundkurve ergeben
sich unter den folgenden Bedingungen 1.250, 1.796 und 1.880 Takte
bis zur ersten, zweiten und dritten Lesung. Der [Prüfer](wait_rxforkedge.py)
verlangt die [Bewegungspfade](wait_rxforkmove.md), die Trennung
der A-Dienste um mindestens 2.470 Takte und drei beobachtete
Zeitgrenzen. Die Zulässigkeit der Vordergrundkurve und die
A-Kette sind noch gesondert zu prüfen. Alle relativen Zeiten
in diesem Abschnitt zählen ab dem ersten Byteende von N238,
C + 27.547.637 auf Arduino #2995.

| Bedingung | Benötigt | In der Aufzeichnung |
|---|---:|---:|
| Ende der Abschaltung nach X8093 | vor 26.240 | 25.270 |
| Ende des Haltens nach X8100 | vor 59.520 | 51.469 |
| Timer1-Flag für X8103 | ab 59.691 | 59.830 |

Der Prüfer entnimmt den drei Grenzen keine Angaben zur
RX-Lesung. Er setzt keinen leeren FIFO innerhalb der Folge
voraus. Die Interruptaufzeichnung prüft die Lage der ersten
beiden positiven Pulse in ihren Aufrufen und die anschließenden
Dienste von 145 und 168 Takten. Die Dauer allein bestimmt
deren Bedeutung nicht. Maßgeblich sind der gebundene E-Zustand
und die Reihenfolge der Buchungen.

## Warum der Rückschritt für Rang null neben dem ADC-Paar entfällt

Die noch verbleibenden vier Abstände von X8103 bis X8107 ergeben
sich aus den jeweiligen Ankern und Bremsperioden. Der früheste
Beginn der TCNT0-Probe nach 1.683 weiteren eigenen Takten liegt
damit bei 75.577. Der Richtungsdienst kostet 183 Takte und liegt
innerhalb von X8107. Die nächste A-Auswahl darf frühestens
bei 75.577 + 2.470 = **78.047** liegen.

B33632 und O9037 werden bei 76.517 und 76.453 fällig. Für den
Beginn einer Wartezeit bei 76.800 bleibt die letzte mögliche
Auswahl der ersten Lesung bei **78.046**. Der Test lässt einen
Gleichstand als Störung zu. Die Trennung um einen Takt entsteht
aus der gewählten unteren Eingangsgrenze. Das beobachtete Flag
für X8103 liegt weitere 139 Takte später.

Beim nächsten Byteende bei 77.440 liegen bereits beide Flags vor
dem vorherigen Byteende. Für Rang null entfallen sie deshalb
nach der [Vorgängerregel](wait_rxforkearly.md). Für höhere Ränge
bleiben beide Kosten enthalten. Das setzt den ununterbrochenen
Vorrang von B und O vor RX und je einen FIFO-Zugriff pro
RX-Auswahl voraus.

| Klasse | Erste | Zweite | Dritte |
|---|---:|---:|---:|
| Ohne A | 1.250 | 1.508 | 1.647 |
| Positiver Puls | 1.047 | 1.186 | 1.270 |
| Abschalten | 1.159 | 1.485 | 1.569 |
| Halten | 1.192 | 1.508 | 1.592 |
| Richtung | 1.220 | 1.359 | 1.443 |
| Beliebiger Folgedienst bis 231 | 1.245 | 1.796 | 1.880 |

In der Aufzeichnung dauerte die längste Lesung ab dem eigenen
Byteende 572 Takte. Andere Pausen, andere Timerphasen und das
endgültige Programm bleiben getrennte Fragen.

## Wiederholung

```sh
python3 -B -m unittest joint.wait_rxforkedge_test
python3 -B -m joint.wait_rxforkedge observe4 mot30-forkmove.out forkcut28.out cal28-forkgrid.out fg30-quiet.out clk21-braketx.out
```

SHA-256 von `WAIT_RXFORKEDGE` samt LF
`4a1b7ff2a870e96679240cb2ce2f5840614e68876fe0221af721d0636aff5beb`.
