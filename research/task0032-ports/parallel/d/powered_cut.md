# M112 während der Mesh-Speicherung bei bestehender Heizfreigabe

**X44 auf 137bd167 erreicht den erwarteten M112-Einstieg.**
Im [CI-Lauf #3003](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53159083604/job/164615294004)
bricht dieser Worker bereits vor dem Planerfall mit E ab. Der
[lokale Prüfer](powered_cut.py) reproduziert den gesamten
X44-Fehlerdatensatz aus `task0032/linked-advance-debt.log` und
die genaue [Assertion in Zeile 156](https://github.com/Nibbels/Repetier-Firmware/blob/137bd1678cc3a74fe0a9a078c19d10f6c8c6aee3/tools/task0032/mesh_fault_linked.py#L135-L176).
Sie verlangt, dass entweder noch eine Busübertragung läuft
oder der EEPROM intern schreibt. Beides ist an dieser Grenze
bereits beendet. Der Firmwareaufruf zum Speichern ist noch aktiv.

## Uhr und Gegenprobe

Zeitnull des warmen verknüpften Versuchs, 16 MHz, alle Zeiten in
CPU-Takten außer den expliziten Timer3-Ticks. Originaleingaben
aus `_fault_at` für X44, Binary V2 mit 616 Takten bis zum
Abschluss, TWI-Kontrolllesung früh, keine Gleichstände. Dieselbe
aktive Heizung und Bewegung in beiden Fällen. Nur der Beginn der
zehn M112-Bytes auf dem Draht wird um eine Millisekunde versetzt.

| Größe | 106 ms, Gegenprobe | 107 ms, CI-Eingabe |
|---|---:|---:|
| Heizfreigabe, Maskenschreibzugriff | 1.620.865 | 1.620.865 |
| Erster M112-Start | 1.696.000 | 1.712.000 |
| Letztes Byte fertig | 1.702.376 | 1.718.376 |
| Letzte UDR0-Lesung fertig | 1.702.409 | 1.718.453 |
| Eintritt emergencyStop | 1.708.114 | 1.724.239 |
| Ab letztem Byteende | 5.738 | 5.863 |
| Größtes Lesealter aller 20 Bytes | 81 | 213 |
| Abstand Eintritt minus EEPROM bereit | −14.317 | +1.808 |
| Kleinster beobachteter Rest in Timer3-Ticks | 12.159 | 12.096 |

Beide Verläufe lesen alle 20 Bytes ohne Verlust. Der letzte
abgeschlossene CALL bei 0x334d8 führt zum tatsächlichen Eintritt
bei 0x70a0. Interrupts sind im äußeren seriellen Lock gesperrt.
Der Heizausgang ist hier noch hoch, Duty 255, Timer3-Maske 2,
eine Freigabe und ein Watchdog-Durchlauf. Die Prüfung endet **vor**
dem Abschaltpfad. Die Messwerte begrenzen weder einen beliebigen
Druckverlauf noch die Zeit bis zur elektrischen Abschaltung.

## Welcher Zustand bei 107 ms vorliegt

1. Der erste Seiten-STOP endet bei 1.642.431. Die fest vorgegebene
   Schreibdauer ist 80.000. Der letzte NACK-Poll endet bei
   1.721.174, also vor dem internen Abschluss bei 1.722.431.
   Der Prüfer vergleicht den vollständig geschriebenen Speicherinhalt.
   Kein neuer Profilwert ist im RAM veröffentlicht.
2. Hardware im Modell bei 1.724.239 frei, STOP-Bit gelöscht,
   `pending` und `transaction` leer. Die [Software](https://github.com/Nibbels/Repetier-Firmware/blob/137bd1678cc3a74fe0a9a078c19d10f6c8c6aee3/Repetier/TwiTransfer.cpp)
   muss den beendeten STOP erst noch abfragen. `active_` zeigt
   weiterhin auf die Adressprobe im Stack bei 8.411. Der Puffer
   steht auf Objekt + 4, Länge null und [Zustand 5](https://github.com/Nibbels/Repetier-Firmware/blob/137bd1678cc3a74fe0a9a078c19d10f6c8c6aee3/Repetier/TwiTransfer.h#L40-L41)
   ist StopAfterAddressNack. Genau dieser letzte Rahmen ist
   softwareseitig noch offen.
3. **Für A** die Gegenprobe bei 106 ms mit der bestehenden
   strengen Bedingung behalten. Für die spätere Kontrolle neben
   dem Speicherinhalt den oben genannten ausstehenden Poll
   nachweisen. Der bestehende Helfer `header_before_readback(False)`
   allein scheitert zusätzlich an Zeile 121, da er beide Zeiger
   bereits auf null verlangt. Der D-Prüfer ruft die unveränderte
   Prüfung `verify_header_program` direkt auf und prüft die beiden
   Zeiger sowie das noch nicht abgeschlossene Polling gesondert.

Die [ADS1100-Überlappung](recheck.md) ist eine andere Diagnose.
[A auf 589326b0](https://github.com/Nibbels/Repetier-Firmware/blob/589326b0ea542d09cdbaf20fb2b6e11184daf24a/research/task0032-ports/parallel/a/STATUS.md)
ordnet sie RF1000 zu. Im X44-Worker wirft
[`_fault_at`](https://github.com/Nibbels/Repetier-Firmware/blob/137bd1678cc3a74fe0a9a078c19d10f6c8c6aee3/tools/task0032/mesh_fault_linked.py#L218-L230)
den Fehler nach der Diagnose erneut. Die spätere
[Planerprüfung](https://github.com/Nibbels/Repetier-Firmware/blob/137bd1678cc3a74fe0a9a078c19d10f6c8c6aee3/tools/task0032/advance-debt-linked.py#L629-L684)
wird im selben Worker daher nicht erreicht.

## Reproduktion

Vom Forschungsordner, SOURCE auf 137bd167, Python 3.12 mit aktiven
Assertions und readelf. 34 Quelldateien gegen GitHub abgeglichen.
Die Abhängigkeiten und [das Archiv](recheck.md) sind an SHA-256
gebunden. Keine Änderung der gemeinsamen Testbedingungen.
Der 107-ms-Test erwartet den präzisen Abbruch. Die 106-ms-Probe
durchläuft die ursprünglichen Bedingungen erfolgreich.

```sh
python3 -B -m parallel.d.powered_cut "$SOURCE" 3003.zip
```

SHA-256 der sortierten Ergebniszeile mit LF
`81400ef5cb2629b31d8e592c5743a0076ceaf0bc25d9bd1bb8420e4f3defae1c`.
