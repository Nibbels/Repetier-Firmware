# X44 · Welche Antworten erreichen die Bettfreigabe?

**Eine einzige ältere Antwort wie `ok 17` mit CR und LF reicht in
allen drei untersuchten Reglerabläufen nicht aus.** Bei der früheren
Hotend-Erneuerung müssten für die [vorbereitete N21-Folge](wait_inflight.md)
je nach Pfad mindestens **14, 15 oder 17 Bytes** im Software-Sendering
stehen. Das sind notwendige Bedingungen. Weder ein hinreichender
Rückstau noch ein gemeinsamer Eintritt aus einem Druck ist damit belegt.

## Zwei Freigaben im selben Reglerdurchlauf

[Der Prüfer](wait_ack.py) führt ab `Extruder::manageTemperatures()`
den Code der vier X44-Abbilder bis hinter die zweite positive Freigabe
aus. Beide Regler haben vorbereitete frische Messungen, Sollwerte von
200 und 60 °C und ADC-Rohwerte von 2.950 und 3.456. Die PID-Grenzen setzt der verknüpfte
Aufruf von `updateTempControlVars`. Die drei Beispiele verwenden
einen Erstwert ohne gültige PID-Historie oder eine vorige Messung mit einer
gefilterten Steigung von null bzw. eins. Die Unterbrechung wird bei
der CLI `0xe438` des Betts betrachtet. Die Freigaben ab der CLI kosten
jeweils 381 und 392 eigene Takte. Für die Rechnung zählt ab dem Beginn
des früheren TCNT3L-Lesens bei `0xe4d4` nur die Arbeit bis **vor** der
zweiten CLI. Die Wartezeit des eigentlichen Z-Dienstes kommt erst danach.

Die Rechnung verlangt den jeweiligen geprüften Befehlsweg, die
I-Bit-Folge und unveränderte Takte im Vordergrund. Die Eingaben des
Interpreters einschließlich seiner Beispieluhren bestimmen diese Wege.
Die **zusätzliche** Zeitgrenze ergibt sich separat aus dem
[vorbereiteten Wartefall](wait_erx.md). Wenn OCR3A = 14.400 aus dieser
Hotend-Erneuerung stammt, war TCNT3 dabei 1.900. Bei TCNT3 = 2.000
vor der Bett-CLI, unverändertem Teiler 256 und ohne Ablauf, Ersatz
oder Neustart der Freigabe bleiben höchstens
(100 + 1) × 256 − 1 + 2 = **25.857 CPU-Takte**. Zwei Takte decken
das LDS ab. Die Probenläufe selbst simulieren keine solche gemeinsame
Uhr. Auch die Leistungswerte sind Beispiele für denselben Zeitpfad.

## Wie viele Gelegenheiten bleiben dem Sender?

Vorausgesetzt sind der ungestörte serielle Betrieb mit 640 Takten
je Byte, unveränderte Freigabe von Sender und Empfänger, gültiger
Stack und keine weitere Veröffentlichung. Der Prüfer überwacht im
Vordergrund Schreibzugriffe auf Ringindizes, Veröffentlichung, UCSR0B
und UDR0. Die Interrupts dürfen hier keine neue Ausgabe anfordern.
Bei leerem Ring beendet der nächste UDRE-Dienst die Freigabe. Damit
muss UDRIE0 schon am Anfang und dann durchgehend gesetzt sein, wenn
der Sender am Ende noch unterbrechen kann.

1. Zähle nur die Takte des Vordergrunds. Die erste Grenze, jede
   gesperrte Grenze und jeweils der erste Befehl nach SEI oder einer
   SREG-Ausgabe entfallen. Der nach RETI fortgesetzte Befehl gehört
   bereits zur Grenze, an der der Dienst ausgewählt wurde.
2. UDR ist anfangs spätestens nach 640 Takten wieder frei. Nach jeder
   schreibenden TX-Auswahl kann die Hardware höchstens weitere 640
   **Vordergrundtakte** verdecken. Während des TX-Dienstes und aller
   Unterbrechungen steht diese Zählung still. Gib jeder solchen Auswahl
   vorsichtshalber ein frei platzierbares, beidseitig geschlossenes
   Intervall der Länge 640. Das deckt auch verschachtelte TX ab.
3. Am letzten betrachteten Punkt darf ein optimales Intervall entweder
   enden oder den Punkt auslassen. Im ersten Fall verbleiben die Punkte
   vor dem linken Rand mit einem Intervall weniger. Im zweiten kommt
   ein unbedeckter Punkt hinzu. Das Minimum liefert die kleinste noch
   zu erklärende Anzahl höher priorisierter Auswahlen.
4. An jeder unbedeckten Grenze muss bei weiter aktivem Sender ein
   anderer Dienst mit Vorrang gewonnen haben. Jede solche Grenze
   braucht einen eigenen Vektoreintritt direkt aus dem Vordergrund.
   Die kürzesten Wege bis RETI kosten in den vier Bildern mindestens
   149, 121, 232, 80 und 66 Takte für Timer1, A, B, Überlauf und RX.
   Der Prüfer lässt alle Verzweigungen zu und berechnet CALL samt
   regulärem Rückweg mit nur einem Takt. Verschachtelte Arbeit und
   die TX-Dauer selbst werden nicht zusätzlich berechnet.
5. Als einzige billigere Konkurrenten als A kommen im betrachteten
   Betrieb RX und Überlauf in Frage. Selbst mit drei übernommenen
   Empfangsbytes und einem alten Überlauf-Flag sind in 25.857 Takten
   höchstens 3 + 1 + ⌊25.857 / 640⌋ = 44 RX und
   1 + 1 + ⌊25.857 / 16.384⌋ = 3 Überläufe möglich. Die Rechnung
   vergibt zuerst die billigsten Dienste. Andere Interruptquellen
   mit Vorrang, künstliche Flags oder kürzere Byteabstände sind
   ausgeschlossen.

| Verlauf | Eigene Takte | Offene Grenzen nach 640 | Zugestandene TX-Schreibzugriffe k | Mindestens übrige Grenzen | Erforderliche Takte bei Einhaltung der Zeitgrenze |
|---|---:|---:|---:|---:|---:|
| Erstwert | 6.385 | 3.776 | 8 | 291 | 39.053 |
| Konstanter Wert | 6.970 | 4.200 | 9 | 262 | 36.129 |
| Steigung eins | 8.193 | 5.114 | 11 | 226 | 32.996 |

In allen drei Zeilen entsteht ein Widerspruch zu 25.857. Selbst mit
einem beliebigen Anfangszustand der beiden Sende-Hardwareregister
muss UDRIE0 daher aus sein oder der Sender hat bereits mindestens
k + 1 Bytes aus dem Ring entnommen. Für m verbleibende Softwarebytes
sind anfangs mindestens k + 1 + m nötig. Die [zwei schreibenden TX](wait_train.md)
brauchen mindestens m = 2. Die Präparation mit `ok 17` benötigt m = 5,
die mit Markertreffer m = 6. Bei k + 1 Intervallen bleiben für diese
drei Wege bereits null unbedeckte Punkte. Eine Aussage über die
tatsächliche Ausführbarkeit folgt daraus nicht.

## Wiederholung

Mit [den gebundenen Eingaben](../solo_auto.md#wiederholen) und aktiven
Assertions ab `research/task0032-ports`. Je Bild werden 3.340 verschiedene
Befehlsadressen abgerufen. Der Bericht einschließlich Zeilenumbruch
hat SHA-256 `079d08e8ab10b4acd02537f15a0455ed8f545b85bb5c2b00649881013a6870a0`.
Die [Tests](wait_ack_test.py) prüfen die Rechnung unter anderem durch
vollständiges Ausprobieren kleiner Intervallmengen.

```sh
python3 -B joint/wait_ack.py "$W/source" "$W/2995.zip" "$W/1431.zip" "$W/3000.zip" "$W/1436.zip" --jobs 4
python3 -B -m unittest joint.wait_ack_test
```

`prepared=True`, `conditional=True`, `runHistory=False`,
`physicalAcceptance=False`, `releaseProof=False`.
