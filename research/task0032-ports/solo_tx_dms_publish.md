# Solo X44 · Veröffentlichung im Drucksensor

**Bei der Prüfung des Ereignisses `Published` reichen beide möglichen
Fortsetzungen für den Empfang aus.** Bei 0x92a4 entfallen damit die
letzten 80 offenen Phasen zu 0xe7f6 und die 68 zu 0xe802.
Der [Prüfer](solo_tx_dms_publish.py) setzt die
[Transportprüfung](solo_tx_fg_transport.md) auf #2995 ohne zusätzliche
Einschränkung der Betriebszustände fort.

## Was bis zu den sieben Öffnungen passieren kann

In beiden Aufrufkontexten testet 0x92a4 mit SBRS das Bit 1 von r4.
Bei gesetztem Bit überspringt der Prozessor den relativen Sprung und
erreicht 0x92a8 nach zwei Takten. Andernfalls erreicht er den Sprung
bei 0x92a6 nach einem Takt. Beide Nachfolger lassen eine Interruptauswahl
zu. Der Prüfer übernimmt für jeden Nachfolger dessen sechs nächste
Grenzen und addiert die Kosten des Tests.

| Fortsetzung | F1 | F2 | F3 | F4 | F5 | F6 | F7 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Ohne Veröffentlichung über 0x92a6 | 1 | 3 | 4 | 381 | 382 | 386 | 388 |
| Mit Veröffentlichung über 0x92a8 | 2 | 3 | 300 | 301 | 316 | 321 | 336 |
| Bisheriges Maximum je Spalte | 2 | 3 | 300 | 381 | 382 | 386 | 388 |

Die Zahlen zählen eigene CPU-Takte des Vordergrunds. Die dritte und
vierte Grenze der letzten Zeile stammen aus verschiedenen Zweigen.
Als Gegenprobe reproduziert diese Zeile genau die noch offenen Phasen.
Die zwei einzelnen Rechnungen berücksichtigen sämtliche bisher
zugelassenen Interrupts und die erneuten Timer1-Eintritte. Beide decken
alle 10.196 gemeinsamen Phasen der beiden betroffenen Paare ab.

| Klasse | TX bis | Paare offen | Davon Drucksensor | Kombinationen aus Paar und Phase |
|---|---:|---:|---:|---:|
| Breit | 84 | 382 | 52 | 2.943.966 |
| Breit | 74 | 351 | 50 | 2.704.571 |
| Fortgesetzte Fahrt | 84 | 297 | 52 | 2.363.432 |
| Fortgesetzte Fahrt | 74 | 272 | 50 | 2.166.867 |

Die acht Vergleichsfälle mit erstem COMPA ab 1.450 oder 2.531 Takten
bleiben unverändert. Die Aussage endet an der ersten Empfangslücke.
`releaseProof=False`.

```sh
python3 -B solo_tx_dms_publish.py /pfad/zu/1b16d032 /pfad/zu/0e71ea8a /pfad/zu/2995.zip
```
