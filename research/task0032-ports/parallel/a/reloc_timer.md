# X44 Solo · Timer0 und frühe Rückwege aus Timer1

[Uhren](reloc_clock.py) und [Fristen](reloc_timer.py) prüfen getrennte
Eigenschaften. Der erste Lauf untersucht die Arithmetik bei höchstens
einem anstehenden Überlauf. Der zweite berechnet unter den Voraussetzungen
von [timer_pair](timer_pair.md) und [timer_short](timer_short.md), ob
dieses Zeitfenster eingehalten wird.

## Lokales Pilotprogramm

Das lokale ELF ist über SHA-256
`9c95d83b6f60111159ab09180e8d5e2f6fdc7f74720c48c096e717f2be4af375`
festgelegt. Es gibt dafür weder einen eigenen CI-Status noch eine
Aussage zum nativen Gegenstück. [pilot_timer.py](pilot_timer.py) liest
die Sketch-Quellen gegen den Checkout und erzeugt das Listing mit
`avr-objdump -I Repetier` erneut. Dadurch sind die zwei von der
Timer1-Analyse benötigten Quellkommentare vorhanden. Jede Befehlszeile
muss einschließlich Adresse und Maschinenbytes übereinstimmen.
Für die lokale Rechnung tritt an die Stelle des fehlenden
Verifikationsberichts die Beschränkung auf den Pilotleser.
Die Graphen und der Auszug für `sample_lower` entstehen im Speicher
aus dem untersuchten Bild und seinen Quellen.

| Prüfung | #3000 und #1436 | Pilot |
|---|---:|---:|
| Text in Byte | 247 316 | 247 704 |
| Befehle ab CRT ohne 13 geprüfte Sprungtabellen | 97 848 | 97 984 |
| Direkte Schreibstellen unter Datenadresse 512 | 1 300 | 1 300 |
| Vordergrundzustände und Kontexte | 107 545 / 680 | 107 656 / 681 |
| Timer1-Zustände vor und nach dem Schnitt | 38 254 / 38 007 | 38 223 / 37 976 |
| Erstes reguläres Timer1-Tor | `0xe7a0` | `0x2c018` |
| Erneute A-Freigabe in `startTimer` | `0x2ee72` | `0x18308` |
| Überlaufvektor | `0xa69e` | `0x11b66` |
| Bruchteil und Millisekunden | `0x4a8` / `0x4a9` | `0x4b0` / `0x4b1` |

Jede verwendete Programmstelle erhält ihr Ziel über den eindeutigen
Funktionsnamen, die geprüfte Länge und den Befehlsversatz. Breite und
Operation müssen übereinstimmen. Speicherfelder folgen ihren Symbolen
aus der [SRAM-Prüfung](reloc_sites.py). Die Sprungtabellen werden pro
Bild aus den geprüften Verteilern gewonnen. Zu den 23 direkten
Schreibstellen aus der Überlaufprüfung kommen zwei für OCR0A. Das
Ersetzen einer einzelnen Stelle durch NOP fällt in 25 von 25 Fällen auf.
Die beiden Bilder der historischen Referenz bestehen diese Gegenprobe
ebenfalls. Die Programmverschiebung aus [timer_after](timer_after.md)
für die frühere Z-Hop-Fassung gilt hier nicht mehr.

Die [Uhrrechnung](clock_pair.py) besteht auf dem Piloten für 32 748
Phasen, 375 Überläufe, 750 Aufrufe von `millis`, 1 125 maskierte
Aufrufe von `micros` und sechs veränderte Operanden. Bei zwei bereits
zusammengefallenen Überläufen fehlt weiterhin einer in der Rechnung.

Die 280 Zustände vor dem regulären Tor enthalten genau die beiden
frühen Ausgänge. Der Rückweg ohne Öffnung kostet höchstens 296
Rumpftakte oder 306 einschließlich Eintritt. Die neu berechneten
Timer1-Kurven ergeben höchstens 2 030, 2 027 und 2 027 Takte für
Fragment, Anfang und Ende. Der Vordergrund kostet mit erneuten
Freigaben höchstens 1 455 Takte. Für COMPA ergeben sich bis zu den drei
Zählerlesungen mindestens 101, 175 und 119 Takte. Ab Beginn der Lesung
bis einschließlich RETI sind es 47, 48 und 48 Takte. Der COMPB-Rumpf
liefert 1 557 Takte ohne Verfeinerung und unter den Timer3- und
Speicherbedingungen 1 122 vor und 1 098 nach Einschränkung der Proben.
Die Kurzrechnung verwendet 1 122.

| Bedingung im regulären Raster | B-Flag bis OCR0B ohne laufenden B | Mit laufendem B | Überlauf bis Quittung |
|---|---:|---:|---:|
| Ab 30, auch mit geteilten Wartezeiten | 3 946 | 3 817 | 14 779 |
| 18 bis 254, auch für jedes positive autonome Reststück | 3 955 | 3 593 | 15 991 |
| Strikte Frist in CPU-Takten | 4 032 | 4 032 | 16 384 |

Die Grenze ab 18 setzt dieselben Timer3- und Speicherbedingungen wie
[timer_short](timer_short.md) voraus. Für 17 Ticks ist der dortige
Ausschluss eines zweiten autonomen A zu schwach. Eine Fristverletzung
folgt daraus nicht. Die Rechnung verlangt einen gültigen Anfang,
laufendes Timer0-Raster, intakte Objekte und die angegebenen Eigentümer.
Sie liefert keine gemeinsame RX-Vorgeschichte und keine Hardwarefreigabe.

## Wiederholung

CPython ab 3.11 mit aktiven Assertions, NetworkX 3.4.2 und die drei
AVR-Binutils aus der Werkzeugbindung von #1436. Die ersten vier
Argumente bezeichnen die Originalarchive #2992, #1436 und #3000 sowie
den Pfad zu `avr-objdump` in der gezeigten Reihenfolge.

Die Programme erhalten #2992, #1436, avr-objdump und #3000 in dieser Reihenfolge. Der Fristenprüfer erhält zusätzlich den Firmware-Checkout. Für den lokalen Versuch folgen `--pilot` und das X44-Verzeichnis. Für den Vergleich beider Bauwege folgen `--pair`, der getestete Commit, die beiden unabhängig bezogenen SHA-256 und die beiden Archive jeweils in der Reihenfolge Arduino und Native.

Der Paarlauf verlangt erfolgreiche Berichte desselben Commits,
Rückbindung des nativen Berichts an das Arduino-Archiv und gleiche
Symbole. Der unveränderte [Paarprüfer](timer_pair.py) muss jede
Differenz der beiden Ladebilder auflösen. Beide Graphen werden aus dem
jeweiligen Listing neu berechnet. Frühere Kosten und Grenzen sind
Vergleichswerte, deren erneutes Erreichen geprüft wird.

## COMPA für laufende E-Bedienung

Der [Timerprüfer](reloc_timer.py) liest die acht Rückkehrlagen
aus den neu bewerteten Vektoren und dem Vordergrund mit EEPROM.
Bei gesetztem OCIE0A und bis zur Auswahl sichtbarem OCF0A
ist die teuerste Kombination in der regulären Timer1-Folge
`afterLowerThenReturn`. Ein niederpriorisierter Dienst belegt
bis zu 1.567 Takte, der Timer1-Rest bis RETI 982, der Vordergrund
mit EEPROM 1.000, der nächste reguläre Timer1-Eintritt bis zur
Öffnung 402 und zwei Fortsetzungen zusammen zwölf. Bis zur Auswahl
genügen 3.963 Takte. Erforderlich sind die sieben geprüften
Interruptquellen, intakte Uhren und Speicherzugriffe, Timer1 ohne
Selbstunterbrechung und sonst geschlossene Dienste. Die frühen
Ausgänge durch mechanische oder terminale Sperre, Abschaltung oder
Widerruf sind hier ausgeschlossen.

COMPA selbst benötigt höchstens 262 Takte. Für das erneute
Scharfschalten bei nahe gelegenem Ziel fallen ab der Zählerlesung
bis zu neun Takte an. Zusammen 4.234. Mit festem I von 36 bis 40
kostet eine Folgebedienung bis zu 42 × 64 + 4.234 = 6.922.
Für die erste Flanke zählen bei gültigem Altzustand bis zu zwei
solcher Intervalle für verbliebene Wartezeit und Richtungswechsel.
Die [Rechnung](../../advance/interval.md) ergibt 19.585 ab
ausführbarer Buchung mit Aktivierung bis 1.378. Beim Eintritt in
`drain()` ersetzen 323 die 1.378. Damit sind es 18.530.
Der Prüfer kontrolliert beide Aufrufkosten im aktuellen Bild.
[Die Anwendung auf die Planung](reloc_debt.md) trennt diese
Fristen vom Warten bei einzeln zurückgehaltenem Schritt.
