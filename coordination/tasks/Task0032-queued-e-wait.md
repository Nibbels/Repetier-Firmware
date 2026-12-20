# Task0032 · Empfang am Ende eines Queue-Segments

## Fragestellung

Erreichen vier aufeinanderfolgende Bytes bei 250 kBaud den Empfangsring vollständig, wenn der letzte X-Schritt schon beendet ist und Timer0 noch die restlichen E-Schritte ausgibt? Pro Byte müssen die richtigen Daten in der richtigen Reihenfolge ankommen. Zusätzlich verlangt der Test jeweils weniger als 1.280 Takte von RXC bis zum Ende des UDR-Lesens. Keine vorzeitige Freigabe des Segments, kein fehlender E-Puls und kein verpasster Timer1-Vergleich.

## Reproduktion vor der Änderung

Das lokale Replay der von GitHub gebauten Bilder [#2943](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49956613411) und [#2947](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50573533773) liefert bei beiden dieselben Ergebnisse. Zwei vorbereitete Segmente mit je sechs X- und E-Schritten, nominal 5.000, Übergang 950, ohne Advance. E-Korrektur 1/32 mit einem Rest von 20/32 vor dem ersten Segment. Das ergibt zwölf X-Pulse und dreizehn E-Pulse. Timer1 wird erstmals nach 2.480 CPU-Takten fällig. Der Empfang beginnt nach der letzten fallenden X-Flanke. Erstes RXC bei 262.100, danach alle 640 Takte. Das Modell setzt vom Start bis RXC 616 Takte an.

| Bild | E-Intervall in Timer0-Ticks | Erstes RXC bis UDR in CPU-Takten |
|---|---:|---:|
| RF1000 | 36 | 1.418 |
| RF2000 | 36 | 1.572 |
| RF2000v2 | 40 | 1.572 |
| RF2000-X44 | 36 | 1.498 |

Beide SREG- und beide Peripherie-Reihenfolgen verlieren bei 263.404 das dritte Byte. Gelesen werden die Indizes 0, 1, 3. Die Firmware setzt Fehlerbit 8 und übernimmt nur die beiden ersten Bytes. Bei 180 Takten früherem Empfang oder ohne E-Korrektur kommt der Burst an. Bei Übergang 958 und überlappender Kompensation verlieren RF2000 und v2 auch in vier weiteren Zeitlagen das dritte Byte.

## Änderung und Abnahme

Nur der erneute Besuch eines erschöpften Segments ändert sich. Timer1 ist bereits selbst gesperrt, TOP vorläufig auf 61.000 gesetzt und kein Schritt offen. Die vorhandene geschützte E-Abfrage bleibt atomar. Andere Interrupts dürfen davor und danach bis zur geschützten Timerprogrammierung laufen. Für den frischen Abschlussanker bleibt der gemeinsam genutzte TCNT1-Latch gesperrt. Die erste Wartezeit direkt nach dem letzten logischen Schritt bleibt bei TOP 1.000. Bei weiter bestehender physischer E-Schuld folgt der nächste Versuch mit TOP 1.280, jeweils vorbehaltlich der bestehenden Untergrenze am Vergleichsende. Das verlängert das angeforderte Wiederholungsintervall um 280 CPU-Takte oder 17,5 µs. Die Anzahl nötiger Wiederholungen kann sich ändern.

Ein isoliertes kurzes Freigabefenster verlagert die kritische Ankunft direkt hinter das Fenster. Auch eine Öffnung bis zum Timerabschluss allein lässt im Zeitmodell bei benachbarter Kompensationsphase noch über 1.280 Takte zu. Diese Voruntersuchungen am veränderten Ablaufmodell dienen der Auswahl. Die Entscheidung erfolgt an den neu gelinkten Bildern.

[Regressionsprüfung](../../tools/task0032/queued_e_wait.py) läuft über `advance-debt-linked.py` auf jedem Bild, einschließlich vier zusätzlicher Fälle mit Kompensation, ADC und wahlweise Timer3-Überlauf. Ausgabe unter `queuedEWaitRxCases`. Reproduktion aus dem Checkout mit `python3 -B tools/task0032/queued_e_wait.py firmware.zip --expect-overrun` für die beiden alten Archive und `python3 -B tools/task0032/queued_e_wait.py firmware.zip --sweep` für den Kandidaten.

Das ist eine endliche Prüfung eines angegebenen warmen Zustands. Die Erreichbarkeit vom Reset, alle möglichen Phasen, die Dauerlast von 20.000 B/s, die mechanische Qualität und die Ursache des gemeldeten Y-Versatzes bleiben getrennte Fragen.
