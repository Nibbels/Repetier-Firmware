# RF2000 Solo · Zwei reproduzierte RX-Verluste und ihr Vergleich am 27.12.2026

**Entwicklungsstand, kein Flash.** [Kandidat d2be5cec](https://github.com/Nibbels/Repetier-Firmware/commit/d2be5cec649a1002d8c705218560e2c287bae441) verlängert die erste Timer1-Öffnung nach dem temporären TOP um zwei NOPs. Dadurch können vor der nächsten Bewegung bis zu drei wartende Interrupts zum Zug kommen. Die gesonderte Prüfung für einen gerade fällig gewordenen E-Impuls bleibt bestehen. [Reproduktion](README.md#automatically-linked-three-opening-solo-comparison)

## Die beiden Paketfolgen

Vorgewärmter Testzustand mit X44 Auto, einem Hotend, Mesh mit neun Z-Schritten und F5880. Die Anforderung beträgt 98 mm/s. Die 256 V2-Befehle zu je 22 Bytes laufen mit 250.000 Baud, 127 Bytes Kredit und Abholung der Bestätigungen im 1-ms-Takt. Die 640 Versätze decken einen Byteabstand in CPU-Takten ab. Die Verschiebung beginnt erst nach Freigabe des jeweiligen Pakets. Die Kontrollläufe reproduzieren den Fehler im beobachteten Paketabschnitt. Die Prüfläufe am geänderten Programm gehen bis zur letzten UDR-Lesung des Pakets und prüfen auch die beiden vorausgehenden Fristen.

| Paket | Vergleich mit Verlust | Verlorenes Byte, ab 1 | Verlust bei Versatz | Geändertes Programm | Kleinste Reserve |
|---|---|---:|---|---|---:|
| N106 bei 8 mm | Versuch mit zwei Öffnungen | 14 | 444 bis 493, 50 Fälle | 640 von 640 vollständig | 418 Takte |
| N169 bei 19 mm | #2992 mit einer Öffnung | 3 | 283 bis 318, 36 Fälle | 640 von 640 vollständig | 247 Takte |

Beide früheren Versuche haben außerdem je 23 Fälle mit Schieberegisterwartezeit und einen Gleichstand an der strikten Grenze von 1.280 Takten. Die getrennte Überlaufgrenze liegt im Modell bei 1.304 Takten. Die Auswertung weist je neun Verfälschungen der Fehlerspur und je fünf Verfälschungen der geänderten Paketmessung zurück. Die ausgewählten Versätze liefern keine Fehlerrate für einen Drucker.

- Bei N106 kommt die erforderliche Bestätigung bei Takt 11.135.680 an. Auf die erste Sendemöglichkeit bei 11.136.001 folgen 13.024 zusätzliche Takte und der untersuchte Versatz. Die langsamste der 14.080 Lesungen betrifft Byte 13 bei Versatz 70 mit einem Alter von 862 Takten.
- Bei N169 endet die Bestätigung bei 17.264.000. Die Abholung liegt bei 17.280.000, die Einreihung einen Takt später und der früheste Sendebeginn bei 17.280.002. Byte 7 bei Versatz 542 erreicht 1.033 Takte. Der früheste Start liegt einen Takt später als auf #2992. Die eigene Vorgeschichte bleibt erhalten.
- Der Test beginnt bei beiden Paketen mit dem geänderten Programm. Ein Austausch einzelner Timer1-Aufrufe oder ein erzwungenes altes Linklayout fließt nicht in diese Werte ein. Die Werte gelten für die geprüften Eingänge bei q = 14.528, m = 0 und Kompensationsphase 0.

## Bindung an die ausführbaren Daten

Die lokale Prüfung vergleicht die aus GitHub bezogenen Quelldateien mit den Blob-IDs der festgelegten Commits. In dieser Arbeitsumgebung ersetzte dieser Abgleich die Git-Checkout-Prüfung. Das #2992-Archiv und die verwendeten Eingaben wurden separat geprüft. Der versionierte Prüfer verlangt saubere Checkouts. Die Diagnose ersetzt weder die Integrations-CI noch die neue P0-Prüfung des endgültigen Builds.

| Gegenstand | SHA-256 |
|---|---|
| Arduino-Archiv #2992 | `12c017339219d0682102cfa3cb3b3b8d0138366c6fbb161957244952fe1542a1` |
| RF2000-X44 HEX #2992 | `da1ef8d75b2d1b3fb86fcf92a5d836dfefcccf460691ba13aa9a35b8554177e1` |
| HEX mit zwei Öffnungen | `16caa850afba6c17298eb3c77d9856b0dd7f21fce35cc1afecc1aaee5b778723` |
| HEX mit drei Öffnungen, automatischer Link | `5a25f2718aba1af13332631dfacff84f99f252e9fd69be314e0c3531b43861c1` |
| Lokales ELF mit drei Öffnungen | `73066995b126244b9713457a9dd813e7f7aea9f4c078f0389b11f96272c03fbb` |
| Automatisch gewähltes Linkerskript | `1e0d2be192d00dede078488b4473740b5c55fa1e6bf3977326802d0701bf6239` |
| UDR-Zeiten N106, 640 × 22 vorzeichenlose 32-Bit-Werte, Little Endian | `45aa0cbf04fee14fe5e134ded1025c72043cd736dfebb0fdf87db71f114f10c3` |
| UDR-Zeiten N169 im selben Format | `b3eefe55029b15348e61a35afa59c7da09ffc80aa7ac76d312f4d1d87e93fb5b` |

Die automatische Belegung verschiebt Timer1 nach `0x9376` und die erste Öffnung nach `0x955c`. Der Prüfer liest die neuen Pfade aus der zu diesem ELF gehörenden Analyse. Die initialisierten SRAM-Daten und die Maschinenbefehle der beiden seriellen Interrupts sind unverändert. Das Programm belegt 247.952 Flash-Bytes und 5.594 Bytes globalen SRAM. Alle 4.404 verglichenen Timer1-Pfadklassen brauchen in der Obergrenze zwei eigene Takte mehr. Die Grenzen der gesperrten Abschnitte ändern sich nicht. Zeiten verschachtelter Interrupts sind in diesen eigenen Kosten nicht enthalten.

## Bewegung und Extruder

Die [Bewegungstests](README.md#solo-advance-and-timer1-timing-on-the-automatic-build) verwenden die automatisch verknüpften Befehle. Die Archive der Referenz dienen dem direkten Vergleich. Die lokalen Aufrufe verwendeten den geprüften Dateibestand des Kandidaten und die Testfunktionen im Skript. Die Git-Prüfung beim Start über die Kommandozeile setzt einen vollständigen Checkout voraus.

| Vergleich | Ergebnis am Kandidaten |
|---|---|
| 29 Direktbewegungspfade | 17.414 Timer1-Aufrufe ohne zu kurzen primären Schrittabstand. Minimale High- und Low-Dauer 154 bzw. 993 Takte. |
| 5 Queue-Profile, 5 Übergänge, 13 SenseOffset-Fälle | Gleiche geprüfte Bewegungs- und Zustandsmerkmale wie #2992. Je zwei Takte mehr eigene Laufzeit in der Obergrenze. |
| E-Impuls und E-Rest | 40 Zeitfälle und 48 Grenzfälle. High mindestens 31 Takte. Richtungswechsel mit mindestens 2.764 Takten Vorlauf. |
| E mit seriellem Empfang | 16 reguläre Fälle und 6 mit Vorhalt, 2.200 abgeschlossene Bewegungsabschnitte und 3.409 steigende E-Flanken. Zehn weitere Wartefälle mit je 40 empfangenen Bytes. |
| Stabile Z-Korrektur mit Advance | 8 Folgen, 4.608 abgeschlossene Abschnitte, 5.840 E-Impulse und 256 Korrekturen. Keine Restschuld. Im zusätzlichen Vergleich von acht Timer0-Phasen maximal 481 Takte Antwortzeit des E-Vergleichs. |
| Z-Korrektur, Advance und RX zusammen | 6 Folgen, 3.456 Abschnitte, 4.920 E-Impulse, 192 Z-Korrekturen. Alle 576 Bytes gelesen. Höchstes Alter 493 Takte. |
| 18 kontinuierliche Folgen | 3.192 Abschnitte und 2.225 geprüfte Vergleichsabstände. Mindestens 644 Takte Reserve. Der einzeln zurückgehaltene Rückwärtsschritt bleibt über 97 Beobachtungen erhalten. Die Fortsetzung rückwärts verbraucht ihn, die Vorwärtsbewegung verrechnet ihn. |

Bei fortlaufend fälligem, freigegebenem E-Dienst beträgt die bedingte Grenze von der gehaltenen Vergleichsmarke bis zur neuen Programmierung oder Deaktivierung 4.231 Takte. Mit zusätzlicher Bepreisung der EEPROM-Stellen sind es 4.234 Takte. Bis zur nächsten unveränderten Gleichheit liegen 16.320 Takte. Ein absichtlich noch nicht freigegebener einzelner Rückwärtsschritt fällt nicht unter diese Rechnung. In den acht stabilen Korrekturfolgen lag die tatsächlich beobachtete Schrittfrequenz je nach Folge 5,95 bis 15,63 Prozent unter der vorgegebenen Frequenz. Die Nachschub- und Geschwindigkeitsregeln blieben unverändert.

## Stack, Register und Heizfreigabe

Aus einem neuen Berichtsverzeichnis mit den [oben bezeichneten Eingaben](README.md#solo-advance-and-timer1-timing-on-the-automatic-build) ausführen.

```sh
python3 "$R/joint_stack.py" "$THREE" "$AUTO" stack.json
python3 "$R/joint_lease.py" "$THREE" "$AUTO" "$NEW" lease.json
```

- Der Konstruktorverweis bei `0x5092` führt jetzt über den Sprung bei `0x039e` nach `0x3b2c0`. Der Sprung dauert drei Takte. Die Prüfung umfasst 234 Konstruktorbefehle und fünf Bytes Stack vor dem Hauptprogramm. Der Sprung braucht keine zusätzliche Rücksprungadresse.
- 2.598 Bytes SRAM nach Abzug der globalen Daten. Vom Hauptprogramm werden im jeweiligen Rechenmodell 1.684 bzw. 1.734 Bytes beansprucht. Für verschachtelte Interrupts kommen 103 und 41 Bytes hinzu. Die rechnerischen Reserven betragen 770 bzw. 720 Bytes.
- Von 115 direkten Schreibstellen in 21 Funktionen liegen 114 an einer anderen Adresse. Bei Zuordnung über Symbol und Offset stimmen die Befehlsbytes, Zielregister und zugeordneten Ausführungskontexte überein. Das erfasst keine zusätzlichen indirekten Aliase.
- Vom Vergleichsereignis des Timer3 bis zum Abschalten beider Heizerausgänge ergeben sich unter den Annahmen des P0-Modells höchstens 22.350 Takte, mit dem EEPROM-Zuschlag 22.357 Takte. Diese Grenze gilt für das Auslaufen der Heizfreigabe. Der Eingang eines Hostbefehls hat einen anderen Startpunkt.

**P0 bleibt offen.** Die unveränderte Freigabeprüfung weist die lokale Einzelmessung zurück. Unter anderem fehlen die überprüfte Zuordnung des neuen ELF und der vollständige CI-Datensatz. Weder die vorhandenen Identitäten noch die Prüfschwellen wurden an die Beobachtungen angepasst.

## Quelltests

Die Tests für den seriellen Empfang enthalten 335 Trennstellen beim Zeilennummernumlauf, 328 Fälle für Wiederanlauf und Reihenfolge sowie zehn verworfene Änderungen des Notfallpfads. Die Prüfung des Stopprampenmodells deckt 3.621.890 Vergleiche ab. Die Prüfungen für den Stoppeintritt und das Leeren der Warteschlange enthalten 189 reguläre und 567 terminale Fälle. Für die letzte Prüfung wurde der vollständige Firmware-Verzeichnisbaum gegen Git-Baum `00dc6bea87b92cf9d034ef837d3e076a4a57cc0d` abgeglichen und lokal indexiert. Das Inventar beschränkt sich in diesem Lauf auf die Firmware und den zugehörigen Test. Die weiteren Quellprüfungen für den gemeinsamen Fehlerpfad, acht Mesh-Übergänge sowie LCD und Host-Abbruch bestanden ebenfalls.

```sh
cd "$THREE"
for name in task0034-terminal-stop task0034-stop-tail task0032-uart-fifo2 serial-protocol cu062-joint-caller cu062-terminal-owner print-job-stop-timing; do
    python3 "tests/$name.py"
done
python3 tests/cu062-machine-fault.py --board RF2000-X44
```

## Start, Heizanforderung und Abschaltbefehl

```sh
python3 "$R/joint_three_start.py" "$FW" "$NEW" "$BOOT" "$OBJDUMP" "$AUTO"
python3 -u "$R/joint_trip.py" "$FW" "$OBS" "$NEW" "$SHA" "$AUTO"
```

Der Starttest verwendet das Bootloader-HEX und das AVR-Objdump der [Startprüfung](README.md). Der erste Durchlauf erzeugte Boot- und Bedienzustände neu, die Wiederholung verwendete die nach SHA-256 geprüften Zwischenstände. Der Treiber berechnet sie beim Aufruf neu. Das simulierte Bedienfeld speichert X44 Auto. Beide Starts lesen je 2.845 interne EEPROM-Bytes ohne Schreibzugriff. Timer0 startet bei Takt 36.239. Ohne PID-Kalibrierung läuft Timer3 ab 10.330.907 und der erste PWM-Vergleich liegt bei 10.345.920. Die relative Phase q ist 15.040 statt 15.296. X4 bleibt trotz Anforderung aus.

Mit synthetischen PID-Werten startet Timer3 bei 10.331.585 und q bleibt 14.528. Das Modell beobachtet X4 ab 12.443.259 aktiv. Bei Flag 4.096 plus 128 Takten liegt das erste Byte von `M104 S0` jetzt 34 Takte vor dem PWM-Eintritt. Der Kontrolllauf mit plus 256 Takten liegt elf Takte nach dem Vergleichswert-Update. Beide Läufe schalten X4 wieder ab.

In den 640 Lagen −64 bis +575 wurden alle 5.120 Befehlsbytes gelesen. Das höchste beobachtete RX-Alter beträgt 854 Takte. **Vom Abschluss des Zeilenendes bis X4 aus stieg das beobachtete Maximum gegenüber #2992 von 8.628 auf 12.848 Takte** (539,25 auf 803 µs, +263,75 µs). Dieses Ergebnis gilt für den geprüften Ausschnitt. Weder der Ablauf der Timer3-Freigabe noch ein beliebiger Druckzustand ist damit vermessen.

## Simulierter UART-Statusfehler während der Bewegung

Der zweite Aufruf vergleicht zwei Fortsetzungen desselben Zustands vor N169. Die Daten und alle Sendezeitpunkte stimmen überein. Alle 22 Bytes wurden jeweils vollständig gelesen. Nur im Fehlerzweig trägt das vierte Byte die DOR-Meldung des Modells. Kein Byte ging physisch verloren. Die Kontrolle bleibt bis Takt 17.361.150 im Druck.

Nach dem Lesen der Fehlerstelle bei 17.282.639 folgen noch 23 X-, zwei Z- und zwei E-Schritte. Ab Eintritt in den Stoppfad bis zur beobachteten Rückkehr kommt kein Schritt mehr hinzu. Das Terminalflag steht bei 17.353.097. X4 ist bei 17.353.341 aus, der Bettausgang bei 17.353.453 weiter aus. Die Warteschlange wird bei 17.353.730 verworfen. Die Beobachtung endet bei 17.354.799. Die 70.702 Takte bis X4 aus entsprechen rund 4,42 ms in diesem einzelnen Fall. Eine allgemeine Reaktionsgrenze, Resynchronisation und Wiederanlauf bleiben gesonderte Aufgaben.

## 16 Druckfolgen mit Advance, Z und UART

Die [14 Grundläufe und zwei zusätzlichen Phasen](README.md#automatically-linked-three-opening-solo-comparison) sind vollständig nachgerechnet. Die zwei zusätzlichen Läufe übertragen ausschließlich die gemessene Phase des unkalibrierten Starts in den warmen Testzustand. Der Lauf beginnt mit einem vorbereiteten Modell. Eine lückenlose Fahrt vom Bootloader bis zum Druck ist damit offen.

| Fälle | Timer1-Aufrufe | Z-Flanken aufwärts | UART-Bytes | ADC-Werte | ADC-Blöcke | Timer3-Umläufe |
|---|---:|---:|---:|---:|---:|---:|
| 14 Grundläufe | 205.739 | 248 | 78.848 | 161.329 | 5.040 | 29 |
| einschließlich beider Zusatzläufe | 235.185 | 282 | 90.112 | 184.376 | 5.760 | 33 |

Alle 16 Läufe enden nach je 9.606 X-Schritten mit 896 E-Schritten netto, Vorhalt und Restschuld null. Kein vorzeitiges Leerlaufen. Mit F5880 lag die durchschnittliche X-Geschwindigkeit im Abschnitt N17–269 je nach Messung bei **30,539 bis 33,056 mm/s**. Die kurzen Linien erreichten die Anforderung von 98 mm/s im Mittel nicht.

- Maximales tatsächlich beobachtetes RX-Alter 986 Takte. Für die zusätzliche Rechnung mit freieren Bytezeiten bei unveränderter vorheriger Auswahl 1.070 Takte. Neue Ausführungsverläufe sind davon ausgenommen.
- Größte beobachtete durchgehende Interruptsperre 661 Takte. Vom Timer0-Umlauf bis zur Bestätigung maximal 945 Takte, vom PWM-Vergleich bis zur Neuprogrammierung maximal 594 Takte. Die knappen Grenzen der Paketvarianten oben gehören zu anderen Sendezeitpunkten.
- Die ADC-Prüfung aller 128 Teilerphasen auf jeder festen Zeitspur lässt mindestens 1.743 Takte Reserve. Die geringste beobachtete Restlaufzeit der Heizfreigabe beträgt 4.776 Timer3-Ticks.

## E-Dienst bei kurzen Vorwärtslinien

```sh
python3 "$R/joint_eservice.py" "$THREE" "$AUTO" bounds.json "$out"
python3 "$R/joint_eservice_controls.py" "$out"
```

Der [Prüfer](joint_eservice.py) bindet das COMPA-Modell und die Z-Wartepfade an den automatischen Link. Die [Gegenprüfung](joint_eservice_controls.py) zählt die Buchungen in je 125 Dreierfolgen für drei Modellannahmen und verwirft sechs gezielt veränderte Geometrie- und Bilanzdaten.

Für die folgenden Grenzen gelten die IRQ-Voraussetzungen der Dienstrechnung, fester E-Abstand I = 36, anfangs ausgeglichene Bilanz, positiver Vorschub ohne ECMP und höchstens 17 Schritte Vorhalt. Die Anfahrt umfasst 1.402 X- und vier E-Schritte bei mindestens 1.072 Takten. Danach folgen 30 oder 31 X-Schritte mit drei oder vier E-Buchungen und mindestens 2.103 Takten innerhalb einer Linie. Der Ansatz setzt an den Linienübergängen keinen Zeitgewinn voraus.

- Vom sichtbaren und freigegebenen Vergleich bis zum Ende des Aufrufs höchstens 4.225 Takte einschließlich EEPROM-Kosten. Mit bis zu neun weiteren Takten zur Freigabe eines übernommenen Ziels rechnet der Prüfer mit 4.234 Takten.
- Bleiben mindestens zwei Schritte in gleicher Richtung offen, beträgt der Ansatz bis zum ersten Schritt höchstens 19.585 Takte, danach höchstens 6.666 Takte je Schritt. Unter diesen Voraussetzungen bleibt die Basisbilanz (offene Schritte minus Vorhalt) zwischen −17 und +4 und die gesamte offene Menge zwischen −17 und +21. Gemessen wurden maximal drei offene Schritte.
- Ohne einen physischen Vorwärtsschritt zwingen spätestens 19 weitere positive Buchungen die Basisbilanz auf mindestens +2. Für die kurzen Linien folgen höchstens 221 X-Flanken ohne E-Vorwärtsschritt. Die Zeit dafür hängt von der Bewegung ab.
- Ab erreichtem, ununterbrochenem `drain()` ohne weitere Buchung gelten höchstens 125.186 Takte bis zum letzten Schritt. Für den gehaltenen Rückwärtsschritt ohne Vorhalt, mit ausgeschaltetem E-Vergleich und abgelaufener Wartezeit gelten die früher angegebenen 11.308 bzw. 11.367 Takte ab IN nur ohne dazwischentretenden Interrupt. Ab Ausführungsbeginn des CLI sind es [11.307 Takte bei ruhendem Z bzw. 11.366 bei begrenzter Korrektur](solo_handoff.md). Der dort geprüfte M400-Pfad begrenzt auch den Vorlauf bei ruhender Queue. **Bis zum Eintreffen einer Entleerungsanforderung bleibt die Dauer offen.** Ohne Nachschub oder Entleerung kann eine einzelne Umkehr zurückgehalten bleiben.

Andere Richtungen, eine neue Kalibrierung, Abbruch, mechanische Toleranz und ein beliebiger Wechsel der Geometrie sind damit nicht freigegeben.

## Nachschub am selben Mesh

```sh
for trial in fixed batch hold drain
do
    python3 -u "$R/joint_supply.py" "$FW" "$OBS" "$NEW" "$SHA" "$AUTO" "$trial" > "$out/supply-$trial.log"
done
python3 "$R/joint_flow.py" "$out"
```

Alle vier Versuche verwenden den ersten Mesh-Knoten bei X = 19 mm, X44 Auto, q = 14.528, unveränderte Bytes und denselben vorbereiteten Druckzustand. Maximal fünf ganze Befehle mit 110 reservierten Bytes bei einem Kredit von 127 Bytes. Es werden nur Host-Zeitpunkte geändert. Die Auswertung trennt das Ende des ACK auf der Leitung, seine Abholung, die Veröffentlichung in der Bewegungswarteschlange und die physische Flanke im Modell.

| Host | X-Mittel N17–269 in mm/s | Größter X-Abstand im Abschnitt in µs | Abstand N237 → N238 in Takten | Maximales RX-Alter |
|---|---:|---:|---:|---:|
| Feste Abholung 640 Takte nach ACK | 31,368 | 425,875 | 4.211 | 1.050 |
| Abholung im 1-ms-Raster | 32,018 | 440,8125 | 4.522 | 934 |
| 200 ms Sendepause vor N238 | 30,853 | 440,8125 | 5.943 | 934 |
| 275 ms Sendepause vor N238 und gestaffelte Fortsetzung | 29,394 | 65.947,8125 | 1.055.165 | 934 |

Beide Pausenläufe verzögern den Vorgänger um 316 Takte und sehen dieselbe zusätzliche Hostabfrage vor. Vor der Pause bei Takt 24.096.003 sind 30 Einträge vorhanden. Bei 200 ms bleiben bis zur Veröffentlichung mindestens vier Einträge. Keine vorherige Leerung und kein innerer Halt in den ersten drei Fällen.

Der vierte Fall erreicht genau einen inneren Halt am Ende von N237. Der letzte Schritt vor der Lücke liegt bei 27.940.439, die Queue wird bei 27.941.050 leer. Die erste der vier Wartebuchungen folgt nach 605.397 Takten (37,84 ms). Die echte Bewegung N238 wird bei 28.547.267 veröffentlicht und ihre erste X-Flanke liegt bei 28.995.604. Die zusätzlichen Sendepausen von 4, 8, 20 und 15 ms sowie die weiteren Hostabfragen gehören nur zur anschließenden Fortsetzung. Der Vergleich bestimmt keine allgemein zulässige Pausendauer.

Alle vier Folgen enthalten je 256 bestätigte Befehle, 5.632 gelesene Bytes, 9.606 X-Schritte, 16 Z-Korrekturen und netto 896 E-Schritte. Kein Schritt vor dem eingestellten Mindestintervall. Die größte beobachtete Verzögerung bis zur Timer0-Überlaufbestätigung beträgt 943 Takte. Der Wiederanlauf nach fehlendem Nachschub setzt einen intakten Datenstrom voraus. Der terminale Überlauffall oben bleibt davon getrennt.

## Direkter Test des Arduino-Programms vom 27. Dezember

Für die Wiederholung sind `CURRENT` (sauberer Checkout von `92c853c816a87ebafe1fb12def40e025cdf3eb31`), `ZIP` (vollständiges Standardarchiv dieses Stands) und `DIGEST` (veröffentlichte SHA-256 des ZIP) zusätzliche Eingaben. `R` bezeichnet das Verzeichnis dieser Datei. Die [Referenzeingaben](README.md#automatically-linked-three-opening-solo-comparison) einschließlich `FW`, `NEW`, `SHA` bleiben auf #2992. Die alten Metadaten unter `JUNCTION` identifizieren die Testeingabe. Die Zeilen `ARDUINO SOLO` und `LOCAL DIAGNOSTIC` identifizieren den tatsächlich ausgeführten AVR-Code. `d` muss neu sein.

```sh
set -eu
d="$out/arduino"
mkdir "$d"
python3 "$R/joint_dated.py" prepare "$ZIP" "$DIGEST" "$d/input"
python3 "$R/joint_axes.py" "$NEW" "$BOOT" "$OBJDUMP" "$d/input"
python3 "$R/joint_dated.py" three_start "$FW" "$NEW" "$BOOT" "$OBJDUMP" "$d/input"
for t in N106 N169 x8 x19 x19r x45 x47 x47r phase29 phase91 zero17 zero18 zero19 zero20 zero45 zero47 cold19 cold47
do
    python3 -u "$R/joint_dated.py" three "$FW" "$OBS" "$NEW" "$SHA" "$d/input" "$t" >"$d/$t.log"
done
for t in fixed batch hold drain
do
    python3 -u "$R/joint_dated.py" supply "$FW" "$OBS" "$NEW" "$SHA" "$d/input" "$t" >"$d/$t.log"
done
python3 -u "$R/joint_dated.py" trip "$FW" "$OBS" "$NEW" "$SHA" "$d/input" >"$d/trip.log"
python3 "$R/joint_dated.py" ledger "$d" --with-cold
python3 "$R/joint_match.py" "$out" "$d" --all
```

Der [Vergleich](joint_match.py) benötigt im ersten Verzeichnis auch die beiden lokalen Phasen `cold19.log` und `cold47.log`, die vier `supply-*.log` und die Ausgabe des lokalen `joint_trip.py` als `status-trip.log`. Er vergleicht die Zeitstempel sämtlicher 640 × 22 Auslesungen pro Paket und die ausgewerteten Bewegungs-, Z-, ADC-, Warte- und Statusdaten. Die ausführbaren Programme vom 26. und 27. unterscheiden sich im M115-Datum.

### Motorfreigaben und abgebrochene Speicherung

Der [Startprüfer](joint_axes.py) beginnt am Timeout des Mega-Bootloaders. Für X, Y und Z verlangt er die expliziten Löschbefehle vor dem jeweiligen DDR-Schreibzugriff bei `0x35b10 → 0x35b12`, `0x35b14 → 0x35b16` und `0x35b1e → 0x35b28`. Ein früherer TWI-Portzugriff genügt für X nicht. Alle drei Ausgänge sind vor dem ersten internen EEPROM-Zugriff initialisiert. Zwölf veränderte Abläufe werden abgewiesen.

Beim leeren EEPROM erfolgen 331 Programmiervorgänge, beim Neustart mit der vollständigen Bank keiner. Im Paneltest werden die Ausgänge in jedem der 24 Starts erneut geprüft. Dazu gehören die Erzeugung der Ausgangsdaten, 22 Neustartpunkte und eine erneute Bedienung nach Reparatur. Bei allen 19 unvollständigen Bytefolgen bleiben die Ausgänge gesperrt und X44 aus. Die fertige Bestätigung lässt X44 zunächst aus. Erst die vollständig gespeicherte Auto-Einstellung aktiviert diesen Modus. Das Bett bleibt unkonfiguriert. Beide Temperaturziele bleiben null. Der Paneltest fasst COMPB-Arbeit zusammen. Keine Aussage über teilweise programmierte Bytes, Spannungsausfall während der Reparatur oder den angeschlossenen Drucker.

## Zeitgrenzen mit den drei frühen Öffnungen

```sh
python3 -u "$R/joint_timer.py" "$CURRENT" "$OBS" "$ZIP" "$DIGEST"
python3 -u "$R/startup_refill.py" "$FW" "$OBS" "$NEW" "$SHA" intervals --single
```

Der [Zeitprüfer](joint_timer.py) liest die Pfade aus dem vollständigen Standardarchiv. Er prüft die Identität beider älteren Beobachter und erwartet die zusätzlichen Öffnungen und zwei weiteren Takte auf dem E-Wartepfad. Die Kurven werden aus den aktuellen Befehlen gewonnen. Die folgenden Grenzen gelten jeweils unter den [Voraussetzungen der Intervallrechnung](intervals.py), einschließlich beider Randaufrufe und einem festen Extruderintervall I ≥ 18. Sie setzen unter anderem normale Aufrufpfade, korrekt bediente Vorgänger, keine externe Neuaktivierung des E-Dienstes, keine Übernahme eines unpassenden Restintervalls, keine Kalibrierungsänderung und keinen Fehler- oder Abbruchpfad voraus.

| Erlaubte Vorgänge | Überlauf bis Bestätigung, I 18–254 | Ab I 255 |
|---|---:|---:|
| Bewegung und klassifizierte Wartepfade | 11.922 | 10.338 |
| Dazu schneller Wiederholungsversuch bei belegtem E-Platz | 13.739 | 11.405 |
| Mit Wiederholung an der physischen Z-Grenze | 13.809 | 11.103 |
| Z-Fall der Referenz #2992 | 14.991 | 13.872 |

Bei laufend wartendem Interrupt niedrigerer Priorität erfordert ein **vollständiger neuer** schneller Wiederholungsversuch mindestens vier eingeschobene Dienste. Ohne COMPB reicht die mögliche Zahl der COMPA-Dienste dafür nicht aus. Angefangene Aufrufe werden separat bepreist. Bei einer Lücke beginnt ein neues Fenster. Die PWM-Grenze bis zur OCR0B-Neuprogrammierung ist in den beiden I-Bereichen 3.817 bzw. 3.543 Takte. Für alle aufgeführten Fälle gelten strikt weniger als 4.032 dafür und weniger als 16.384 bis zur Überlaufbestätigung. Die Mengen und Preise der Z- und E-Rechnungen unterscheiden sich. Für eine gemeinsame Obergrenze ist das jeweilige Maximum zu wählen.

### Empfang mit ADC, Tasten und Z-Korrektur

Der [Prüfer für aufeinanderfolgende Bytes](joint_prefix.py) beginnt am Ende des ersten Bytes ohne älteres ungelesenes Byte. Der früheste nächste Abschluss liegt 640 Takte später. Das Lesen muss strikt vor 1.280 Takten Alter erfolgen. Die Kette endet, wenn die Rückkehr aus dem RX-Dienst garantiert vor dem nächsten möglichen Byteabschluss liegt. Bei Gleichheit wird weitergerechnet.

Für k bereits erfolgte Dienste vor einer Auswahl gelten zwei Möglichkeiten. Ohne Timer1 zählt der kumulierte Vordergrundpreis g(k). Bei einem neuen Timer1 werden j Rückkehrstellen im Vordergrund und die übrigen k−j in Timer1 angesetzt. Über alle j wird das Maximum aus g(j) plus der Zeit vom Timer1-Eintritt bis zu seiner (k−j+1)-ten Auswahl gebildet. Die volle Arbeit der Konkurrenten sowie jeder bisherige RX-Dienst mit 86 Takten werden zusätzlich gerechnet. Bis zum Lesen kommen 33 Takte hinzu. Die obere Schranke des einen Präfixes wird dabei nie von der Schranke eines anderen abgezogen. Eine zweite Auswertung ordnet die Konkurrenten, vier Lesevorgänge und den Timer1-Eintritt explizit an.

- Höchstens ein neuer Timer1 bis zu den benutzten Öffnungen. Er muss den [geprüften aktiven X/E-Pfad oder den inaktiven Pfad](intergate.py) erreichen, mit stepperWait = 0 und ohne Sonder- oder Bremsfall. Der inaktive Pfad schließt die komplette Z-Korrektur ein. Für die sieben Auswahlstellen gelten aktiv 172, 173, 174, 349, 432, 434, 436 Takte und inaktiv bis zu 172, 173, 174, 237, 239, 859, 861.
- Über die ganze Kette einschließlich übernommener Arbeit höchstens je ein COMPB, Überlauf und COMPA, sonst kein weiterer Konkurrent, auch kein TX. COMPA frühestens nach der ersten RX-Auswahl in den folgenden beiden Fällen.
- COMPB bis 588 Takte gemäß [adc_phase.keys](adc_phase.py). ADC-Veröffentlichung und Tastenscan, beide Tick-Aktualisierungen zugelassen, keine COMPB-Kompensation, kein Heizrahmen, keine Timer3-Synchronisierung, X24-Anforderung null, Tasten frei und kein vorheriger Tastenzustand oder Jog-Bremsen. Der Timer0-Überlauf kostet höchstens 87 Takte.
- Heizfreigabe ab dem Ende des CLI, vorher Interrupts aktiviert, gültige Freigabeprüfung ohne Fehler und kein Timer3-Umlauf im Schnappschuss. Der [Maskenpreis](grant_mask.py) von 393 schließt den RJMP ein. Die folgenden sechs POP kosten je zwei Takte.
- Der zweite Fall verwendet [short_one](mask_windows.py) mit allen dort genannten Ausschlüssen STOP und SHORT über die jeweils vollständig überlappende Transaktion und höchstens einer Synchronisierung je Schnappschuss. Eine angefangene Instruktion wird zusätzlich zugelassen.

| Vordergrund | Obergrenzen der vier Lesungen ab Byte 1 | Letzte Rückkehr | Zulässiger COMPB-Preis |
|---|---|---:|---:|
| Heizfreigabe | 1.277, 1.881, 2.394, 2.482 | 2.535 | 590 |
| short_one | 1.279, 1.881, 2.394, 2.482 | 2.535 | 588 |

Die erste Lesung bindet. **Drei bzw. ein Takt** Abstand zur ersten strikten Grenze sind rechnerische Abstände in diesem Modell. Der nächste höhere COMPB-Preis scheitert an der strikten Ungleichung. Die Zuordnung zum tatsächlichen Bewegungszustand und die Ereigniszahlen bleiben nachzuweisen. Die unbeschränkte Tastenkostenklasse sowie frühes COMPA bestehen diese gemeinsame Abschätzung mit den genannten Preisen nicht.

Bei höchstens sechs zusätzlichen Vordergrundtakten bis zur nächsten tatsächlich zulässigen Auswahl je Rückkehr gilt eine weitere Rechnung. Das Budget für **COMPB plus anfänglichen Vordergrundrest plus etwaigen alten Timer1-Rest** beträgt bei frühem COMPA 548 Takte aktiv und 660 inaktiv, bei spätem COMPA jeweils 975. Ein alter Rest ab der letzten Sperre vor correctionDeadline kostet höchstens 501 Takte. Die engere Grenze von 215 gilt nur bei erledigter Korrektur und nominalem TOP unter 65.280. Der Prüfer testet die Grenze und jeweils einen weiteren Takt. Die älteren Rechnungen unter RX_IDLE und RX_KEYS behalten bewusst die gröberen Vergleichspreise bei. Sie beantworten andere Teilfragen.

### Hinreichende Startbedingungen für die Ereigniszahlen

Für die beiden ADC-Zeilen lässt sich die Annahme der Ereigniszahlen weiter eingrenzen. Beginnt das Fenster im Vordergrund ohne laufenden Interrupt, mit korrekt neu programmiertem PWM-Vergleich und ohne bereits zusammengefallene Ereignisse, darf eine schon sichtbare COMPB-Anforderung maximal 1.560 Takte alt sein und eine Überlaufanforderung maximal 13.848. Bei 4.096 bzw. 16.384 Takten Abstand wird die nächste Anforderung frühestens bei 2.536 sichtbar. Die Rechnung reicht bis zur spätesten vierten Rückkehr bei 2.535.

Für den späten COMPA-Fall muss nach der ersten RX-Auswahl entweder die Kette enden oder die erste Rückkehr bei mindestens 640 Takten liegen. RX lässt keine verschachtelte Ausführung zu. Bei unverändertem I = 36 beträgt der Mindestabstand bis zur zweiten selbsttätigen COMPA-Auswahl 101 + 37 × 64 + 1 = 2.470 Takte. Sie liegt damit frühestens bei 3.110. Das Argument reicht bei I = 28 bis 254 einschließlich des Richtungsabstands, wenn keine Neuaktivierung, kein externer Neustart und kein Rest einer älteren langen Wartezeit hinzukommen. Bis zum ersten möglichen zusätzlichen Ereignis gelten die Preise der begrenzten Kette. Diese endet früher. Wann die Voraussetzungen im Druck wieder vorliegen, folgt daraus nicht.

## Nachrechnung auf den beiden vollständigen Archiven

Die folgenden Eingaben verwenden den Standard-Push `92c853c816a87ebafe1fb12def40e025cdf3eb31`. `CURRENT` und `R` bezeichnen die oben definierten Quellverzeichnisse. `ZIP` ist #2994, `NATIVE` ist #1430, `NEW` bleibt #2992. `AVR_BIN` ist das bin-Verzeichnis der festgelegten Arduino-AVR-Werkzeuge mit GCC 7.3.0. Python ab 3.11 mit NetworkX verwenden. Alle Ergebnisdateien in einem neuen Arbeitsverzeichnis außerhalb der Quellbäume erzeugen.

```sh
set -eu
DIGEST=3a01fe8f4560426aa9a56beeff89abdc22825b9eb1973383709078cd1ee131d4
python3 -I -S "$R/solo_date.py" "$ZIP"
python3 -B "$R/solo_compare.py" "$CURRENT" "$ZIP" "$NATIVE"
python3 -B "$R/solo_archive.py" "$CURRENT" "$ZIP" "$DIGEST" "$NEW" p0.json \
  --tools "$AVR_BIN" --compare-lto --h3 "$OBS/tools/task0032-h3-irq.py"
python3 -B "$R/solo_resources.py" stack "$CURRENT" "$ZIP" "$NEW" stack.json
python3 -B "$R/solo_resources.py" lease "$CURRENT" "$ZIP" "$NEW" lease.json
python3 -B "$R/joint_arithmetic.py" "$CURRENT" "$OBS" "$ZIP" math27.json --sha256 "$DIGEST"
```

Der [Datumsvergleich](solo_date.py) kann als weiteres Argument das lokale Ergebnis `AUTO` vom 26. Dezember lesen. Die geladene Anwendung umfasst 247.952 Bytes mit SHA-256 `d2f13cd8002fab90eadce3aff6a37ff8461e54abb832ca06076ae7ad81536861`. Der Interpreter füllt seinen restlichen Adressraum bis 262.144 Bytes mit Nullen, wodurch die Prüfsumme seines gesamten Speichers `3896e5ce44b12cecdc7e1ac22b267f2eeeb933acc81129c5a7f4f9281ce337dc` lautet.

Der [Solo-Vergleich](solo_compare.py) benutzt die Originalfunktionen des nativen Prüfers. Von den 556 abweichenden Bytes liegen 424 im Trampolinbereich, eines im Konstruktorverweis und 131 in den Sprungtabellen. Der Prüfer löst die Verweise auf und prüft die Ziele. Das ist keine Aussage über identische Laufzeiten auf dem nativen Link.

Der [Archivvergleich](solo_archive.py) prüft 45 Prüfermodule und 200 Firmwaredateien sowie das Ergebnis der elf unveränderten Solo-Bedingungen. Gegenüber #2992 ist in diesen 200 Quelldateien ausschließlich HAL.cpp geändert. Der zusätzliche LTO-Link reproduziert die Anwendungsbytes. Beim Vergleich relativ zum jeweiligen Symbol entsprechen sich die 1.300 direkten, 4.778 indirekten und 115 separat geprüften System-Schreibstellen. Auch die 124 volatilen Zielausdrücke stimmen relativ überein. Absolute Adressen unterscheiden sich. Der unabhängige IRQ-Test besteht einschließlich zehn Gegenproben.

Die [Ressourcenrechnung](solo_resources.py) bezieht alle Befehle und die regulären Berichtsdaten direkt aus #2994. Gegenkontrollen prüfen unter anderem die sechs geschützten Aufrufstellen, die Belegung vor main und die Zuweisung von Abschaltpfaden. Einschließlich 144 Bytes für verschachtelte Interrupts verbleiben mit der konservativen Hauptprogrammrechnung 720 Bytes SRAM. Die bedingte Grenze ab Timer3-Vergleich beträgt 22.350 Takte, mit EEPROM-Zuschlag 22.357. Die [Quotienten-, Wurzel- und Rampenprüfung](math27.md) besteht auch auf dem vollständigen ZIP.

**Keine Freigabe.** Die unveränderte P0-Prüfung bestätigt auf diesem Link vier von elf Solo-Bedingungen. Die aktuellen Zuordnungen für Quellstand, ELF, Registerzugriffe und Befehlsadressen sind noch nicht als geprüft hinterlegt. Die Einzelrechnungen belegen separate Eigenschaften und lösen keine Eintragung in eine Freigabeliste aus. Die allgemeine Timer1-Laufzeit bleibt trotz geschlossener Teilpfade offen.

### Unabhängige Kontrolle der Start-, Abschalt- und Freigabewege

```sh
python3 -B "$R/solo_start_stop.py" "$NEW" "$ZIP"
python3 -B "$R/solo_publication.py" "$CURRENT" "$ZIP" > publication.json
```

Der [Start- und Abschalttest](solo_start_stop.py) benötigt zusätzlich pyelftools. Der Konstruktor liegt in #2994 hinter dem Sprung bei `0x39e`. Die 704 Konstruktorbytes, die initialisierten Daten und beide verglichenen Abschaltfunktionen sind im alten und neuen Programm gleich. Der Test liest die drei tatsächlichen Aufrufer bei `0x1053e`, `0x1089c` und `0x1e766` aus dem neuen Programm. Er verwirft 17 absichtlich veränderte Eingaben.

Pro Programm ergeben sich aus 256 Werten des Zustandsbytes, zwei Watchdog- und zwei Interruptzuständen sowie vier Registerbelegungen 4.096 Fälle. Die Eingaben umfassen auch undefinierte Zustandswerte. 96 Fälle kehren bei bereits gesetztem Terminalzustand zurück, 2.000 erreichen die Watchdog-Warteschleife und 2.000 die Übergabe an Adresse null bei EIND = 0. Der Prüfer verfolgt alle 27 Schreibzugriffe des Abschaltzweigs. Die vier kontrollierten Gruppen enden nach 23, 55, 68 und 94 eigenen Takten und damit innerhalb der angesetzten 24, 56, 69 und 95. Die Zeiten beginnen erst mit dem Aufruf, ohne konkurrierende Unterbrechungen oder eine Ausführung nach dem Neustart.

Der [Freigabetest](solo_publication.py) kontrolliert alle 131.072 Kombinationen aus Timer5-Restwert und Compare-Flag. Die geprüfte Fortschrittsbedingung gilt exakt von 5 bis 12.500 bei gelöschtem Flag. Dazu kommen 1.200 Kombinationen von Heizanforderung und PWM-Aufruf sowie ein Durchlauf mit beiden Ausgängen HIGH. Beim gesetzten Ablauf-Flag werden beide Ausgänge LOW und der WDI-Pegel bleibt unverändert. Zwei Struktur- und fünf Interpreter-Gegenproben werden abgewiesen.

| Ab Fortschrittsprüfung bis zum jeweiligen Ereignis | Maximale Takte in der Simulation | Berechnete Obergrenze |
|---|---:|---:|
| Übernahme der Freigabe | 286 | 719 |
| WDI-Flanke | 37 | 41 |
| Letztes HIGH der PWM | 108 | 176 |

Die drei Grenzen gelten unter den Voraussetzungen der gespeicherten Maskenrechnung bei einer Schutzzeit von 1.024 Takten. Die Stichproben im AVR-Interpreter benutzen fest vorgegebene Timerzustände und eine synthetische Messreservierung. Weder der reale Temperaturverlauf noch eine durchgehende Zeitspur vom Einschalten an sind damit verifiziert.

## Bewegungszeit und CPU-Anteile bei wechselndem Nachschub

Der [Profilvergleich](joint_flow.py) setzt dieselben vier Hostläufe wie oben voraus. Er kontrolliert zwei verschiedene Zeitabschnitte. Der erste umfasst 7.709 Abstände zwischen 7.710 steigenden X-Flanken im Abschnitt N17–269. Bei 152,38 Schritten/mm sind das 50,591 mm. Von der beobachteten Zeit wird die Summe der je Schritt vorgesehenen Mindestintervalle abgezogen. Die Differenz enthält auch zusätzliche Wartezeit und bei leerer Queue den Stillstand. Sie lässt sich keinem einzelnen Dienst zuschreiben.

| Host | Gesamt in ms | Summe der Intervalle in ms | Darüber hinaus in ms | X-Mittel in mm/s | Streuung über acht Linien |
|---|---:|---:|---:|---:|---:|
| Feste Abholung | 1.612,793 | 1.228,117 | 384,676 | 31,368 | 9,07 % |
| Gebündelt | 1.580,068 | 1.199,977 | 380,091 | 32,018 | 7,51 % |
| Pause 200 ms | 1.639,737 | 1.260,371 | 379,366 | 30,853 | 12,69 % |
| Pause 275 ms, gestaffelte Fortsetzung | 1.721,146 | 1.279,919 | 441,227 | 29,394 | 16,42 % |

Die Streuung ist der Variationskoeffizient der gleitenden X-Mittel über acht Linien. Die Summe der vorgegebenen Intervalle im gebündelten Versuch entspricht für diese Strecke 42,160 mm/s. Die weiteren 380,091 ms erklären den Unterschied zu den erreichten 32,018 mm/s. Auch die Mindestintervalle selbst enthalten bereits einen erheblichen Abstand zur Anforderung von 98 mm/s. Diese Rechnung hält die beobachtete Folge von Intervallen fest. Änderungen können die Folge verschieben.

Der zweite Abschnitt beginnt am Ende des 64. ausgeführten G1 und endet mit dem 192. G1. Der Prüfer summiert die [exklusiven Zeiten](joint_flow.py) ohne Doppelzählung der in Timer1 ausgeführten Unterbrechungen. Die beiden Sendepausen beginnen erst danach.

| Host | Timer1 | G1-Ausführung | Weitere Interrupts | Übriges Hauptprogramm | Gesamttakte |
|---|---:|---:|---:|---:|---:|
| Feste Abholung | 5.812.310 | 3.864.692 | 1.512.741 | 1.598.123 | 12.787.866 |
| Gebündelt, auch vor beiden Pausen | 5.784.933 | 3.868.267 | 1.508.988 | 1.597.607 | 12.759.795 |

Im gebündelten Abschnitt entfallen damit 45,34 % der Takte auf Timer1 und 30,32 % auf die G1-Ausführung. Diese Anteile beziehen sich auf das beobachtete Zeitfenster. Sie sind weder freie Kapazität noch eine Obergrenze für beliebige Druckpfade.
