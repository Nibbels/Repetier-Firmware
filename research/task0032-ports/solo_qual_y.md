# Solo X44 · Alle Befehlsadressen mit festem Abstand zu Y

**Auf beiden Bauwegen sind alle 3.464 Schreibstellen und alle 3.843 Lesestellen mit konstantem Abstand zu Y eingegrenzt.** Die letzten beiden Schreibstellen bei 0x1bc14 und 0x1bc16 legen eine Koordinate im Arbeitsraster des Bettscans ab. Der gemeinsame Stand gilt für die verknüpften Programme aus Arduino #2997 und Native #1433.

Der [Gesamtprüfer](solo_qual_y.py) bildet die Menge aller LD, LDD, ST und STD mit festem Abstand zu Y im Vordergrundgraphen jedes Programms direkt aus den Befehlswörtern. Er vergleicht diese Menge mit der [Einteilung der Rahmenprüfung](solo_qual_frame.md). Die Einzelprüfungen laufen jeweils mit den vollständigen Eingangsprüfungen und Gegenproben. Nur Ergebnisse für unveränderte Programme gehen in die Gesamtmenge ein.

| Gruppe | Schreiben | Lesen |
|---|---:|---:|
| Eigener lokaler Rahmen | 3.211 | 3.548 |
| Argumente des Aufrufers | 0 | 14 |
| [Befehle, Mesh und Druckmessung](solo_qual_pointer.md) | 140 | 79 |
| [Aufruferpuffer, Queue und statische Objekte](solo_qual_offset.md) | 61 | 123 |
| [Druckabschluss, Menü und Druckmessung](solo_qual_ui.md) | 9 | 21 |
| [Temperaturregler](solo_qual_temperature.md) | 23 | 14 |
| [Bewegung und aktiver Eintrag](solo_qual_motion.md) | 8 | 14 |
| [Diagnose und Heizanforderung](solo_qual_report.md) | 8 | 11 |
| [EEPROM-Puffer](solo_qual_storage.md) | 2 | 11 |
| [Letzte Kraftmessung](solo_qual_startup.md) | 0 | 4 |
| [Bettkorrektur](solo_qual_bed.md) | 0 | 4 |
| [Koordinaten im Bettscan](solo_qual_raster.md) | 2 | 0 |
| Summe je Bild | 3.464 | 3.843 |
| Offen im gemeinsamen Lauf | 0 | 0 |

Jede zusätzliche Gruppe muss auf beiden Programmen dieselben Befehlsadressen liefern. Der Prüfer entfernt jede Stelle genau einmal aus der noch offenen Menge. Zwei zusätzliche Gegenproben müssen scheitern, wenn bereits abgezogene Adressen erneut gemeldet werden oder die Zahl der Lesezugriffe nicht stimmt.

Die 17 früher für den Start offenen Lesestellen in `senseThermalReady` gehören bereits zu den 123 Leseadressen der Aufrufer- und Objektprüfung. Die [Prüfung der Startreihenfolge](solo_qual_startup.md) schließt ihren Aufruf vor Initialisierung des Extruderzeigers aus. Sie erhöhen die Summe daher kein zweites Mal.

Die Aussagen setzen den dokumentierten Speicherbesitz, die geprüften Interruptbedingungen, intakte Registerablagen und die Objekt- und ABI-Bedingungen der Teilprüfungen voraus. Zeigerfortschaltung, X- und Z-Zugriffe und fachliche Feldinhalte bleiben getrennte Fragen. Die bedingte SRAM-Reserve beträgt weiterhin 720 Byte. `releaseProof=False`.

Beide unveränderten Archive in der angegebenen Reihenfolge übergeben. Python ab 3.11 mit aktiven Assertions verwenden.

```sh
python3 -IB solo_qual_y.py 2997.zip 1433.zip
```
