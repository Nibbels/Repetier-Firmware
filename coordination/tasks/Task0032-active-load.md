# Task0032 · Empfang, Advance und aktive Z-Korrektur am 16. Dezember 2026

**Entscheidung nach Punkt 3.** Den [Entwicklungsstand 5d4b3a18](https://github.com/Nibbels/Repetier-Firmware/commit/5d4b3a188efc128fde2696e277eb536787b5f308) beibehalten. In den geprüften Abläufen gab es keinen Anlass, den Druckkern oder die Heizperioden zu ändern. Keine Freigabe für Hardware oder Release. Der nächste Prüfblock zu Interrupts, Speicher und Stack ist separat.

## Empfang und erneute Wiederholung

Zusätzlich zu den [328 bisherigen Recovery-Fällen](Task0032-handoff-panel.md) liefen **216 Fälle** mit dem C++-Empfänger. Das Modell hält die erste Zeile in der Befehlsqueue. In ASCII, Binary V1 und V2 folgen ein zweiter oder dritter Resend, jeweils mit normalem Zeitverlauf und über den 32-Bit-Zeitgeberüberlauf. Geprüft sind unter anderem 1.999, 2.000 und 2.001 ms für Veröffentlichung, beobachtete Übergabe und aufgestautes ACK.

- 60 Fälle führten N1 und N2 je einmal in der richtigen Reihenfolge aus.
- 132 Fälle stoppten den Transport einmalig vor Ausführung. Dazu gehören die physischen Fehlermarker FE, DOR und UPE sowie der überfüllte RX-Ring. Die Stresstests mit 255 und 256 Bytes überschreiten absichtlich den Hostkredit 127.
- 24 Fälle erkannten vollständiges oder geteiltes M112 bei ausstehendem ACK, voller Befehlsqueue und vollem TX-Puffer vor der Ausführung der Bewegungen.
- Drei absichtlich fehlerhafte Kopien scheiterten an den vorgesehenen Fristprüfungen.

Der Empfängertest endet an der Übergabe an das UART-Datenregister. [Repetier-Server 1.4.18, unveränderte Historie und frische Antwort](Task0032-rx-recovery.md#nächste-entscheidung) bleiben offen. Nach einem physischen Verlust ist ein verdeckter fremder Befehl weiterhin möglich. Keine Ausweitung von Resend.

## 25 kombinierte AVR-Spuren auf vier Boards

**16 Datenströme.** Nach drei vorbereiteten X-Fahrten zu je 144 Schritten verarbeitet das echte AVR-Programm 32 oder 64 nummerierte Binary-V2-G1 mit identischer Gesamtstrecke von weiteren 256 X- und 112 E-Schritten. Pro Board und Segmentierung erhält es dieselben Bytes einmal mit flachem und einmal mit geneigtem Profil. Beide laufen mit aktiver Kompensation, Advance 20, Hotend 0 mit einem Sollwert von 200 °C, Heizfreigaben durch den AVR-Code, PWM, ADC, Display und Kredit 127. Die Sensorwerte sind simuliert. Die beiden Y-Zeilen des Testprofils haben bei X = 8, 10 und 12 mm die Tiefen 0, 9 und 0 Schritte. Die erste Schicht startet mit eingeregelter Korrektur. Das Modell prüft jeden Sollwert gegen die vom AVR eingelesene X-Position und jede Z-Flanke gegen Richtung und verbleibende Differenz.

| Board | E-Rückpulse bei 32 / 64 G1 | Höchster offener E-Betrag bei 32 / 64 G1 | Kleinste FIFO2-Reserve bei 32 / 64 G1 in Takten |
| --- | ---: | ---: | ---: |
| RF1000 | 11 / 9 | 5 / 6 | 702 / 301 |
| RF2000 | 11 / 9 | 5 / 6 | 521 / 648 |
| RF2000v2 | 12 / 10 | 6 / 5 | 647 / 576 |
| RF2000-X44 | 11 / 9 | 5 / 6 | 619 / 621 |

Die Tabelle gilt für das geneigte Profil. Jeweils neun negative und vier positive Z-Pulse führen von 173 über 164 auf 168. Das flache Profil bleibt auf 173. Alle acht Paare haben dieselbe Folge der E-Pulsrichtungen und denselben maximalen E-Rückstand. Die Zeitpunkte unterscheiden sich. Netto 112 E-Schritte, abschließend Vorhalt und Rückstand null. Kein Leerlauf der Queue vor ihrem letzten Eintrag. Bei 64 G1 erreichte der Schreibindex auf allen Boards wieder den Anfang des Rings. Je zwei Z-Pulse lagen während laufender E-Ausgabe nach Einschalten des Heizpins und vor dem letzten empfangenen Byte. Die kurzen G1 erreichten mit Profil bis zum letzten ACK 4.973 bis 5.395 B/s bei angebotenem Takt von 20.000 B/s. Das belegt keine dauerhaften 20 kB/s.

**Neun Bedienfolgen.** Drei vorbereitete Blöcke mit je 240 X- und E-Schritten bei maximal 5.000 Primärschritten/s, dazu 20 nummerierte G21, Drucksensor, LCD, Heizung, EEPROM-Schreiben und Rücklesen. DOWN und UP erzeugten +6 und −6 Z-Pulse bei genau einem EEPROM-Programm. Die einzelne Gegenprobe mit nur 2 µm verbleibendem SenseOffset erzeugte −7. X44 benötigte für das Tastenpaar beide möglichen Reihenfolgen bei gleichzeitigem TWI-Ereignis. Je Spur 934 E-Pulse, netto 720 und kein Endrückstand. Der größte vorübergehende E-Rückstand betrug 37 Schritte, das höchste beobachtete Alter 107.107 Takte (6,69 ms) auf RF2000v2. Eine mechanische Toleranz ist daraus nicht ableitbar.

**Über alle 25 Spuren** wurden 15.624 Eingangsbytes vollständig gelesen. Die kleinste beobachtete FIFO2-Reserve lag bei 273 Takten. In vier Spuren auf RF2000 und X44 veröffentlichte der ADC zwischen Reservierung und Verbrauch einen neuen Wert. Die Prüfung verfolgt beide Zeitstempel. Die Freigabe gehört zur alten Reservierung, der neue Wert bleibt frisch. Die Firmware und ihre Abschaltfristen wurden dafür nicht geändert. Geprüft wurde eine laufende Freigabe für ein Hotend, keine Heizbettabschaltung und kein Fristablauf.

## Einordnung der Grenzfälle

- In den 25 Spuren ist die zusätzliche Extrusionskorrektur durch das Ausblenden des Profils (ECMP) null. Separat enthalten die Originaldaten aus #2929 unter `stableCmpChainCases` 32 Spuren mit Advance, ECMP von 419430/8388608, festem Z-Ziel ±32 und 1.000 oder 5.000 Primärschritten/s. Alle erreichten 576 Primärschritte und 32 Z-Pulse ohne offenen E-Rest. Der höchste Betrag lag bei 38, das höchste Alter bei 112.449 Takten. Ein laufender Profilwechsel mit zugleich variablem ECMP und Heizung bleibt außerhalb beider Serien.
- Der bekannte Sonderfall in `nestedChainCases` hält einen einzelnen entgegengesetzten E-Schritt bis zur expliziten Entleerung oder einer passenden Folgeanforderung zurück. Acht Spuren enden dort mit −1. Diese Richtungsregel liefert allein keine allgemeine Altersgrenze.
- Nach zwei 128er-Blöcken prüft der gesonderte EEPROM-Test zusätzliche Einzelschrittblöcke vor einem abschließenden Block mit vier Schritten. Je sechs Spuren. Bei vier Zusatzblöcken wird die Queue vor der Publikation leer. Bei sechs liegt die letzte X-Flanke noch danach, die konservative Reserve bleibt negativ. Das Minimum bei sieben beträgt +56 Takte, bei acht +11.688 Takte. Acht ist ein brauchbarer Testfall. Daraus folgt keine allgemeine Mindestbelegung.

## Reproduktion

[Prüfzweig 50e335a9](https://github.com/Nibbels/Repetier-Firmware/commit/50e335a92905721c8332c0e3fe032ea40924a5bf) und [GitHub-Actions-Lauf](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49838334822) ergänzen [Canonical #2929, Versuch 2](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49801358596). Alle vier Jobs waren grün. Alle 25 kompakten Ergebniszeilen stimmten mit der lokalen Auswertung überein. Die unveränderten vier Firmwarebilder stammen aus Artefakt `17010664263`, SHA-256 `85b8cc3121fd1de2ff056c4d02f50a2dd28fee605f3cd1bd96bf03055c4e209d`. Bei Ablauf des Artefakts die [rückgelesene Kopie](Task0032-handoff-panel.md) verwenden. Der [Ablauf](https://github.com/Nibbels/Repetier-Firmware/blob/50e335a92905721c8332c0e3fe032ea40924a5bf/.github/workflows/task0032-active-load.yml) zeigt die drei separaten Aufrufe für den Empfang, die Reserve und den Lastvergleich. Nur die Prüfwerkzeuge auf dem Task-Zweig wurden erweitert. Auf Main wurden ausschließlich die Dokumentation und der Übergabestand ergänzt.
