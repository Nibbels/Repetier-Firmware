# X44 · Welche TX-Dauer der lange M116-Fehler zulässt

Unter den folgenden Bedingungen entfällt `0x2d216 × 0x27812` auch bei
TX bis 84. Bei angenommener M116-Abschaltung kann der unterbrechende
TX nur **74 Takte** kosten. Bei Transport und Diagnosespeicher bleiben
die vollen 84 zulässig. Die Zeit beider Teile wird getrennt angesetzt.

| Angenommene Abschaltung | TX | Alter Timer1 | Vordergrund | Bis UDR | Summe |
|---|---:|---:|---:|---:|---:|
| M116 | 74 | 386 | 783 | 33 | 1.276 |
| Transport oder Diagnosespeicher | 84 | 386 | 719 | 33 | 1.222 |

Der kurze Abbruch ohne Abschaltung bleibt im 84er-Modell. Für die
anderen Heizbefehle gilt der [Queue-Ausschluss](heatwait.md). Die
[Grenzen der Tastgrade](heatwait_duty.md) gelten weiterhin. Die
dortigen drei rechnerischen Ausnahmen ab TX 78 setzen genau die
Kombination voraus, die dieser Zusatzschritt ausschließt.

## Voraussetzungen

Der [Prüfer](heatwait_marker.py) verwendet die reguläre Initialisierung
von Arduino #2995 und den normalen G-Code-Aufruf aus der Hauptschleife
bei `0x364c2`. Er setzt die bisherigen Bedingungen für die belegte Queue,
gültige Objekte, Register, Stapel und Interruptbesitz voraus. Die
aufgerufenen Helfer bewahren insbesondere die lokalen Zeiger der
Ausgabefunktion. UART, Druckauftrag, Startlinie und Wiederholung haben
die vorgesehenen Schreiber. Kein Neustart, keine fremde
Befehlseinspeisung. Der Nachweis erfordert weder einen leeren TX-Ring
noch den ersten TX im Timer1. Die Aussage bleibt auf die erste
Empfangsfolge und die bisherigen 10.196 gemeinsamen Phasen begrenzt.

## Zustandsfolge bis zum Fehler

1. Nach dem Setzen der [Resend-Markierung](../solo_tx_marker.md) bei
   `0x1069e` gelingt die Veröffentlichung gemäß
   [Ringprüfung](txready.md). Vor der nächsten Befehlsausgabe schreibt
   der Vordergrund die Wiederholungsphase 2. Die einzige Rückkehr zu
   0 verlangt zuvor Phase 3. Diese verlangt bereits eine gelöschte
   Markierung. Bei offener Markierung kommen am Dispatcher nur 1, 2
   oder 4 infrage. Die Prüfung bei `0x36426` sperrt 1 und 2. Bei 4
   setzt die vorangehende Transportprüfung eine dauerhafte Fehlersperre.
   Der Pfad über `0x36420` überspringt zwar die Prüfung, scheitert aber
   mit demselben gespeicherten Ergebnis bei `0x3645e`.
2. Der Dispatcher kann die Startlinie erst nach deren Rückkehr
   erreichen. Deren aktive Phase muss vor der Rückkehr über `0x37da0`
   gelöscht werden. Die Bedienung kann nur eine bereits aktive
   Startlinie abbrechen. Die zeitweiligen Druckphasen 2, 3, 5 und 6
   liegen innerhalb des Abschlusses oder der Ausgabe. Bei unveränderter
   Phase und freiem Terminalbyte führen alle Rückwege vor der nächsten
   Befehlsausgabe über `leaveCompletion` bei `0x27b06`, das 0 oder 1
   schreibt. Phase 4 wird in der Hauptschleife abgefangen, die höheren
   Phasen sperren die Ausgabe. Damit startet das betreffende M116 in
   Phase 0 oder 1 und ohne aktive Startlinie.
3. Die [letzte Veröffentlichung](heatwait.md) lässt sich über alle
   M116-Iterationen wählen. Der Zähler bleibt bei später belegter Queue
   und angenommener Abschaltung durchgehend positiv. Damit kann die
   Bedienung Phase 4 nicht anfordern. Eine Stopphase ab 7 bliebe bis
   zur Fehlerentscheidung gesperrt. Der Übergang 1 auf 0 ist zulässig.
4. Die beiden Empfangsaufrufe bei `0x32acc` und `0x32ad6` erfordern
   eine Stopphase. Der Aufruf bei `0x9e46` benötigt die Startlinie oder
   einen laufenden Abschluss. Für `0x9f3a` müsste der Dienstzustand
   null sein. M116 selbst übergibt 3, alle elf erreichbaren inneren
   Aufrufer übergeben Werte zwischen 1 und 4. Damit kann bis zum
   betrachteten TX keine Markierung hinzukommen.

Die [Gegenproben](heatwait_controls.py) öffnen jede der sechs
Verzweigungen zur Empfangsroutine einzeln. Dann kehrt jeweils ein
Graphweg zur Markierung zurück. Sie prüfen außerdem sechs Gruppen
von Rückwegen und die Taktgrenze bei 77 und 78. Aus
`research/task0032-ports` mit aktiven Assertions ausführen.

```sh
python3 -B joint/heatwait_marker.py /pfad/1b16d032 /pfad/2995.zip
python3 -B joint/heatwait_controls.py /pfad/1b16d032 /pfad/2995.zip
```
