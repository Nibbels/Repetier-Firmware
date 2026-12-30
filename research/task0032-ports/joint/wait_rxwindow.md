# X44 · Welche Verschiebungen der Byteenden denselben Ablauf ergeben

Der [Beobachter](wait_rxwindow.py) erfasst vom ersten G28 bis zum
Ende der vier Referenzfahrten für jedes Byte ein Intervall. Der Test
verlangt die unveränderten Prüfsummen der [vier Fahrten](wait_actual.py).
Alle Verschiebungen gelten für ganzzahlige CPU-Takte im selben Modell
mit gleicher Eingabe, gleicher Zeitbasis und anfangs leerem Empfänger.
Die zulässigen Hostabstände kommen als eigene Bedingungen hinzu.

## Entscheidung an der Befehlsgrenze

* Bleiben I-Bit oder Folgeanweisung gesperrt, ist RX hier ohne Einfluss.
  Dasselbe gilt, wenn Timer1 oder einer der Timer0-Vektoren 21 bis 23
  gewinnt. Die Priorität prüft der vorhandene Interpreter.
* Darf RX eingreifen und kommt stattdessen TX oder eine normale
  Anweisung zum Zug, muss das nächste noch ungelesene Byte später als
  dieser Takt eintreffen. Das ergibt die **untere Grenze** plus eins.
  Ein solcher Test verlangt eine leere Empfangs-FIFO.
* Wählt der Prozessor RX, muss das älteste ungelesene Byte spätestens
  jetzt vorliegen. Diese **obere Grenze** gehört zum Intervall. Die
  wirkliche Entnahme aus UDR0 erfolgt jeweils 33 Takte danach. Bei
  Rückstau ist zwischen zwei Auswahlen keine leere FIFO erforderlich.

Die beiden Registerlesungen von UCSR0A und UDR0 liegen ausschließlich
im gewählten RX mit gesperrten Interrupts. Der Beobachter prüft die
Programmstellen sowie alle Schreibzugriffe auf UCSR0A und UCSR0B im
betrachteten Abschnitt. RX und sein Interrupt bleiben aktiv. Das
Statusbyte sieht beim gewählten RX stets ein anstehendes Byte.
TX-Leerstand hängt im Modell allein von der bisherigen Ausgabe ab.
Die [Routine](wait_activeloss.md) wertet für den Verlust nur die
Fehlerbits aus. Vorausgesetzt sind fehlerfreie Zeichen auf der Leitung.

## Induktion über die gesamte Folge

Vom gleichen Ausgangszustand aus bleibt an jeder Grenze die Auswahl
gleich. Bei RX liest der Prozessor dasselbe Byte in derselben
Reihenfolge. Vorher darf ein weiteres Byte eintreffen. Ein drittes
wäre frühestens 1.280 Takte nach dem ersten möglich. Daher verlangt
der Prüfer für **jedes** Byte die strikte Frist auch bei seinem
frühesten zulässigen Ende. Damit kann kein früherer Überlauf die
Induktion voraussetzen oder unterbrechen. Ein Gleichstand beim
dritten Byte genügt nicht. Bei den ersten beiden zählt die
Auswertung einen Gleichstand vorsorglich als Rückstau.

Der Referenzhost sieht vor einem Blockwechsel nur die gemeinsame
Leerheit von ausstehenden und schon eingetroffenen Bytes. Die letzte
Entnahme liegt auf demselben Takt. Dasselbe gilt für Antworten und
deren Zeitpunkte. Verschobene Byteenden können Diagnosezeiten ändern.
Die Aussage betrifft die Ausführung der Firmware und deren Auswahl
der Interrupts. Die Hostfreigaben, der Paketinhalt und die Abstände
müssen zusätzlich zu den einzelnen Intervallen eingehalten werden.

Für jede Folge schneidet `bounds` das Intervall mit der vorgegebenen
Hostgrenze. Vorwärts erhöht das vorige früheste Ende plus Mindestabstand
die Untergrenze. Rückwärts begrenzt das nächste späteste Ende minus
Mindestabstand die Obergrenze. Beide Extremfolgen sind selbst zulässig,
weil jede Einzelgrenze das jeweilige ursprüngliche Ende enthält.
Beliebige Mischungen sind nur unter Einhaltung der Abstände zulässig.
Außerhalb dieser Klasse kann bereits eine einzelne geänderte Auswahl
einen neuen Ablauf erfordern.

## Nachprüfung

Ab `research/task0032-ports`, mit den [Eingaben der Referenz](wait_observe.py)
und einem neuen Ausgabeverzeichnis. Die 200, 275 und 500 ms vor N238
zweigen aus dem gemeinsamen Zustand bei 222 freigegebenen Paketen ab.
Bei einer nicht vollständig beendeten Fahrt, geänderten Hauptspur oder
abweichenden Anzahl von RX-Entscheidungen bricht der Lauf ab.

```sh
python3 -B -m unittest joint.wait_rxwindow_test
python3 -B joint/wait_rxwindow.py "$FW2992" "$ZIP2992" "$BOOT" "$OBJDUMP" "$APP2995" "$ZIP2995" "$OUT"
```

Die vier lokalen Dateien `rx-*.json` enthalten die Intervalle vor dem
Abgleich mit dem jeweiligen Host. Die [Tests](wait_rxwindow_test.py)
vergleichen die Extremwerte mit einer vollständigen kleinen Aufzählung
und prüfen Priorität, gesperrte Folgeanweisung, Rückstau und die
strikte Frist. Die Ausführung mit verschobenem Start und die Auswertung
der ganzen Fahrten sind eigene Prüfungen. Keine Hardwarefreigabe.
