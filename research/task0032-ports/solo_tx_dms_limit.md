# Solo X44 · Erste COMPA-Auswahl bei der Kraftmessung

**Eine erste COMPA-Auswahl frühestens 1.339 CPU-Takte ab Beginn des verschachtelten TX genügt für alle 79 noch offenen DMS-Paare.** Bei freiem Marker und TX bis 74 Takte genügen 1.329 für die verbleibenden 71. Diese Untergrenzen müssten am E-Dienst separat nachgewiesen werden. Für andere Vordergrundaufgaben gelten sie nicht.

Der [Prüfer](solo_tx_dms_limit.py) führt die [Rechnung mit dem aktiven Zeiger](solo_tx_dms_null.md) mit denselben drei Eingaben und aktiven Assertions aus. Im breiten Modell mit erlaubter Wiederholung prüft er jede verbliebene Gruppe über alle 10.196 Phasen. Die Tabelle gibt den ersten Takt an, ab dem die Rechnung für die ganze Gruppe schließt. Bei einem Takt weniger bleibt mindestens eine Phase offen. Eine spätere Untergrenze lässt jeweils nur eine Teilmenge der bisherigen COMPA-Auswahlen zu.

| Timer1 bei TX | TX bis 84 | TX bis 74 mit freiem Marker |
|---|---:|---:|
| 0xe7a8 | 286 | 276 |
| 0xe7f4 | 86 | 76 |
| 0xe7f6 | 1.339 | 1.329 |
| 0xe802 | 1.333 | 1.323 |
| 0xe8f4, 0xe8f6 | 87 | 77 |
| 0xec24 | 86 | 76 |
| 0xec26 | 1.092 | 1.082 |
| 0x28454 | 1.015 | 882 |
| 0x2d216 | 1.110 | 1.100 |
| 0x31464 | 90 | bereits geschlossen |

Bei 1.338 verbleiben ab 0xe7f6 die Fortsetzungen 0x93a8 und 0x93aa mit 164 und 232 offenen Phasen. Bei TX bis 74 und 1.328 sind es dort 62 und 96. Unter den sieben Stellen mit nachgewiesenem Nullzeiger bestimmt 0xec26 die Grenze. Einen Takt darunter bleibt dort jeweils 0x92aa in allen 10.196 Phasen offen. Die Gegenproben betreffen die Abschätzung bis zur ersten Empfangslücke. Sie belegen keine Erreichbarkeit auf der Hardware. `releaseProof=False`.
