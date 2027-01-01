# RF2000-X44 Solo, Rückstau und Halte in der kurzen V2-Folge

Im lokalen 16-MHz-Modell bleibt bei **275 ms** die Bewegungsqueue gefüllt.
Trotzdem hält X zweimal an. Bei **500 ms** läuft die Queue nach N237
leer. Nach den vier neuen Warmups gelingt der Anschluss von N238 an N239.
Beide Fahrten und die Gegenprobe mit einem ASCII-M400 enden nach M400
bei **X/Y/Z/E = 7.802/0/254/896** Schritten. M114 meldet die nominelle
Höhe 0,20 mm. Die Mesh-Korrektur beträgt am Ende −2 Z-Schritte.

Die Werte gelten für das lokale ELF
`9c95d83b6f60111159ab09180e8d5e2f6fdc7f74720c48c096e717f2be4af375`
mit 24 Byte `Printer::layers`. Es ist ein Pilotversuch ab Reset mit
der archivierten Hotend-Konfiguration, Heizbett ohne hinterlegte
Maximaltemperatur, X44 Auto, Modellschaltern und Mesh. Die ältere
[V2-Auswertung](../../joint/solo_credit.md) auf #2995 hat eigene
Zeitwerte. Die Unterschiede zwischen den Programmen lassen sich
nicht auf eine einzelne Firmwareänderung zurückführen. Keine
Hardwaremessung, keine Aussage zum konkreten Server und keine Freigabe.

## Sendekredit und Stillstand

Nach Homing und der Anfahrt auf X9,4 und Z0,2 setzt N14 M110 die
Nummerierung. Der [Sender](../../solo_endpoint_binary.py) überträgt
256 absolute G1-Ziele von X0,20 bis X51,20 in 0,20-mm-Schritten mit
E0,0125 bis E3,20 und F5880. Der erste Druckzug fährt rückwärts in X.
N271 bis N273 sind M400, M114 und M104 S0. Fünf offene V2-G1 belegen
110 Byte. Pro Byte vergehen 640 Takte. Erst nach vollständigem LF von
ACK N plus einem Byte darf N+5 beginnen. Vor N238 beginnt bei Takt
143.644.506 zusätzlich die Pause. Beide Varianten laufen mit demselben
Prozessorzustand weiter. Vor N271 zweigt bei 275 ms die Gegenprobe ab.

| Je Fahrt ab N15 | Beobachtung |
|---|---:|
| Rahmen / nummerierte Quittungen / Aufrufe | 259 / 259 / 259 |
| Bytes mit reinem V2 / mit ASCII-N271 | 5.666 / 5.669 |
| Zeitfenster mit 40 belegten Bewegungsplätzen | 82 |
| Längstes volles Fenster | 107.230 Takte |
| ACK im vollen Fenster veröffentlicht / vollständig gesendet | 71 / 68 |
| Paketstarts im vollen Fenster | 61 |
| G1-Aufrufe im vollen Fenster | 68 |
| Davon fünf vollständige Folgepakete bis zur ersten Platzfreigabe | 43 |

Für alle 68 G1 war die eigene Quittung beim Aufruf schon veröffentlicht.
Die Veröffentlichung der nächsten Quittung lag mindestens 65.303 Takte
nach der ersten Platzfreigabe, der Start von N+6 mindestens 70.476 Takte
danach. Einmal erscheint `busy: processing` zwischen ACK77 und ACK78.
Der Prüfer rekonstruiert die Ausgabe aus TX-Ring und UDR einschließlich
des LF einer Quittung. Die längste gemessene Zeit vom Byteende bis zum
UDR-Lesen beträgt 898 Takte. Die Abschlusszustände zeigen keine
Verlustmeldung und keinen Abbruch.

| Pause | Neue Zeile | Belegung bei den Planertests | Austritt vorher / Eintritt neu in Schritten/s | Belegung nach Entnahme des Vorgängers | Abstand der X-Flanken in Takten |
|---|---|---|---|---:|---:|
| 275 ms | N238 | 2 | 0 / 0 | 6 | 49.281 |
| 275 ms | N239 | 2 | 0 / 0 | 13 | 48.887 |
| 500 ms | N238 | 4 Warmups | 0 / 0 | 0 | 3.651.035 |
| 500 ms | N239 | 4 und 4 | 2.947 / 2.947 | 13 | 6.751 |

Bei 275 ms lesen die ersten Tests um 148.166.726 und 148.273.257 jeweils
zwei Einträge. Damit entfällt der zweite Test. X hält nach N237 und N238
bei 6.796 bzw. 6.827 Schritten. In jeder Lücke liegen zwei negative E-Flanken.
Bei 500 ms ist N237 bereits bei Takt 148.514.341 entnommen. N238 beginnt
erst bei 151.644.506 auf der Leitung. Die Planerwerte werden an den
Verzweigungen und an den gespeicherten Raten bei Veröffentlichung und
Entnahme verglichen. Geteilte Plätze für N56/57, N222/223 und N264/265
zählen jeweils einmal.

An den [40 Marken](../../joint/solo_continuity.md) von N230 bis N270
ohne separates N264 stimmt X jedes Mal. E und Z zählen vorzeichenrichtig
bis vor die nächste X-Flanke, zuletzt bis vor M114. Zwischen 275 und
500 ms unterscheiden sich 19 E-Werte um bis zu sieben Schritte einschließlich
Vorhalt und zwei Z-Werte um je einen Schritt. Ab den Mesh-Stufen bei
X 6.857/7.238/7.619 steigen die Z-Ausgänge bei X 6.873/7.281/7.624
bzw. X 6.877/7.246/7.654. Die erste späte Z-Flanke fällt in beiden Läufen
auf N240. Jede Spur erkennt je Achse eine ausgelassene, doppelte und
verspätete positive Flanke. Vier weitere Gegenproben verwerfen einzeln
veränderte TX-Köpfe, den Empfangsmodus N271, die Testbelegung N239 und
dessen gespeicherte Eintrittsrate.

## Modusgrenze an M400

Nur in der Gegenprobe ersetzt `N271 M400*35` mit LF den binären Rahmen.
Die Bytes bis N270 sind identisch. Bis vor dem ersten Byteende N271
stimmen die protokollierten Ereignisse überein. `checkedStream` wechselt
für N270/N271/N272 von 2 auf 1 und zurück auf 2. Die letzte Binärkennung
wechselt dazu passend vor der jeweiligen Quittungsfreigabe. Die drei
zusätzlichen Bytes beeinflussen die Zeitlage noch vor dem Ende der Bewegung.
Gegenüber reinem V2 bei 275 ms bleiben alle 40 X- und Z-Werte gleich,
16 E-Werte weichen um einen Schritt ab. Auch hier bleibt kein Rest.

Die getrennte [Empfängerprobe](reloc_v2_mode.py) verwendet den C-Test
[recovery_stream.inc](https://github.com/Nibbels/Repetier-Firmware/blob/0aaa5d15ac05b2a8bbeaebefc5b02f2e609b5c9a/research/task0032-ports/parallel/c/recovery_stream.inc)
mit den Paketen dieser V2-Folge und denselben sechs Einzelstörungen.
Beide gesunden Folgen sind erfolgreich. Bei reinem V2 werden alle sechs
Fehler repariert. Mit ASCII-N271 ergibt sich folgendes Bild.

| Störung | N270 | N271 | N272 |
|---|---|---|---|
| Prüfsumme falsch | repariert | Unreplayable | Unreplayable |
| Paket fehlt, nächstes kommt an | Unreplayable | Exhausted | Unreplayable |

Bei fehlender N271 fordert der Empfänger binäre Wiederholung an.
Die Probe sendet dreimal 64 Nullbytes plus das unveränderte ASCII-Paket.
Nach jeweils 2.000 ms Modellzeit und insgesamt drei Anforderungen bleibt
der Transport bei N270 stehen. In keinem Fehlerfall sind UART-Verlustbits
gesetzt. Diese 14 Quelltests prüfen den Empfänger mit kontrollierter
Eingabe. Nur die drei gesunden Fahrten durchlaufen das AVR-Zeitmodell.

## Wiederholung

Unter Linux mit aktiven Assertions, PyPy 3.11.17, CPython 3.12.16,
NetworkX 3.4.2 und g++ 14.2.0. `PORTS` zeigt auf `research/task0032-ports`
mit den A-Hilfen, `C` auf das separate Verzeichnis `parallel/c` von
[0aaa5d15](https://github.com/Nibbels/Repetier-Firmware/tree/0aaa5d15ac05b2a8bbeaebefc5b02f2e609b5c9a/research/task0032-ports/parallel/c).
`BASE` ist der unveränderte Quellbaum 35798809. `Z` enthält die drei
Originalarchive, `DUMP` ist der zugehörige avr-objdump, `PILOT` das lokale
RF2000-X44-Verzeichnis einschließlich `build/sketch`, `FW` der dazugehörige
Firmwarebaum mit Tests und `OUT` ein neuer Ausgabeordner. Die
[Abbildung](reloc_sites.py) überträgt die Gates aus #3000 nur zur
Strukturkontrolle. Die [Aufzeichnung](reloc_v2.py) teilt den Vorlauf
mit fork, der Elternprozess wartet jeweils auf das Kind.
Der [Prüfer](reloc_v2_check.py) prüft zuerst die Befehlsstellen und
verwendet dann die drei festen Rohspuren. Keine V1-Fahrt wird wiederholt.

```sh
A="$PORTS/parallel/a"
PYTHONPATH="$A" pypy3 -B "$A/reloc_v2.py" "$BASE" "$Z/2992.zip" "$Z/1436.zip" "$DUMP" "$Z/3000.zip" "$PILOT" "$OUT"
PYTHONPATH="$A:$C:$PORTS" python3 -B "$A/reloc_v2_check.py" "$PILOT" "$DUMP" "$OUT"
PYTHONPATH="$PORTS" python3 -B "$A/reloc_v2_mode.py" "$FW" "$PILOT" "$C"
```

| Datei außerhalb von Git | SHA-256 |
|---|---|
| 275.json | `a07944075a5811feac6dafc5d6cfd8857b1024ba613da58060597ec04ebde52c` |
| 500.json | `bb65c6b5c4727fc899cdaafe7932315237e46b7b381a442e6898c0a755c9cb90` |
| ascii.json | `075cfbae2be11c7ddf31ea6c117398ce407570577ca565021ff0874c6d4c77b1` |
| Vier Prüferzeilen mit LF | `21ea52b6a50c604af031b933befbd768b8a48af05d584b8b02f8c0809631c5f6` |
