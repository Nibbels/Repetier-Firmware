# Solo X44 · Widerruf zwischen zwei Prüfungen der Kraftmessung

**Elf weitere Adresspaare sind in allen 10.196 gemeinsamen Phasen abgedeckt.** Bei TX bis 84 bleiben von den [480 offenen Paaren](solo_tx_fg_stop.md) noch 469. Die Kraftmessung umfasst davon 63. Der [Prüfer](solo_tx_strain_revoke.py) übernimmt die bisherigen Betriebsbedingungen und erlaubt beliebig viele vollständige Timer1-Aufrufe zwischen den beiden Prüfungen.

## Warum der Zeiger und die Freigabe zusammenhängen

Bei 0x91ec im Vordergrund ist entweder ein Queue-Eintrag aktiv oder die Beobachtung widerrufen. Ohne positive Prüfung des Bewegungskontexts gelangt der Dienst über 0x91e6 zum Widerruf. Ein positiver Test benötigt unter derselben Sperre einen aktiven Eintrag. Der Widerruf setzt die unteren beiden Bits von 0x0439 auf eins und hinterlässt bei 0x0438 den Zustand 0 oder 3.

Der Prüfer betrachtet für den nächsten Timer1 alle 38.254 Zustände, einschließlich Fahrten außerhalb der engeren Druckklasse. Wenn der Eintritt mit aktivem Eintrag erfolgt und ein Widerruf ausbleibt, kann der Aufruf nur mit aktivem Eintrag zurückkehren.

- Der Nullzweig bei 0x313d8 scheidet aus. Bis zur Probe hat kein Pfad den Zeiger geändert. Bei den drei direkten Fahrten ist r22 vor dem Aufruf von `finishMove` null. Die [wiederholte Prüfung von Restschritten und Achsen](solo_tx_null.md) schließt 0x2d236 in beiden Eintrittszuständen aus.
- Bei der nahtlosen Fortsetzung darf der Zeiger kurz null werden. Jede Rückkehr nach dieser Löschung hat den Nachfolger bei 0x2d1a4 und 0x2d1a8 eingetragen. Seine Adresse 0x0c63 + 65 × Index bleibt für jeden Byte-Index ungleich null.
- Die sechs anderen Vektoren beschreiben weder die Zeigerbytes noch die beiden Kontrollbytes direkt. Für indirekte Zugriffe, Objekte und Register gelten dieselben Eigentumsbedingungen wie bei der [Nullzeigerprüfung](solo_tx_dms_null.md).

Vom Beginn der Beobachtung bei 0x91ec bis zur letzten betrachteten Sperre prüft das Programm 2.857 Vordergrundadressen einschließlich 52 Unteraufrufkontexten. Das Löschen der Bestätigungsbits bei 0x9372 erhält die unteren beiden Bits. Der Übergang in die Vorbereitung bei 0x9bee setzt Zustand 1 voraus. Nach Widerruf bleibt bis zu den drei Prüfungen daher der Widerruf erhalten.

## Kürzere Fortsetzung bei fehlendem aktivem Eintrag

Für die [sieben Timer1-Stellen mit Nullzeiger](solo_tx_dms_null.md) gilt bis zur letzten benötigten Vordergrundauswahl weiterhin der Nullzeiger. Die Tests bei 0x9344, 0x93b2 und 0x9d36 können deshalb jeweils nur zum Ablehnungszweig führen, sofern der Dienst den Test überhaupt erreicht. Für die früheren gesperrten Aufrufe gilt weiterhin die bisherige Rechnung.

| Vordergrund ab CLI | Eigene Takte bis zur ersten Auswahl vorher | Mit Widerruf |
|---|---:|---:|
| 0x9338 | 139 | 26 |
| 0x93aa | 153 | 44 |
| 0x9d1e | 162 | 39 |

Der Prüfer verfolgt alle sieben Auswahlen, einschließlich der Fortsetzungen einen Befehl vor CLI sowie ab 0x9dde. Die elf geschlossenen Paare entfallen auf 0xec26 (sieben), 0xec24 (drei) und 0x28454 (eins).

| Klasse | TX bis | Paare offen | Davon Kraftmessung | Kombinationen aus Paar und Phase |
|---|---:|---:|---:|---:|
| Breit | 84 | 469 | 63 | 3.341.224 |
| Breit | 74 | 429 | 59 | 3.070.740 |
| Fortgesetzte Fahrt | 84 | 343 | 63 | 2.623.994 |
| Fortgesetzte Fahrt | 74 | 311 | 59 | 2.396.467 |

Die Spalten für eine erste COMPA-Auswahl ab 1.450 oder 2.531 Takten bleiben unverändert. Die Rechnung endet wie zuvor an der ersten Empfangslücke. Eine Aussage über beliebige spätere Ankünfte oder eine Hardwarefreigabe folgt daraus nicht. `releaseProof=False`.

Mit aktiven Assertions und denselben drei Eingaben wie die [Stoppprüfung](solo_tx_fg_stop.md) ausführen.
