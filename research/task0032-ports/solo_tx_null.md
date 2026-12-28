# Solo X44 · Timer1 nach Rückgabe eines Queue-Eintrags

Bei weiter belegter Queue und ohne Aufwärmzweig sinkt die Laufzeit ab TX bei `0x28454` von [203 Takten](solo_tx_slots.md) auf höchstens 199 bis RETI. Bei `0x2ca4e` stehen vor diesem Abschnitt noch fünf Takte und eine Auswahl. Die stärkere Eingrenzung folgt aus dem Zustand beim nächsten Timer1.

## Welcher Aufruf kann vor der siebten Auswahl zurückkehren?

- Der vorbereitete Nachfolger über `0x2d194` erreicht vorher mindestens sieben Auswahlen.
- Der Aufruf mit Rückkehr nach `0x2d23a` würde einen erschöpften oder unbewegten Eintrag voraussetzen. Auf allen 51 Zuständen vom ersten Test bei `0x31490` bis zu diesem Zweig bleibt der Eintrag unverändert. Die Weitergabe über r24 und r25 stellt den Zeiger in Y wieder her. Beide Tests lesen dieselben vier Bytes ab Y+60 und prüfen dieselbe Bitmaske bei Y+3. Der erste hat die Bewegung bereits bestätigt. Die eingeschachtelten Dienste müssen die Daten und Register wie bisher erhalten.
- Übrig bleibt der Weg über `0x2d0ae`. `retireFront` löscht beide Zeigerbytes bei `0x28472` und `0x28476`. Der Aufruf liefert 1.000, bei `0xe8f4` folgt der kurze Zweig. Der [Prüfer](solo_tx_null.py) zählt alle verbleibenden Rückwege einschließlich der beiden Flagtests.

| OCF1A bei 0xe916 | Bei 0xe920 | Ab 0x28454 | Ab 0x2ca4e | stepperWait |
|---|---|---:|---:|---:|
| frei | frei | 185 | 190 | 0 |
| gesetzt | frei | 187 | 192 | 0 |
| frei | gesetzt | 197 | 202 | 1.001 |
| gesetzt | gesetzt | 199 | 204 | 1.001 |

Die zweite Zeile bleibt vorsorglich enthalten. Nur wenn das einmal gesetzte Flag bis zur zweiten Prüfung gesetzt bleiben muss, darf `monotone=True` sie ausschließen. Der alte Timer1 hat bei `0xe7c4` eine Restzeit von null gesehen. Der Prüfer verfolgt die Register ab dem Laden bei `0xe6fe` einschließlich des möglichen gemeinsamen Löschens ab `0xe76a`. Der kurze Rückweg schreibt nur bei gesetztem zweiten Flag eine neue Restzeit.

## Der nächste Timer1

Bei Restzeit null ist der aktive Zeiger weiterhin null. Selbst bei belegter Queue ist noch kein neuer Eintrag aktiv. Der folgende Timer1 erreicht die ersten sieben Auswahlen einschließlich Eintritt in höchstens **172, 173, 174, 239, 240, 861 und 862 Takten**. Bei positiver Restzeit gelten die [bisherigen Schranken](solo_tx_spacing.md). Beide Fälle schließen ein weiteres RETI vor der siebten Auswahl aus. Die zusätzliche E-Stelle bei `0xe7ba` bleibt in beiden Reihen ungezählt.

Ist bereits das erste Flag gesetzt, schreibt `0xe91c` eine Eins nach `0x020c`. Der nächste Timer1 überspringt bei `0xe62c` die längere Aktualisierung der Z-Uhr. Bei gesetztem zweiten Flag sinken die sieben Kosten dann auf 162, 163, 164, 182, 183, 184 und 185. War nur das zweite Flag gesetzt, war bereits der alte Rückweg um zwei Takte kürzer. Für die erste Auswahl ergibt das ab `0x28454` höchstens das Maximum aus 199 + 162 und 197 + 204, also 401 Takte zuzüglich Vordergrund und anderer Dienste.

`JOINT_PENDING` zieht die zwei Takte in der gemeinsamen Rechnung von jeder Auswahl im nächsten Timer1 ab. **Nur** zusammen mit den vollen alten 199 bzw. 204 Takten verwenden. Frühere Vordergrundauswahlen behalten diese vollen Kosten. Die verringerte Reihe ist keine eigenständige Obergrenze für einen beliebigen Timer1.

## Geltungsbereich

Die [bisherigen Bedingungen](solo_tx_chain.md) für Eintritt, Timerbesitz, gesicherte Objekte, Register, Stapel und Sichtbarkeit des vorherigen Vergleichs gelten weiter. Insbesondere gelten beim freien zweiten Flag die bisherigen Abstandsbedingungen. Nur Timer1 darf den aktiven Zeiger setzen. Der Prüfer bindet die vier direkten Schreibstellen für einen von null verschiedenen Wert an die beiden Aktivierungen. Indirekte Zugriffe müssen die gültigen Objektgrenzen einhalten. Zwischen Rückgabe und dem nächsten Timer1 darf niemand die Restzeit oder den aktiven Zeiger verändern. Für `JOINT_PENDING` muss zusätzlich die Markierung in `0x020c` bis zum Lesen erhalten bleiben. Sonst bleibt die bisherige Reihe bis 227 Takte erforderlich. Ein Queue-Abbruch, andere Eigentümer oder ein später sichtbar werdender alter Vergleich sind nicht abgedeckt.

Mit den beiden Eingaben von [solo_tx_phase.py](solo_tx_phase.md) und aktiven Assertions ausführen. `releaseProof=False`.
