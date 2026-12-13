# Task0032 · Vorschubreduktion und Stopp bei vollem XE-Ring

## Entscheidung vom 13. Dezember 2026

Alle 16 durchgehenden Läufe erreichen beide Hälften eines geteilten Ringplatzes bei 40 von 40 belegten Plätzen. In 32 davon abgezweigten Stopps kam X zum Stillstand. Der Extruder glich die ausstehenden Schritte und den Advance-Vorlauf vollständig aus. Die Prüfung umfasst die Freigabe der Ringplätze und die bereits gesendeten G1. Für diesen 8X/4E-Versuch bleibt die Firmware unverändert.

Die [früheren Startphasen](Task0032-motion-handover.md) bleiben separat nachvollziehbar. Die neun früheren Versuche mit einer direkt vorgegebenen Intervallskalierung bleiben ausgeschlossen. Die neue Serie verwendet in allen Fällen den UART-Start bei Takt 65.536 und den regulären Sensorpfad.

## Prüfstand

- [Firmware 33548cc5](https://github.com/Nibbels/Repetier-Firmware/commit/33548cc5aaf08be3882e8217510e077a3ce61707) mit [Canonical 2880](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49153438908), [Native 1316](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49153438849) und [Supplemental 1836](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49153438934). Alle drei Push-Läufe waren erfolgreich. Die neuen Versuche liefen separat auf den verknüpften AVR-Abbildern des Canonical-Laufs.
- [Prüfstand für 10 mm/s](https://github.com/Nibbels/Repetier-Firmware/commit/3bb7146b313593fe8bdd4c732fa824e22f2b517f) und [Erweiterung mit Vergleichsprogramm](https://github.com/Nibbels/Repetier-Firmware/commit/9ba129871a1182793f2bc92e21e69c3029eb1131) sind isolierte Testquellen. Die Firmware und deren Flash-, SRAM- und Stackbedarf bleiben unverändert.
- Pro Board gleicher binärer Datenstrom in allen vier Varianten. 128 absolute G1 mit je acht X- und vier E-Schritten nach drei vorbereiteten X-Fahrten zu je 144 Schritten. 127 Byte Hostkredit, 640 Takte Empfangsverzug des Hosts, mindestens 14.400 Takte zwischen Frame-Starts. Advance mit 0 oder 20 ms.
- Kalibrierter Modellzustand mit ebener Bettkompensation, Z bei 1.000 Schritten, erste Schicht bei 500. DMS-Profil von 1.200 bis 2.000 Digits, E unverändert, maximal 50 % weniger Vorschub. Die Konvertierungen 3 bis 5 liefern 3.000 Digits, die übrigen null. Der Simulator setzt den externen Messwert. Die Firmware liest über TWI, filtert und ändert den Vorschub um höchstens einen Prozentpunkt je Aktualisierung. Der Prüfer rekonstruiert den Verlauf aus den beiden Lesevorgängen, prüft die geschützte Veröffentlichung beider Bytes und die Rückkehr zum neutralen Faktor. Ein schon vorbereitetes Intervall behält seinen Wert. Die größte tatsächlich erreichte Reduktion beträgt je nach Abtastzeitpunkt neun oder zehn Prozent. Das Profil kehrt in allen durchgehenden Läufen von selbst auf neutral zurück.

## Laufende Bewegung

H1 und H2 bezeichnen die erste und zweite der beiden logischen Bewegungen eines gemeinsamen Ringplatzes. Die Spalte 40/40 zählt die unterschiedlichen G1 mit mindestens einem ausgeführten Schritt bei voller Belegung. Die nächsten zwei Spalten nennen die G1-Nummern, bei denen die Firmware während voller Belegung selbst einen neuen Intervallfaktor schrieb. Der Prüfer rekonstruiert die Belegung aus Veröffentlichungen und Freigaben und zählt unabhängig davon die gleichzeitig aktiven physischen Plätze anhand ihrer Lebensdauer. Bei 10 mm/s teilen sich 59 G1-Paare einen Platz, bei 5 mm/s sind es 60. Die 128 G1 benötigen damit insgesamt 69 bzw. 68 physische Veröffentlichungen. Einzelne G1 ohne Partner erscheinen in keiner Hälfte.

| mm/s | Board | Advance | 40/40 H1 / H2 | Neuer Faktor in H1 | Neuer Faktor in H2 | Reduzierte konstante X-Rate in Schritten/s | E vor / zurück |
|---:|---|---|---:|---|---|---:|---:|
| 10 | RF1000 | aus | 5 / 21 | – | 20, 37, 45 | 1371 | 512 / 0 |
| 10 | RF1000 | an | 4 / 21 | – | 37, 45 | 1386 | 525 / 13 |
| 10 | RF2000 | aus | 4 / 21 | – | 37, 45 | 1386 | 512 / 0 |
| 10 | RF2000 | an | 4 / 21 | – | 37, 45 | 1386 | 525 / 13 |
| 10 | RF2000v2 | aus | 9 / 21 | – | 37, 45 | 1371 | 512 / 0 |
| 10 | RF2000v2 | an | 8 / 21 | – | 37, 45 | 1371 | 525 / 13 |
| 10 | X44 | aus | 4 / 21 | – | 37, 45 | 1386 | 512 / 0 |
| 10 | X44 | an | 3 / 21 | – | 37, 45 | 1386 | 525 / 13 |
| 5 | RF1000 | aus | 22 / 22 | 8, 26 | 13, 17, 31, 35, 39, 43, 47 | 692 | 512 / 0 |
| 5 | RF1000 | an | 22 / 22 | 8, 26 | 13, 17, 31, 35, 39, 43, 47 | 692 | 519 / 7 |
| 5 | RF2000 | aus | 22 / 22 | 8, 26 | 13, 17, 31, 35, 39, 43, 47 | 692 | 512 / 0 |
| 5 | RF2000 | an | 22 / 22 | 8, 26 | 13, 17, 31, 35, 39, 43, 47 | 692 | 519 / 7 |
| 5 | RF2000v2 | aus | 22 / 22 | 8, 30, 34 | 13, 17, 21, 39, 43, 47, 51 | 685 | 512 / 0 |
| 5 | RF2000v2 | an | 22 / 22 | 8, 34 | 13, 17, 31, 39, 43, 47, 51 | 685 | 519 / 7 |
| 5 | X44 | aus | 22 / 22 | 8, 26 | 13, 17, 31, 35, 39, 43, 47 | 692 | 512 / 0 |
| 5 | X44 | an | 22 / 22 | 8, 26 | 13, 17, 21, 31, 35, 39, 43, 47 | 692 | 519 / 7 |

Die zuvor fehlenden H1-Treffer mit Advance liegen bei 10 mm/s auf RF2000 in G1 44, 46, 48 und 50, auf X44 in G1 44, 46 und 50. Bei diesem Vorschub ist die Reduktion in H1 bereits aktiv. Bei 5 mm/s setzt die Firmware in allen acht Kombinationen schon während G1 Nummer 8 in H1 bei 40/40 einen neuen Faktor. Je Lauf stimmen alle 1.024 X-Intervalle der Befehle mit der unabhängigen Rechnung überein. Alle durchgehenden Läufe enden nach netto 512 E-Schritten mit ausgeglichener E-Schuld und ohne verbleibenden Advance.

## Bremsen und Verwerfen

Jeder Stopp übernimmt den Zustand vor dem letzten bereits vorbereiteten Schritt einer H1 oder H2 ab G1 35. Einziger Eingriff in den Maschinenzustand beim Abzweig ist die Änderung der laufenden Jobphase auf `Braking` beim Eintritt in Timer1. Danach erfolgen Bremsung, E-Ausgleich, Eintritt in `Draining`, E-Sperre und das Leeren durch `discardQueuedMoves()` im verknüpften Code. H1 übergibt denselben Platz an H2 mit weiter 40 belegten Plätzen. H2 gibt einen Platz frei und wechselt mit 39 belegten Plätzen zum Nachfolger. Erst danach wird der verbleibende Ring verworfen.

Zeiten in Millisekunden ab Phasenwechsel bei 16 MHz, jeweils über 16 Stopps pro Vorschub. X und E bezeichnen die letzte fallende Flanke. Die Nachbeobachtung beginnt erst mit dem letzten Löschzugriff. Die Zahl der X-Schritte enthält den bereits vorbereiteten Schritt. Der Prüfer berücksichtigt dafür auch die letzte X-Flanke vor dem Schnitt. Warteintervalle des Timers enthalten keinen zusätzlichen X-Schritt.

| mm/s | X-Schritte | Timer-Warteintervalle | Letzte X-Flanke | Letzte E-Flanke | Ring leer | Nachbeobachtung |
|---:|---:|---:|---:|---:|---:|---:|
| 10 | 6 | 0 | 7,48–8,27 | 7,53–9,01 | 8,13–57,61 | 3,03–6,82 |
| 5 | 3 | 3–4 | 12,02–13,49 | 2,28–13,67 | 23,64–41,89 | 3,02–3,17 |

Mit Advance standen beim Schnitt bei 10 mm/s 14 E-Schritte Vorlauf aus. Drei weitere nominelle Schritte und die Rücknahme des Vorlaufs ergeben netto −11 E-Schritte im Stoppabschnitt. Der Prüfer erfasst dafür einen Vor- und zwölf Rückpulse. Bei 5 mm/s ergeben sieben Schritte Vorlauf und ein weiterer nomineller Schritt netto −6. Ohne Advance bleiben drei bzw. ein Vorwärtspuls. Die negativen Teilbilanzen gehören zum Ausgleich des zuvor aufgebauten Vorlaufs.

Die Zeit bis zum Leeren schließt die Wartezeit auf den Vordergrund ein. [HAL](https://github.com/Nibbels/Repetier-Firmware/blob/33548cc5aaf08be3882e8217510e077a3ce61707/Repetier/HAL.cpp#L1253-L1263) setzt den Feature-Takt ungefähr alle 50 ms. [Commands](https://github.com/Nibbels/Repetier-Firmware/blob/33548cc5aaf08be3882e8217510e077a3ce61707/Repetier/Commands.cpp#L242-L248) ruft darüber die Funktionsverwaltung auf. [PrintJob](https://github.com/Nibbels/Repetier-Firmware/blob/33548cc5aaf08be3882e8217510e077a3ce61707/Repetier/PrintJob.cpp#L6-L18) wiederholt den Abschluss, bis [Printer](https://github.com/Nibbels/Repetier-Firmware/blob/33548cc5aaf08be3882e8217510e077a3ce61707/Repetier/Printer.cpp#L806-L823) den Stillstand und den E-Ausgleich akzeptiert. Diese Zeiten sind beobachtete Einzelwerte.

Der Host bietet ab dem Schnitt keine weiteren Frames an. Bereits gesendete Bytes bleiben erhalten. Bei 10 und 5 mm/s wurden über die jeweiligen Stopps 106 und 112 weitere Zeilen im blockierten Zustand zur Bestätigung vorgemerkt. 8 bzw. 16 bereits angenommene, noch unveröffentlichte G1 wurden verworfen. Ein bereits veröffentlichter Aufruf darf zurückkehren. Ein noch wartender Auftrag darf keine Bewegung veröffentlichen. Am Beobachtungsende stimmen Lese- und Schreibindex überein. Aktive Zeile, Wartezeit, E-Schuld, Advance, Befehlsqueue und Empfangsrest sind null. Während der Nachbeobachtung entstanden weder neue motorische Flanken noch neue Bewegungsaufträge. Die Prüfung endet vor der Freigabe der Jobsperre.

## Reproduktion

Den [erweiterten Prüfstand](https://github.com/Nibbels/Repetier-Firmware/tree/9ba129871a1182793f2bc92e21e69c3029eb1131) mit POSIX und Python ab 3.10 verwenden. Benötigt wird das unveränderte [Firmware-Artefakt 16694282269](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49153438908/artifacts/16694282269) mit SHA-256 `1b727d499c909e92a7405ba52eb4e2361d20a32eddf8520e45b6a10d044b1153`. Die Arbeitsdaten liegen außerhalb des Quellbaums.

```bash
python3 -B tools/task0032/g1_flow_matrix.py --archive "$ZIP" --work "$NEU" --jobs 2
python3 -B tools/task0032/g1_flow_matrix.py --archive "$ZIP" --work "$NEU" --jobs 2 --verify-only
```

Der zweite Lauf prüft die vorhandenen Aufzeichnungen erneut. Pro Eingabe wurden 45 absichtlich beschädigte Varianten erkannt, insgesamt 720. Zusätzlich bestanden die zwölf G1- und zwei USART-Testprogramme. Im ersten Prüfstand wurden RF1000 mit Advance und X44 ohne Advance mit früherem UART-Start als getrennte Kontrollen ohne DMS-Impuls wiederholt.

## Separater Versuch zur Leerlaufmeldung

Das anfangs für 5 mm/s gewählte Ende nach 2.120 ms führte in acht Vorläufen zum Abbruch der Prüfung, die ausschließlich G1-Bestätigungen zulässt. Ein eigener Diagnoselauf auf RF2000 mit Advance erfasste nach 128 ausgeführten Befehlen und 131 abgeschlossenen Bewegungen einschließlich Vorlauf bei Takt 32.494.336 bis 32.494.845 die sechs Bytes `wait\r\n` im TX-Puffer. Das entspricht der [Leerlaufmeldung nach mehr als einer Sekunde](https://github.com/Nibbels/Repetier-Firmware/blob/33548cc5aaf08be3882e8217510e077a3ce61707/Repetier/GCodeInput.cpp#L706-L724). Die zusätzliche Ausgabe belegt keine weitere Bewegung. Eine Übertragung der vollständigen Meldung bis zum Host wurde hier nicht geprüft.

Die acht Vorläufe zählen nicht zur Abnahme. Für die Vergleichsmatrix muss der Lauf mindestens 1.912 ms bei 5 mm/s oder 1.620 ms bei 10 mm/s dauern. Zusätzlich müssen alle 128 Befehle verarbeitet, die letzte Bewegung beendet, E und Advance ausgeglichen und die UART-Übertragungen abgeschlossen sein. Die Prüfung erwartet weiterhin exakt die G1-Bestätigungen.

## Grenzen und Fortsetzung

Dieser AVR-Test beginnt an der Jobphase und endet während `Draining`. Der [Folgeversuch](Task0032-xe-ratios.md) prüft weitere X/E-Verhältnisse, Rückzug bei laufendem X und verzögerten Nachschub. Ein getrennter Hosttest verbindet die Stoppbestätigung mit der nächsten Auftragsannahme. Die vorgegebene Druckkurve bleibt ein Sensormodell. Für die gemeinsame Abnahme fehlen reale Last, der Nachweis auf dem Gerät und die gemeinsamen Zeit- und Ressourcengrenzen. Die bisherigen Entscheidungen zu [Diagonalen und Nachschub](Task0032-motion-handover.md) bleiben bestehen.
