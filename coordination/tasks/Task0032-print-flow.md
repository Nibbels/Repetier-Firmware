# Task0032 · Gleichmäßiger Druck bei wechselndem G-Code-Nachschub

**Entscheidung vom 20. Dezember 2026.** [#302](https://github.com/Nibbels/Repetier-Firmware/pull/302) übernimmt die geglättete Zulassung für kurze XY-Wege in den Entwicklungszweig. Das Ziel bei 250.000 Baud ist der nutzbare, gleichmäßige Druck bei korrekter Quittierung und Fehlerbehandlung. Eine feste Nutzdatenrate ist kein Abnahmekriterium. Vergleichsstand ist [#2954](Task0032-integration-2954.md). [Punkt 5](Task0032-point5.md) und die gemeinsame Freigabe [H1 bis H4](Task0032.md) bleiben offen.

## Regel und geprüfte Alternativen

Nur [MotionPlanner.cpp](../../Repetier/MotionPlanner.cpp) ändert Produktionsverhalten. Keine neue Option, kein zusätzlicher Queue-Platz. Ein Zeitstempel über acht Intervalle erfasst auch verzögert zugelassene Wege. Bereits bereitstehende Befehle im selben Millisekundentakt geben keine Anfangsrate vor. Bleibt ein Platz belegt, darf das erste Intervall von 4 bis 125 ms die Rate initialisieren. Danach gilt wieder das Acht-Intervalle-Fenster. Ein Rückgang wirkt doppelt so schnell wie eine Erholung. Der Schutz bei geringer Belegung bleibt unabhängig davon aktiv. [Geltungsbereich und Rundung](../../docs/motion-timing.md) umfassen 2 bis 64 Primärschritte derselben XY-Achse, maximal 256 im Fenster. Die Einzelschrittfolge der bisherigen Periodenprüfung bleibt außerhalb dieser Regel.

- Der [Lauf #2957](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50609560854) auf [ec91b8e3](https://github.com/Nibbels/Repetier-Firmware/commit/ec91b8e3cb6b32317b6699b9635b9b624ccdc223) deckte einen verlorenen Fensteranfang bei Abständen unter 4 ms auf. [Regression](../../tests/task0044-grid.cpp) für 3/4 und 125/126 ms, Zeitüberlauf, Budgetgrenze, Abfall und Wiederanstieg. Die gelinkte Prüfung hält die Rate nach 10 ms und verwirft veraltete Daten nach 1010 ms.
- [#2958](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50611615753) bestand die Pflichtprüfungen, bremste den gemischten RF1000-Pfad aber von 18,334 auf 15,754 mm/s. Bei durchschnittlich 38,376 belegten Plätzen lernte der Schätzer seine eigene Wartezeit als Mangel. Bei 32 bis 39 Einträgen kann die Schätzung jetzt steigen oder auslaufen. Ein langsameres Fenster senkt sie dort nicht.
- Im neuen Native-Replay steigt dieser Pfad gegenüber #2954 auf 18,690 mm/s. Die Wartearbeit geht von 2.786.968 auf 1.922.477 Takte zurück. Belegung 33,847 → 33,018, Geschwindigkeitstäler 45 → 29, E-Rückpulse 13 → 3, E-Saldo jeweils 668. Gerade 15,228 → 15,273 mm/s, lange Diagonale unverändert 14,222 mm/s.

## Hostmodell und lange Lücken

[Ein identischer Testtreiber](https://github.com/Nibbels/Repetier-Firmware/blob/433bed1c62f5af7a951c545c336b109210e3141a/tools/task0032-print-sweep.py) läuft einmal je Quellbaum von #2954 und #302 mit dem Wurzelverzeichnis als Argument. Beide Ausgaben als Argumente vergleichen. 40 Plätze, 20 vorgelegte Befehle, idealer Timer. Nullwerte sind Abtastungen der geplanten Rate an X-Flanken von 5 bis 45 mm. Ein Leerstand zählt separat und schließt das reguläre Ende aus. Die vorzeichenbehafteten Endpunkte bleiben gleich.

| Eingaben | Nullwerte vorher → nachher | Leerstände vorher → nachher | Bewegungszeit gesamt |
|---|---:|---:|---:|
| 640 stoßweise Folgen | 499 → 0 | 29 → 0 | +1,28 % |
| 96 wechselnde Folgen | 50 → 0 | 0 → 0 | +1,75 % |
| 300 längere Unterbrechungen | 44.933 → 1.400 | 3.956 → 1.029 | +1,81 % |
| Alle 2.017 einschließlich gleichmäßiger, verzögerter und Grenzfälle | 262.951 → 6.930 | 24.817 → 6.456 | +1,88 % |

Unter den 1.717 Fällen außerhalb der langen Unterbrechungen stieg keiner der beiden Zähler im Einzelvergleich. Unter 300 Unterbrechungen stiegen die Nullwerte in 13 Fällen. Ein Fall hatte mehr Leerstände, von 5 auf 9 bei 0,11 mm, 1,1 ms und 120 ms Pause nach je 32 Befehlen. Größte relative Zeitverlängerung 5,09 %. Hier kann die endliche Queue einen unterbrochenen Datenstrom weiterhin nicht überbrücken.

## Messung am gelinkten Programm

[16 beheizte V1/V2-Replays](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50621982956) auf vier Boards, [Beobachter](https://github.com/Nibbels/Repetier-Firmware/blob/62345d58a661748b0527f76c4df40f62a8d8b864/tools/task0032-print-flow.py). Gemessen werden die tatsächlichen X-Steigflanken des AVR-Modells. Jede der 16 Fahrten zählt gleich. Die Geschwindigkeit über acht Befehle reicht von deren erster bis letzter X-Steigflanke. Streuung ist die Standardabweichung geteilt durch den Mittelwert je Fahrt. Im Fenster N17 bis N269 fehlen die Umkehr und die Randsegmente. Die E-Summe umfasst den ganzen Lauf. Die vorzeichenbehafteten Endsalden stimmen in allen 16 Paaren überein. Kein vorzeitiger Leerstand, keine verfrühte X-Flanke, alle 256 ACKs pro Lauf.

| Kennzahl | #2954 | #302 | Verbesserung in Läufen |
|---|---:|---:|---:|
| Mittlere X-Geschwindigkeit (mm/s) | 24,546 | 24,249 | 6/16 |
| Langsamstes Acht-Befehle-Fenster je Lauf, Mittel (mm/s) | 13,597 | 16,310 | 14/16 |
| Relative Streuung über acht Befehle | 29,36 % | 6,22 % | 16/16 |
| Relative Streuung der einzelnen X-Abstände | 29,06 % | 13,84 % | 16/16 |
| 99. Perzentil der Abstände je Lauf, Mittel (µs) | 603,06 | 517,76 | 16/16 |
| Längster Abstand je Lauf, Mittel (µs) | 706,08 | 645,75 | 13/16 |
| E-Rückpulse gesamt | 196 | 105 | 16/16 |

Auf RF2000 bei 0,0625 mm verengt sich die Spanne über acht Befehle von 6,97–39,51 auf 8,51–14,92 mm/s. Auf RF2000v2 fällt bei derselben Geometrie der Mittelwert von 14,40 auf 12,78 mm/s. Bei 0,11 mm steigen die längsten Abstände auf RF2000, v2 und X44. Über N16 bis N270 einschließlich der Ränder sinkt die Streuung über acht Befehle ebenfalls in allen Läufen, im Mittel von 29,54 auf 6,88 %. In der Mitte N79 bis N206 steigt die mittlere Geschwindigkeit von 23,17 auf 24,62 mm/s. Die Fenster sind nicht austauschbar.

## Volle Queue, Empfang und Wiederholung

[Serientest](../../tests/serial-recovery.inc) mit zwei belegten Befehlsplätzen, voller Bewegungsqueue und produktiver Warteschleife. Geprüft sind die Reihenfolge von `busy` und Quittungen, N1 bis N7 jeweils einmal, beschädigtes N3 mit `Resend:3`, 31 Nullbytes und Wiederaufnahme sowie DOR und M112 beim Warten. [Protokoll](../../docs/communication.md). Eine Quittung bestätigt keine physische Ausführung.

[Zwölf V2-Läufe](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50623580293) mit Heizlast, 256 Befehlen zu 22 Byte und 640 Takten je Byte solange Kredit frei ist. [Draht und Wartezeiten](https://github.com/Nibbels/Repetier-Firmware/blob/7d076f740b9c9f81e845938a93cc1f3834d20bd7/tools/task0032-xef-burst.py) sowie [gleiches Zeitfenster für G1 und Interrupts](https://github.com/Nibbels/Repetier-Firmware/blob/7d076f740b9c9f81e845938a93cc1f3834d20bd7/tools/task0032-wire-work.py) prüfen 67.584 Bytes und 3.072 Quittungen. Zu Beginn folgen sechs Befehle lückenlos aufeinander, weil die erste Quittung vor dem sechsten Start eintrifft. Höchstens 110 von 127 Bytes waren offen. Alle Queues erreichten 40, keine leerte sich vor dem Ende. Eine um 25 % höhere erlaubte Spitzenrate gegenüber dem Vergleich mit 800 Takten je angebotenem Byte verändert X über N16 bis N270 nur um −0,571 bis +0,612 %. Die Rückpulse bleiben in allen zwölf Paaren gleich.

Bei den acht kürzeren Pfaden warteten 622 von 2.048 Aufrufen auf einen freien Platz, maximal 471.547 Takte oder 29,47 ms. Jeweils war die eigene Quittung schon veröffentlicht. Während des Wartens erschien keine weitere, und vor Rückkehr wurde wirklich ein Platz frei. Maximaler Abstand aufeinanderfolgender ACKs dort 39,108 ms. Über alle zwölf Läufe vom letzten Byte eines Befehls bis zum Empfang seiner Quittung maximal 116,17 ms. Diese Wartezeiten erreichen die Zweizekunden-Schwelle für `busy` nicht.

**Empfangsgrenze.** Bei 25.759 verschachtelten RX-Aufrufen und allen weiteren Bytes blieb der Abstand vom UDR-Lesen bis zum übernächsten Byte positiv. Minimum 132 Takte. Die späteste Lesung auf RF2000 brauchte ab Byteende 1.148 Takte, davon 231 Timer1, 240 COMPA, 564 COMPB, 80 Überlauf und 33 RX. Längste beobachtete durchgehende Interruptsperre 689 Takte, Überlauf bis Quittierung 1.100 von 16.384, PWM bis Neuprogrammierung 753 von 4.032. Dies sind endliche Messungen. Der Softwarepuffer kann einen Hardwareüberlauf nicht ausschließen.

[UART-Prüfung](https://github.com/Nibbels/Repetier-Firmware/blob/9291bd475b5f22fd80ac798c463410ee026bb56f/tools/task0032-uart-marker.py) auf acht ELF-Dateien. Die 622.080 Ringkonstellationen einschließlich 122.880 zusätzlicher Fälle außerhalb der konservativen Vorprüfung zeigen keine vorzeitige Freigabe durch ältere Sendebytes. 65.536 geordnete Fehlerpaare halten FE, DOR und UPE fest. 96 Gegenproben. Instruktionskosten ohne Eintritt, einschließlich RETI in Takten für RX normal/voll/Fehler 74/71/58 und TX leer/normal/gesperrt/Marke 53/66/70/76. Die konservativen Grenzen bleiben bestehen.

## Was das Tempo begrenzt

Die mittleren 128 Befehle von N79 bis N206 laufen im Vordergrund vom Ende des G1 davor bis zum Ende von N206. IRQ-Kinder sind ihrem eigenen Vektor zugeordnet. Die vier rechten Spalten sind eine disjunkte Zerlegung derselben Zeit in CPU-Takten auf RF2000. Wegen der Queue können die X-Flanken zu früheren Befehlen gehören. Das Soll ist die rechnerische Fahrt bei angefordertem Vorschub ohne Anfahr- und Bremszeit, keine Durchsatzforderung.

| Strecke je G1 und Soll | Rechnerische Takte | Verstrichen | G1 ohne Wartefunktion | Wartefunktion ohne IRQ | Timer1 ohne Kinder | Übrige Arbeit |
|---|---:|---:|---:|---:|---:|---:|
| 0,0625 mm bei 75 mm/s | 1.706.666 | 9.216.103 | 3.887.425 | 774.825 | 2.010.684 | 2.543.169 |
| 0,11 mm bei 100 mm/s | 2.252.800 | 10.285.021 | 3.776.905 | 444.695 | 3.250.932 | 2.812.489 |
| 0,2 mm bei 100 mm/s | 4.096.000 | 12.870.043 | 3.964.496 | 4.864 | 5.717.943 | 3.182.740 |

Bei 0,2 mm entfallen davon 5.033.546 Takte auf Timer1 mit inneren X-Schritten, 1.094.132 auf die unmittelbare Verbindungsrechnung und 784.057 auf die Bewegungsvorbereitung. In einer **getrennt nach Generation** gezählten Auswertung brauchen die 3.901 X-Aufrufe zu genau diesen Befehlen 5.737.670 eigene Takte. Diese Summe wird nicht zur Tabelle addiert.

Die [Pfaduntergrenze](https://github.com/Nibbels/Repetier-Firmware/blob/7d076f740b9c9f81e845938a93cc1f3834d20bd7/tools/task0032-x-group-floor.py) des unveränderten Einzelpulsgraphen beträgt je X-Aufruf 673 Takte auf RF1000 und 670 auf den übrigen Boards. Am RF2000 bleiben selbst bei dieser Untergrenze nach 3.901 Aufrufen und 2.816 RX-Diensten zu beobachteten 82 Takten von 4.096.000 nur 1.251.418 Takte übrig. Allein der beobachtete G1-Anteil ohne Wartefunktion kostet 3.964.496 Takte. Eine Änderung am Warten oder an der Leitung allein reicht nicht aus. Nächster Vergleich ist eine einfachere Aufteilung der Arbeit zwischen gleichartigen G1 und inneren X-Schritten. Maßstab sind ersparte eigene Takte und die längste Sperre bis zur nächsten Interruptauswahl bei gleicher Bremsstrecke, Pulszahl und Schutzzeit. Der lokale Gegenlauf nutzte den vorhandenen Graphadapter und zwei Gegenproben pro Board. Das ist keine obere Laufzeitgrenze.

**E-Bilanz.** Über dieselben zwölf vollständigen Fahrten einschließlich Start und Auslauf beträgt der Abstand aus veröffentlichtem Grundbedarf plus Advance minus vorzeichenbehafteten E-Flanken höchstens zwei Mikroschritte in beide Richtungen. Mindestens zwei mit gleichem Vorzeichen bleiben längstens 5.845 Takte oder 0,3654 ms offen. Genau einer längstens 3.648.097 Takte oder 228,01 ms. Am Ende stimmen alle Summen, Rest und Vorhalt sind null. Keine verallgemeinerte mechanische Toleranz aus diesen Zahlen. Die 400 getrennten Z/E-Projektionen stimmen mit #2954 überein, SHA-256 `fc443879fae3352e3901ab9c66da3c308b566beab68338a07b6d758de9f32cb2`. Die 40 Empfangskontrollen beim E-Nachlauf bestehen mit dem ersten Zugriff nach 33 Takten.

## Zwei Sonderfälle im Prüfer

- [RF2000v2 V1](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50619914066/job/156194965399) traf zwei aufeinanderfolgende Timer1-Aufrufe vor der Bedienung von COMPB. Der frühere Prüfer erwartete zwingend einen E-Aufruf dazwischen. Die neue [Prüfung mit neun Gegenbeispielen](https://github.com/Nibbels/Repetier-Firmware/blob/62345d58a661748b0527f76c4df40f62a8d8b864/tools/task0032/pwm_direct.py) fordert für die direkte Folge, dass COMPB im ersten Aufruf fällig wird, kein anderer Dienst dazwischenliegt und COMPB im zweiten vollständig ausgeführt wird. Beobachtet 181 + 74 + 165 + 83 = 503 Takte, auf RF1000 bei V2 31 + 36 + 165 + 81 = 313. Die [bedingte Schranke](https://github.com/Nibbels/Repetier-Firmware/blob/9291bd475b5f22fd80ac798c463410ee026bb56f/tools/task0032/irq_pending.py) behält die Vordergrundreserve bei und lässt nur den nachweislich fehlenden E-Dienst aus. Für diese direkte Folge 2.852/3.128/3.128/2.911 Takte in Tabellenreihenfolge, jeweils unter 4.032. Die übrigen Formen und Fristen werden weiterhin geprüft.
- [RF1000 V2 bei 0,2 mm](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50623580293/job/156206450349) trifft Takt 20.353.728 mit Sendefertigstellung und neuem UDR-Schreiben. Beide Reihenfolgen wurden ab Reset geprüft. Schreiben zuerst verschiebt ACK N195 und Sendestart N200 um −64 Takte, eine steigende X-Flanke N157 um −56 und einen E-Puls um +82 Takte. Die Bilanzen bleiben gleich. Die beiden Wiederholungen sind ein Lastfall.

## Wiederholung und offene Grenzen

Die zugehörigen Diagnosequellen liegen auf dem [separaten Zweig](https://github.com/Nibbels/Repetier-Firmware/tree/7d076f740b9c9f81e845938a93cc1f3834d20bd7). Für die V2-Prüfung sind die Eingaben und Aufrufe im [Workflow](https://github.com/Nibbels/Repetier-Firmware/blob/7d076f740b9c9f81e845938a93cc1f3834d20bd7/.github/workflows/task0032-xef-real.yml) festgehalten. Bei Verwendung des archivierten Integrationspaars `TARGET_SHA` und `ZIP_SHA` auf dessen geprüfte Angaben setzen. Der Lauf mit 16 Paaren verwendet den [früheren Beobachter](https://github.com/Nibbels/Repetier-Firmware/blob/62345d58a661748b0527f76c4df40f62a8d8b864/tools/task0032-print-flow.py) mit den jeweiligen vier ELF-Dateien. Der alte RF2000v2-Fall nutzt die zu #2954 gehörige Bildzuordnung. Je Vergleich sind nur passende Geometrie, gleiche Endsalden und gleicher Hostkredit zulässig.

- UART mit `python3 -B tools/task0032-uart-marker.py MERGE CANONICAL.zip NATIVE.zip` wiederholen. [Planerisolation](https://github.com/Nibbels/Repetier-Firmware/blob/9291bd475b5f22fd80ac798c463410ee026bb56f/tools/task0032-planner-isolation.py) mit `MERGE DIGEST CANONICAL.zip` prüfen. Unter den dokumentierten ABI- und Speicherannahmen sind die 23 direkten Lese- und 18 Schreibstellen auf dem 10-Byte-Schätzer von keinem aktiven Interruptvektor erreichbar. Eine lokale Zeitabfrage je Planerfunktion mit 10 Takten ab CLI bis SREG, konservativ 15 mit RET. Das schließt vorgelagerte Sperren aus.
- **H1 und H2** bleiben für größere E-Rückstände, variable Geometrie, Lastkombinationen und durchgängige Zeitgrenzen offen. Die Versuche beweisen weder alle Ankunftsphasen noch physische Schrittverluste. Die Ursache des beobachteten Y-Versatzes bleibt offen.
- **H3** bleibt bei 19/48 formalen P0-Kriterien. Aktuelle Quellen und indirekte Registerzugriffe, Start- und Abschaltpfade, Fortschritt, GPIO, Stapel, Kosten und Hostinventar vollständig auf den endgültigen Programmen prüfen. Die Zusatzprüfungen ersetzen keine formalen Kriterien.
- **H4** bleibt nach Transfer der Scan-Regression für die verbliebenen Verbraucher und die gemeinsame Abnahme mit 0039 und 0044 offen. Für die spätere Freigabe bleiben die unabhängigen Prüfungen und die physische Abnahme erforderlich.

## Identität und Archiv

| Ereignis | Geprüfter Commit | Canonical | Native/CMake | Simulation |
|---|---|---|---|---|
| PR #302, Kopf [c0dc6a62](https://github.com/Nibbels/Repetier-Firmware/commit/c0dc6a62d1abb75e310e110ec5402ae061f1cf45) | [f9c7bb70](https://github.com/Nibbels/Repetier-Firmware/commit/f9c7bb70e9d1e6a865d6de1d10010ad5ebe2cc8b) | [#2959](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50616255447/job/156183653798) | [#1395](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50616255786/job/156183655001) | [#1915](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50616255460) |
| Push ai-firmware-review | [0d79336a](https://github.com/Nibbels/Repetier-Firmware/commit/0d79336aac8b7056a685f667f5b2694fac8209f7) | [#2960](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50623212821/job/156205315107) | [#1396](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50623212846/job/156205315297) | [#1916](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50623212868) |

Beide Ereignisse sind grün. Beide Merges haben die Eltern `3ef25c642843dc65526b7ecad121a8a307fc4a0f` und `c0dc6a62d1abb75e310e110ec5402ae061f1cf45` sowie Baum `b39620b95a9279cb60a71a47e1cd2ed1636f8efe`. Die zusätzlichen beheizten V1/V2-Versuche liefen auf dem Testmerge. Für alle acht Programme stimmen ELF und HEX jeweils mit dem Integrationslauf überein. Die Transportdaten unterscheiden sich nach Commit-Zuordnung nur in den Prüfsummen der Disassembly-Dateien mit anderem Build-Pfad. Registerbefehle und IRQ-Daten der Boards wurden verglichen. Die eigenständigen Prüfungen von UART, Planerisolation, Z/E, Zahlenbereich und bedingten IRQ-Schranken liefen auch direkt mit den Integrationsarchiven.

| Board | Flash / frei (B) | Statischer SRAM / bedingt frei (B) | Bedingte Abschaltung (Takte) |
|---|---:|---:|---:|
| RF1000 | 246684 / 7268 | 5590 / 787 | 22149 |
| RF2000 | 253696 / 256 | 5722 / 640 | 22994 |
| RF2000v2 | 253656 / 296 | 5742 / 620 | 22994 |
| RF2000-X44 | 248486 / 5466 | 5590 / 774 | 22406 |

Gegenüber #2954 steigen die Flash-Werte um 54/60/60/54 Byte. Statischer SRAM sinkt um ein Byte. RF2000 erreicht genau die 256-Byte-Reserve. Vor weiterer Produktionsarbeit mit zusätzlichem Platzbedarf muss Platz frei werden. Die Paare sind aufgelöst, sechs negative Kontrollen bestehen. Die 199 geprüften Quelldateien für den Zahlenbereich ergeben `73faef2809a5fc632fb003c24544eba891d9853396370d26f16083a01dbacd0a`.

| Mitglied unter BOARD/build | Canonical SHA-256 | Native SHA-256 |
|---|---|---|
| RF1000 Repetier.ino.elf | `cb89ab98005a640dd4d8d9ce4453a6b67d2af5572bd303b5fc32364823b6cfe3` | `2596042479386e57b66e886ab620281eb68ee571e050cf7ede32e96de4e40584` |
| RF1000 Repetier.ino.hex | `cc20264fc7cb182affacbf87a87bfeb64f2c7d29e199949748b35857d279981e` | `241c428eb3984a83064c3ef2379ad5e614d841036f86296b1fdee16faa10d601` |
| RF2000 Repetier.ino.elf | `a26112be286d934242459657791721ec9109398a82efc7b2e632e4413cea774e` | `922086b0fa973b9dcfad1ce679604ad67e69f0a8e78374a6c78e15b19222f041` |
| RF2000 Repetier.ino.hex | `7bbf3bef1350fb732c9439a2c21074b79a4b4cf9069b6ec9da528d7ae6a413b3` | `3e173b30ad187d342ce61dff670b0240d98668b7124d4af50b708e93fab4c672` |
| RF2000v2 Repetier.ino.elf | `13fb91cf5e02b2982e87ddc58eb628227c7f4faa585c30f5204004ff76c81708` | `233fdeb1bc811c1717ebdbe0ef1bddd75a6e1ceaeaa02ed089010a1d1a0d1d28` |
| RF2000v2 Repetier.ino.hex | `06bcb2ce1a6f324b8aeea20798ebfede6c881ac35a478e6700814383bea45920` | `96bb4b68a4f4e1437a81f309f393f8e7ccd91f6d3fb300c8a8ece9112a22528c` |
| RF2000-X44 Repetier.ino.elf | `8bbb55ed6b1e0de7de58c66327dcf148246fd87b327bb3be8fcc40c6950b9e5f` | `85f85223c197a2ae0931711bc3bbeda8d66e96daee50ed977270b013b8b194ea` |
| RF2000-X44 Repetier.ino.hex | `6572e5731723c0f3880d7fe9064a4b861d8f5c13cd8627049c208aa7c3bb0f4a` | `2517597bfc342409ee47bc1e033bfa0b05ebefd8ea8a1b1c4741be4af84fca30` |

Originale unter `Repetier-Firmware-Archive/new-evidence/Task0032/` als Eingabe für die nächsten gelinkten Bewegungs-, P0- und Paarvergleiche. Upload und Rücklesung stimmen in Bytezahl und SHA-256 überein. Die identischen Programme des Testmerges wurden nicht doppelt archiviert.

| Archiv | Bytes | SHA-256 | Transferlauf |
|---|---:|---|---|
| [canonical-2960-0d79336a-artifact-17367152535.zip](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50623212821/artifacts/17367152535) | 90729553 | `4ee6aab8f8edbc774adedd4e5c46878b2fc0726a2388c3e9e614d40c4d2e3605` | 50629998821 |
| [native-1396-0d79336a-artifact-17367207496.zip](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50623212846/artifacts/17367207496) | 31457909 | `016bcfd13f0e565c827f4a4b382c0646c4497fb37c81264d403535d2c23722b2` | 50630070754 |

Testmerge-Archive 17363607326 (`bc49a4f951e6df42a3f08f43a768913bc444bdce4f483ca35086de2176d835e4`) und 17362689312 (`4383df227e24ed6d1b2bd48e92ada68cfd543d40e4646287771bcf2e9aa7f2be`). Der jeweilige Paarvergleich bestätigt den exakten Digest seines Canonical-Archivs.

## Scanprüfung und Extrusion auf #303

[PR #303](https://github.com/Nibbels/Repetier-Firmware/pull/303) mit Kopf `944cbe31531b78b799d5a36a7417eed270079f66` integriert die fünf zuvor übersehenen Scan-Fälle. Beide Ereignisse sind grün. Die Zusatzläufe umfassen jeweils die archivierten Kosten und den Vergleich der Timerphasen. Die übrigen bedingten Jobs liefen nicht.

| Geprüfter Commit | Canonical | Native/CMake | Simulation |
|---|---|---|---|
| Testmerge `f3b480a04fbf086e7404712e5eb1abf4f758f7a2` | [#2961](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50630353091/job/156227515755) | [#1397](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50630353086/job/156227515611) | [#1917](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50630353059) |
| Integration `7b837f331805219ab5162a3d00baf919281d3099` | [#2962](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50634509341/job/156240613506) | [#1398](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50634509359/job/156240613174) | [#1918](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50634509256) |

Die SHA aus jeder summary.json und der Canonical-Digest im jeweiligen Native-Paarbericht stimmen. Pro Ereignis stimmen alle 16 ELF- und HEX-Prüfsummen einzeln mit der obigen #302-Tabelle überein. Keine zweite externe Ablage identischer Programme. In beiden Canonical-Archiven bestätigt der reguläre Guarded-Drive-Test pro Board die 5.000 Scanraten, Nullwert, Obergrenze, Vorbereitung und Periodenübergabe. P0 jeweils 19/48.

| Archiv-ID | ZIP-SHA-256 |
|---|---|
| 17369326747 | `d9771f5f0ea0419960d8f6089ffe1a434d87b5335c76df8f99e9f8dc9ad9213d` |
| 17369735482 | `8e28cd4067fef9b8c962b9f49cbe36832035cf1861f16f799b19c23b52d081d7` |
| 17370469655 | `bd70c66991aa5f4f55c595b81de1572428250aca973e1caeadeabd481f559b6a` |
| 17370933099 | `fba2d345eeb49e21188f185f18c6b615cf14f617c78e173bfe50892bf2a4f3b7` |

**Bedingte Zeiten.** Lokaler Gegenlauf mit dem Originalarchiv #2962 und den [Prüfern auf 7d076f74](https://github.com/Nibbels/Repetier-Firmware/tree/7d076f740b9c9f81e845938a93cc1f3834d20bd7/tools). In Python mit aktiven Assertions für `task0032/irq_pending.py` die Parameter merge und digest von main auf #2962 setzen. Für `task0032-point5/queue_e_2943.py` nur die Eingabepins SHA und DIGEST auf dieselben Werte setzen, run ausführen und danach check aus `task0032-v1-density.py` mit demselben Modul importieren. Die [Voraussetzungen der Dienstrechnung](Task0032-point5.md#e-dienst-bei-beliebig-langen-folgen-von-warteschlangensegmenten) und die [Profilgrenzen für #2943](Task0032-point5.md#prüfung-der-abschlussbedingungen-auf-2943) bleiben erforderlich. Zeiten in CPU-Takten.

| Board | COMPA ab anstehendem Flag | Block pro E-Puls | Einmalig | Zwei Pulse ohne Advance |
|---|---:|---:|---:|---:|
| RF1000 | 4093 | 6525 | 11259 | 24309 |
| RF2000 | 4670 | 7102 | 12413 | 26617 |
| RF2000v2 | 4670 | 7358 | 12157 | 26873 |
| RF2000-X44 | 4250 | 6682 | 11573 | 24937 |

Ohne Advance bis zu 1,680 ms für beide Pulse ab wirksamer Aktivierung. Mit Advance bleiben für vollständige Segmente bis 1/15 bei 5 % bzw. 1/27 bei 100 % ECMP höchstens L + 5 Schritte offen. L bezeichnet den maximalen Vorlauf. Für 5/38 bei mindestens 38 Slots und Profilwurzeln bis 15.000 bzw. 8.000 gilt L + 6. Im 1/256-mm-Test bei mindestens neun Slots, fortgeführtem Rest und Q16-Verstärkung bis 160 gelten bei 12.000 bzw. 7.000 höchstens 36 bzw. 26 Schritte einschließlich Vorlauf. Keine allgemeine Zeitgrenze für einen gehaltenen Einzelschritt und keine mechanische Freigabe. Unveränderte EEPROM- und Timerkonfiguration während der jeweiligen Folge vorausgesetzt.
