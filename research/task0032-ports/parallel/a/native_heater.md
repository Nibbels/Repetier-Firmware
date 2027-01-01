# RF2000-X44 · Sperrzeiten und Heizfreigaben in Native #1436

Der [Vergleich](native_heater.py) rechnet mit dem ELF, dem Listing und den
Symbolen aus Native #1436. Die Referenz ist der A73-Bericht in Arduino #3000.
Beide ZIPs stammen aus [c48c392c](https://github.com/Nibbels/Repetier-Firmware/commit/c48c392c0f0d8cd2fa074e57079126c48d5ed70c).
Für die Wiederholung erhält der Prüfer in einem neuen Python-Prozess
(3.12.16, NetworkX 3.4.2, Assertions aktiv) zuerst diesen Quellenstand,
dann die beiden [Originalarchive](https://github.com/Nibbels/Repetier-Firmware/blob/971deb03ecd23b69f7c24f9195c0439cbcae80f4/coordination/tasks/Task0032-auto.md#eingaben-und-abgleich)
in der Reihenfolge Arduino, Native. Die ZIPs, der eingebettete Bericht
und die 45 Python-Werkzeuge sind an ihre SHA-256 gebunden. Die drei
benötigten Sketchquellen stimmen mit der nativen Abhängigkeitsliste
und nach Entfernen der ersten Zeilendirektive mit Arduino überein.

Die A73-Werkzeuge liefern auf den nativen Daten dieselben IRQ- und
Vordergrundberichte einschließlich aller 680 Eintrittskontexte. Die
Zuordnungen der 1.300 direkten Registerschreibstellen und 4.778 indirekten
Schreibstellen stimmen in Adresse, Befehlswort und Zielklasse überein.
Für 115 Systemregister-Schreibstellen sind zusätzlich die Aufrufkontexte
verglichen. Die Adressrechnung setzt weiterhin gültige Objekte, Indizes,
AVR-ABI, Stack und die dokumentierte Registerzuständigkeit voraus.

| Bezugspunkt | Bedingte Grenze in CPU-Takten bei 16 MHz |
|---|---:|
| Timer5-Fortschrittsprüfung bis erfolgreiche Heizfreigabe | 719 |
| Fortschrittsprüfung bis letzte steigende Heizflanke im PWM-Pfad | 176 |
| Fortschrittsprüfung bis Watchdog-Flanke | 41 |
| Timer3-Vergleich bis beide PORT-Bits LOW einschließlich EEPROM-Kosten | 22.357 |
| Abschaltzweig ab Eintritt in Commands::emergencyStop bis beide Heizungen LOW, eigene Arbeit | 24 |

Für die drei positiven Pfade gilt die Schutzfrist von 1.024 Takten.
Die vierte Zeile umfasst 256 Takte für das Sichtbarwerden des Flags,
1.573 für einen vorher ausgewählten PWM-Dienst, 16.448 bis zum nächsten
sichtbaren PWM-Vergleich, 3.985 für bereits begonnene Arbeit und 95 bis
zum letzten Abschaltbefehl. Es gelten die [Bedingungen der Abschaltrechnung](https://github.com/Nibbels/Repetier-Firmware/blob/c48c392c0f0d8cd2fa074e57079126c48d5ed70c/tools/task0034/lease_response_bound.py),
insbesondere laufende Timer, intakte Freigaben und beibehaltene
Ablaufflags bis Abschaltung oder gültigem Widerruf. Beim Notstopp kann
die erste Anweisung vor CLI bei freigegebenen Interrupts unterbrochen
werden. Die 24 Takte sind daher keine allgemeine Reaktionsfrist.

Sechs Gegenproben verändern je einen der zwei LOW- oder HIGH-Befehle,
lassen einen Vordergrundkontext offen oder erlauben Verschachtelung
im RX-Vektor. Alle werden nach der Eingangsprüfung abgewiesen.
Die kanonische P0-Zulassung bleibt an die Arduino-Bilder gebunden.
Die Rechnung verwendet die bestehenden Algorithmen auch für Native.
Timer1 hat im A73-Bericht eine Sperrgrenze von 1.378 Takten. Die
Gesamtdauer eines Aufrufs, die RX-Frist und die Quittung des
Timer0-Überlaufs gehören in den gesonderten H2-Nachweis.

## Flash und SRAM

[Die Prüfung der Linkerbelegung](native_layout.py) erhält im selben
Verzeichnis nur die beiden ZIPs in der genannten Reihenfolge. Beide
Maps liefern dieselben 18 PROGMEM-Abschnitte mit insgesamt 19.689 Bytes
und letzter belegter Adresse `0x5090`. Damit liegen diese Daten im
16-Bit-Bytebereich. Der Startup-Code liest die 680 initialisierten
SRAM-Bytes ab `0x3c614` mit RAMPZ und ELPM. Die Abstände vor dem
Einstieg bei `0x20000` und vom Anwendungsende bis `0x3e000` betragen
256 und 5.956 Bytes. Die erste Reserve trifft die Mindestgrenze genau.

Der Prüfer übernimmt die [gesondert bestätigten Stackgrenzen](https://github.com/Nibbels/Repetier-Firmware/blob/971deb03ecd23b69f7c24f9195c0439cbcae80f4/coordination/tasks/Task0032-solo-audit.md#h3--nachprüfung-auf-den-geladenen-bildern).
Die erste freie Adresse hinter den statischen Daten ist `0x17da`.
Mit 1.734 Bytes Vordergrund und 144 Bytes verschachtelten Interrupts
reicht der modellierte Stack von oben bis einschließlich `0x1aaa`.
Dazwischen bleiben **720 Bytes**. Der Diagnosewert von 770 Bytes
setzt zusätzliche Ausschlüsse beim Homing voraus. Je Bild scheitern
vier Gegenproben mit fehlendem PROGMEM-Abschnitt, um ein Byte
verkürzter Reserve, dem Diagnosewert oder verändertem ELPM.
