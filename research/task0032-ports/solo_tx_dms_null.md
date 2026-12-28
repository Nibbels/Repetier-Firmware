# Solo X44 · DMS nach Timer1 mit gelöschtem aktivem Zeiger

**Von den 819 offenen Adresspaaren der [Queue-Prüfung](solo_tx_occupied.md) bleiben 743, darunter 79 von 114 aus der Kraftmessung.** Die Rechnung lässt weiterhin E- und Z-Wiederholungen sowie den sofortigen Eintritt mit gespeicherter Restzeit zu. Sie nutzt den Unterschied zwischen einer belegten Queue und einem bereits aktiven Eintrag.

## Zustand bis zur siebten Auswahl

Der [Prüfer](solo_tx_dms_null.py) verfolgt beide Bytes des aktiven Zeigers bei 0x168b und 0x168c. Ab 0xec24 und 0xec26 gilt bereits der [Nulltest](solo_tx_z.md) bei 0xebea. Ab 0x28454, 0x2ca4e, 0x31464, 0x31478 und 0x3147c beginnt die Prüfung mit unbekanntem Zeiger. Auf jedem Weg zu einem RETI vor der siebten Auswahl sind dann beide Bytes null. Die Löschungen bei 0x28472 und 0x28476 oder 0x31426 und 0x3142a reichen dafür aus. Andere direkte Schreibstellen verwerfen die bisherige Information.

Keine der vier direkten Stellen zum Setzen des Zeigers liegt im Vordergrundgraphen mit 107.545 Zuständen. Wie bei der [Rückgabe eines Eintrags](solo_tx_null.md) bleiben gültige Objekte, erhaltene Register, ein intaktes Nullregister und Timer1 als einziger Eigentümer der Aktivierung vorausgesetzt. Auch mit Aufwärmzweig erreicht der nächste Timer1 bei Restzeit null alle sieben Auswahlen vor RETI in höchstens 172, 173, 174, 239, 240, 861 und 862 eigenen Takten. Mit positiver Restzeit gilt die bestehende Reihe bis 227 Takte. Somit kann sich der Vordergrund nach einer neuen Aktivierung erst jenseits der betrachteten Auswahlen fortsetzen.

An allen 31 auffälligen DMS-Adressen reproduziert die Gegenprobe die 217 ursprünglichen Grenzen. Der Nulltest bei 0x30ebe führt jetzt über 0x30ed4 zur Rückgabe null. Der Prüfer nutzt die [Testergebnisse](solo_tx_sense.md) nur dann, wenn der dazugehörige Aufruf im selben gesperrten Abschnitt der Fortsetzung lag. F(1) sinkt an 0x91e0, 0x92aa, 0x9338, 0x93aa und 0x9d1e auf 151, 164, 139, 153 und 162 Takte. F(3) an 0x9d1e sinkt von 502 auf 316.

## Offene Paare bis zur ersten Empfangslücke

Von den 819 Paaren betreffen 471 die sieben geprüften Timer1-Stellen. Die neue Eintrittsgrenze allein lässt davon 428 offen, die DMS-Fortsetzung noch 395. Die übrigen 348 Paare bleiben unverändert. Bei den 6.200 Phasen ohne frühes COMPB und ohne frühen Überlauf bleiben insgesamt 544 Paare offen, davon 62 aus der Kraftmessung.

| Vordergrund | TX bis | Ohne Zusatz | COMPA ab 1.450 | COMPA ab 2.531 |
|---|---:|---:|---:|---:|
| Breit | 84 | 743 | 95 | 87 |
| Breit | 74 | 689 | 91 | 85 |
| Fortgesetzte Fahrt mit regulärem ADC-Vorlauf und zweitem Widerruf | 84 | 535 | 24 | 18 |
| Fortgesetzte Fahrt mit regulärem ADC-Vorlauf und zweitem Widerruf | 74 | 478 | 22 | 13 |

Für die Tabelle gelten dieselben drei Eingaben, aktiven Assertions, 10.196 Phasen und Bedingungen wie bei der [Queue-Prüfung](solo_tx_occupied.md). Insbesondere benötigt TX bis 74 den freien Marker. Jede verbleibende Phasenmenge ist eine Teilmenge der vorigen. Die Werte zählen rechnerisch offene Paare und erlauben keine Aussage über tatsächlich verlorene Bytes. `releaseProof=False`.
