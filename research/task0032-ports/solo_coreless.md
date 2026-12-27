# RF2000 Solo · unabhängige Gegenlinks und direkte Timer0-Zugriffe

Task0032 H3 und Task0039. Quellstand der beiden Builds ist
`1b16d0320fe91624862b47eaf07987b5c74c0f00`. Die P0-Prüfer stammen von
`7af9fd81da621cba46dacd7ffc976d1c8c4eca83`. Der spätere Prüferstand
ändert die archivierte A73-Bewertung von #2995 nicht rückwirkend.
Der strikte P0-Neulauf ist ein eigener Nachweis.

## Eingaben und Wiederholung

Unter Linux mit Python 3.11 oder neuer ohne Optimierung zuerst
`solo_coreless.py`, dann `solo_clock_words.py` ausführen. Beide erhalten
in dieser Reihenfolge das Repository von 7af9fd81, das originale
Arduino-ZIP #2995, das Native-ZIP #1431 und den absoluten bin-Ordner
von AVR GCC 7.3.0-atmel3.6.1-arduino7. Nur die Python-Standardbibliothek
wird gebraucht. Die vier Links laufen nacheinander in temporären Ordnern.

| Eingabe | SHA-256 |
| --- | --- |
| #2995 ZIP | `c439f282cf8f7e8fe5c877e8691affd7e42268896bce2f65d9e1f152efee4b61` |
| #1431 ZIP | `811db3bf902b9e6ddee4b51e8bfe77f30b800e5fb6398bee209967a8ed2effde` |
| #2995 Solo ELF | `f23bc4cd807bdd71ec176ef26a41aae71dc4a449c4dba89d358bc26c28a57f7b` |
| #1431 Solo ELF | `e92a1943f40416699358f819264af72de366fdced5800ddf429075b2f6119ea0` |

## Ergebnis

Alle 200 Sketch-Quellen stimmen nach der Arduino-Vorverarbeitung.
Die Native-Prüfung umfasst 51 Objekte, 196 Projektdateien, 24 externe
Abhängigkeiten, fünf Bibliotheks- und CRT-Dateien und 28 Tool-Hashes.
Im eingebetteten CMake-Bericht unterscheiden sich gegenüber Native nur
Map- und Input-Audit-Hash. Das ist ein Berichtsvergleich. Separate
CMake-Objekte wurden hier nicht erneut gelinkt.

| Eingänge ohne Arduino-Core | Ergebnis für 247996 geladene Bytes |
| --- | --- |
| 51 native Objekte | exakt #1431 |
| 51 Arduino-Objekte ohne generiertes .ino-Objekt | exakt #1431 |
| alle 52 Arduino-Objekte und ein nachweislich leeres Archiv an der Stelle von core.a | exakt #2995 |
| alle 52 Arduino-Objekte ohne Archiv | 526 abweichende Bytes gegenüber #2995, ausschließlich Sprungadressen |

Damit reproduzieren die Gegenlinks beide Anwendungsbilder ohne
Arduino-Core-Code. Die 75 ausgewählten Archivmitglieder und der
ATmega2560-CRT bleiben erhalten. #2995 und #1431 unterscheiden sich an
421 Bytes der Trampoline, einem Konstruktorbyte und 108 Bytes in
Sprungtabellen. Alle 57 Vektoren und die aufgelösten Ziele des Konstruktors
und der 269 Einträge in 13 Tabellen stimmen überein. 103 niedrige Ziele
werden direkt und 74 hohe über Trampoline adressiert. 38 geänderte
Vergleichsbilder wurden verworfen.

Die drei ELF-Programmheader und die vollständigen Ladebytes beider HEX
sind geprüft. 5956 Flashbytes bleiben bis 0x3e000. Bei 5594 statischen
SRAM-Bytes, 1734 bedingten Vordergrund- und 144 IRQ-Bytes bleiben
rechnerisch 720 Bytes. Der zweite Prüfer kontrolliert die P0-Bindung an
ELF, Symbole, Disassembly und Quellfingerabdruck sowie diese Rechnung.
Er leitet die Stackgrenzen nicht neu her.

## Direkter Zugriff und Grenzen

Die Wortdekodierung beginnt am CRT, überspringt die 13 bekannten Tabellen
und zählt einschließlich Füllwörtern 97848 Instruktionen. In beiden Bildern
bestätigt sie alle 23 direkten Schreibstellen aus dem auf #2995 bezogenen
Overflow-Bericht in #1431. Hinzu kommen zwei OCR0A-Stellen bei 0xd996 und
0x2ee6a. Keine direkten Schreibstellen für GTCCR, CLKPR, PRR0 und OSCCAL
im untersuchten Bereich. Alle 50 Änderungen an den lokalen Schreibfolgen
wurden erkannt.

Die Prüfung deckt keine indirekten Zugriffe, Unterbrechungen zwischen
Instruktionen oder Laufzeitgrenzen ab. Der Bericht lässt die obere
Bestätigungszeit und den Ausschluss zusammenfallender Überläufe offen.
Für die strikte Grenze unter 16384 Takten fehlen die gemeinsame
Fensterrechnung und die unabhängig geprüften Sperrintervalle. Auch die
vollständige Prüfung der Weitergabe und die übrigen H3-Bedingungen
bleiben separat. Kein Bootloader- oder Gerätelauf.
