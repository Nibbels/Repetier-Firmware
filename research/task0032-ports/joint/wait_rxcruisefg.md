# X44 · Vordergrund bei N15 über B27370 hinaus

**Ab C + 2.245.911 reichen 170, 171 und 173 eigene Takte bis zu
den ersten drei Öffnungen.** Der [neue Schleifenkopf](wait_rxcruisecut.md)
liegt nach dem Temperaturdienst bei B27370. Die Grenze gilt auch
über B27566 hinweg bis einschließlich C + 3.576.537. Auf Arduino
#2995 ist C gleich 120.474.342.

## Welche Kurve wann gilt

| Abschnitt | F(1) | F(2) | F(3) | F(4) | F(5) | F(6) | F(7) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Temperaturverwaltung möglich | 392 | 394 | 396 | 398 | 400 | 402 | 404 |
| Wie oben, Bettanforderung null | 368 | 370 | 372 | 374 | 376 | 378 | 380 |
| Temperaturverwaltung beendet, Druckentscheidung offen | 300 | 301 | 303 | 304 | 306 | 308 | 310 |
| Zusätzlich Druckstopp ausgeschlossen, Temperaturvergleich offen | 219 | 221 | 223 | 225 | 227 | 229 | 233 |
| Ab dem bestätigten Schleifenkopf | 170 | 171 | 173 | 175 | 177 | 179 | 203 |

Die Spalte j+1 gilt für j verdrängte Öffnungen ab RETI samt
Pflichtbefehl. Bei beliebigem Anschnitt kommen sechs Takte dazu.
Die letzte Zeile ergibt dann **176, 177 und 179** für die ersten
drei Spalten. Laufzeiten eingeschobener Interrupts kommen gesondert
hinzu. Ein früherer Wechsel zwischen den Zeilen erfordert den
jeweiligen Nachweis auch für bereits begonnene Aufrufe.

Es gelten der [aktive Vordergrund](wait_rxmotionfg.md) bei
belegtem Ring, die [Schreiber des Schichtminimums](wait_rxfirstfg.md)
und das reguläre G1-Profil mit unverändertem Werkzeug nach M104 S210.
Keine neue Sollwertvorgabe, Pause, Bedienaktion, Direktfahrt,
Abschaltung, verlorene Heizfreigabe oder neue COMPA-Freigabe durch
den Vordergrund. E-Buchungen und ein aktiver Eintrag sind zulässig.
Der [Timer0-Kalender](wait_rxcruisegrid.md) setzt die rechtzeitige
Bedienung der Flags voraus.

## Breite Rechnung ab B27370

Ab C + 1.975.002 lässt der [Prüfer](wait_rxcruisefg.py) die
Temperaturverwaltung, die positive Heizfreigabe und beide Wege der
Druckentscheidung zu. Die erste Zeile braucht keinen festen
Temperaturwert. Schon am [früheren Schnitt](wait_rxfirstrevoke.md)
war das Schichtminimum negativ und `unused_` null. Unter den
genannten Bedingungen bleiben diese Eigenschaften erhalten. Auch
bei freigegebener Heizung endet die DMS-Fortsetzung bei `0x9384`
über `0x9388`. Damit entfällt die Verkettung über `0x9d1e`, die
in der allgemeinen Kurve für einen aktiven Eintrag bei der dritten
Öffnung noch 502 Takte kosten konnte. Die ersten beiden Zeilen
werden jetzt durch die Heizfreigabe bestimmt.

## Druckschutz und neue E0-Probe

Die neue Druckprobe kann die dritte seit dem früheren Schnitt sein.
Ohne zusätzliche Einschränkung kostet die Sperre bei `0x32fe2`
bis zur ersten Öffnung bis zu 300 Takte. Ist das Ergebnis innerhalb
der Grenzen, führt der Vergleich bei `0x32fe6` nach `0x32fe8`. Die
Firmware löscht das Sperrbit bei `0x0a45`. Bis zum nächsten offenen
Befehl bei `0x32cd4` vergehen 13 Takte einschließlich des Sprungs
nach Wiederherstellung von SREG. Für die sieben Öffnungen sind es
ab dieser Sperre 13, 15, 16, 18, 20, 22 und 24 Takte.

Den Temperaturvergleich weiterhin offen zu lassen hat einen Preis.
Bei positiver Bereitschaft prüft der Messdienst den Bewegungskontext
innerhalb der Sperre bei `0x91e0`. Eine lokale Ausführung mit aktiver
X-Bewegung und negativem Schichtminimum benötigt 210 Takte bis
einschließlich `OUT` bei `0x91f2`. Bei fehlender Bereitschaft sind
es 37. Diese Ausführungen prüfen zwei Eingänge der Sperre. Ihr
Auftreten in der Druckfahrt folgt daraus nicht.

## Gültigkeit über den nächsten Feature-Tick

Am neuen Schnitt sind beide Tick-Bits und der Zähler des
Druckstoppfensters null. E0 ist ausgewählt. Die Messung ergibt
190 °C bei Soll 210 °C. Damit ist die Ablehnung nach dem
Temperaturdienst erneut belegt. Die [Schreiberprüfung und der
Widerruf](wait_rxfirstrevoke.md) werden mit der neuen Befristung
verwendet. Ohne weiteren Temperaturtick und ohne neuen Sollwert
bleibt der erste Kontexttest bei `0x9460` unerreichbar. Der Prüfer
bewertet alle 31 DMS-Einstiege und die Planersperre bei `0x22b16`
erneut.

Bis C + 2.777.817 ist kein Feature-Tick möglich. B27566 setzt
dann das Feature-Bit. Bis vor den nächsten Temperaturtick B27761
kommt höchstens [eine Druckprobe](wait_rxnextfg.md) hinzu. Der
Zähler kann somit höchstens eins erreichen. Selbst die Entscheidung
bei `0x32fe6` entfällt, unabhängig vom Messwert. Die Rückwärtsrechnung
mit beiden Feature-Zweigen liefert dieselben sieben Grenzen wie
zuvor ohne Feature-Dienst. Der Anspruch endet vor B27761.
Keine gemeinsame RX-Frist und keine Hardwarefreigabe.

## Wiederholung

Mit aktiven Assertions ab `research/task0032-ports`. Die beiden
Eingaben `REVOKECUT` und `CRUISECUT` enthalten jeweils die markierte
Ergebniszeile samt LF aus [wait_rxfirstrevoke](wait_rxfirstrevoke.md)
und [wait_rxcruisecut](wait_rxcruisecut.md).

```sh
python3 -B -m unittest joint.wait_rxcruisefg_test joint.wait_rxnextfg_test joint.wait_rxfirstrevoke_test
python3 -B joint/wait_rxcruisefg.py "$W/source" "$W/2995.zip" "$W/Csrc" "$W/observe4" "$REVOKECUT" "$CRUISECUT" | sha256sum
```

SHA-256 der Ergebniszeile samt LF
`f07de5294ecc1241d1650ead34d694a894ab5f07b7503e632669c2c6553522ad`.
