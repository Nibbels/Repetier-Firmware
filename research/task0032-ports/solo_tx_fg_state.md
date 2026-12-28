# Solo X44 · Welche Stop- und Pausenprüfungen zusammenpassen

**Von den [721 offenen Adresspaaren](solo_tx_dms_tail.md) bleiben 662.** Bei 17 Paaren schließt der bereits geprüfte Pausenzustand die Kombination mit einer frühen Timer1-Rückkehr aus. Bei 42 weiteren reicht die kürzere Vordergrundzeit. Zusätzliche Einschränkungen für die Fahrt oder den Zeitpunkt eines neuen Timer1 werden nicht benötigt.

## Welche Prüfungen der alte Timer1 durchlaufen hat

Der [Prüfer](solo_tx_fg_state.py) verwendet dieselben drei Eingaben und aktiven Assertions wie der Vorgänger. Er lässt die alten Zeitgrenzen für Timer1 und alle E- und Z-Wiederholungen bestehen. Bei sieben Auswahlen vor RETI gilt bereits der frühere Nachweis. Für eine frühere Rückkehr prüft er, ob der alte Timer1 an beiden Kombinationen vorbeikommen kann.

- Bei 0xe8b2 und 0xe8c0 gelten die bisherigen Zweige für freie Queue-Fahrt. Damit war `stopBraking()` falsch und die Pausenphase null.
- Dasselbe gilt bei 0xecec und 0xecf4. Falls die erste Kombination über 0xe886 umgangen wurde, war der Terminalwert bei 0xe87e ungleich null. Beim erneuten Test an 0xec2c kann er dann nicht null sein. Dieser Weg muss auf der geprüften Queue-Fahrt zur zweiten Kombination führen.

Im Graphen ohne diese beiden Testfolgen erreicht von den 15 betroffenen TX-Stellen nur 0xe7a8 außer 0xe7f4 und 0xe7f6 noch RETI. Ab 0xe7a8 liegen dann mindestens sieben Auswahlen davor. An 0xe7f4 und 0xe7f6 bleiben die bisherigen Schranken bestehen.

## Folgen für den Vordergrund

Die Druckphase bei 0x0a9d gehört dem Vordergrund. Timer1 kann das Terminalbyte bei 0x0aa2 nur auf 1 oder 2 setzen. Damit kann eine zuvor falsche Stopprüfung nicht wahr werden. Die einzige direkte Pausenschreibstelle von Timer1 bei 0x1a112 setzt 1 oder 2. Die sechs weiteren geprüften Vektoren beschreiben keines der drei Bytes direkt. Die bisherigen Voraussetzungen für indirekte Zugriffe, gültige Objekte, Stack und Register bleiben bestehen.

- Ab 0x27452, 0x27458, 0x2745a und 0x2745c springt der wiederholte Stopptest bei 0x27464 nach 0x2748e. Bis zur siebten Öffnung genügen höchstens 43 eigene Takte.
- Die Fortsetzungen 0x1d58a und 0x1d58c verlangen, dass der Vordergrund bei 0x1d556 die Pausenphase 12 oder 13 geladen hat. Kein zwischenzeitlicher Interrupt kann daraus vor der Prüfung im alten Timer1 die Phase null machen. Bei einer Fortsetzung direkt auf 0x1d588 bleibt der kurze Sprung nach 0x1d568 möglich. Bis zur siebten Öffnung genügen dann 14 Takte.

Die Auswertung bleibt auf die erste Empfangsfolge nach dem verschachtelten TX und die bisherigen 10.196 Timerphasen begrenzt. Sie belegt keine tatsächlichen Empfangsfehler. `releaseProof=False`.
