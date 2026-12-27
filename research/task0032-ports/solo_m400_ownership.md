# Solo · Programmänderungen durch den M400-Abgleich

Der [Adressvergleich](solo_m400_ownership.py) erhält den unveränderten Quellbaum von `1b16d0320fe91624862b47eaf07987b5c74c0f00` und die Arduino-Archive #2994 und #2995 in dieser Reihenfolge. Er benötigt Python ab 3.11 mit pyelftools und networkx 3.4.2. Die Eingaben sind durch ihre Prüfsummen gebunden. Der frühere [Vergleich von #2992 und #2994](solo-relocation.md) bleibt separat reproduzierbar.

Der Prüfer ordnet die 97.831 bisherigen Befehle einschließlich der 128 Füllwörter zu. Die 17 hinzugekommenen Befehle in `dispatchMachine` belegen 44 Byte. Sie prüfen nach dem Warten die aktive Kompensation und die Fehler- und Stoppsperren. Der Aufruf von `recalculateZCompensation` steht bei 0xb372. Der folgende Aufruf von `needsCMPwait` entscheidet über die Wiederholung ab 0xb346. Keine der zusätzlichen Anweisungen schreibt selbst Register im I/O-Bereich. Die Schreibstellen der aufgerufenen Funktionen sind im Vergleich enthalten.

Bei M104 sind zwei Blöcke mit der Prüfung auf P umgeordnet. Die beiden bedingten Sprünge kehren die Bedingung um und tauschen die nachfolgenden Sprungziele. Für beide Zustände des Nullflags verifiziert das Skript die Ziele. Bei positivem S ohne P verkürzt sich dieser Teil um einen Takt, mit P verlängert er sich um einen Takt. Der Weg für S0 umgeht diese beiden Blöcke. Der Test macht keine Aussage über die gesamte Antwortzeit.

Geprüft sind 57 Vektoren, 177 Trampoline, der Konstruktor, 269 Einträge in 13 Sprungtabellen, 1.300 direkte Registerschreibstellen, 4.778 indirekte Schreibstellen, die 26 festen indirekten Registerziele und die 115 Systemregisterstellen mit ihren Ausführungskontexten. Alle 17 Gegenproben an veränderten Kopien wurden abgewiesen. Die Voraussetzungen zu gültigen Objekten, Stack, AVR-Aufrufkonventionen, Registerwiederherstellung, EIND und Tabellenindizes bleiben bestehen. Die P0-Entscheidung erfolgt separat mit dem vollständigen Viererprüfer.

## Vergleich mit dem geprüften Viererstand

[Der Vergleich der Schreibstellen](m400_board_stores.py) verwendet als Eingaben den unveränderten Quellbaum von 1b16d032, die vollständigen Arduino-Archive #2992 und #2995 und das Binärverzeichnis von Arduino AVR GCC 7.3.0. Er bindet beide Archive vor dem erneuten Linken an ihre Prüfsummen und verwendet die 45 Originalprüfer. Der Vergleich betrachtet neben den Registeradressen die relativen Befehlsadressen, Opcodes, indirekten Zielklassen und die in der LTO-Ausgabe markierten Ziele.

| Bild | Flash in Byte | Direkte Registerstellen | Indirekte Speicherstellen | LTO-Ziele | Davon volatile Objekte |
| --- | ---: | ---: | ---: | ---: | ---: |
| RF1000 | 246.314 | 1.254 | 4.764 | 4.751 | 118 |
| RF2000 | 253.308 | 1.329 | 4.890 | 4.878 | 125 |
| RF2000v2 | 253.268 | 1.329 | 4.890 | 4.878 | 125 |
| RF2000-X44 | 247.996 | 1.300 | 4.778 | 4.765 | 124 |

Gegenüber #2992 verschiebt sich der Rest von Timer1 um vier Byte. In allen vier Bildern verschiebt M400 den nachfolgenden Teil von `dispatchMachine` um 44 Byte. Auf beiden Dual-Bildern führt ein weiterer Rücksprung an Offset 4192 per `JMP` zu Offset 130. Der frühere `RJMP` an Offset 4148 hatte dasselbe relative Ziel. Der längere Sprung beansprucht zwei zusätzliche Byte und einen Takt. Der Prüfer erkennt die Umstellung nur an diesen Stellen an.

Für den Vergleich der LTO-Zieltexte sind neun intern neu nummerierte GCC-Namen je Bild explizit zugeordnet. Sie betreffen je 32 Stellen im Dispatcher, darunter den Index von `queue.slots_` für `flags` und `task`. Feldnamen, Konstanten und aktive Prüfsummen bleiben Teil der Prüfung. Die 115 Systemregisterstellen je Bild stimmen mit ihren Ausführungskontexten überein. Das Verfahren prüft Zielzuordnungen unter den oben genannten Voraussetzungen. Es begrenzt weder alle Laufzeitindizes noch die Laufzeit ganzer Aufrufe.
