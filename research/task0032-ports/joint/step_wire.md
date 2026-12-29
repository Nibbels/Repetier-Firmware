# X44 · Erster RX beim gleichzeitigen Z- und E-Schritt

**Das Heizpaar `0x2d216 × 0xe438` besteht bei fortgesetzter Fahrt
auf allen 10.196 gemeinsamen Phasen, wenn der Schritt nicht zugleich
nominales Z benötigt und wegen fehlender E-Kapazität zurückkehrt.**
Für diesen letzten Fall genügt selbst bei TX bis 84, wenn das dritte
empfangene Byte erst ab Takt 1.305 ab TX endet. Schon 25 zusätzliche
Takte gegenüber der frühesten Rechnung reichen dafür. Das entspricht
1,5625 µs bei 16 MHz. Die Prüfung verlangt keine Pause auf dem Sender.

Die Aussage gilt auf Arduino #2995 für den [ersten wartenden TX](ready_age.md)
unter den dort festgelegten Altersgrenzen, beim gemeinsamen Zeitraster
und mit den [Vorgängerbedingungen](step_gate.md). Ein früheres COMPA
(A) in diesem Timer1 ist [bereits abgedeckt](booking.md). Für A unmittelbar
vor IN gilt die [gemeinsame Flankenrechnung](step_grant.md). Die folgende
Ableitung betrifft die übrigen Auswahlen. Die Grenze ist hinreichend.
Ein früherer Empfang bedeutet keinen nachgewiesenen Byteverlust.

## Was bis zur ersten Lücke übrig bleibt

Die [fünf Rückwege](step_retry.md) werden mit [allen neun
E-Kapazitätsfällen](step_capacity.md) verbunden. Bei einer Heizfreigabe
bis 392 Takte besteht die ganze Folge. Bei längerer Freigabe hat ein
früheres COMPB (B) nicht selbst synchronisiert. Die [Priorität vor IN](step_gate.md)
lässt höchstens 4.032 Phasen zu. Auf diesen Phasen sind die drei
Z-Rückwege und der markierte E-Aufschub bereits vollständig abgedeckt.
Bei E mit Rest null gilt Folgendes.

1. Ab der letzten Zählerprobe greift der TOP von Probe plus 160, da
   schon die Untergrenze 670 größer als 512 ist. Der Treffer ist mit
   vier Takten Unsicherheit vor Ende der langen Freigabe sichtbar.
   Timer1 gewinnt am ersten offenen Befehl.
2. Der Folgeeintritt hat vier Pflichtöffnungen spätestens nach 168,
   169, 170 und 371 eigenen Takten. B und der Überlauf kommen frühestens
   nach 2.528 bzw. 2.464 Takten ab TX. Der zweite autonome A kann nicht
   vor 2.531 gewinnen. Mit einem A und drei RX endet RX3 spätestens
   bei `84 + 271 + 516 + 371 + 231 + 3 × 82 = 1.719`, also vor 1.920.
3. Ohne A an der ersten Öffnung gelingen alle Lesungen. Mit A liegt
   die erste Lesung spätestens bei
   `84 + 271 + 516 + 169 + 231 + 33 = 1.304`. Maßgeblich ist allein,
   ob das dritte Byte dann schon fertig sein könnte. Das erste darf
   während TX beliebig früh enden. Auch Zeit zwischen den Byteenden
   zählt. Das Ausbleiben des dritten Bytes genügt ebenfalls.

| E-Aufschub bei Rest null | Eigene Takte im alten Timer1 | Zusätzlich zu 1.280 bei Heizkosten 501 | Bei 516 |
|---|---:|---:|---:|
| Nominales Z fehlt oder ist noch nicht fällig | ≤ 241 | 0 | 0 |
| Z fällig, Advance aus | 256 | 0 | 10 |
| Z fällig, Advance vorwärts | 269 | 8 | 23 |
| Z fällig, Advance rückwärts | 271 | 10 | 25 |

Bei TX bis 74 sinken die Zusatzzeiten um zehn, mindestens auf null.
Die [Rechnung](step_wire.py) kontrolliert den einheitlichen Versatz
des ersten Byteendes mit den 210 Reihenfolgen, jeweils auch mit einem
Takt weniger, wenn eine Zusatzzeit nötig ist. Die gesonderte Prüfung
der vier A-Positionen erlaubt die Verteilung der Zusatzzeit bis zum
dritten Byte. Bei einem ersten A bis 206 statt 231 Takten braucht auch
die längste Zeile keine Zusatzzeit.

## Welche Vorgeschichten noch eine Bedingung benötigen

Zwei RX vor TX verlangen vom ältesten zugehörigen Byteende bis zum
Zielbyte mindestens 1.280 Takte. Für eine Zusatzzeit d scheitert die
Schranke nur, wenn der Weg ab dem ersten NOP plus RX-Alter und d
**größer** als 1.280 ist. Ein B kann dabei höchstens 166 Takte nach
dem NOP ausgewählt werden. Mit nur einem vorherigen RX müssen B und
Überlauf beide gewonnen haben. Ihr Abstand ist 64, der B-Preis dann
höchstens 582. Das Überlaufflag kann in diesem Fall am NOP höchstens
312 Takte alt sein. Wäre es vor IN schon sichtbar gewesen, hätte es
an dieser Stelle selbst gewonnen oder B wäre bereits bedient worden.

Die [Taktlage der Heizfreigabe](step_grant.md) begrenzt d auf jeder
Phase separat. Die folgende Tabelle zählt pro Spalte die noch offenen
Phasen bei TX bis 84 und gleichzeitigem Z/E-Aufschub. Die Spalten
überlappen. Ohne diesen Aufschub sind alle Werte null.

| RX-Alter | B/O-Alter | Ohne Advance | Vorwärts | Rückwärts |
|---:|---:|---:|---:|---:|
| 691 | 1.523 | 1.688 | 3.573 | 3.579 |
| 968 | 1.206 | 1.928 | 4.032 | 4.032 |
| 223 | 1.523 | 390 | 802 | 802 |
| 0 | 0 | 240 | 490 | 490 |

Auch ohne Kenntnis der Byteenden deckt eine erste A-Auswahl ab
Takt 1.040 das ganze Paar ab. Diese Bedingung betrifft den ersten
wartenden TX. Die [Gegenproben](step_wire_test.py) prüfen alle
16.384 Positionen für verschiedene Zusatzzeiten und den Wechsel beim
RX-Alter von 223 auf 224. Der Nachweis endet an der ersten Lücke.
`releaseProof=False`.
