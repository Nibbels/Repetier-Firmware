# Task0032 · E-Nachlauf und Empfang · Diagnosezweig

Die Integration bleibt auf [PR #301](https://github.com/Nibbels/Repetier-Firmware/pull/301) beschränkt. Die zusätzlichen Prüfprogramme liegen auf dem [separaten Diagnosezweig](https://github.com/Nibbels/Repetier-Firmware/tree/8ba04a6f1c1f46773c6efcc458734c66acd84dfb/tools).

Ausgangspunkte sind [der integrierte Entwicklungsstand](https://github.com/Nibbels/Repetier-Firmware/commit/32aaa27be99367a2d2836580fc2b2e042d80c9e8), [der G1-Vergleich](Task0032-g1-admission.md) und der [neue Fehlerfall mit seriellen Empfangsdaten](https://github.com/Nibbels/Repetier-Firmware/blob/5cc702ee69c6d565bbd2a21b0ac8667c643df2d4/coordination/tasks/Task0032-queued-e-wait.md). [5cc702ee](https://github.com/Nibbels/Repetier-Firmware/commit/5cc702ee69c6d565bbd2a21b0ac8667c643df2d4) ändert gegenüber #2947 drei Produktionseinheiten. Der EEPROM-Zugriff prüft reale und gespeicherte E-Perioden vor der Veröffentlichung, der Schrittausführer prüft den noch ausstehenden physischen E-Nachlauf mit geänderter Interruptzulassung und erneutem TOP 1.280. Die Intervallrechnung vor der Übergabe bleibt unverändert.

- [Bereichsprüfung](../../tools/task0032-domain.py) auf allen 199 C++- und Header-Dateien mit GCC und den vier Boarddefinitionen erneut bestanden. Neue Gesamtbindung `2087ba365f9b8d3abca1def5d39139f55e806a900686e4005798649d5efe2e75`. Die frühere Referenzbindung bleibt aktiv. [Bisherige Tabellen](Task0032-domain-2946.md).
- [Y-Beispiel](Task0032-y-sample.md) mit dem [Host-Replay](../../tools/task0032-y-queue.py) erneut geprüft. Bei 40, 8 und 5 belegbaren Plätzen stimmen sowohl die Queue-Protokolle als auch die Ereignisfolgen mit #2946 überein. Je Durchgang 23.383.575 Primärereignisse, 18.450.182 Y-Schritte und 21.361 Y-Richtungswechsel. Alle 19 Fehlerkontrollen greifen. Die Nutzerdaten bleiben privat. Das Beispiel läuft mit Advance und simuliert unmittelbar bedientes E. Die tatsächliche Warteverzweigung bei ausstehendem E ohne Advance wird deshalb separat am AVR geprüft.

## Vom G1-Auftrag zur letzten E-Wartephase

Der [Hosttest](../../tools/task0032-real-pair.py) benutzt den RF2000-Planer mit dekodierten Feldern, absolutem E, Advance aus und einer wirksamen ECMP-Korrektur von 1/32. Zwei identische 6X/6E-Segmente aus dem präparierten Zeitversuch sind keine Begründung für die Erreichbarkeit. Bei Gleichstand wird E die Hauptachse. Deshalb werden zuerst zehn G1-Aufträge mit je zwei E-Schritten bei F60 eingestellt, dann X0,046 E0,17066 F1969 und X0,079 E0,21004. Der Host führt vier Vorlaufeinträge und den E-Vorlauf mit sofortiger Bedienung zwischen den Aufrufen aus.

Mit 152,35 E-Schritten/mm, 1.500,3 mm/s² und maximal 46 bzw. 41,5 mm/s bleiben zwei getrennte Queue-Einträge mit 7X/6E und 5X/6E, Hauptachse X bzw. E, A=228570 und vmax=5000. Der Übergang liegt bei 1.335, 1.344 oder 1.353 Schritten/s für XY-Jerk 1,50, 1,51 oder 1,52. Der Host prüft auch Gleichstand, zwei weitere Übergänge, beide E-Perioden und die Abrechnung bis zum leeren Ring. Der [AVR-Vergleich](../../tools/task0032-last-search.py) übernimmt alle 65 Bytes je Eintrag, die Indizes, die E-Richtung und den ECMP-Rest. Die zwei Einträge erzeugen insgesamt 12 X- und 13 E-Impulse. Die Port-, Timer-, Empfangs- und Nebenlastphasen außerhalb dieser Übergabe bleiben vorgegeben. Die Übertragung der RF2000-Einträge auf weitere Boards ist ein Belastungsvergleich. Sie belegt keine vollständige Vorgeschichte auf diesen Boards.

Auf #2947 verliert der RF2000 trotz anfangs leerem Empfangspuffer jeweils Byte 3 aus vier Bytes im Abstand von 640 Takten. Die drei Kontrollen halten Empfangs- und Timer1-Phase beim Wechsel des Programms fest.

| Übergang | Timer1-Phase | Erstes RXC | Takte bis zum Lesen | Empfangene Indizes |
|---:|---:|---:|---:|---|
| 1335 | 2481 | 262111 | 1594 | 0, 1, 3 |
| 1344 | 2681 | 262116 | 1681 | 0, 1, 3 |
| 1353 | 2881 | 262133 | 1691 | 0, 1, 3 |

Die Suche protokolliert je Timer1-Phase alle möglichen RX-Auswahlzeitpunkte vor dem ersten Byte. Nur der Abschnitt ab 617 Takten nach der letzten fallenden X-Flanke bis zum ersten Leerlaufeintritt ist abgedeckt. Im Vordergrund steht jeweils ein NOP nach RETI. Der ungünstigste Zeitpunkt wird pro Board, Profil und Last mit vollständigem Empfänger, FIFO, Ring und vier wirklichen Byteereignissen nachgespielt. Das Maximum für das erste Byte begrenzt keine beliebigen Folgebytes. Die [unabhängige IRQ-Auswertung](Task0032-H3-irq.md) dokumentiert weitere Grenzen.

## Bewertung von #2952

[PR #301](https://github.com/Nibbels/Repetier-Firmware/pull/301) · [Kopf 4c0d50ad](https://github.com/Nibbels/Repetier-Firmware/commit/4c0d50adbe0084c9471f7f10197f7846bbad3fa4) · [Testmerge 67dfd05e](https://github.com/Nibbels/Repetier-Firmware/commit/67dfd05ec956c7ec7939debe17346897646fde0e) mit erstem Elternstand [86be2fd4](https://github.com/Nibbels/Repetier-Firmware/commit/86be2fd4733372f949532f8330575ade98598ae8). [AVR #2952](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50579875985) · [Native #1388](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50579875969) · [Supplemental #1908](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50579875934). Alle drei bestanden. Dieser Abschnitt beschreibt nur die Prüfung vor dem Integrationspush.

Die Firmware verwirft nicht darstellbare aktive und gespeicherte Paare aus E-Schritten und Vorschub vor dem Schreiben. Beim Laden prüft sie beide Werkzeuge vor der ersten Anwendung. Die Grenzwerte und unterbrochenen Lesevorgänge sind [Hostprüfungen](https://github.com/Nibbels/Repetier-Firmware/blob/4c0d50adbe0084c9471f7f10197f7846bbad3fa4/coordination/tasks/Task0032-e-clock-admission.md). Die zweite Änderung öffnet die Interrupts beim erneuten Prüfen des [E-Nachlaufs](https://github.com/Nibbels/Repetier-Firmware/blob/4c0d50adbe0084c9471f7f10197f7846bbad3fa4/coordination/tasks/Task0032-queued-e-wait.md). Die erste Warteperiode bleibt bei 1.000, die Wiederholung erhält 1.280 Takte. Das Setzen des Timerankers bleibt atomar.

| Board | Flash in Byte | Differenz zu #2951 | Frei bis 0x3e000 | Statisches SRAM | Vordergrund + IRQ | Bedingt frei | Höchste Lesezeit der 10 Fälle |
|---|---:|---:|---:|---:|---:|---:|---:|
| RF1000 | 246.630 | +866 | 7.322 | 5.591 | 1.672 + 143 | 786 | 684 |
| RF2000 | 253.636 | +988 | 316 | 5.723 | 1.686 + 144 | 639 | 1.209 |
| RF2000v2 | 253.596 | +988 | 356 | 5.743 | 1.686 + 144 | 619 | 1.209 |
| RF2000-X44 | 248.432 | +854 | 5.520 | 5.591 | 1.684 + 144 | 773 | 701 |

Kein zusätzliches statisches SRAM. Bei RF2000 bleiben über die 256 Byte Pflichtreserve hinaus nur 60 Byte. Das gilt für die Anwendungsgröße. Auch die separate Bereichsprüfung des Wiederanlaufs ist erforderlich. Das Stackmodell setzt die dokumentierten Aufrufregeln, gültige Zugriffe und eine Timer1-Schachtelung mit einem weiteren IRQ voraus.

### Empfang und Timer

Alle zehn kanonischen Fälle pro Board lesen die vier Bytes in Reihenfolge. Im ursprünglichen Fehlerfall liegt die erste Lesung jeweils nach 33 Takten. Die [84 identischen Ankunftszeiten auf RF2000v2](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50583509944) haben mindestens 1.243 Takte Reserve der ersten Lesung, mindestens 937 für spätere Lesungen und 704 im FIFO-Kriterium. Eine feste Ankunft kann nach einer Änderung günstig liegen. Deshalb werden neue ungünstige Phasen getrennt gesucht.

Die [gesonderte Zeitrechnung](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50583761465) für den [geöffneten Wartepfad](Task0032-wait-carry.md) ergibt bei bereits laufender PWM im E-Helfer bis 1.265 und bei erst auswählbarer PWM bis 1.270 Takte. Außerhalb des Helfers hängen die Grenzen von der ADC-Phase ab. Im engeren [Bewegungsmodell](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50584399670/job/156084363478) ergeben sich für den Timer0-Überlauf 13.545, 14.422, 14.422 und 13.648 Takte. Diese Rechnungen mit verschiedenen Voraussetzungen dürfen nicht als allgemeines Maximum kombiniert werden.

Die [14 V2-Aufträge](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50583526758) und [19 weiteren Prüfungen](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50583526776) bestanden. Die neue Suche auf v2 ergibt 93 Takte kleinste FIFO-Reserve bei 64 vorangehenden Befehlen. In 15 früheren positiven Vergleichsfällen bleiben mindestens 442 Takte Reserve, die Endsalden sind null. Der Intervalltest auf jedem Board umfasst 65.024 Fälle, davon 32.372 mit Korrektur. Keine daraus abgeleitete Garantie für beliebige Eingaben.

Die [Phasensuche auf dem verknüpften AVR-Programm](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50583509964) umfasst 3.001 Timer1-Phasen je Board, Eingangsart und Lastzustand. Zwei Eingangsarten und drei Lastzustände auf vier Boards ergeben 72.024 untersuchte Kombinationen. Höchste beobachtete Taktzahlen vom ersten RX-Abschluss bis zur Lesung im untersuchten Abschnitt ab 617 Takten nach der letzten fallenden X-Flanke bis zum ersten Leerlaufeintritt, in der Reihenfolge der drei Lastfälle des jeweiligen Protokolls.

| Board | Vorbereitete Einträge | Einträge aus dem G1-Planer | Frühere Auswahl, größter abgeleiteter Wert | Kleinste Reserve im untersuchten Abschnitt |
|---|---:|---:|---:|---:|
| RF1000 | 1.100 / 1.173 / 1.183 | 1.101 / 1.173 / 1.183 | 1.049 | 97 |
| RF2000 | 1.121 / 1.210 / 1.220 | 1.123 / 1.210 / 1.220 | 1.071 | 60 |
| RF2000v2 | 1.121 / 1.209 / 1.219 | 1.122 / 1.209 / 1.219 | 1.071 | 61 |
| RF2000-X44 | 1.117 / 1.196 / 1.206 | 1.119 / 1.196 / 1.206 | 1.067 | 74 |

Der Zeitvergleich sucht die ungünstigste Gelegenheit zur Auswahl der Empfangsroutine. Je Maximum wurde eine vollständige Folge aus vier Bytes nachgespielt. Alle 24 Folgen sind verlustfrei. In den drei unveränderten RF2000-Fehlerfällen aus der Tabelle oben beträgt die Antwort jetzt 33 Takte. Zusätzlich 144 gezielte Kontrollen je Board. Die sieben zusätzlichen Timer1-Zustände je Board verändern in der gesonderten Graphprüfung die bisherigen Maxima von #2947 nicht. Die Reserve von 60 Takten betrifft diese Suche. In der separaten bedingten Obergrenze für den E-Helfer sind es zehn. Außerhalb dieser Bereiche ist keine Mindestreserve abgeleitet.

### Bewegungsfolgen und Endsaldo

Der [Vergleich von 400 Ketten](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50584037550) mit #2943 lässt alle 264 Z- und 64 verschachtelten E-Projektionen unverändert. Von 72 seriellen E-Fällen ändern 25 die Zeitspanne zwischen den äußeren Primärflanken, maximal +832 Takte in Fall 7 auf RF2000v2. Der [Prüfer](../../tools/task0032-ew-chains.py) bindet jede geänderte Größe je Fall, kontrolliert die angeforderten Abstände und verwirft acht einzelne Änderungen. Die Bilanzen bleiben gleich. Die 20.104 Takte maximale beobachtete E-Compare-Antwort enthalten den absichtlich verzögerten Fall 5.

Zwölf Fälle lassen je einen Rückschritt offen. Auf jedem Board betrifft das den seriellen Fall 15 und die verschachtelten Fälle 3 und 7. Aus +32, −1 und 64 E-freien Slots mit aktivem Advance bei Verstärkung null resultieren 32 physische Schritte und −1 im Saldo. Beobachtet über 1.604.448 bis 1.604.451 Takte, keine Altersgrenze. In den Folgefällen 16 und 17 führen −1 bzw. +1 zur Ausgabe beider Rückschritte bzw. zur Verrechnung ohne Puls. Es gilt die [Entscheidung zum Einzelschritt](https://github.com/Nibbels/Repetier-Firmware/blob/2776ff9fa2173a129adfd73756faa02ba337a3c4/coordination/tasks/Task0032-point5.md#h1--ein-e-mikroschritt-und-die-endsumme).

Der [V2-Versuch mit Sendepause](../../tools/task0032-g1-resume.py) erreicht denselben Saldo durch Vorlaufabbau. Nach dem bytegleichen 594-Byte-Präfix mit 33 G1 wird ab Takt 8.000.000 eine oder werden fünf weitere Vorwärtsbewegungen gesendet. Die simulierte Maschine läuft durch. Weder M400 noch ein Eingriff in RAM oder Uhr erzwingen eine Korrektur. Die Basisbuchung +1 verrechnet −1 jeweils 173 Takte vor der nächsten X-Flanke. [Vier Wiederholungen](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50584811541) ergaben die folgenden Werte. Acht Gegenproben mit fehlendem Puls oder doppelter Buchung wurden erkannt.

| Board und letzter Befehl | Basisbuchung +1 | Netto-E | Größter Betrag | Längste Zeit ab zwei offenen Schritten | Letzte E-Flanke nach Queue-Leer |
|---|---:|---:|---:|---:|---:|
| X44 N34 | 8.521.110 | 123 | 6 | 13.565 | 16.051 |
| X44 N38 | 8.537.114 | 137 | 6 | 13.512 | 16.048 |
| v2 N34 | 8.526.064 | 123 | 6 | 14.855 | 17.544 |
| v2 N38 | 8.544.062 | 137 | 7 | 17.977 | 20.643 |

Alle Zeiten in CPU-Takten. Insgesamt 119 bzw. 133 nominale und jeweils vier zusätzliche E-Schritte. Die größte Abweichung entsteht beim abschließenden Abbau von sechs Vorlaufschritten bei schon vorhandenem −1. Bei 256 Schritten/mm entsprechen sieben Schritte rechnerisch 0,02734 mm am Filament. Kein X- oder Y-Puls in den Abschnitten ab zwei offenen Schritten, ein Z-Korrekturschritt bei X44 N34. Diese Beobachtung legt keine mechanische Toleranz fest.

### M400 und Quittung

Der [erste Zusatzlauf](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50583509941) enthält 18 erfolgreiche Vergleiche. Der damalige X44-Prüfer erkannte die bereits dokumentierte frühe Quittung nach dem erneuten Linken nicht mehr. Die [Wiederholung aller 19 Aufträge](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50584028323) besteht. Die 15 neuen Phasen haben mindestens 93 Takte FIFO-Reserve. Alle 18 zuvor grünen Vergleichsausgaben sind inhaltlich identisch. Für die X44-Ausnahme verlangt der [Prüfer](../../tools/task0032-m400-probe.py) das exakte ELF und die gesamte frühere Abfolge.

Auf X44 ist die Quittung bei 8.015.616 Takten angekommen. Der letzte E-Rückschritt steigt bei 8.016.052 und fällt 31 Takte später. Der Ausgleich bestätigt den leeren Zustand bei 8.039.932 und die Ausführung kehrt bei 8.040.174 zurück. Damit liegt die Empfangsbestätigung 436 Takte vor der Flanke, die Rückkehr 24.122 Takte danach. Auf v2 liegt die Bestätigung 655 Takte nach der Flanke. In beiden Fällen sind Saldo und Vorlauf bei Rückkehr null. Die serielle Empfangsbestätigung allein eignet sich nicht als mechanische Endmeldung.

### Durchsatz und Laufzeit

[Vergleich mit realen Rahmengrößen und aufgeschlüsselten G1-Kosten](Task0032-xef-cost.md). Die beheizten 0,2-mm-Fahrten erreichen bei angeforderten 100 mm/s auf vier Boards im mittleren Flankenfenster 28,38 bis 29,77 mm/s. Beim RF2000 überschreitet Timer1 allein das Bewegungsbudget. Die Vordergrundarbeit über dieselben Befehlsnummern überschreitet bei allen acht 100er-Spuren ebenfalls das Budget. Der [private Druckfall](Task0032-y-sample.md) ergänzt zwei tatsächlich dekodierte Folgen und ihre Fortsetzung nach einer Pause.

[Beheizte V1-Fahrten](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50583509942) mit je 256 G1. Der Vergleich mit [#2946](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50573582475) ergibt für alle acht Läufe dieselben V1- und Saldoausgaben bis auf die Commitkennung. #2946 ist die fehlgeschlagene Simulation mit zum erfolgreichen #2947 bytegleichen AVR-Dateien. Die vier Flankenspannen im mittleren 1.219-X-Schritte-Fenster stimmen auch mit [#2947](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50582001803) überein. Bei all60 beträgt der Netto-E-Wert 1.120, bei v2 1.024. Bei all75 sind es 280 bzw. 256. Die längste Phase mit Betrag ab zwei Schritten dauert hier 7.550 Takte. Der andere V2-Versuch oben erzeugt einen größeren Rückstand.

| Board | ACK all60 in B/s | ACK all75 in B/s | RX all75 Mitte in B/s | G1-Eigentakte Mitte | Timer1-Eigentakte Mitte | X in mm/s ab Zeile 2 bei all75 |
|---|---:|---:|---:|---:|---:|---:|
| RF1000 | 2.631,20 | 3.936,04 | 4.310,31 | 3.846.814 | 2.576.950 | 14,803 |
| RF2000 | 2.651,38 | 3.920,84 | 4.297,97 | 3.886.240 | 2.501.905 | 14,591 |
| RF2000v2 | 2.820,93 | 3.838,27 | 4.162,84 | 4.058.897 | 2.597.188 | 14,363 |
| X44 | 2.649,88 | 3.938,05 | 4.336,82 | 3.835.425 | 2.499.139 | 14,670 |

Bei 20.000 B/s hätten die mittleren 128 Aufträge 1.945.600 Takte. Beide Kostenblöcke überschreiten für sich schon das gesamte Budget. Die [Befüllungsrechnung](Task0032-x-budget.md) erreicht auch mit voller Queue und dem bisherigen Zeitanker auf der verlängerten Spur höchstens 19.758,58 B/s unter ihren Voraussetzungen. [Kontrolllauf #2952](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50583509960). Eine schnellere einzelne Routine oder ein größerer Puffer allein reichen für dieses Lastziel nicht. Auch das [Abwarten weiterer X-Pulse innerhalb desselben Aufrufs](Task0032-x-groups.md) reicht bei gleichbleibenden äußeren Teilpfaden nicht.

### Softwareprüfung P0 und Bestand

[Gemeinsame Nachprüfung](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50584399670) auf den beiden unveränderten Archiven. Der erste [Durchlauf](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50583521000) erwartete noch 212 Prüfdateien in tools/task0032. Die 213. Datei ist die neue vom Pflichtlauf über advance-debt-linked.py geladene queued_e_wait.py. Der Test verlangt die konkrete Git-Identität und die Aufrufkette. 87 Dateien sind über beide Arten von Prüfungen erreichbar, 18 nur regulär, 65 nur über bedingte Jobs und zunächst 43 ungeklärt. Die [Auflösung der Shell-Schleifen](Task0032-H4.md) identifiziert weitere sieben bedingte Verbraucher und ordnet die übrigen 36 einzeln ein. Daraus folgt keine Löschfreigabe.

Die 253 Python-Namen, vier Übersetzungs- und Startschritte und die Compilerabfrage passen zum Launcher. 258 Befehle und die zusätzliche Befehlsliste ergeben 259 Textpfade. Die zwei ausführbaren Dateien sind ebenfalls gebunden. Der [Test](../../tools/task0032-h3-host.py) verwirft alle 261 Auslassungen, 251 unerwartete Leerdateien und sieben weitere Änderungen. Das bisherige P0-Gate ist an 87 historische Pfade gebunden.

Weitere Teilprüfungen betreffen 200 Quelleinheiten, 86 FastIO-Pins, sechs geschützte Aufrufe, 115 direkte Registerschreiber und zwei frühe Watchdog-Schreibstellen je Board. Der Start benötigt fünf Byte Stack vor main. Geprüft sind 13 Tabellen mit 269 Zielen und drei Abschaltkontexte je Board. Die lokalen Freigabetests umfassen 644 Bedingungen, 42 Aufrufstellen und 56 Gegenproben. Die abgeleitete Zeit von der Fortschrittsprüfung bis zur Freigabe beträgt 661, 829, 829 und 719 von 1.024 Takten. Die [Löschpfade und die Widerrufsdauer](Task0032-H3-revoke.md) sind zusätzlich für jeden bestückten Kanal geprüft. Eine [zusätzliche Bindung](Task0032-H3-revoke.md#identität-der-programme-und-schreibstellen) prüft Quelle, ELF und beide Registerlisten gemeinsam. Die allgemeine Beurteilung aller indirekten Zugriffe und die unabhängige Gesamtabnahme bleiben offen.

**P0 bleibt bei 19/48.** Die Bedingung `separateThroughputEvidence` im bisherigen Prüfer vergleicht historische Interruptmerkmale. Details im [IRQ-Nachweis](Task0032-H3-irq.md). Ein neuer Nachweis dafür ersetzt den tatsächlichen Durchsatztest H2 nicht. Die 29 offenen Kriterien werden weder umgebogen noch als erfüllt gezählt.
