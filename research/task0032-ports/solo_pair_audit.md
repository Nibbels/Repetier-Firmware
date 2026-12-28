# Solo X44 · Vom Watchdog-Einstieg bis main

**Beide Programme erreichen nach der Recovery denselben Inhalt der 5.594 statischen SRAM-Bytes.** Der [Prüfer](solo_pair_audit.py) führt die Kette vom archivierten STK500v2 über den Watchdog-Sprung bis zum Einstieg in main ohne künstliche Übergabe des Speichers aus. Er liest beide [geprüften Bilder](solo_irq_preserve.md) aus #2997 und #1433 bei `22defc3618ba3445c4eafe324529fe8e9aa73f17`. Die CI-Probe für die Recovery endet am Anwendungsvektor bei null. Die [Stackprüfung](solo_native_stack.md) behandelt separat den Start der Anwendung und die Rahmen ab main.

Das Bootloader-HEX aus dem Native-Prüfarchiv liefert 7.454 Bytes ab 0x3e000. Beide Anwendungen umfassen je 247.996 Bytes vor dem Bootloader. Beim Arduino-Bauweg stimmt die Kombination exakt mit dem archivierten Gesamt-HEX und mit dem BIN einschließlich der 5.956 mit 0xff gefüllten Lückenbytes überein. Für Native wird der gleiche Bootloader nur im Modell ergänzt. Die 256 Nullbytes vor dem Recovery-Einstieg liegen innerhalb beider Anwendungen. Alle 57 Vektoreinträge je Tabelle wurden direkt aus dem Flash geprüft.

## Verlauf

Pro Bauweg durchläuft der Prüfer die 32 Bitmuster der unteren fünf MCUSR-Bits. Die Startwerte der allgemeinen Register und des SRAM bleiben unbekannt. Die auf den alten Stapel geschriebenen unbekannten Register werden nie als Entscheidung benutzt.

- Bei den 16 Mustern ohne WDRF endet die Prüfung nach 126 Befehlen vor dem ersten Befehl des Monitors bei 0x3e724. Der alte Heizmarker wurde bis dahin nicht beschrieben. Der weitere Verlauf im Monitor ist außerhalb dieser Prüfung.
- In den 16 Fällen mit WDRF löscht der Bootloader MCUSR, schreibt zweimal unmittelbar nacheinander WDTCSR und benutzt bei EIND gleich eins die beiden durch seinen Startcode gelöschten Bytes bei 0x200. EICALL erreicht nach 128 Befehlen die Byteadresse 0x20000. Der tiefste zuvor eingestellte SP ist 0x20ad. Er entspricht einer vorübergehenden Reservierung von 338 Byte und wird vor dem indirekten Aufruf bereits zurückgesetzt.
- Der 30-Byte-Einstieg sperrt die Interrupts, schreibt den Wert 0xd39a6c52 und springt nach insgesamt 138 Befehlen zum Anwendungsvektor. Der Prüfer gleicht Schrittzahl und SP mit dem bisherigen CI-Bericht ab. Die Anwendung setzt SP und EIND neu. Ihre frühe Initialisierung speichert MCUSR gleich null bei 0x17d5 und führt die beiden unmittelbar aufeinanderfolgenden Watchdog-Schreibzugriffe erneut aus.
- Die Anwendung löscht 4.909 BSS-Bytes und kopiert 680 Bytes aus dem Flash. Der Konstruktor führt über den jeweils eigenen Sprungstummel 234 Befehle mit 185 verschiedenen Schreibzielen im statischen Bereich vor 0x17d5 aus. Beim Eintritt in main nach 23.475 Befehlen ist der Recovery-Marker bei 0x17d6 vollständig erhalten. Der niedrigste SP der Anwendung bis dahin liegt bei 0x21fa, die fünf belegten Bytes bestätigen die getrennte Startrechnung.

Der Vergleich umfasst die 5.594 Bytes ab 0x200. Das temporäre Register r0 enthält beim Eintritt in main noch das unterschiedliche niederwertige Byte des Konstruktorwortes. Eine Gleichheit aller Register wird nicht vorausgesetzt. Elf Gegenproben pro Bauweg verändern nach der Eingangsprüfung Vektoren, EIND, Watchdog-Ziel, Resetentscheidung, Sperre, Marker, Konstruktorwort, BSS-Ende, Kopierquelle oder Konstruktorwert. Alle werden abgewiesen.

## Wiederholung und Gültigkeit

CPython 3.12 mit aktiven Assertions, nur Standardbibliothek und das benachbarte `solo_irq_preserve.py`. Beide Argumente sind die vollständigen Originalarchive.

```sh
python3 -B "$R/solo_pair_audit.py" 2997.zip 1433.zip
```

Der eingeschränkte Decoder verfolgt C, Z und I im SREG. Die Zählung betrifft ausgeführte Befehle, keine Taktgrenze. Die Prüfung setzt den Bootloader ab 0x3e000, intakten Flash, Reset der Peripherie und keine angenommenen Interrupts während des kurzen SEI-Fensters im Bootloader voraus. Sie modelliert weder Watchdog-Oszillator und Fuses noch physische Signalpegel oder den tatsächlich installierten Bootloader. Kein Startversuch am Gerät. `releaseProof=False`.
