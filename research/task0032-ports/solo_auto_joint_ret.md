# X44 · Die dritte Auswahl nach RET

[solo_auto_joint_ret.py](solo_auto_joint_ret.py) schließt im Modell
ohne zusätzliche Frühgrenze mit einem einzigen Rücksprung vier
Adresspaare bei TX bis 84 und zwei bei TX bis 74. Bei 1.450 und
2.531 Takten ändert sich kein Paar. Die neuen Grenzen gelten für die
bisherigen regulären Eintrittsklassen, mit und ohne Z15.

Der [Vordergrundgraph](solo_native_stack.py) ab `main` umfasst auch die
Sprungtabellen. Im ELF von RF2000-X44 aus #2995 führen genau drei externe
Kanten zu der Funktion mit RET bei `0x2077e`. Alle drei sind Aufrufe des
Einstiegs bei `0x2073e`. Rücksprünge aus Unterfunktionen bleiben im
Stackrahmen. Die ersten fünf Takte benötigt RET selbst.

| Aufruf | Fortsetzung | Erste Befehle | Takte bis zur dritten Auswahl |
|---|---|---|---:|
| `0x97b4` | `0x97b8` | MOV, RJMP | 8 |
| `0x9c3a` | `0x9c3e` | MOV, LDS | 8 |
| `0x91da` | `0x91de` | IN, CLI | 6 plus Grenze bei `0x91e0` |

Den langen Weg erfasst die bestehende [DMS-Rechnung](solo_tx_sense.md)
ab CLI mit 286 Takten. Damit genügen bei den alten Timer1-Stellen
`0xe7f6` und `0xe802` insgesamt 292 statt 347 eigene Vordergrundtakte.
Bei `0xec26` und `0x28454` genügen sogar 157 Takte. Dort bleibt der
[aktive Zeiger null](solo_tx_dms_null.md). Im Vordergrund wird er nicht
veröffentlicht. Ein neuer regulärer Timer1 erreicht seine ersten sieben
Auswahlen vor RETI, sodass die Aktivierung den betrachteten Vordergrund
nicht mehr verändern kann. Die benötigte Grenze am CLI beträgt dann 151.

Alle anderen Spalten bleiben unverändert. Die Pausen für andere Dienste
und Timer1 zählen wie bisher gesondert. Die Prüfung kontrolliert die
Eingangskanten, CALL-Nachfolger und Befehlsbytes sowie die ursprünglichen
Taktgrenzen. Die drei lokalen Tests mit geänderten Kanten und fünf
veränderten Befehlen laufen mit `python3 -B solo_auto_joint_ret_test.py`.
Die Auswertung aller 24 Varianten war beim zweiten Durchgang unverändert.
`releaseProof=False`.
