# X44 · Erste erfolgreiche Aktivierung von N15

**Timer1 braucht höchstens 4.193 eigene Takte von der Auswahl bis
RETI. Die Aktivierung fordert TOP 47.338 an.** Bei rechtzeitig
ersetztem altem TOP, freiem Vergleichsflag und ohne Z-Aufteilung
liegt der nächste Schritttermin 47.339 Takte nach dem auslösenden
Flag. Die Aktivierung selbst erzeugt weder einen X-Schritt noch
eine E-Buchung.

Der [Prüfer](wait_rxwakesuccess.py) untersucht Arduino #2995, die
[Weckbedingungen](wait_rxwakepath.md) und die reguläre Ausführung
ohne Störung, Verwerfung, Bedienaktion, Pause, Bremsung oder direkte
Bewegung. Diesmal erreicht die vorzeichenlose Differenz der
Millisekundenwerte bei `0x30d68` mindestens 27. Der Aufruf setzt
`ready_` auf `0x0f` und gelangt bei `0x31480` zur Initialisierung.
Der aktive Zeiger bleibt nach RETI gesetzt. Für den Vordergrund ab
dieser Rückkehr ist das gesondert zu berücksichtigen.

## Welches Segment bleibt erhalten?

Der [Vorlauf](wait_rxwakeup.md) bindet das erste Segment im
Ringplatz 20 am Schleifenkopf C + 77.695. Der Wiederholungsmodus
prüft zusätzlich alle 65 Bytes dieses Eintrags. Die Rechnung
benutzt ab dort keine aufgezeichneten Auswahl- oder Rückkehrzeiten.

* X ist die Primärachse mit 1.402 Schritten in negativer Richtung.
  N15 enthält vier positive E-Schritte, Y und Z stehen. Die
  Primärbeschleunigung beträgt 228.570, die Höchstrate 14.939 und
  der Advance-Wert 3. Es gelten weiterhin gültige veröffentlichte
  Einträge, der reguläre [G1-Strom](wait_activesize.md) und die
  geprüften Schreiber. Bis zur Aktivierung wird N15 nicht verkürzt.
* Der Planer kann `vEnd` und das zugehörige Fixierungsbit ändern.
  Die Rechnung umfasst den gesamten Bereich von null bis 14.939,
  einschließlich einer fehlenden oder unbrauchbaren Folgelinie.
  N16 kehrt die X-Richtung um. Damit scheitert `sameGrid` schon
  am Richtungstest. `storeRepeat` kann die 1.402 Schritte ebenfalls
  nicht mit N16 vereinigen. Die Verknüpfungsflags bleiben vor dem
  Eintritt bei `0x8d` oder `0x8f`. Ein möglicher Nachfolger kann
  nur die bereits bereiten XYZ- und E0-Treiber anfordern.
* Das Bit `FLAG_JOIN_FIRST_LAYER` ist in beiden Fällen null.
  Beide Aufrufe der Kandidatenprüfung liefern daher null, auch
  bei verändertem Schichtminimum. Das schließt keinen Weg anhand
  eines einzelnen beobachteten Minimums aus.
* Beide E-Salden sind beim Eintritt null. Das Starten aus dem
  Stillstand übergibt die Rate null an `updateAdvanceSteps`.
  Der neue Vorhalt ist damit null. Erreicht der Pfad überhaupt
  `0x2ee86`, bleibt der alte Vorhalt unverändert. `0x2ee72`
  zur Aktivierung von COMPA ist im verbleibenden Graphen unerreichbar.

## Erster Abstand

`startQueuedEnergy` setzt die Energie auf null. Die Anzahl bis zum
Erreichen der Obergrenze ist aufgerundet
14.939² / (2 × 228.570) = **489**. Die verbleibenden 1.402
Schritte sind größer. Auf dem betrachteten Pfad ohne Wiederholung
und Rasterübergang kann `reserveQueuedExit` die Austrittsenergie
ändern. Die Anzahl 489 bleibt erhalten.

Die Intervallskalierung ist null oder liegt zwischen 1.024 und
20.480. Selbst die stärkste Absenkung ergibt die ganzzahlige
Zielrate 746. Ihr Quadrat ist größer als 457.140. Deswegen erreicht
die nächste Grenze unabhängig von der Austrittsenergie genau
457.140. Die abgerundete Wurzel ist 676. Der
[erste Abstand](wait_writers.py) ergibt aufgerundet
32.000.000 / 676 = 47.338. Der Zähler umfasst auch den letzten
Zählerschritt.

Für die Übertragung auf die Zeitachse muss der alte TOP bis zur
vorläufigen Umschaltung auf 61.000 halten. Bei altem TOP 2.000
genügt dafür eine Auswahlverzögerung plus 163 kleiner als 2.001.
Bleiben ab dem auslösenden Flag bis RETI auch mit allen
Unterbrechungen zusätzlich 128 Takte unter 47.338, wird der TOP
weder angehoben noch vor RETI wieder erreicht. Bei weiterhin
ausgeglichener Z-Korrektur ist der nächste Vergleich dann der
reguläre Schritttermin. Der erste physische Puls im Folgedienst
bedarf seiner eigenen Ausführungsprüfung.

## Kosten des verknüpften Programms

Der Prüfer trennt die erste Motoranforderung von einem zweiten
Aufruf für den Nachfolger anhand der Rückkehradressen `0x31478`
und `0x315f6`. Für die vier arithmetischen Schleifen gelten die
[gebundenen Rücksprunggrenzen](wait_activeamort.md) aus
`irq-cpu.json`. Die beiden Divisionen erlauben je 32 Rücksprünge,
die Schiebeschleife neun und die Wurzel 14. Der aufgelöste
Graph enthält 3.267 Knoten. Die 36 Ausführungsproben für Skalen,
Austrittsraten, Schichtminima und Sperren des Nachfolgers werden
Kante für Kante gegen diesen Graphen geprüft.

| Messpunkt ab Auswahl | Höchstens eigene Takte |
|---|---:|
| Vorläufiger TOP geschrieben | 163 |
| Beginn der Millisekundenprobe | 546 |
| Letzte garantierte Öffnung bei `0xe802` | 3.978 |
| Beginn der TCNT1-Probe bei `0xe83c` | 4.078 |
| OCR1A vollständig geschrieben | 4.092 |
| RETI abgeschlossen | 4.193 |

Der Status wird beim Wecktest, in der Kanalprüfung und bei der
Initialisierung gesichert und wiederhergestellt. Das Register r17
ist während der Prüfung des Schichtminimums auch innerhalb des
Aufrufs bei `0x1ede6` geschützt. Der Prüfer kontrolliert das
Speichern und Zurückholen am Stack, einschließlich des verschachtelten
Kandidatenaufrufs. Wie beim [Weckpfad](wait_rxwakepath.md) zählt
erst die zweite Grenze nach einer Statuswiederherstellung als
garantiert offen. Die erste bleibt für die Anzahl möglicher
Einschübe erhalten.

Mindestens **624** und höchstens **2.454** Öffnungen bleiben.
Die Anzahl beschreibt Befehlsgrenzen. Die tatsächliche Zahl der
Unterbrechungen ist durch das jeweilige Ankunftsraster zu begrenzen.
Zu den folgenden Werten kommen die Zeiten der verdrängenden
Dienste hinzu.

| Eigene Takte bei verdrängten Auswahlen | 0 | 1 | 2 | 3 | 4 | 5 | 6 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Ab Anschnitt bis Auswahl | 194 | 199 | 200 | 233 | 234 | 321 | 322 |
| Frischer Eintritt bis Auswahl | 170 | 171 | 172 | 233 | 234 | 321 | 322 |
| Rest bis RETI | 215 | 217 | 218 | 219 | 220 | 221 | 222 |

## Wiederholung

```sh
python3 -B joint/wait_rxwakesuccess.py replay "$FW2992" "$ZIP2992" "$BOOT" "$OBJDUMP" "$APP2995" "$ZIP2995" | tail -1 | sha256sum
python3 -B -m unittest joint.wait_rxwakesuccess_test
python3 -B joint/wait_rxwakesuccess.py "$W/source" "$W/2995.zip" "$W/Csrc" | sha256sum
```

SHA-256 der Ergebniszeilen mit LF

* Vorlauf auf den gebundenen Speicher- und Registerwerten
  `aedd37f8dde1c7afc7f7932831d8c2182cf72d5dd9dfa0a19dc99c2e1e2843f4`
* Rechnung
  `d6b3f38623bfb1594d7287e42072ba977b137d3f7e53540f22227e53fe4fa7ac`

Die [Tests](wait_rxwakesuccess_test.py) prüfen Eingabefelder,
Austrittsraten und unvollständige Graphen. Keine Hardwarefreigabe.
