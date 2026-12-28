# Solo X44 · Zweite Heizprüfung beim Sperren

**Bei der [Übergabe des letzten G1](solo_tx_drain.md) benötigen zwei der fünf Paare keine zusätzliche Wartezeit für COMPA.** Die Rückkehr aus TX liegt bei 0x2ca4e, die des Vordergrunds bei 0xf08c oder 0x2b4f8. Auch bei bis zu 84 TX-Takten und 233 Takten für COMPA reichen die 10.380 Timerphasen mit den ersten B- und Überlaufflags frühestens bei Takt 1.486. Die erste Lesung liegt spätestens bei Takt 1.269.

Die Stellen gehören zur Sperre nach einer Simulationsanforderung und zur thermischen Fehlerbestätigung. Beide rufen unter CLI bei 0xf098 beziehungsweise 0x2b504 dieselbe Routine 0x2b444 auf. Der Sprung bei 0x2b44e führt zum Widerruf beider Heizfreigaben. Der erste Aufruf bei 0xdca0 verwendet Kanal null, der zweite bei 0xdca6 Kanal eins. In der gemeinsamen Routine bewahrt r29 den Kanal über die Fristprüfung bei 0xdc3e. Der Speicherzugriff bei 0xdc7c schreibt null nach 0x07ec plus Kanal. Bis zum zweiten Aufruf bleibt die Sperre erhalten. Damit liest der zweite Fristtest bei 0xdbd2 null und verzweigt bei 0xdbd8 nach 0xdbf4. Die erste Fristprüfung und beide Prüfungen der Bettleistung bleiben unverändert.

[solo_tx_revoke.py](solo_tx_revoke.py) verwendet dieselben drei Eingaben und aktiven Assertions wie der Übergabeprüfer. Der Kontrolllauf hält beide Prüfungen unabhängig. Danach berücksichtigt der Prüfer die Null nur auf dem zweiten Weg und verfolgt die vollständigen Folgen bis zu sieben Öffnungen. Für beide Adressen entstehen dieselben kumulierten Takte.

| Fall | F1 | F2 | F3 | F4 | F5 | F6 | F7 | Erste Lesung höchstens | Offene Phasen |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Unabhängig | 447 | 448 | 449 | 454 | 456 | 458 | 459 | 1.281 | 10.380 |
| Zweite Prüfung mit Kanal null aus | 435 | 436 | 437 | 442 | 444 | 446 | 447 | 1.269 | 0 |

Die bisherigen Bedingungen bleiben bestehen, insbesondere gültige Objekte und Register, kein zusätzlicher Fehleraufruf bei 0xdc16 und die regulären Timer1-Entscheidungen bis zu den jeweils benutzten Öffnungen. Die Rechnung prüft die Zeit eines angeschnittenen Sperrpfads unter diesen Bedingungen. Sie beweist weder das Erreichen beider Stellen während M400 noch eine allgemeine Garantie für Fehlerübergänge. Die drei Paare mit der positiven Heizfreigabe bei 0xe436 oder 0xe438 bleiben hier unverändert. `releaseProof=False`.
