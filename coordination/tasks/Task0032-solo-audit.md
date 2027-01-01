# RF2000 Solo · Start, Stack und Testabdeckung

## H3 für RF2000-X44 auf 64cd6eef

**01.01.2027 · H3 für das gewählte Solo-Paar erfüllt.**
[Quelle, drei Push-Läufe, Eingaben und Archivnachweis](Task0032-auto.md#rf2000-x44-auf-64cd6eef)
gelten für Arduino #3007, Native #1443 und Simulation #1963.
Der [direkte Vergleich](https://github.com/Nibbels/Repetier-Firmware/blob/d17b11fd836d6e6b262f6b4625e7af523d892d26/research/task0032-ports/parallel/a/reloc_pair.md) überträgt die
programmspezifischen Ergebnisse von #3006/#1442. Ein Wechsel des
Programms oder der Prüfbedingungen erfordert erneuten Abgleich.

* [Eingebettete und unabhängige strenge P0-Prüfung](https://github.com/Nibbels/Repetier-Firmware/blob/d17b11fd836d6e6b262f6b4625e7af523d892d26/research/task0032-ports/parallel/a/reloc_pair.md#strenger-vergleich-am-original)
  mit je 48 erfüllten Bedingungen und 470 Gegenproben. Nach
  Zuordnung der Eingabearchive sind die Ergebnisse in jedem Feld
  gleich. Der separate LTO-Neubau reproduziert alle vier Ladebilder.
  Die [Prüfung der geänderten Zugriffe und Schutzbereiche](#p0-und-h3-für-den-übergang-am-oberen-ausblendende)
  gilt für dieselben Maschinenbefehle.
* [Vier Gegenlinks und beide Resetmatrizen](https://github.com/Nibbels/Repetier-Firmware/blob/d17b11fd836d6e6b262f6b4625e7af523d892d26/research/task0032-ports/parallel/a/reloc_native_pair.md)
  auf #3007/#1443 bestätigt. 248.392 Byte Flash. Abstände
  vor 0x20000 und bis 0x3e000 jeweils 256 und 5.560 Byte.
  Der erste Wert entspricht dem geforderten Mindestabstand. SRAM nach statischem Bedarf sowie Vordergrund und IRQ
  8.192 − 5.602 − 1.734 − 144 = **712 Byte**. Die bedingte
  Timer3-Grenze bis zu beiden niedrigen Heizausgängen beträgt
  22.357 Takte. Für die Erneuerung gelten 719 von 1.024 Takten.
* [Direkter Bau und CMake 3.31.6](https://github.com/Nibbels/Repetier-Firmware/blob/d17b11fd836d6e6b262f6b4625e7af523d892d26/research/task0032-ports/parallel/a/reloc_cmake.md#x44-auf-64cd6eef)
  mit 51 Aufrufen und 220 Abhängigkeiten bestätigen Anwendungs-HEX
  und ELF ohne Debug-Daten aus #1443. Vollständige lokale ELF
  untereinander gleich. Alle vier Konfigurationsgegenproben bestanden.
* Auf dem identischen Programmpaar sechs WDRF-Verläufe mit je
  127 vollständig verarbeiteten Bytes, maximal 374 Takte bis UDR.
  [Scan-Auswahl](https://github.com/Nibbels/Repetier-Firmware/blob/d17b11fd836d6e6b262f6b4625e7af523d892d26/research/task0032-ports/parallel/a/reloc_scan.md) mit 6.400 Positionsfällen
  je Programm sowie [Uhrprüfung und Timer0](#h3-und-h4-auf-f37aed6b)
  bestätigt. Die allgemeine Erreichbarkeit und gemeinsame
  Frist aller Ereignisse im laufenden Druck gehört zu H2.

## H4 auf dem ausgewählten Paar

[Abhängigkeitsprüfung](https://github.com/Nibbels/Repetier-Firmware/blob/d17b11fd836d6e6b262f6b4625e7af523d892d26/research/task0032-ports/parallel/a/link_consumers.md) erneut mit
64cd6eef und den beiden gesicherten ZIPs. 512 Abhängigkeitslisten,
255 Python-Einstiege, 1.464 direkte Verweise sowie 75 verwendete
Bibliotheksmitglieder abgeglichen. Der Werkzeugabgleich umfasst
24 Header, vier Archive und das Startobjekt. Die fünf Prüfeinstiege
von 0039 und die [weiter benötigten historischen Eingaben](#h4--welche-prüfungen-erhalten-bleiben)
bleiben erhalten. Die zwei im erfolgreichen Fall stillen Tests
haben weiterhin dieselben Eingaben. Keine Ablösung oder Löschung.
Die Hinweise zu Wiring und zu den acht Recovery-Linkerskripten
bleiben bestehen. Für eine spätere Verteilung gilt die getrennte
[Herkunftsprüfung](Task0039-distribution.md). Die gemeinsame
Abnahme von 0032 und 0039 bleibt offen.

## P0 und H3 für den Übergang am oberen Ausblendende

[Arduino #3006](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53174335433) für `f37aed6bc53913fe7100cc0869e352e302e53b6a`,
SHA-256 `5c63b1ab2d6d10b99a39122e63323c592317d1f545710575fd069aeb44bb58bb`.
Die Referenz ist #3000. Alle geladenen ELF-Sektionen, die HEX-Dateien
und die Symbollisten stimmen je Board mit dem lokalen Pilotlauf überein.
Nur `.debug_info`, `.debug_line` und `.debug_str` weichen im ELF ab.
Der Prüfer bindet die vollständigen ELF-Dateien aus #3006 sowie die
zugehörigen Symbole und Listings. Beim Listing entfällt ausschließlich
die pfadabhängige Kopfzeile.

Der mitgelieferte A73-Bericht von #3006 meldet für die vier
neuen Bilder 20 von 48 Bedingungen, `releaseProof=false` und 14 negative Kontrollen.
Die eigenständige Auswertung desselben unveränderten ZIP-Inhalts
mit den [Prüfern aus 64cd6eef](https://github.com/Nibbels/Repetier-Firmware/tree/64cd6eefc3847c3d96bcda732c37d0db136f45ec/tools/task0034) ergibt **48 von 48 Bedingungen und 470 negative
Kontrollen**. Jede der vier Board-Auswertungen stimmt mit der getrennten
Vorprüfung überein. Das Ergebnis gilt für den Softwareumfang von P0.

| Board | Flash | Statisch | Vordergrund konservativ | IRQ | Reserve | Takte bis alle Heizpins aus |
|---|---:|---:|---:|---:|---:|---:|
| RF1000 | 246714 | 5600 | 1722 | 143 | 727 | 22156 |
| RF2000 | 253694 | 5738 | 1741 | 144 | 569 | 23001 |
| RF2000v2 | 253654 | 5758 | 1741 | 144 | 549 | 23001 |
| RF2000-X44 | 248392 | 5602 | 1734 | 144 | 712 | 22357 |

Die Reserve ergibt sich aus 8192 Byte abzüglich der drei Speicherposten.
Für die zweite Stackrechnung gelten die bisherigen vier Ausschlussflags
und eine Nachrichtenexpansion. Es gibt keine neuen Ausschlüsse zur
Lebensdauer von Aufrufen. Auf X44 liegt der Konstruktor direkt bei
`0xbb48`. Der Tabellenaufruf sowie das Sichern von Y belegen zusammen
fünf Byte vor dem Eintritt in main.

### Herkunft der Speicherzugriffe

Im Vergleich zu #3000 ändern sich fünf von 200 Sketch-Dateien. Die zwei
zusätzlichen 32-Bit-Felder in `Printer::layers` erklären acht weitere
statische Byte. Je 16 direkte Byte-Schreibstellen auf diese Felder liegen
in `StartLine::runPrepared` und `PrintLine::prepareQueueMove`. Je acht
liegen in `Printer::disableAllSteppersNow`, `Printer::homeAxis` und
`EepromZones::LiveSettings::finishMotion`.

Die AVRs schreiben direkt an 1254, 1329, 1329 und 1300 Stellen in den
MMIO-Bereich einschließlich GPIO und SREG. Die Operanden und die
Reihenfolge je Funktion bleiben gleich. Ein zusätzlicher Vergleich der
AVR-Befehlswörter für STS, OUT, SBI und CBI mit den Adressen der
mitgelieferten avr-libc ordnet je Board 115 erreichte Schreibstellen den
beobachteten Systemregistern einschließlich 25 TIMSK-Schreibstellen zu.
SREG wird über den Interruptzustand geprüft. Zwei frühe WDTCSR-Zugriffe
liegen vor main bei gesperrten Interrupts.

| Erreichbar aus | Stellen |
|---|---:|
| Vordergrund allein | 97 |
| Vordergrund und IRQ 17 | 6 |
| Vordergrund und IRQ 22 | 1 |
| Vordergrund und IRQ 17, 22 und 32 | 1 |
| IRQ 17 allein | 2 |
| IRQ 21 allein | 5 |
| IRQ 22 allein | 2 |
| IRQ 26 allein | 1 |

Der Vergleich ergibt 125 Zuordnungen zu 115 verschiedenen Stellen.
Die Zahl der indirekten Schreibstellen steigt auf 4780, 4906, 4906
und 4794. Darunter sind unverändert 23, 27, 27 und 26 feste
MMIO-Ziele. Die Zunahme um 16 je Programm entfällt vollständig auf
`recalculateZCompensation()`. Dort steigt die Zahl der lokalen
`STD Y+…` von 56 auf 72. Beide Fassungen reservieren 36 Byte und
nutzen Offsets 1 bis 36. Die markierte LTO-Assemblierung ordnet
alle 72 Stellen dem lokalen Rahmen `%sfp` zu. Die übrigen speziellen
Ziele, insbesondere die Z-Schrittpins und der ausstehende E-Saldo,
behalten die geprüften Befehle und die Anordnung je Funktion.

### Sperrzeiten und Heizabschaltung

Die lokale Sperrzeit von `StartLine::runPrepared` wächst von 150 auf
166 Takte. `Printer::disableAllSteppersNow` gewinnt acht gesperrte
Zustände bei gleicher Obergrenze. Die 64 Werte der kumulativen
Vordergrundkurve stimmen auf jedem Board mit #3000 überein.
Für X44 steigen die Vordergrundzustände von 107545 auf 107656,
die Kontexte von 680 auf 681. 270 Kontexte sind maskiert. Die größte
lokale Sperre liegt bei 994 Takten, der mit EEPROM bewertete
Vordergrundanteil bei 1000 Takten. Die Timer1-Analyse erfasst 38223
Zustände und 38256 Paare für die Selbstsperre. Sie findet 53 offene
Stellen und 1378 Takte als Sperrgrenze. Im Kontrollflussgraphen von
Timer1 bleiben 116 stark zusammenhängende Komponenten offen. P0
liefert daher keine Obergrenze für die gesamte Bearbeitungszeit.

Die Grenzen für Heizabschaltung ab Compare-Gleichheit verwenden die
bisherigen bedingten Annahmen zu Timerfortschritt, Verschachtelung
und gültigen Speicherzugriffen. X44 benötigt höchstens 719 Takte
vom Fortschrittstest zur Freigabe, 41 bis WDI und 176 vom PWM-Test
zum letzten Einschalten. Für diese drei Wege gilt jeweils die 1024-Takt-Grenze.

### Reproduktion und historische Gegenkontrollen

Die historischen Auswertungen von #2995 und #3000 bestehen mit
dem neuen Prüfsatz ebenfalls je 48 von 48 Prüfungen und 467 bzw. 470
negative Kontrollen. #3005 scheitert weiterhin an der exakten
Hardwarezuordnung und dem Veröffentlichungsnachweis.

Mit aktiven Python-Assertions, dem neuen Prüfsatz in `tools/task0034`
und dem archivierten Arduino-AVR-Werkzeugsatz für den Offline-Link.
`A` ist das ZIP von #3006, `ASHA` dessen SHA-256 und `BUILD` der Commit f37aed6b,
`BIN` enthält avr-gcc 7.3.0 und die zugehörigen Binutils. Die
Offline-Verknüpfung setzt vertrauenswürdige Originalobjekte voraus.

```sh
set -eu
cd tools/task0034
sha256sum linked_ownership.py linked_publication.py linked_response.py linked_stack.py linked_structure.py p0-release-gate.py review-lto-stores.py | sha256sum
python3 -B global-a73-evidence.py "$A" "$ASHA" "$BUILD" --linked --require-p0-proof > "$out/strict.json"
sha256sum "$out/strict.json"
python3 -B review-lto-stores.py "$A" "$ASHA" "$BIN"
```

| Ausgabe mit LF | SHA-256 |
|---|---|
| Manifest der sieben Prüfer | `9466f9de55d0d922b20404a8d146c123993f355e7094a56e3111dbb3dd97f9cd` |
| Strenge Auswertung von #3006 | `f5e59badb4e0e5ccb3771d02f85241cc7bd448986520b9e847f652e8450dc0b0` |

## H3 und H4 auf f37aed6b

Die [neue Eingangsprüfung](https://github.com/Nibbels/Repetier-Firmware/blob/0a0f1d9dee07e047cdccb16e426f5c01af04e338/research/task0032-ports/parallel/a/link_consumers.md#aktuelles-programm-f37aed6b)
bestätigt alle 512 Abhängigkeitslisten und die 75 verwendeten
Bibliotheksmitglieder. Fünf Firmwaredateien haben sich seit #3000
geändert. Der Vergleich der 1.464 direkten Stellen berücksichtigt
die gemeinsame Berechnung des Ausblendendes. Beim X-Test für den
ADS-Status ist jetzt auch die Grenze +119 vorgeschrieben.

[Beide X44-Programme](https://github.com/Nibbels/Repetier-Firmware/blob/0a0f1d9dee07e047cdccb16e426f5c01af04e338/research/task0032-ports/parallel/a/STATUS.md#für-d--programm-und-archivpaar-f37aed6b)
bestehen die [Uhrprüfung](https://github.com/Nibbels/Repetier-Firmware/blob/0a0f1d9dee07e047cdccb16e426f5c01af04e338/research/task0032-ports/parallel/a/reloc_timer.md)
mit 32.748 Phasen, 375 Überläufen, 750 Millisekunden- und 1.125
maskierten Mikrosekundenabfragen sowie sechs Gegenproben pro Bild.
Die [erweiterte Rechnung](https://github.com/Nibbels/Repetier-Firmware/blob/0a0f1d9dee07e047cdccb16e426f5c01af04e338/research/task0032-ports/parallel/a/reloc_17.md)
ergibt auf beiden Bauwegen unter den dort genannten Bedingungen
ab 16 Timer0-Ticks auch für jeden positiven autonomen Rest
höchstens 3.946 CPU-Takte bis OCR0B, mit altem B 3.453.
Bis zur Überlaufquittung sind es höchstens 15.851 und damit 533
weniger als die Periode. Erforderlich sind u. a. ein reguläres
B-Raster und höchstens eine Timer3-Quittierung pro B.
Für die Klasse ab 18 ohne diese Verschärfung gelten 3.955,
3.593 und 15.991. Für die X44-Fahrten mit Intervall 36 gilt
die Rechnung ab 30 nur bei passender Restzeit. Die Uhrprüfung
allein belegt keine beliebige Empfangsfolge.

## Frühere Eingaben und Nachweise

**01.01.2027 · H3/H4.** Die unabhängige Stackrechnung für beide Bauwege
wurde auf [#3000 und #1436](Task0032-auto.md#eingaben-und-abgleich) sowie
der [archivierten Referenz #2995 und #1431](Task0032-m400.md#task0039-und-reproduzierbare-eingaben)
wiederholt. Die exakten ZIPs sind für einen erneuten Lauf erforderlich. Der [Vergleich bis 3a0e3b63](https://github.com/Nibbels/Repetier-Firmware/compare/c48c392c0f0d8cd2fa074e57079126c48d5ed70c...3a0e3b63fb0ca739d9f5bd82365b98317dac04fd)
enthält zehn Markdown-Dateien in `coordination/tasks`. Der geprüfte
Integrationsstand bleibt `c48c392c0f0d8cd2fa074e57079126c48d5ed70c`.

Beide [Originalarchive des Abnahmekandidaten](Task0032-auto.md#eingaben-für-die-gemeinsame-abnahme-von-0032-und-0039)
sind mit bestätigter Rücklesung gesichert. Die
[Scanprüfung](https://github.com/Nibbels/Repetier-Firmware/blob/dc02912cb1d398c47fb962415e4425497cfa8294/research/task0032-ports/solo_pair_audit_scan.md)
auf beiden X44-Programmen ergibt dieselben Werte und Zeiten für
65.540 Uhreingaben, 1.481 Einstellungen und 6.400 Positionsentscheidungen
je Bild. Sie erkennt je 16 veränderte Operanden. Diese Prüfung betrifft
die Auswahl der Messpunkte im Programm. Der mechanische Scan am Gerät
bleibt zurückgestellt.

## H3 und 0039 · Erneuter Bau mit ECMP auf 40a98a21

Der [Vergleich von D](https://github.com/Nibbels/Repetier-Firmware/blob/ea5398f46936458ea911b8b888ac61f09df1f9c7/research/task0032-ports/parallel/d/revisions.md) und As unabhängiger Abgleich
der geladenen X44-Dateien zeigen pro Bauweg identische Programme
auf #3003/#1439 und #3004/#1440. Bei eingeschalteter Heizung dauert
die Annahme ab letztem Byteende auf Arduino #3004 für M112 bei
106 bzw. 107 ms Drahtbeginn 5.738 bzw. 5.863 Takte. Der bleibende
UART-Rahmenfehler benötigt 14.865 bzw. 15.245 Takte.

[Direkt und über CMake](https://github.com/Nibbels/Repetier-Firmware/blob/645b711c8a9611f40b77da54c7342049ee589523/research/task0032-ports/parallel/a/reloc_cmake.md) entsteht auf 40a98a21
das HEX aus Native #1440. Nach Entfernen der Debugdaten stimmt
auch das ELF überein. Alle 51 Übersetzungsaufrufe und 220
Abhängigkeiten sind abgeglichen. Die [vier Gegenlinks](https://github.com/Nibbels/Repetier-Firmware/blob/645b711c8a9611f40b77da54c7342049ee589523/research/task0032-ports/parallel/a/reloc_coreless.md)
bestehen den inhaltlichen Vergleich. Der Paarprüfer verweigert
den Abschluss wegen der offenen P0-Prüfung. Das rote
Bewegungsreplay für RF2000 in #3004 bleibt davon unabhängig.
Der [Schichtwechsel](Task0032-abschluss.md#nachtrag-zum-ausblendende)
ändert das Programm und erfordert einen erneuten Vergleich.

## H4 · Compiler und Testeingänge

[Die Prüfung der tatsächlich eingebundenen Dateien](https://github.com/Nibbels/Repetier-Firmware/blob/8d327241e9088cc62f774a61786082752bb343c5/research/task0032-ports/parallel/a/link_consumers.md)
bestätigt für #3000 und #1436 insgesamt 512 Abhängigkeitslisten.
X44 verwendet auf beiden Wegen dieselben 51 Übersetzungseinheiten
mit 196 verschiedenen Projektdateien. 75 Bibliotheksmitglieder
aus vier Archiven und 24 externe Header wurden mit dem ursprünglichen
Werkzeugpaket abgeglichen. Die 1.464 direkten Aufruf- oder
Sprungstellen messen keine Ausführungshäufigkeit. Sieben
Gegenproben greifen. Von 14 nativen 0044-Berichten prüft einer
das X44-Lookahead isoliert. Die lange RF1000-Diagonale und der
ergänzende X44-Lauf sind getrennte Versuche.

[Der Prüfer für den Nachfolger](https://github.com/Nibbels/Repetier-Firmware/blob/8d327241e9088cc62f774a61786082752bb343c5/research/task0032-ports/parallel/a/reset_pair.md)
wiederholt auf den Originalen je Bauweg 16 Monitor- und 16
Watchdog-Eintritte mit je elf negativen Reset- und Markerproben.
Die vollständigen Verläufe des neuen Gerätestands brauchen neue
Archive. Der hier beschriebene lokale Aufbau ist eine Vorprüfung.

## H3 · Sechs Druckverläufe auf beiden Bauwegen

Die [sechs Fahrten auf Native #1436](https://github.com/Nibbels/Repetier-Firmware/blob/082b2cca541ef3ad2134d46c874d6a28b3bd31d8/research/task0032-ports/joint/solo_native_contours.md)
ergeben von Programmstart bis nach dem Abschalten je eine bytegleiche
Rohspur zu Arduino #3000. Beide Programme stammen aus `c48c392c`.
Verglichen wurden eine ungestörte Kontur, zwei Pausen vor N58, ein
Prüfsummenfehler an N91 sowie der Verlust von Antworten oder Befehlen
ab N48. Auch die [gesonderte Gerade mit Extrusion](https://github.com/Nibbels/Repetier-Firmware/blob/1d46370b13dab51454a8eb7fe5d01e128ef60f9d/research/task0032-ports/joint/solo_speed_pair.md)
stimmt überein. Das gilt trotz abweichender Zeiger im nativen Programm.

Der erneute Lauf der Zeitprüfungen auf den nativen Daten bestätigt
die [Ergebnisse der Referenzfahrten](Task0032-abschluss.md#ergebnis-für-den-solo-referenzdruck).
Für die internen Wartebedingungen von M400 gibt es zusätzliche
Beobachtungen auf #3000. Die anderen Ankunftsfolgen, die bedingten
V2-Rechnungen und die USB-Verbindung zum Drucker bleiben getrennt.

## H3 · Nachprüfung auf den geladenen Bildern

Der [Prüfer](https://github.com/Nibbels/Repetier-Firmware/blob/9b149d9c0b068ab3cba72b0aeb09f40888c6b964/research/task0032-ports/solo_auto_stack.py)
benötigt in dieser Reihenfolge den Werkzeugstand `c48c392c`, das Arduino-ZIP,
das zugehörige Native-ZIP und die unveränderte Standardausgabe der
[strengen P0-Wiederholung](Task0032-m400.md#strenge-wiederholung-auf-den-fertigen-zips)
mit diesem Werkzeugstand und der jeweiligen Quellkennung. Getrennte
Python-Prozesse mit aktiven Assertions verwenden. Die ZIPs, ELF, HEX,
P0-Berichte und sieben Stackwerkzeuge sind an ihre Prüfsummen gebunden.

| Paar | P0 mit 48 bestandenen Prüfungen | SHA-256 der Standardausgabe |
|---|---:|---|
| #2995 und #1431 · `1b16d032` | 414 Gegenproben | `6bfd1d2b39d944f6880788a6a4d9e3fc1176cbf8d29abbd6960489e1c8cf34ad` |
| #3000 und #1436 · `c48c392c` | 417 Gegenproben | `cf6cab3944436a144a37acdc9db63c64bd90e4547c6a120e5bde0b5f769ddf4d` |

Der in #2995 eingebettete alte Bericht enthält keine konservative
Stackrechnung. Die Neuberechnung muss für beide Arduino-Archive bei
Start, Interrupts, Vordergrund und Bildprüfsummen mit dem eingebetteten
Bericht übereinstimmen. Auf #3000 gilt das auch für die Stackrechnung.

* Je Bild passen alle 247.316 Bytes von `recovery-text.bin` zum ELF-Text.
  Vor dem identischen 30-Byte-Einstieg bei `0x20000` liegen 256 Nullbytes.
  Die beiden Berichte über je 36 Bootfälle stimmen pro Paar überein.
  Die Arduino-Binärdatei mit Bootloader enthält die vollständige Anwendung
  von 247.996 Bytes, danach ausschließlich `0xff` bis vor Adresse `0x3e000`
  und denselben 7.454-Byte-Bootloader. Dessen SHA-256 ist
  `538daad6a09278178b14ef2aa736701e501f6367cc2f355fa755fe792b3c22e7`.
  Der Vergleich beider Anwendungen deckt die 680 initialisierten Datenbytes
  mit ab und weist alle 19 Änderungen der Gegenprobe zurück.
* Die [Start- und Stackbedingungen](Task0032-solo-groups.md#stack-beider-programme)
  gelten unverändert. Der Konstruktor benötigt vor `main` fünf Byte.
  Je Programm ergeben 647 Funktionen und 8.743 Aufrufkontexte 1.734 Byte.
  Timer1 bleibt in allen 24.665 geprüften Zuständen gegen Wiedereintritt
  geschützt. Die acht Vektoren belegen zusammen höchstens 103 + 41 Byte.
  Bei intakten Objekten, Indizes, Registern und den geprüften Sperren
  bleiben **8.192 − 5.594 − 1.734 − 144 = 720 Byte SRAM**.
* Die Y-Prüfung umfasst pro Bild 3.465 Schreib- und 3.847 Lesestellen
  einschließlich der fünf Zeigerfortschaltungen. Alle 17 vor der
  Initialisierung fraglichen Extruderzugriffe sind ausgeschlossen.
  Die [X/Z-Zuordnungen](Task0032-auto.md#indirekte-speicherzugriffe)
  und ihre Voraussetzungen sind ein eigener Nachweis.

## H3 und 0039 · Linktest ohne Arduino-Core

Der [Linktest](https://github.com/Nibbels/Repetier-Firmware/blob/c24ef0808c5ae1d790aa3b67b107ee70dd8fe0aa/research/task0032-ports/solo_coreless.py)
verwendet `c48c392c`, #3000, #1436 und das Binärverzeichnis von
AVR GCC 7.3.0-atmel3.6.1-arduino7. Die 28 Werkzeugdateien stimmen
mit der CI überein. Alle 200 Sketchquellen wurden gegen Git geprüft,
ebenso die verwendeten 45 Task0034-Prüfer. Die Eingabeprüfung erfasst
außerdem die 51 nativen Objekte, 220 Abhängigkeiten sowie fünf
Bibliotheks- und Startdateien. 38 Gegenproben am Bild, vier falsche
Archivpaare und zwei vertauschte Prüferstände werden erkannt.

| Neu verknüpfte Objekte ohne Arduino-Core | Ergebnis für 247.996 geladene Bytes |
|---|---|
| 51 native Objekte | Bytegleich mit #1436 |
| 51 gemeinsame Sketchobjekte aus #3000 | Bytegleich mit #1436 |
| Alle 52 Sketchobjekte aus #3000 mit leerem Archiv an der bisherigen Stelle | Bytegleich mit #3000 |
| Alle 52 ohne Archiv | 526 abweichende Bytes zu #3000 ausschließlich in Sprungstummeln, Konstruktoreintrag und Tabellen. Aufgelöste Ziele identisch. |

Damit ist der Link ohne Arduino-Core auf diesen Bildern direkt geprüft.
Der im CI-ZIP enthaltene CMake-Bericht wurde mit dem nativen Bericht
verglichen. Die lokale Prüfung hat die archivierten Objekte neu verknüpft.

## H3 · Lokaler Neubau zu Native #1436

Am 31.12. entstanden aus dem sauberen Quellstand `c48c392c` über
das native Skript und das CMake-Ziel jeweils neue X44-Builds.
Der [Vergleich mit dem Originalarchiv](https://github.com/Nibbels/Repetier-Firmware/blob/d8a081c34e17f1f2f5c8ae9e12ccc56fce4897ec/research/task0032-ports/solo_cmake_repeat.md)
bestand. Beide Einstiege verwenden denselben AVR-GCC und das native
Buildskript. Auf beiden Wegen sind Anwendungs-HEX, ELF ohne Debugdaten,
Symbole, Recovery-Text und Verifikation bytegleich mit Native #1436.
Die ELF-Dateien mit Debugdaten stimmen untereinander überein und
weichen von der ELF aus CI ab. Alle 51 Übersetzungsbefehle und
74 Linkeingänge passen nach Pfadbereinigung. Die Inhalte der 220
Abhängigkeiten und der fünf Bibliotheks- und Startdateien stimmen.
CMake wies vier ungültige Konfigurationen ab. Ein zweiter Aufruf
ohne Änderungen ließ HEX und Bericht samt Änderungszeiten unverändert.

Der [frühere Vergleich](Task0032-solo-groups.md#unabhängiger-cmake-build-und-scanpunkte)
gilt für #2997 und #1433. Das neue Ergebnis ergänzt ihn für den
nativen Bauweg auf `c48c392c`. Der Arduino-Bauweg hat einen eigenen
[Bildvergleich](Task0032-auto.md#eingaben-und-abgleich).

## H3 · Watchdog-Neustart mit frühem Empfang

[Reset, Marker und sechs Läufe auf #3000 und #1436](https://github.com/Nibbels/Repetier-Firmware/blob/44a8f07ee45a92ff349767edc655899874a53110/research/task0032-ports/solo_pair_audit_watchdog_3000.md)
sind für RF2000-X44 wiederholt. Pro Bild führen 16 Resetmasken in
den Monitor und 16 mit WDRF nach 23.475 Befehlen zu `main`. Die lokale
Entscheidung über 32 Masken und 2³² Markerwörter setzt stabile Eingaben
und normale Rückkehr der aufgerufenen Funktionen voraus.

Bei gesetztem Watchdog-Reset erreicht die Firmware den thermischen Stopp
je nach Sendebeginn 40.467 bis 42.019 Takte vor der ersten Entnahme aus
dem Empfangsring. Alle 127 Bytes kommen in Reihenfolge an. Die Firmware
quittiert alle 21 Zeilen und führt keine aus. Die längste gemessene Zeit
bis zur UDR-Lesung beträgt 356 Takte. Der Vergleich endet in der Diagnose
bei fester Timerphase und vorgegebenen ADC-Werten. Die Auslösung am
Gerät und spätere Hostreaktionen bleiben offen.

## H4 · Welche Prüfungen erhalten bleiben

Im Vergleich zu [#2997 und #1433](Task0032-solo-groups.md#bestätigung-der-builds)
stimmen alle 308 und 204 Abhängigkeitslisten nach Vereinheitlichen nur
des temporären Buildordners überein. Für die 51 gemeinsamen X44-Einheiten
ergeben sich dieselben 3.669 lokalen Einträge aus 196 Dateien.
`Motion.cpp` bleibt der einzige X44-Verwender von `FastRoot98.h`.
Die historischen Testeingaben und die Hostnutzer von `PreparedStepCadence.h`
und `RampArithmetic.h` bleiben erhalten.

246 von 262 gemeinsamen Arduino-Hostdateien sind bytegleich. Die 16
Abweichungen betreffen Aufrufliste, Revision, Inventare, Zeilennummern,
temporäre Pfade, Laufzeit und die Reihenfolge der Textausgabe.
Einziger zusätzlicher Hosttest ist [recovery-scan-boundary](../../tests/recovery-scan-boundary.py)
mit vier bestandenen Tests zur Trennung von Sprungtabelle und Folgebefehl.
Die [vier übernommenen Gruppen](https://github.com/Nibbels/Repetier-Firmware/blob/9dfd65830212058070aae7090ace74318c4bf724/research/task0032-ports/solo_build_consumers.md),
das Advance-Protokoll und alle sieben Dateien von `direct-energy-host`
sind zwischen #2997 und #3000 bytegleich. Hier wurden die archivierten
CI-Ausgaben verglichen. Alle 58 lokalen Tests der Automatisierung bestanden.
Die Stackprüfung und ihre Eingabekontrollen bleiben bei einer Ablösung
der Werkzeuge zusammen mit diesen Regressionen erforderlich.

Der [direkte Abgleich auf diesem Paar](https://github.com/Nibbels/Repetier-Firmware/blob/32f169ba4a97957e7142a6ca7784c7771b1dedc4/research/task0032-ports/solo_pair_consumers_3000.md)
bestätigt für alle 255 Python-Einstiege jeweils einen Aufruf und
eine Protokolldatei. Alle fünf Einstiege von 0039 bleiben erhalten.
Für die beiden ohne Textausgabe wurden 34 Prüfungen lokal wiederholt.
In beiden X44-Linkläufen liefern vier Bibliotheken identische 75
Mitglieder mit 4.123 Flashbytes und zwei statischen SRAM-Bytes.
Vier Gegenproben scheitern wie erwartet. Die Herkunft der sieben
abweichenden externen Header, des Startobjekts und der Bibliotheken
ist [vor einer Verteilung](Task0039-distribution.md#vor-einer-verteilung)
zu klären.

**Offen** bleiben insbesondere die gemeinsame Zeitrechnung, der Abgleich
an geänderten endgültigen Bildern und die gemeinsame Abnahme mit
[0039](Task0039.md#contract-and-remaining-acceptance). Der lokale Neubau
trifft keine Aussage über den installierten Bootloader, die Wiederherstellung
am Gerät oder eine Freigabe.

## Eingaben und Aussagekraft der CI

A hat die vier ausgeführten Jobs der drei Push-Läufe auf
`c48c392c0f0d8cd2fa074e57079126c48d5ed70c` und die
[Originalarchive für Arduino und Native](Task0032-auto.md#eingaben-und-abgleich)
erneut abgeglichen. Der [Quellenvergleich](https://github.com/Nibbels/Repetier-Firmware/blob/f5d64c05c7dfbb52b8b696f52bbb42670a70457c/research/task0032-ports/parallel/a/simulation.py)
über alle 72 Commits bis einschließlich Übergabe `971deb03` findet
nur elf Aufgabenprotokolle. Das belegt unveränderte Prüfeingaben.
Für die Übergabe gibt es damit keinen neuen Build.

| Erfolgreicher Job | Artefakt | Bedeutung für Solo |
|---|---:|---|
| [Arduino #3000](https://github.com/Nibbels/Repetier-Firmware/actions/runs/52395578140/job/162070784726) | 18094033428 | Vier Firmwarebilder, Hosttests, kanonischer P0-Bericht |
| [Native #1436](https://github.com/Nibbels/Repetier-Firmware/actions/runs/52395577794/job/162070784690) | 18094805850 | Vier Bilder, CMake und Paarvergleich |
| [Phasen #1956](https://github.com/Nibbels/Repetier-Firmware/actions/runs/52395577929/job/162070787725) | 18090354435 | 3.200.000 Modelloperationen ohne verfrühte Freigabe |
| [Kosten #1956](https://github.com/Nibbels/Repetier-Firmware/actions/runs/52395577929/job/162070787191) | 18090253761 | 1.440 Modellfälle mit historischen Einzelkosten |

Die [lokale Wiederholung](https://github.com/Nibbels/Repetier-Firmware/blob/f5d64c05c7dfbb52b8b696f52bbb42670a70457c/research/task0032-ports/parallel/a/STATUS.md)
beider Simulationen bestätigt die zwei ZIP-Prüfsummen, 14 Werkzeuge,
drei Git-Eingaben und die bytegleichen Ergebnisse. Beide Ausgaben
sind aus Git reproduzierbar. Dafür ist kein weiteres Dauerarchiv nötig.
Für die tatsächliche Latenz am X44 zählt der gemeinsame AVR-Ablauf.

Von [14 nativen 0044-Läufen](https://github.com/Nibbels/Repetier-Firmware/blob/4756fdd0a31156320cf9f5fe7792d0326001f46e/research/task0032-ports/parallel/a/consumers.md)
prüft einer den isolierten X44-Lookahead. Die lange CI-Diagonale mit
529 Vorwärts- und 17 Rückpulsen gehört zu RF1000. Die getrennten
Hostkontrollen für 24, 32, 40 und 48 Plätze sowie die Regressionen aus
den sechs früheren Entwürfen bleiben erhalten. Vier gezielte Änderungen
an den Berichten wurden unabhängig von den ZIP-Prüfsummen erkannt.

## Timer0 und Überläufe

Die [Uhrenprüfung auf beiden X44-Programmen](https://github.com/Nibbels/Repetier-Firmware/blob/76fc02d83623efe8ac3ce768e6f352eeacc8cbd5/research/task0032-ports/parallel/a/clock_pair.py)
deckt je Bild 32.748 Eintrittsphasen, alle 125 Bruchteile im Überlaufdienst,
beide 32-Bit-Übergänge und sechs erkannte Gegenproben ab. Ab Eintritt in
`micros` liegen die erste Zählerlesung bei +13, die Flagprobe bei +14 und
die bedingte Nachlesung bei +20 CPU-Takten ohne Unterbrechung.
Bei einem ausstehenden Überlauf stimmt die Rechnung. Bei zwei künstlich
zusammengefallenen Überläufen fehlen 1.024 µs. Die strikte Frist von
weniger als 16.384 Takten bis zur Quittung bleibt eine H2-Bedingung.

## H3 · Zwei Bauwege vor der ECMP-Korrektur

Für die [beiden Originalprogramme](Task0032-auto.md#eingaben-und-abgleich)
von c48c392c wiederholt A die [Heizfrist und Belegungsrechnung](https://github.com/Nibbels/Repetier-Firmware/blob/23e8245fa8c46a18051fd766ed17b8d5e551c3ac/research/task0032-ports/parallel/a/native_heater.md)
auch auf Native #1436. Die 680 Aufrufkontexte im Vordergrund stimmen
mit Arduino #3000 überein. Unter den dort aufgeführten Voraussetzungen
sind es ab Timer3-Vergleich bis zur Abschaltung beider Heizungen
höchstens 22.357 CPU-Takte. Daraus folgt keine RX-Frist. Beide
Programme belegen 19.689 Bytes in 18 PROGMEM-Abschnitten. Die beiden
Recovery-Reserven betragen 256 und 5.956 Bytes. Die erste liegt
am Mindestwert. SRAM-Reserve unter der verwendeten Stackgrenze
8.192 − 5.594 − 1.734 − 144 = 720 Bytes.
Die strenge Arduino-Wiederholung am Original-ZIP besteht 48/48
Prüfungen und 417 Gegenproben.

Die [Timer0-Graphen beider Programme](https://github.com/Nibbels/Repetier-Firmware/blob/23e8245fa8c46a18051fd766ed17b8d5e551c3ac/research/task0032-ports/parallel/a/timer_pair.md)
enthalten je 107.545 Vordergrund- und 38.254 Timer1-Zustände.
Im regulären Raster ab E-Intervall 30 Timer0-Ticks mit kurzen
Schlussstücken liegen die Obergrenzen bei 3.946 Takten bis zum
Nachstellen von OCR0B und 14.779 bis zur Überlaufquittung. Bei
36 Ticks, beliebiger B-Phase und ohne kurze Reststücke sind es
3.838 und 15.301. Die strikten Fristen sind 4.032 und 16.384.
Neben der Frist setzt die Uhrenprobe voraus, dass nach einem
schon umgeschlagenen TCNT0 bei der Flagprobe TOV0 sichtbar ist.
Diese Ergebnisse gelten nur für die genannten Klassen und Bilder.
Bei Änderung des Schrittpfads sind insbesondere Codebelegung,
Laufzeiten, Interruptgraphen und Ressourcen neu zu prüfen.
