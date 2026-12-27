# RF2000 Solo · Adressen und Registerschreibstellen in #2994

Der [Vergleich](solo_relocation.py) ordnet für RF2000-X44 das Standardprogramm #2994 dem geprüften Stand #2992 zu. Er verwendet die vollständigen Arduino-Archive, den Quellbaum von #2994 und dieselben Prüfmodule wie [solo_archive.py](solo_archive.py). Python ab 3.11 mit pyelftools und networkx genügt.

```bash
python3 -B solo_relocation.py "$CHECKOUT" "$CI2994" "$CI2992"
```

## Befund

Die 200 Sketch-Dateien entsprechen nach Einbeziehung der Arduino-Präambeln dem Quellbaum von #2994. Gegenüber #2992 ändert sich nur HAL.cpp. Abgesehen von eigenen Kommentarzeilen und Leerzeilen kommen zwei NOPs in der ersten Timer1-Öffnung hinzu. Das SEI wandert von 0x292a2 nach 0x955c.

Beide HEX-Dateien enthalten bytegenau den jeweiligen Flashinhalt aus dem ELF. Die 680 Bytes initialer SRAM-Daten und 202 SRAM-Symbole bleiben identisch. Der Textbereich wächst von 247.268 auf 247.272 Bytes. Im Konstantenbereich wechselt der Tag des Erstellungsdatums von 26 auf 27.

| Vergleich | Ergebnis |
|---|---|
| Code ab 0x5094 | 731 eindeutige Labels, 97.829 zugeordnete Befehle einschließlich 128 Füllwörtern und genau zwei neue NOPs |
| Kontrollfluss | 19.052 direkte Ziele einschließlich Überspringbefehlen und 90.609 mögliche Folgekanten zugeordnet |
| Vektoren und Tabellen | 57 Vektoren, 177 Trampoline, der Konstruktor und 269 Einträge in 13 Sprungtabellen führen nach Umrechnung jeweils zum gleichen Ziel |
| Geänderte Befehlscodierungen der zugeordneten Paare | 3.604 CALL, 278 JMP, 3 RJMP, 10 SUBI und 13 SBCI für die Tabellen sowie 1 LDI für die Startadresse der SRAM-Initialwerte |
| Schreibstellen | 1.300 direkte MMIO-Schreibstellen und 4.778 indirekte Speicherbefehle mit gleicher Zuordnung, davon 26 mit konstanter MMIO-Adresse |
| Systemregister | 115 Schreibstellen mit gleichen Ausführungskontexten und zwei frühe Watchdog-Schreibstellen |

Die Adressen der 26 indirekten Schreibstellen in fünf Funktionen ergeben sich aus den geladenen Konstanten und Registerkopien bis zum jeweiligen ST. Der Vergleich prüft die Adressen gegen die hinterlegte Tabelle. Die übrigen indirekten Schreibstellen behalten ihre bisherige Klassifizierung. Elf gezielte Änderungen an Kopien der bereits eingelesenen Daten werden erkannt, darunter ein falsches Sprungziel, ein geänderter MMIO-Zeiger und ein veränderter NOP.

## Reichweite

Der Vergleich setzt gültige Objekte, korrekten Stack, AVR-Aufrufkonventionen, Registerwiederherstellung durch Interrupts, EIND gleich null und die bisherigen Indexgrenzen der Sprungtabellen voraus. Er belegt die statische Zuordnung. Laufzeitwerte, Interruptreihenfolge und Zeitgrenzen sind getrennt zu prüfen. Für #2994 bleiben 4 von 11 P0-Prüfungen erfüllt. Die formale Zuordnung exactReviewedSourceElfMmio und releaseProof bleiben falsch.
