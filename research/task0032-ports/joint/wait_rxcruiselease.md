# X44 · Timer3- und Timer5-Fristen vor und nach B27370

**Schon der Schleifenkopf bei C + 455.030 reicht, um einen
Fristablauf bis einschließlich +3.579.065 auszuschließen.**
Insbesondere muss dazu der Temperaturdienst von B27370 noch
keine neue Freigabe erteilt haben. Ab dem zweiten gebundenen
Schleifenkopf bei +2.245.911 reicht die Rechnung bis +5.180.601.
Beide Grenzen enthalten 2.528 Takte über das jeweilige Ende des
Timer0-Kalenders hinaus. C ist 120.474.342 auf Arduino #2995.

## Zwei getrennte Ausgangspunkte

Der [Prüfer](wait_rxcruiselease.py) bindet die Speicher- und
Registerbilder an die [erste Rückkehr](wait_rxwakecut.md) und
[die Rückkehr nach X457](wait_rxcruisecut.md). An beiden Stellen
sind Heizuhr und Watchdog aktiv. Der Fehlermerker ist null.
Die rohen Anforderungen betragen 250 und 0, TIMSK3 ist 2.
Nur der Hotendvergleich ist eingeschaltet. OCR3B ist noch null.

| Schnitt ab C | Vergleich | Letzter Schreibabschluss | OCR | Rest bei Schnitt | Rest bei Ende | Erstmals nur vier Schritte übrig | Flag |
|---|---|---:|---:|---:|---:|---:|---:|
| +455.030 | 3A | +396.336 | 51.077 | 12.270 | 67 | +3.595.034 | +3.596.314 |
| +455.030 | 5A | +401.445 | 51.067 | 12.290 | 87 | +3.600.154 | +3.601.434 |
| +2.245.911 | 3A | +2.071.681 | 57.622 | 11.820 | 356 | +5.270.554 | +5.271.834 |
| +2.245.911 | 5A | +2.136.732 | 57.846 | 12.074 | 610 | +5.335.578 | +5.336.858 |

Restangaben sind Zählerschritte, Zeitangaben CPU-Takte. Jeder
Schnitt verwendet nur die jeweils vorherigen Einträge der vier
gebundenen Fahrten. Die Zeilen für den ersten Schnitt benötigen
keine der beiden späteren Erneuerungen. Weder der Zeitpunkt einer
weiteren Erneuerung noch ein dauerhafter Tastgrad ist vorgegeben.

Die Timer starten bei 10.331.616 und 10.339.106 mit Teiler 256
und globaler Phase null. Der letzte Zählerumlauf vor C liegt
bei 110.994.688 bzw. 111.002.368. Die Zählerprüfung akzeptiert
Restwerte von 5 bis 12.500. Die Tabelle zieht deshalb fünf
Zählerschritte vom Flagtermin ab. Das Flag erscheint erst einen
Zählerschritt nach Gleichheit.

Für gesetzte Flags verwendet der Prüfer die Vorgeschichte. Die
gespeicherten Bytes von TIFR3 und TIFR5 im Speicherabbild sind
keine Abfrage des laufenden Peripheriemodells. Der
[Beobachter](../joint_start.py) prüft beim Schreiben von TIMSK3,
dass bei bisher oder neu freigegebenem Kanal 0 dessen Flag frei
ist. In jedem Präfix folgt der letzte Maskenschreibzugriff mit
Wert 2 auf die letzte Freigabe. Bis zum Schnitt bleibt der neue
Vergleich in der Zukunft. Die [Timer5-Rechnung](wait_rxlease.md)
prüft jeden Abschnitt seit dem Start erneut bis zum jeweiligen
Schnitt.

## Warum ein späterer Auftrag den Termin nicht vorzieht

1. **Timer3.** Die letzte positive Anforderung am Schnitt ist
   geschützt. Ihre Fristprüfung liest den Zähler unter CLI.
   Die [Schreiberprüfung](wait_activelease.md) umfasst die
   Veröffentlichung von Tastgrad und Freigabe ebenso wie den
   Widerruf beider Kanäle. Für jeden erfolgreichen neuen Auftrag
   liest `0xe4d4` den Zähler. Die Subtraktion von `0xcf2c`
   entspricht der Addition von 12.500 modulo 65.536. Nur
   `0xe524` und `0xe57c` übernehmen den neuen Vergleich für
   den jeweiligen Kanal nach dem Schreiben des hohen Bytes.
2. **Widerruf und Neustart.** Der Widerruf schaltet den Kanal aus
   und löscht die Anforderung unter derselben Sperre. Ein altes
   Flag eines zuvor inaktiven Kanals ist zulässig. Beim erneuten
   Einschalten löscht `0xe52c` das passende Flag nach dem
   Vergleichsschreiben und vor der Aktivierung. Der frühere
   Bettvergleich null liegt bereits hinter dem Zähler. Bis zum
   Ende gibt es keinen Umlauf. Auch ein zwischenzeitlich
   deaktivierter neuer Vergleich bleibt bis dahin in der Zukunft.
3. **Timer5.** Der einzige spätere direkte Schreiber `0xefce`
   verwendet ebenfalls den eben gelesenen Zähler plus 12.500.
   Der Prüfer bindet die [Fortschrittsprüfung](wait_activeclock.md)
   und die Abfrage bei `0xd294` an dieselben Register und Grenzen.
   Keine der regulären ISR setzt einen neuen Vergleich.
4. **Rechnung ohne Überlauf.** Sei a der Zähler am Schnitt und b
   der Zähler am Ende. Für das anfängliche Ziel n gilt
   `b + 5 ≤ n ≤ a + 12500`. Jede erneute Probe s im Intervall
   liefert das fortlaufend gezählte Ziel `s + 12500 ≥ n`.
   Auch wenn das gespeicherte Wort überläuft, bleibt die Entfernung
   bei jeder anschließenden Probe zwischen 5 und 12.500. Ein
   angeschnittener alter Schreibvorgang entfällt an beiden
   Schleifenköpfen.

Damit können weder der Eingangstest von COMPB bei `0xded8` noch
die beiden Prüfungen am PWM-Rahmen bei `0xdf2e` und `0xdf3a`
wegen dieser Zeitgrenzen die Heizabschaltung auslösen. Dasselbe
gilt für die freigegebenen Vergleichsflags bei COMPA und Timer1.

Vorausgesetzt sind der ununterbrochene normale Timerbetrieb, kein
Reset oder fremder Zugriff, gültige Kanäle, Stack, Register und
Objekte sowie die geschützten Schreiber des Profils. Sensorfehler,
ein Ausfall der Temperaturregelung und die tatsächliche elektrische
Abschaltung sind eigene Fragen. Der Nachweis fordert keine positive
neue Anforderung und erteilt keine Hardwarefreigabe.

## Wiederholung

Ab `research/task0032-ports` mit aktiven Assertions. `SNAP` enthält
`events.json` und die zugehörigen nummerierten `.mem` und `.reg`
Dateien. Nur die beiden vollständigen Bilder mit den hinterlegten
Kennungen werden verwendet. Die alternative Aufrufform erzeugt die
Beobachtungen im Speicher aus demselben Vorlauf.

```sh
python3 -B -m unittest joint.wait_rxcruiselease_test joint.wait_rxlease_test
python3 -B joint/wait_rxcruiselease.py "$W/source" "$W/2995.zip" "$TRACES" "$T5" "$SNAP" | sha256sum
python3 -B joint/wait_rxcruiselease.py "$W/source" "$W/2995.zip" "$TRACES" "$T5" "$FW2992" "$ZIP2992" "$BOOT" "$OBJDUMP" "$APP2995" "$W/2995.zip" | tail -1 | sha256sum
```

SHA-256 der Ergebniszeile samt LF
`a1c6a63c2c6ac0254ce1f8d8a1d3d0d4a595858ec2040daeb3f41df3ccfed03e`.
