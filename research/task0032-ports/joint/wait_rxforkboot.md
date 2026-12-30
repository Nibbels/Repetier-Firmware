# X44 · Vier Eingänge vor dem ersten Byteende von N238

Der [Beobachter](wait_rxforkboot.py) startet das Modell auf
Arduino #2995 einmal. Vor dem Anfordern des 224. V2-Pakets kopiert
er den Zustand wie beim [Vergleich der Eingabeintervalle](wait_rxwindow.md).
Der Host legt die Pause von 0, 200, 275 oder 500 ms erst bei
N238 ein. Die vier Läufe enden an den im
[Bewegungsprüfer](wait_rxforkx.md) festgelegten Zeitpunkten.

Der Beobachter verlangt an jedem dieser Punkte einen offenen
Vordergrund mit freigegebenen Interrupts. Er vergleicht sowohl
die 8.704 Speicherbytes mit den 32 Registern als auch die daraus
und aus den Peripheriemodellen ermittelten Felder mit festen
SHA-256-Werten. Bei der leeren Queue ist die Nummer 236 nur
eine Adresse für die Abfrage. Der Platz ist nicht aktiv.
Die Ausgabedateien bleiben außerhalb des Repositorys.

## Wiederholung

Wie bei [MORECUT](wait_rxmorecut.md) werden die vier Header
der EEPROM-Bank, das ältere Archiv, der Bootloader, das AVR-Werkzeug,
die vorbereiteten Anwendungsdaten und das Archiv #2995 benötigt.
Das Ausgabeverzeichnis muss neu sein. Die Tests verändern absichtlich
jeweils nur einen der beiden Prüfwerte.

```sh
python3 -B -m unittest joint.wait_rxforkboot_test
python3 -B -m joint.wait_rxforkboot "$NEW" "$FW2992" "$ZIP2992" "$BOOT" "$OBJDUMP" "$APP2995" "$ZIP2995"
python3 -B -m joint.wait_rxforkx "$W/observe4" "$W/Csrc" "$NEW"
```

Der [gemeinsame Eingangsprüfer](wait_rxforkcut.md) übernimmt
die vier Protokolle und Abbilder für die zeitliche Zuordnung.
