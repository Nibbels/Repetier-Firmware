# Solo X44 · Die fünfte Senderfolge auf beiden Bauwegen

**Arduino #2997 und der native Bau #1433 reproduzieren das Protokoll von #2995 bytegenau.** Jeder Lauf beginnt beim Bootloader. Die [einmalige Wartebedingung auf N237](solo_tx_packet_gap.md) betrifft nur den simulierten Sender. Die X44-Firmware bleibt unverändert.

Der [Prüfer](solo_build_packet.py) verwendet die eigenständige [Bildprüfung beider Bauwege](solo_build_print.md) für `22defc3618ba3445c4eafe324529fe8e9aa73f17`. Die Prüfung bindet jedes Archiv an ELF, HEX, Symbole, Maschinenbefehle und die jeweilige Konstruktoradresse. Für alle drei Läufe gilt dieselbe Implementierung der Senderegel. Der Referenzlauf durchläuft die [vollständige Prüfung der fünf Verläufe](solo_tx_packet_gap.py). Für beide neu ausgeführten Programme muss der gesamte Inhalt von `replay.json` mit der Referenz übereinstimmen.

| Größe | Ergebnis je Lauf |
|---|---:|
| Eingangsbytes | 5.734 |
| In Timer1 verschachtelte TX | 867 |
| Während dieser TX beendete G1-Bytes | 0 |
| Längste Zeit bis zur UDR-Lesung insgesamt | 948 Takte |
| Längste Zeit bis zur UDR-Lesung bei den G1 | 918 Takte |
| Erste UDR-Lesung von N238 nach Byteende | 34 Takte |
| Kleinste Belegung bis zur Veröffentlichung von N238 ab dem Aufschub | 39 von 40 |
| E-Pulse insgesamt / netto | 910 / 896 |

Eine Überschneidung bleibt bei Byteindex 56 vor den G1 bestehen. Die Queue wird am Ende einmal leer. Der Vergleich mit dem ursprünglichen Sender ohne Pause ergibt für die letzte X-Flanke fünf Takte früher, die letzte E-Flanke einen Takt später und für den Beginn von M114 2.864 Takte später. Das Ergebnis gilt für diese Vorgeschichte und die protokollierten Größen. Es belegt keine allgemeine Senderegel oder Gerätefreigabe. `releaseProof=False`.

## Wiederholung

Die Eingaben und Werkzeuge entsprechen der [ursprünglichen Gegenüberstellung](solo_build_print.md#wiederholung). Für die vier Referenzverläufe in DIR und die fünfte Eingabe FIFTH gilt die [Anleitung für N238](solo_tx_packet_gap.md#wiederholung). Jedes neue Programm erhält einen eigenen Prozess und ein neues Ausgabeverzeichnis.

```sh
for program in arduino native
do
    pypy3 -B "$R/solo_build_packet.py" "$program" "$BUILD" "$REF" "$ZIP2992" "$BOOT" "$OBJDUMP" 2997.zip 1433.zip "$program"
done
python3 -B "$R/solo_build_packet.py" check 2995.zip "$DIR" "$FIFTH" arduino native
```

Der SHA-256 der jeweils 3.993.968 Byte lautet `6d6265c78fe28e3ccb7c6c00b8b2c640d76eba2e12741059336bcc2d57fb7026`.
