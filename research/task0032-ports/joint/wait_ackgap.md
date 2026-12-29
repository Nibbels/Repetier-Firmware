# X44 · Können ACK16 und ACK17 zusammen im Sendering stehen?

**Wenn anfangs höchstens sieben Bytes im Software-Ring stehen,
ist das letzte alte Byte vor der nächsten Veröffentlichung entnommen.**
Das gilt für die regulären binären G1 von N16 bis N21 im
[frühen Auftrag](../solo_endpoint_binary.py) unter den unten
angegebenen Bedingungen. Bei sieben Bytes pro Antwort bleiben
damit auch direkt nach jeder dieser Veröffentlichungen höchstens
sieben im Ring. Eine ältere Ausgabe kann noch in UDR oder im
Schieberegister liegen. UDRIE0 kann trotz leerem Ring gesetzt sein.

Mit der [Vorlaufprüfung der Heizfreigaben](wait_column.md) entfällt
damit für solche Aufrufe die ganze untersuchte Gruppe mit verschachteltem
TX. Das setzt zusätzlich den dort geprüften Reglerweg und die
dortigen Vorlaufbedingungen voraus. Die ursprünglichen Paarzahlen
bleiben bestehen.

## Wie viel Arbeit liegt zwischen zwei Veröffentlichungen?

Der [Prüfer](wait_ackgap.py) führt `GCodeInput::readFromSerial`
ab `0x1037c` auf jedem der vier Bilder aus. Die Veröffentlichung
endet jeweils nach dem STS bei `0x2a02a` an den TX-Kopf `0x066a`.
Bei zwei unmittelbar aufeinanderfolgenden Aufrufen mit N16 und
N17 liegen die 44 Bytes schon im RX-Ring ab Position 90. Die
beiden Befehlsslots sind frei, der TX-Ring ist anfangs leer.
Zwischen den Aufrufen stellt der Prüfer verschiedene Zahlen
bereits entnommener Bytes ein. Die Zeiten enthalten alle
Vordergrundbefehle der beiden Ausschnitte zwischen den
Veröffentlichungen einschließlich der RX-Pumpe.

| Vorgabe vor dem zweiten Aufruf | Eigene Takte zwischen ACK16 und ACK17 |
|---|---:|
| Keine Entnahme | 5.090 |
| Eine bis sechs Entnahmen | 5.084 |
| Sieben Entnahmen und TX aus | 4.947 |

Die drei Werte sind isolierte Ausführungen. Der erste Fall hält
TX künstlich an. Der dritte setzt alle Entnahmen schon vor dem
zweiten Aufruf voraus, ohne dafür Zeit zu verbuchen. Für ein
Druckfenster sind die folgenden **Untergrenzen** nützlicher.
Sie lassen nach der vorherigen Veröffentlichung schon den Rest
des vorherigen Aufrufs und die gesamte Arbeit im Aufrufer weg.

| Paket bis zum neuen TX-Kopf | Ab erstem produktiven readFrame | Ab readFromSerial | Wenn der alte Ring bis dahin belegt bleiben soll |
|---|---:|---:|---:|
| N16 | 4.567 | 4.756 | 4.887 |
| N17 | 4.578 | 4.767 | 4.898 |
| N18 | 4.591 | 4.780 | 4.911 |
| N19 | 4.603 | 4.792 | 4.923 |
| N20 | 4.508 | 4.697 | 4.828 |
| N21 | 4.518 | 4.707 | 4.838 |

## Voraussetzungen für die Reihenfolge

* Geprüfte V2-Pakete mit korrekter Nummer, 22 Bytes, gesunder
  Betrieb, kein Fehler, keine Wiederholung oder fremde Ausgabe.
  Vor der ersten betrachteten Pumpe stehen höchstens sieben Bytes
  an. Dieser Einstieg ist separat zu belegen. Im Versuch ist die
  vorige Antwort schon vollständig veröffentlicht. Ein G1 des
  nächsten Pakets wird erst danach gelesen.
* Für jeden produktiven Aufruf gelten die geprüften Pfade von
  `readFromSerial`, `readFrame` und dem Transportdienst. Kein
  offenes ACK beim Eintritt, ein freier Kommando-Slot, kein
  ausgeliehener Text und bereits ein verfügbares Byte beim
  ersten Verfügbarkeitstest. Keine verborgene zusätzliche Sperre,
  gültige Objekte, Register, Ringindizes, Stack und Speicherbesitzer.
  Der Prüfer übernimmt den vorangegangenen, unveränderten Teil
  des Pakets. Die letzte Entnahme eines Teilaufrufs sieht danach
  einen leeren Empfänger oder einen abgeschlossenen Rahmen.
* Im [Eingabepfad](../../../Repetier/GCodeInput.cpp) endet
  `readFrame` nach dem ersten vollständigen Rahmen. Vor einem
  weiteren Rahmen muss die vorherige Bestätigung veröffentlicht
  sein. Bei höchstens sieben belegten Plätzen und mindestens
  56 freien passt die nächste Antwort mit sieben Bytes in einem
  Stück. Die Pfade mit aufgeschobener Bestätigung, Sperre oder
  zusätzlicher Meldung sind getrennt zu untersuchen.
* Bis die bisherigen Bytes entnommen sind, muss UDRIE0 gesetzt
  sein. Bei einem direkt vorausgehenden ACK liegt das Wiederfreigeben
  nach dem Schreiben von `tx_.head` noch vor der Rückkehr zur
  nächsten Pumpe. Ausschließlich der normale TX-Dienst entnimmt
  Bytes. Für jeden einzelnen produktiven Aufruf gelten die
  [Zeitbudgets](wait_column.md#vorlauf-bis-zur-betrachteten-stelle)
  vom Eintritt bis zur Rückkehr bzw. bis zur Veröffentlichung.
  Zwischen zwei solchen Aufrufen darf die CPU andere Aufgaben
  ausführen. Weitere Entnahmen helfen, Nachfüllen ist ausgeschlossen.

## Abrechnung je Pumpenaufruf

Der AVR-Prüfer vergleicht jeden Zeitabstand mit einer zweiten
Befehlsrechnung. Er kontrolliert die RX-Entnahmen bei `0xf65e`,
die Rahmenbytes, die neue Liniennummer, den G1-Slot, die
Antwortbytes und die Veröffentlichung. Die ersten 21 Bytes
werden zunächst mit N16 durch alle Teilaufrufe geführt. Vor dem
letzten Byte bestimmt der gemeinsame Binärkopf die Länge. Nutzdaten
werden bis zur vollständigen Länge nur kopiert. Für das abschließende
Stück führt der Prüfer die sechs Pakete einzeln aus, einschließlich
Prüfsumme, Dekodierung und Dezimaldarstellung der Antwort.
Das ergibt 231 + 6 × 22 = 363 Ausschnitte je Bild.

Im Widerspruchsfall ist mindestens ein altes Byte bis zum
neuen TX-Kopf im Ring. Daher nimmt jede produktive Pumpe am
Anfang den aktiven Transportweg, ein unvollständiger Besuch
auch am Ende. Die drei geprüften Abfragen der Sendefrist
benötigen von `0xd4c0` bis `0xd476` je 19, 25 oder 31 Takte.
Für die garantierten Auswahlpunkte entfallen alle Stellen darin.
Der Abstand der übrigen Punkte wird auf die kürzeste Dauer
verkürzt. Die höchste Zahl möglicher konkurrierender Dienste
verwendet dagegen jeweils die längste Dauer.

Der Anfang bis `readFrame` kostet so mindestens 320 eigene Takte.
Ohne den vorausgesetzten Rückstand genügen 189. Ein positiver
Vorschaurest fügt bei `0xf668` pro betroffenem Byte zwei Takte
hinzu. Der zweite Schreibslot fügt beim Umschlag über `0x10292`
einen Takt hinzu. Für die Mindestauswahl werden beide Zusätze
weggelassen, beim Zeitbudget für fremde Dienste voll berechnet.
Die Kontrollfälle wechseln außerdem die Slotbelegung und prüfen
den Indexumschlag beider Ringe.
Für die getrennte Untergrenze ohne TX-Bedingung zählt bei einem
Teilaufruf nur `readFrame` bis vor dessen Epilog bei `0xf512`.

## Alle Aufteilungen des Pakets

Ein Teilaufruf beginnt mit i gelesenen Bytes und endet mit j,
wobei 0 ≤ i < j ≤ 22. Die [Intervallrechnung](wait_column.md)
gibt jedem Teilaufruf erneut bis zu 640 eigene Takte bis zum
ersten freien UDR. Für k Schreibdienste folgen k frei platzierbare
geschlossene Intervalle. Bleiben mehr Auswahlpunkte übrig als
konkurrierende Dienste möglich sind, reichen k Schreibdienste
nicht. Die Rechnung prüft k = 0 bis 6. Sie fordert höchstens
sieben Entnahmen oder einen bereits leeren Ring. Auch im
Schiebemodell werden nur die 566 Takte je Intervall verwendet.
Ein ununterbrochener Zeichenstrom ist nicht erforderlich.

Für jede Grenze j minimiere die bisher erforderliche Zahl bis i
plus den Wert des Teilaufrufs von i bis j über alle i. Das erfasst
alle 2²¹ = 2.097.152 Aufteilungen je Paket. Die drei Mindestzeiten
oben verwenden denselben Vergleich. In allen Zeitrechnungen
erreicht ein einziger Aufruf das Minimum.

| Eingabe | wait, 608 | mixed, 608 | wait, 566 | mixed, 566 |
|---|---:|---:|---:|---:|
| N16 bis N19 | 7 | 7 | 7 | 7 |
| N20 und N21 | 7 | 6 | 7 | 7 |

Die sechs bei `mixed` und 608 sind eine Grenze des Nachweises.
Schon beim ungeteilten Paket N20 reicht diese Rechnung nur für
sechs Entnahmen. Das verwendete [Schiebemodell](wait_prior.md)
mit 566 schließt die Lücke. Die Induktion über alle sechs
Antworten braucht diese stärkere Annahme ab N20, wenn das
weitere Budget gilt. Keine der Rechnungen setzt den Empfang der
Antwort beim Host mit der Entnahme aus dem Sendering gleich.

## Wiederholung

Ab `research/task0032-ports` mit [den Referenzeingaben](../solo_auto.md#wiederholen)
und aktiven Assertions ausführen.

```sh
python3 -B joint/wait_ackgap.py "$W/source" "$W/2995.zip" "$W/1431.zip" "$W/3000.zip" "$W/1436.zip" --jobs 4
python3 -B -m unittest joint.wait_ackgap_test joint.wait_column_test joint.wait_ack_test joint.wait_chain_test joint.wait_tx_test
```

Die vier Bilder stimmen in 1.197 abgerufenen Befehlsadressen und
im Ergebnis überein. SHA-256 der Ausgabe mit Zeilenumbruch
`878ae4270294728b8f3005386de7a7ef44e7a0be7d8380bb74b548b07528c428`.
Die [Tests](wait_ackgap_test.py) prüfen kurze Aufteilungen durch
vollständiges Aufzählen und die Grenzen der verdeckten Intervalle.
Keine unbedingte Aussage über alle Druckverläufe oder Hardware.
`conditional=True`, `runHistory=False`, `releaseProof=False`.
