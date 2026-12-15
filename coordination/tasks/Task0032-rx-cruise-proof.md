# Task0032 · Empfang und Periodenwiederverwendung am Austritt

[PR #283](https://github.com/Nibbels/Repetier-Firmware/pull/283) verbindet die Wiederverwendung einer exakt gleichen Timer1-Periode mit einem kürzeren RX-Lesepfad. [Versuch, Voraussetzungen und Grenzen](Task0032-rx-cruise-trial.md). Die Prüfung gilt für die verlinkten AVR-Programme im Modell bei 16 MHz. Die Geschwindigkeit ist die Vorgabe. Ein Abbruch beim ersten Verlust belegt nur den beobachteten Präfix.

## Unterbrochener Empfangsnachweis

**#2899 ist gesperrt.** Der [ergänzende Lauf](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49514341995/job/152436958344) mit [festem ADC](https://github.com/Nibbels/Repetier-Firmware/tree/8235eec629986a46d2e33ef865b66d77e744dd9b/tools/task0032) bricht auf RF2000 bei 40 mm/s, Advance an, Phase 0 ab. Die lokale Wiederholung liefert alle 10.108 Bytes in Reihenfolge, ohne DOR. Zeichen 3.729 (ab null) ist in Takt 4.849.256 fertig. Der zugehörige UDR-Leseabschluss in 4.850.574 liegt **38 Takte nach** dem Empfangsende von Zeichen 3.731. Das Modell hält dieses Zeichen im Schieberegister. Der geforderte Nachweis mit zwei Empfangsplätzen scheitert.

Die beobachtete Interruptsperre von Takt 4.849.245 bis 4.849.530 schließt den Zeitabruf beim Reservieren des Heizungs-ADC ein. Timer1, PWM und Timer0-Überlauf kommen vor RX zum Zug. [7cf81d9e](https://github.com/Nibbels/Repetier-Firmware/commit/7cf81d9e89f14f1abb0e68849741b59ea6cfcc35) reserviert Rohwert, Zeit und Gültigkeit gemeinsam und prüft das Alter nach Wiederherstellung des Interruptzustands. Eine inzwischen veröffentlichte Folgemessung darf durch das Verwerfen einer veralteten Reservierung nicht verloren gehen. Die lokalen Prüfungen schließen Grenzalter, Überlauf der Uhr, gleichzeitige neue Messung sowie einen nachfolgenden Sensorfehler ein. Die betroffenen Taktwerte sind Beobachtungen am verlinkten AVR-Programm, keine allgemeinen Obergrenzen.

[Canonical #2901](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49517232029), [Native #1337](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49517232102) und [Simulation #1857](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49517232027) gehören zum Testmerge `2a9faa7748b776846e344bdc8363e7fd20c6e409`. Die folgenden Ergebnisse zu #2899 und dessen Transportfällen sind keine Abnahme dieses neuen Programms.

### Reproduktion und übrige Lastfälle auf #2899

Der [Prüfer](https://github.com/Nibbels/Repetier-Firmware/tree/add30a9cacbd599976bf87a4e992e1cabb884ba1/tools/task0032) bindet das unveränderte Empfangsmodell und die genaue Eingabe. `g1_rx_fifo_counterexample.py` mit dem Archiv #2899 und dem Pfad zum Prüfstand als Argumente erkennt genau eine Verletzung. Er akzeptiert nur den Abbruch an der FIFO-Prüfung mit vollständiger Nutzlast, den gemessenen Vektoreintritten und der zugehörigen Interruptsperre. Für ein Folgeprogramm ist zusätzlich `--capture` mit dem vollständigen Lauf `RF2000.sweep.on.40.z` nötig. Dort muss jeder Abstand positiv und das Schieberegister frei von Wartezeiten sein.

Die übrigen **107 von 108** Lastfälle wurden einzeln nachgeprüft. 105 enden regulär, zwei mit Softwareverlust. Alle acht erzwungenen Stillstände und ihre 56 Gegenproben bestehen. Bei festem ADC sind über alle Startphasen 69 von 78 Fällen vollständig bestätigt, acht enden bei 75 mm/s mit Verlust, einer verletzt die FIFO-Bedingung. Bei 60 mit Advance beträgt der Rückstand 114 / 113 / 114 / 91, ohne Advance 82 / 84 / 83 / 84. Bei 75 mit Advance trifft der erste Verlust die Kommentarbytes 449 / 419 / 430 / 480, ohne Advance 568 / 559 / 542 / 551.

Die 16 gemischten E-Verläufe bestehen einschließlich der 384 Gegenproben. Der separate Prüfstand verwendet dafür die geprüften Quellbereiche von `joint-chain-window.py` aus 88b52f42. Die frühere Referenzbindung wies die geänderte Austrittsbedingung zurück. Beim Vergleich mit #2896 bleiben Rückpulse, Stopps, maximale ausstehende E-Schritte und Queue-Stand am Prüfpunkt gleich. Das Quittungsfenster verkürzt sich elfmal und verlängert sich fünfmal. Die Differenzen reichen von −17.344 bis +3.264 Takten.

## Referenz und Prüfumfang

Referenz ist [Canonical #2896](Task0032-rx-gap-proof.md#programme-und-speicher) zum Testmerge `21829f32fed1340932aa39daf84830a968c50d51`. Die Originaldatei ist im [Nachweis zu #282](Task0032-rx-gap-proof.md) hinterlegt. Die Main-Programme vom Folgetag unterscheiden sich im M115-Datum und den zugehörigen HEX-Prüfsummen.

- [Fester ADC](https://github.com/Nibbels/Repetier-Firmware/tree/f3dec4168f43771508c0b83426ef2e33587c185f/tools/task0032) mit 108 gemeinsamen Lastfällen, acht erzwungenen Stillständen und 16 Folgen mit gemischter Extrusion. Die 36 weiteren Phasen bis 50 mm/s sind auf #2896 vollständig, bei höchstens 100 von 127 Bytes Rückstand. Bei 60 ohne Advance liegen die drei weiteren Phasen bei 120, 122 und 121. Bei 60 mit Advance sowie bei 75 mit und ohne Advance brechen alle neun weiteren Phasen ab.
- [Veränderlicher ADC](https://github.com/Nibbels/Repetier-Firmware/tree/efa38704a1e24d053c6ca549f3d8bcae95956ad4/tools/task0032) mit sechs binären G1, 108 Befehlsbytes und 10.000 Kommentarbytes ab 122 ms. Der modellierte ADC-Wert fällt von 512 erstmals nach 50 ms und dann alle 100 ms um eins. [Prüfer für alle 28 Fälle](https://github.com/Nibbels/Repetier-Firmware/blob/aa517e5f162627a118355feef7a0bae5f742794a/tools/task0032/g1_rx_adc_set.py). Bei 44 mit Advance sind alle vier Läufe vollständig. Der Rückstand erreicht 121, 123, 121 und 125 Bytes. Bei 60 ohne Advance gehen die ersten Bytes an Position 5.708, 5.700, 5.703 und 5.725 des Kommentarstroms verloren. Bei 60 mit Advance scheitern alle 20 Phasen zwischen Position 5.692 und 5.739.
- Jeder der vier vollständigen Verläufe enthält zwei Lesevorgänge für jedes der sechs verfügbaren DMS-Ergebnisse. Alle drei Bytes eines Lesevorgangs gehören zum selben fertigen Ergebnis. Das größte beobachtete Alter von Fertigstellung bis TWI-STOP beträgt 885.566 Takte. Das ist kein Grenzwert für die Freigabe einer Höhenkorrektur.

Die [Phasen](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49507399322) und [ADC-Verläufe](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49507921361) verwenden die unveränderten Bilder aus dem Originalarchiv. Der [Sammler](https://github.com/Nibbels/Repetier-Firmware/commit/ac91b897fdbe5ea2658e0527eb6c394d6c4b1680) kann Teilmengen aufteilen. Er baut keine Firmware. Die Vollständigkeitsprüfung und alle Vergleiche laufen nach dem Zusammenführen. Die temporären Rohdaten lassen sich aus den verlinkten Prüfern und dem Originalarchiv neu erzeugen.

## Getrennter DMS-Versuch

[Entwurf #284](https://github.com/Nibbels/Repetier-Firmware/pull/284) ergänzt auf dem Head von #283 nur [084cf4c3](https://github.com/Nibbels/Repetier-Firmware/commit/084cf4c3a9947e8989458921b0d6448420533532). Der Eintritt in den DMS-Dienst widerruft eine unzulässige Beobachtung bereits unter Sperre. Nur für diese Beobachtung entfällt die zweite Prüfung der Temperaturbereitschaft am Dienstende. Der abschließende Widerruf, die erneute Prüfung bei zulässigem Start, die Messung selbst sowie die Überwachung der Heizer bleiben erhalten.

Die neue Host-Gegenprobe erkennt den doppelten Aufruf auf 88b52f42 und eine absichtlich entfernte Endprüfung bei zulässigem Start. Die Prüfungen für frische Messwerte, ADC-Commit, SenseOffset-Auswahl, CMP-Auswahl, vollständiges Homing, Pause und Maschinenfehler bestehen lokal. Vor einer Auswahl sind Aufwand, Messalter, Zeitabstände und RX-Reserve im gelinkten Programm zu vergleichen. Die kalte Heizphase allein belegt den zulässigen SenseOffset-Pfad nicht.

[Canonical #2900](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49509935349) scheitert bei aktivem Heizer am RF1000. Beim Rahmenfehler nach 107 ms ist die Programmierung des Mesh-Headers beim terminalen Sperren bereits abgeschlossen. Die Diagnose am Teilarchiv 16867200600 zeigt bei 106 und 107 ms denselben Schreib-STOP bei 1.644.833 und Ende der Programmierung bei 1.724.833 Takten. Die Sperre erfolgt bei 1.711.800 bzw. 1.727.911. Beide Fälle erfordern eigene Erwartungen, unveränderte RAM-Daten, ausschließlich abgelehnte Abfragen und die Kontrolle des vollständigen EEPROM-Inhalts. Bisher sind dies lokale Teilprüfungen. [Prüfung der Temperaturdaten beim DMS-Dienst](https://github.com/Nibbels/Repetier-Firmware/blob/b6af284dbbec50281d68ad278b04f79ca0d4b2e7/tools/task0032/g1_rx_gauge_linked.py).

[36bb0c78](https://github.com/Nibbels/Repetier-Firmware/commit/36bb0c784314429329274aafc0b817e21cac8616) verändert nur die Tests. Die Varianten schreiben vor dem Start fest, ob die Programmierung beim Sperren aussteht oder abgeschlossen ist. Beide vertauschten Erwartungen scheitern lokal. [Canonical #2902](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49518516837), [Native #1338](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49518516896) und [Simulation #1858](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49518516874) gehören zu `a7c466af8c2481516c4abe25b90ce01f695491b0`.

## PR-Prüfungen und Originale

Head `88b52f42c8190cf4c369a52b8eea9ff1aa44ec91` auf Basis `4d9f3ca6945473a8f15bba4b63cab7f70221efc1`. Für Testmerge `b3af25ad0410a1670906705eb63454397276ca33` bestehen [Canonical #2899](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49506276381), [Native #1335](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49506276379) und die beiden aktiven Prüfungen von [Simulation #1855](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49506276387). Native ordnet alle Unterschiede zum exakten Arduino-Archiv zu. Alle 148 eingebetteten Quelldateien stimmen mit dem Head überein.

| Archiv | ID | Bytes | SHA-256 |
|---|---:|---:|---|
| Canonical | 16865033375 | 86.203.785 | `1bceea03124acd15696759fe79e51266714ba14a2c82bb2aa556a74f6ce9e6eb` |
| Native | 16866710323 | 31.209.294 | `9b36626bdae2d256358c9f1a34db98b9dc2fc60d78636a8024d96edcc1edcc40` |

Das [Rücklesen](https://github.com/Nibbels/RFx000-Evidence-Access/actions/runs/49514364448) von `Repetier-Firmware-Archive/new-evidence/Task0032/pr283-2899-b3af25ad-artifact-16865033375.zip` ergibt die Länge und Prüfsumme des Canonical-Originals. Die [Aufnahmen](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49514341995) verwenden den [festen](https://github.com/Nibbels/Repetier-Firmware/tree/8235eec629986a46d2e33ef865b66d77e744dd9b/tools/task0032) und den [veränderlichen](https://github.com/Nibbels/Repetier-Firmware/tree/390f2b343d8f34ab095800a56bffc1076132ed07/tools/task0032) Prüfstand.

| Board | Flash in Bytes | Statisches SRAM in Bytes | SRAM vor Stack | Timer1, azyklisch gesperrter Pfad in Takten | Bedingte Reaktion ab Compare-Gleichheit in Takten |
|---|---:|---:|---:|---:|---:|
| RF1000 | 246.422 | 5.460 | 2.732 | 2.160 | 22.940 |
| RF2000 | 253.368 | 5.594 | 2.598 | 2.166 | 23.796 |
| RF2000v2 | 253.328 | 5.614 | 2.578 | 2.166 | 23.796 |
| RF2000-X44 | 248.292 | 5.460 | 2.732 | 2.141 | 23.183 |

Gegenüber #2896 steigt der Flashbedarf pro Board um 16 Bytes. Das statische SRAM und die aufgeführten bedingten Obergrenzen aus `irq-cpu.json` und `a73-linked.json` bleiben gleich. Timer1 benötigt unter den Modellannahmen höchstens 103 Stackbytes einschließlich Rücksprungadresse. Für die Eigenzeit bleiben pro Board 116 Fälle unaufgelöst. Die azyklischen Pfade liefern keine globale Antwortzeit.

## Veränderlicher ADC auf #2899

Alle 28 Läufe bestehen. Pro Lauf sind es 10.108 empfangene und verbrauchte Bytes, 3.072 X-Schritte, netto 384 E-Schritte und kein ungeplanter Stopp. Bei 44 mit Advance sinkt der Rückstand auf 98 / 98 / 97 / 98 Bytes. Bei 60 ohne Advance sind es 107 / 102 / 103 / 105. Bei 60 mit Advance stimmen alle 20 Spitzen und die [sechs vollen Fenster](Task0032-rx-cruise-trial.md#besetzung-des-letzten-ringplatzes) mit dem lokalen Versuch überein. Dabei beträgt der kleinste Abstand zwischen freigegebenem Ringplatz und folgendem UDR-Leseabschluss 415 Takte. Das kleinste Intervall bis zum nächsten vollständig empfangenen Zeichen ist 364 Takte. Diese Größen haben verschiedene Endpunkte.

Die Prüfung rechnet 85.848 interne Perioden nach. 23.796 Veröffentlichungen können innerhalb des ursprünglichen Horizonts entfallen, davon 1.565 mit Skalierung und 140 unmittelbar vor dem Übergang. Der Prüfer erkennt die vertauschte Regel in allen 28 Läufen. Alle 28 enthalten je zwei Abfragen der DMS-Ergebnisse 1 bis 6. Das höchste beobachtete Alter bis zum Ende der Leseübertragung beträgt 1.086.577 Takte. Keine pauschale Reserve für weitere Arbeiten ableiten.

## Transportfehler und Speicherzugriff

Der [gepaarte Prüfstand](https://github.com/Nibbels/Repetier-Firmware/tree/5d9eb829b7505c39c75f576c0ce7b1d0c7884d96/tests) verwendet dieselben Aufrufe wie [#282](Task0032-rx-gap-proof.md#fehlerreaktion-bei-eeprom-zugriff), in der Reihenfolge #2896 und #2899. Beide Zeitspalten für Rahmenfehler und die Überfüllung beginnen am gesetzten Verlustbit und enden bei der terminalen Sperre. M112 zählt vom vollständigen Eingang bis zur Annahme. Alle Zeitwerte sind beobachtete Takte im jeweiligen Ablauf.

| Board | Überfüllung | Rahmenfehler | Rahmenfehler mit Heizleistung | M112 | M112 mit Heizleistung |
|---|---:|---:|---:|---:|---:|
| RF1000 | 798 → 2.701 | 27.971 → 27.586 | 3.029 → 2.992 | 6.493 → 6.499 | 6.188 → 5.613 |
| RF2000 | 2.416 → 506 | 58.573 → 57.693 | 2.579 → 2.556 | 19.979 → 19.919 | 6.065 → 5.658 |
| RF2000v2 | 2.015 → 382 | 44.146 → 42.227 | 2.554 → 2.581 | 19.733 → 19.992 | 5.654 → 5.732 |
| RF2000-X44 | 500 → 2.987 | 42.182 → 42.231 | 3.102 → 3.256 | 10.846 → 10.924 | 5.952 → 5.960 |

**Gegenfälle bleiben sichtbar.** Auf RF1000 und X44 steigen bei Überfüllung die beobachteten Zeiten. 2.552 der 2.701 bzw. 2.327 der 2.987 Takte entfallen auf Interrupts. Zwischen Verlust und Sperre kommt je ein X- und E0-Anstieg hinzu. Auf RF2000 und v2 entfallen die früheren beiden Anstiege. Keiner der zehn verlängerten Fehlerläufe zeigt weitere Flanken nach der Sperre bis einschließlich erster Timer1-Rückkehr. Die Einspeisung überschreitet das Hostguthaben absichtlich. Ab dem Verlust wird kein weiterer Befehl veröffentlicht.

Am v2 trifft der Verlust auf das Anhängen eines bereits gelesenen Bytes. 54 verbrauchte Bytes sind fünf ganze Rahmen und vier Bytes des sechsten. Exakt fünf werden angenommen, ausgeführt und quittiert. Die Prüfung umfasst diesen Teilrahmen und verwirft 38 veränderte Resultate auf v2, je 14 auf den weiteren Boards. Beim beheizten Rahmenfehler am v2 fällt der Ausgang 230 Takte nach Sperre ab. Die bereits gestartete Programmierung bleibt bis nach der ersten Timer1-Rückkehr ausstehend und der RAM-Offset unverändert.

Alle 36 Referenz- und 37 Kandidatenverläufe zeigen Eingang während des Speicherns. Die zusätzliche Reihenfolge entsteht beim RF1000 mit aktiver Kompensation. In Takt 1.958.592 fallen Abschluss des CR und die Übergabe des LF zusammen. Das LF beginnt je nach Reihenfolge sofort oder 64 Takte später. Alle 131 TX-Bytes, die sieben Z-Pulse mit jeweils 87 Takten HIGH, Ziele, Rücklesen und Veröffentlichung stimmen überein. Drei Gegenproben verändern die Reihenfolge, den Sendestart und eine Z-Flanke. Die kleinste beobachtete Bewegungsreserve über alle Boards steigt von 1.065.970 auf 1.072.599 Takte. Beide Stände erreichen höchstens 120 belegte Plätze.
