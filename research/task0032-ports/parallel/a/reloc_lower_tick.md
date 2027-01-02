# H1 · Vom übernommenen Lower zum neuen Z-Ziel

Stand 02.01.2027, RF2000-X44 Solo, 64cd6eef. Der
[ELF-Prüfer](reloc_lower_tick.py) schließt an die [Übernahme](reloc_drain_lower.md)
bei 0x1068e an. Die nächste Veröffentlichung ist im regulären
Betrieb durch **6.662.656 Takte oder 416,416 ms** bedingt begrenzt.
Die Rechnung benutzt die Schutzfrist. Sie sagt weder eine Wartezeit
dieser Größenordnung voraus noch beweist sie das Ausbleiben des
Schutzablaufs. Bis zum letzten physischen Z-Puls ist ein weiterer
Nachweis nötig.

## Geltungsbereich

Fortgesetzter regulärer Betrieb mit laufendem Timer5 ohne abgelaufenen
Vergleich. Jeder COMPB wird vor dem nächsten bedient, ohne verlorene
Termine. CMP bleibt eingeschaltet, Kalibrierung gültig und der eben
übernommene Offset stabil. Keine weitere Minimumänderung, kein Editor,
keine Speicherverletzung. Wie beim [Nachweis des Vordergrundfortschritts](reloc_drain_progress.md)
gelten die dortigen Ausschlüsse für die periodische Bedienung.
Eine reguläre XY-Folgefahrt ist jetzt zugelassen. Zwischen den
Besuchen verbraucht kein anderer Weg das CMP-Bit und erneuert
kein anderer Weg Timer5. Insbesondere keine Sonderbedienung beim
Start, im Notfall, beim EEPROM-Zugriff oder Abschalten der CMP,
kein verschachtelter Dienst und keine zweite Erneuerungsquelle.
Die Prüfung nennt sämtliche direkten Aufrufstellen in den Bildern.
Die Zulässigkeit dieser Bedingungen für beliebige Befehlsfolgen
ist damit nicht bewiesen.

## Reihenfolge

1. COMPB erhöht OCR0B um 64, Abstand 4.096 CPU-Takte. Das
   Countdown-Byte startet laut .data mit 62. Bei null folgen
   abwechselnd 63 und 62. Der Store 0x2b78e setzt 0x0504.
   Von einer beliebigen Phase sind es bis zum nächsten Setzen
   höchstens 63 Perioden plus eine für die Bedienung, also
   262.144 Takte. Ein schon gesetztes Bit darf gesetzt bleiben.
2. Der reguläre Aufruf 0x11336 liest das Bit. Bei gelesenem
   Nullwert überspringt CPSE den Löschstore. Ein später eintreffender
   Tick bleibt erhalten. Bei gelesenem Einswert kann ein erneutes
   Setzen zwischen Lesen und Löschen zusammenfallen. In diesem Fall
   steht die Neuberechnung bereits fest. Bei regulärer Rückkehr
   erreicht der Weg 0x11390 zwingend vor 0x1139c. Nur ein schon
   an der Nullabfrage vorbeigelaufener Besuch kann nach dem ersten
   Setzen noch ohne Aktualisierung Timer5 erneuern. Danach erzwingt
   das Bit die Berechnung vor der nächsten Erneuerung. Ein früherer
   anderweitiger Aufruf der wirksamen Neuberechnung verkürzt den Weg.
3. Der lokale Befehlsgraph der Berechnung enthält beide Meshwege
   und alle Verzweigungen der Quantisierung. Bei den angegebenen
   Freigaben erreichen alle Pfade 0xf074. Der effektive Offset wird
   mit dem Geometrieanteil addiert, Z-Ziel und ECMP-Verhältnis stehen
   unter derselben Sperre von 0xf0c2 bis 0xf120. Bei passendem
   Offset in Stufe 1 folgt außerdem der Wechsel in Stufe 2.
4. Eine Restfrist und höchstens eine Erneuerung ergeben ab dem
   Setzen höchstens 2 × 3.200.256 Takte bis zur Veröffentlichung
   oder einem Timer5-Vergleich. Die Summe enthält das Warten auf
   das Setzen. Sie beginnt erst bei Übernahme des Lower.
   Der [Hosttest der Folgefahrt](reloc_lower_follow.md) behandelt
   die Zustellung bei vorgegebenen Z-Gelegenheiten.

## Wiederholung

Wie bei der Übernahme mit beiden X44-Archivpaaren und dem dort
gebundenen avr-objdump ausführen.

    python3 -B parallel/a/reloc_lower_tick.py "$FW" "$OBJDUMP" 3006.zip 1442.zip 3007.zip 1443.zip

Je ELF 46 und 19 lokale Adressen am B-Eintritt und Setzpfad,
77 und 46 im regulären Besuch mit und ohne Tick, 657 und 73
vor und ab Offsetlesen. 18 verworfene Änderungen auf beiden Bildern
zusammen. Rückkehr der aufgerufenen Unterprogramme ist vorausgesetzt.
