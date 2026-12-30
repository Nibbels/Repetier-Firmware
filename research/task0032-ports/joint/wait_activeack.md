# X44 · ACK-Frist vor dem vollen Transportstopp

**Beim produktiven inneren X mit `0xe802 × 0x27812` über `0x711a`
kann die ACK-Frist unter den folgenden Bedingungen nicht die erste
Störung sein.** Im Sendepuffer dürfen beim Vormerken alle 63 Plätze
belegt sein. Bis zu einem noch scheiternden Versuch kommt kein anderes
Byte hinzu. Das Alter bei der Prüfung beträgt höchstens **1.803 ms**.

## Geltung

Arduino #2995, [Referenzauftrag mit Vorlauf](wait_activedirect.md)
bei korrekt und in Reihenfolge verarbeiteten Befehlen, ohne Panelaktion,
Scan oder weitere Einspeisung. Der Auftrag enthält weder G20 noch M111.
Es gelten die dortigen Annahmen zu Queue, Stapel, Objekten, unveränderten
Aufruferdaten und den geprüften Schreibern. Insbesondere keine fremden
indirekten Schreibzugriffe auf die hier geprüften Zustände.

Beginn am ersten äußeren Schleifenkopf mit gesundem Protokoll und ohne
vorgemerktes ACK, Druckphase 0 oder 1, Pause, Startlinie, Scan, Thermikbit
2 von `0x06b9` und thermische Meldung `0x08bf` jeweils null. Gesucht
ist der erste [Wechsel von Wiederholungsphase 0](wait_activereplay.md)
über die ACK-Altersprüfung. Kein früherer anderer Fehler, kein Reset,
Terminal null bis zur Aufnahme des vollen Stopps. Für die Zeitrechnung
gelten alle [Uhr- und Dienstbedingungen](wait_activeclock.md), insbesondere
die durchgehend gültige Timer5-Frist und die beiden Sendefenster je
vollständigem Temperaturdurchlauf. Die Zahl der Aufrufe zur Z-Korrektur
braucht für diese ACK-Grenze keine eigene Schranke.

## Warum keine zusätzliche Ausgabe dazwischenpasst

1. **Vormerken und Rückkehr.** Der [Prüfer](wait_activeack.py) verfolgt
   ab `0x36e64` beide Rücksprünge aus dem Vormerken, den Rücksprung aus
   `readFrame` sowie alle möglichen äußeren Fortsetzungen. Die frühe
   Eingabe bei `0x9e46` scheidet mit Startlinie null und Druckphase
   0 oder 1 aus. Im Profil schreiben nur `0x32d5a` und `0x36ed2`
   die Phase, jeweils 0 und 1. Bei `0x9f3a` muss der periodische
   Dienst mit Zustand 0 laufen. Von neun Aufrufstellen erlaubt das nur
   `0x364e0`. Keine liefert Zustand 3 für die Ausgabe bei `0x9eee`.
2. **Ausstehende Antwort.** Nur ein erfolgreicher Versuch bei `0xd430`
   löscht die Vormerkung. Dann entfällt die Altersprüfung dieses ACK.
   Andernfalls sperren `0x10468` das nächste Lesen samt `wait` und
   `0xf418` die Meldungen von `keepAlive`, einschließlich `processing`.
   `0xf13c` verschiebt die Befehlsausführung. Nach einem angenommenen
   Fristfehler melden die Tests bei `0x103e4` oder `0x10498` sofort
   den Fehler. Weitere Dienste verlassen `0xf258` vor einem neuen Versuch.
   Bis zum Stopp bleibt die Vormerkung erhalten.
3. **Bewegungsqueue.** Schon mit allen Rückwegen aus der Diagnose gibt
   es so keine neue Veröffentlichung bei `0x17076`. Der produktive
   Schritt verlangt deshalb seit dem Vormerken eine durchgehend positive
   Queue. Damit entfallen Inaktivitätsausgaben über `0x32bb6` und die
   [Diagnosewege nach der letzten Veröffentlichung](wait_activedirect.md).
4. **Pause und Druckwarnung.** Erst Terminal null erzwingt im alten
   Timer1 `0xe884 → 0xe8ae`. Damit führt jeder betrachtete X-Weg über
   die Pauseprüfung bei `0xe8c0` mit Ergebnis null. Ohne diese
   Terminalbedingung gibt es einen Umweg. Keiner der elf direkten
   Pausenschreiber des Profilgraphen schreibt 0 oder 9. Der indirekte
   Reset bei `0x1ec1a` bleibt zunächst über `0x1d794` erreichbar.
   Diese Rückkehr zum Druck verlangt bei `0x1d57e` Phase 9. Die anderen
   Resetwege scheiden bereits über Terminal, Profil und belegte Queue
   aus. Eine gesetzte Pause bliebe daher gesetzt. Die DMS-Warnung bei
   `0x33244` führt vor einem weiteren Transporttest zwingend zum
   Pausenauftrag bei `0x3325e`. Bei noch freier Pause setzt er unter
   diesen Bedingungen die Pause. Damit entfallen die Warnung selbst
   und die Ausgaben über `0x32cdc` und `0x333ba` für diesen X-Fall.
5. **Temperaturmeldungen.** Der Zugang über `0x2c274` verlangt ein
   gesetztes Terminal. Der andere Zugang zu `0x2ba20` verlangt eine
   thermische Meldung. Die erste Bestätigung bei `0x2b4da` sieht
   Thermikbit 2 noch frei und liefert 1 zurück. Alle drei Aufrufer
   erreichen dann vor einer weiteren Ausgabe aus der Meldung oder
   Transportprüfung den thermischen Stopp bei `0x2773e`. Dieser setzt
   bei freiem Terminal den Wert 4.

Im verbleibenden Graphen mit 22.692 Befehlsadressen ist `0xd430`
der einzige Aufruf von `tryWriteSpan`. Der blockierende Einzelschreiber
ist unerreichbar. Bei gültigem Puffer und 1 bis 8 Byte kann der Versuch
nur an fehlendem Platz scheitern, vor jeder Veröffentlichung.

## Alter beim abgelehnten Versuch

Bei Länge s müssen an der Platzprobe `0x29fe8` noch mindestens
`64 − s` Plätze belegt sein. Ohne weitere Veröffentlichung bleibt
der Ring durchgehend belegt und höchstens `s − 1` Entnahmen sind möglich.
Die Zeitprobe `0xd3de` liegt davor. Spätere Entnahmen beeinflussen
ihr Alter nicht. Mit D = 3.200.512 Takten reichen nach der
[Timer5-Rechnung](wait_activeclock.md) `640 + (s + 1) × D` Takte.

| Vorgemerkte Zeile | Bytes | Entnahmen bis | Alter bis |
|---|---:|---:|---:|
| 0 im Vorlauf | 6 | 5 | 1.402 ms |
| N15 bis N99 | 7 | 6 | 1.602 ms |
| N100 bis N273 | 8 | 7 | 1.803 ms |

M110 bestätigt N14 gesondert. Ein zusätzliches Byte bei s = 8
würde mit dieser Rechnung die Grenze von 2.000 ms bereits verfehlen.
Ausgaben vor dem Vormerken müssen keine eigene Mengengrenze erfüllen.
Die separate Fortschrittsfrist, Empfang und andere Fehlerursachen
sind eigenständig zu behandeln.

## Nachprüfung

Ab `research/task0032-ports` mit aktiven Assertions, NetworkX 3.4.2,
Quellstand `1b16d032` und dem Sketch-Verzeichnis `Repetier` unter
`$W/Csrc`. Bei vollständigem Quellbaum genügt dieser als erstes Argument
und das dritte entfällt.

```sh
python3 -B -m unittest joint.wait_activeack_test joint.wait_activeclock_test joint.wait_activereplay_test
python3 -B joint/wait_activeack.py "$W/source" "$W/2995.zip" "$W/Csrc" | tail -1 | sha256sum
```

Der verknüpfte Prüfer verwirft 20 Operandänderungen. Das einzelne
Öffnen von 15 Sperren bringt jeweils andere Sender im Graphen zurück.
520 vorbereitete Aufrufe prüfen für alle betrachteten Zeilennummern
genau passenden Platz und einen Platz zu wenig, jeweils über den
Uhrüberlauf. Die [Tests](wait_activeack_test.py) prüfen zusätzlich
alle Ringpositionen und möglichen Entnahmen bis zur Platzprobe.

SHA-256 der letzten Zeile samt Kennung und LF
`88058dbfba8af09102d4dc5134399ae47797140a365b33067a2b457d5b2bcf49`.
Keine Aussage über eine vollständige Druckfahrt, keine allgemeine
Paarreduktion und keine Hardwarefreigabe.
