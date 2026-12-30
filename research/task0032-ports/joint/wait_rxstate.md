# X44 · Planerzustand bei Freigabe und Ausführung von N15

**Alle 149 Eingabebytes aus der [Planerrechnung](wait_rxmove.md)
stimmen bei C und beim Eintritt in den N15-Planer mit dem simulierten
Speicher überein.** Die tatsächliche Druckphase ist 1 und der
Schreibplatz 16. Diese beiden Parameter ersetzen die Vorgabewerte
der Tabelle. Die Ausführung verwendet E = 0,0125 und F = 98 mm/s.
Der [Prüfer](wait_rxstate.py) bindet auch die jeweils 8.704 Speicher-
und 32 Registerbytes als Ganzes.

Arduino #2995, gemeinsamer Vorlauf der Referenzfahrt vor der
Pausenverzweigung. Der Beobachter liest vor dem jeweiligen Befehl.
Er ändert weder den Speicher noch die Zeitlage. Die erste Prüfung
verwendet wieder die 136 unveränderten Bytes am Schleifenkopf nach G28.
Die folgenden Zeitangaben zählen ab der Hostfreigabe C bei 120.474.342.

| Takt relativ zu C | Kontrollpunkt | Zustand |
|---:|---|---|
| −241.967 | M | Noch zwölf RX-Bytes, TX-Indizes beide 39, Wartezähler 55 |
| 0 | C | RX-Indizes beide 68, TX-Indizes beide 43, UDRIE0 aus, beide Zeilenzähler 14 |
| +43.068 | Eintritt bei `0x34604` | Leere Bewegungsqueue, Platz 16, gültiger Rahmen, positiver E-Anteil |
| +68.094 | Vor `0x229dc` | Dieselben 149 Planerbytes, weiterhin leere Queue |
| +70.061 bis +70.323 | Vier Besuche von `0x17076` | Vor dem Mengenwechsel stehen 0, 1, 2 und 3 Einträge im Ring |
| +71.696 | Aufruf bei `0x31464` | Vier Warteeinträge, erster Platz 16 |
| +71.911 | Timer1 wieder freigegeben | Drei Einträge, aktiver Zeiger null, TOP 32.768 und Rest 67.232 |

Bei C stehen Temperatur- und Feature-Bit, Wartezähler, Timer1-Rest
und beide Korrekturwerte auf null. Der Zähler für den Temperaturtick
steht bei 299. Der aktiven Z-Korrektur im früheren ASCII-Fenster folgt
hier ein ausgeglichener Zustand. Das Ergebnis bestätigt die
[unabhängig aus den Timer1-Abständen abgeleitete Entnahme](wait_rxcredit.md).
Der Zeitpunkt +71.911 liegt vor der Rückkehr bei +71.976.

Diese Gegenprobe gilt für die konkrete simulierte Vorgeschichte.
Bei geänderten Eingaben bleiben die Voraussetzungen der Zeitrechnung
einzeln zu prüfen. Keine Hardwarefreigabe.

```sh
python3 -B -m unittest joint.wait_rxstate_test
python3 -B joint/wait_rxstate.py "$FW2992" "$ZIP2992" "$BOOT" "$OBJDUMP" "$APP2995" "$ZIP2995" | grep '^WAIT_RXSTATE ' | sha256sum
```

SHA-256 der Ergebniszeile samt LF
`7e91dacab40f48c343810a54e1017f1280f76b117ec696d23330d423e0acc72e`.
