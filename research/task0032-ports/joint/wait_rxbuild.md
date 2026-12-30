# X44 · Die RX-Auswahl auf Arduino #3000 erneut ausführen

Die [Wiederholung](wait_rxbuild.py) verwendet das CI-Archiv von
`c48c392c0f0d8cd2fa074e57079126c48d5ed70c`. Der [Archivprüfer](../solo_endpoint_audit.py)
erhält ausschließlich für diesen Aufruf die Kennungen von #3000.
ZIP, ELF, geladener Flash, Intel HEX, Disassemblierung und Symbole
sind an eigene Prüfsummen gebunden. Der frühere Aufbau der Testbank
mit #2992 bleibt bestehen. Der [Fahrtenprüfer](wait_rxwindow.py)
verlangt für alle vier Pausen die bisherigen Hauptspuren von #2995.
Diese Prüfsummen bleiben unverändert.

Alle vier vollständigen Hauptspuren und alle vier Folgen der
RX-Entscheidungsintervalle stimmen zwischen beiden Arduino-Programmen
bytegenau überein. Das sind 5.734 ausgewählte RX pro Fahrt. Der
unveränderte Abschnitt vor der Verzweigung ist in allen vier Fahrten
enthalten. Diese Gleichheit betrifft die simulierten Eingaben. Sie
überträgt keine anderen Abläufe, insbesondere keine abweichenden
Statusabfragen oder Startphasen, auf das neue Programm. Die nativen
Bilder und die reale Hardware sind hier nicht ausgeführt.

Ab `research/task0032-ports` mit aktiven Assertions. Beide
Ausgabeverzeichnisse müssen neu sein. Die Dateiprüfung umfasst die
vier RX-Folgen und den unverzweigten Hauptbericht. Die drei
abgezweigten Hauptberichte werden beim Erzeugen im Speicher verglichen.

```sh
python3 -B -m unittest joint.wait_rxbuild_test
python3 -B joint/wait_rxwindow.py "$FW2992" "$ZIP2992" "$BOOT" "$OBJDUMP" "$APP2995" "$ZIP2995" "$OUT2995"
python3 -B joint/wait_rxbuild.py "$FW2992" "$ZIP2992" "$BOOT" "$OBJDUMP" "$ZIP3000" "$OUT3000"
diff -qr "$OUT2995" "$OUT3000"
```

Die [Tests](wait_rxbuild_test.py) prüfen die Begrenzung auf diesen
Aufruf und die Ablehnung einer fremden Datei. Keine Hardwarefreigabe.
