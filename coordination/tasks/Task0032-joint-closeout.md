# Task0032 · Gemeinsame Prüfung mit Task0039 und Task0044

## Aktueller Entwicklungsstand vom 16. Dezember 2026

[PR #297](https://github.com/Nibbels/Repetier-Firmware/pull/297) ist in [6c5ca6c2](https://github.com/Nibbels/Repetier-Firmware/commit/6c5ca6c2ed42ebc1ce3c8b2361e6947076a3a880) enthalten. Der bisherige Byteverlust nach der Sendepause auf X44 ist in der Simulation behoben. **Punkt 4 liefert einen gemeinsamen Messstand auf allen vier Boards. Punkt 5 hat die Freigabeprüfung nicht bestanden.** [Ergebnisse und verbleibende Bedingungen](Task0032-point5.md). Die zeitlichen Grenzen unten gelten unter den angegebenen Annahmen. Die automatisierte Freigabe `releaseProof` ist weiterhin falsch. Keine Hardwareprüfung, kein Flashen und keine Freigabe zur Verteilung.

### Änderung und Entscheidung

Im [Timer1-Handler](https://github.com/Nibbels/Repetier-Firmware/blob/6c5ca6c2ed42ebc1ce3c8b2361e6947076a3a880/Repetier/HAL.cpp#L837-L842) gibt es unmittelbar vor der langsamen Z-Korrektur zwei zusätzliche Möglichkeiten, anstehende Interrupts zu bedienen. Es läuft dabei kein aktives Warteschlangensegment. Der direkte Bewegungspfad ist bereits getrennt, TOP steht fest, Timer1 bleibt gegen Wiedereintritt gesperrt und es ist kein Schrittpuls offen. Die vier Instruktionen `sei / nop / nop / cli` kosten acht Byte Flash je Board und kein statisches SRAM.

Heizperioden, Heizgrenzen, Extrudertakt, Nachschubregel von 8 ms, Hostkredit 127 und die Bewegungsplanung bleiben erhalten. Es gibt keine Annahme einer neuen hardwareseitigen Abschaltung am Heizbett. Die Änderung verkürzt eine ungünstige Empfangslücke. Sie erhöht weder den programmierten Vorschub noch die Schrittfrequenz.

### Empfang nach einer Pause

Einem beheizten Lauf mit 32 oder 64 G1 folgt eine weitere reguläre, nummerierte Binary-V2-Zeile. Maximal 126 Bytes sind gleichzeitig ausstehend. Die strenge Prüfung verlangt für jedes Byte mit zwei Nachfolgern einen abgeschlossenen UDR-Zugriff vor dem dritten Zeichenabschluss. Ein Zeichen dauert 640 Takte. Das ist schärfer als die reine Prüfung auf ein gesetztes Überlaufbit. Der betrachtete Abschnitt endet beim letzten ACK.

| X44 mit 65 Befehlen, erstes neues Zeichen bei Takt 7.581.717 | Vorher | Mit #297 |
|---|---:|---:|
| Reserve am betroffenen Byte in Takten | −136 | +1.247 |
| Verhalten | Ein Zeichen fehlt | Alle 1.170 Bytes gelesen |
| Kleinste Reserve im gesamten korrigierten Lauf | – | +562 |

Alle sechs Zeitpunkte aus der Ausgangsmessung und acht weitere bestanden die Prüfung. Für die neuen Startzeiten wurden die längsten geeigneten Lücken nach einer Bestätigung gewählt. Von 17 Ausführungen sind 14 Kombinationen aus Board, Befehlszahl und Zeitpunkt verschieden. Bei Gleichstand der simulierten Ereignisse wurden beide Reihenfolgen berücksichtigt. Die knappste Reserve beträgt **92 Takte bzw. 5,75 µs** beim RF2000v2 mit 33 G1 und Zeichenabschluss bei Takt 6.258.575. Andere Startphasen oder beliebig lange Folgen sind dadurch nicht abgedeckt.

Beim ersten [Vergleich](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49875462025) scheiterten zwei Prüfungen an der zusätzlichen Annahme, dass das bisher schlechteste Zeichen das Minimum bleiben müsste. Der [zweite Vergleich](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49876125687) prüft positive Reserve für alle vollständigen Dreiergruppen und wiederholt die alten Fälle. Der neue Gesamtvergleich bindet alle Fälle an das tatsächliche Push-Archiv.

### Gemeinsame Belastung bei 16 MHz

Die 42 regulären Läufe umfassen 25 beheizte Bewegungs- und Bedienfälle, acht Leitungstests und neun Fahrten mit dynamisch abnehmender Z-Korrektur in der zweiten Schicht. Beim RF2000v2 mit 64 Befehlen fallen zwei TX-Reihenfolgen an. Die Wiederholungen mit zusätzlichem G1 sind separat gezählt. Keine erforderliche Überlauf- oder PWM-Bedienung ging in diesen Messfenstern verloren oder fiel mit einer weiteren zusammen.

| Board | Empfangene Bytes | Überläufe Timer0 | Max. bis Bestätigung | PWM-Ereignisse | Max. bis OCR0B | Max. bis UDR | Min. FIFO-Reserve | Stackspitze in Byte |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| RF1000 | 9.040 | 4.628 | 1.128 | 18.526 | 679 | 977 | 303 | 699 |
| RF2000 | 9.040 | 4.629 | 1.018 | 18.525 | 720 | 972 | 363 | 718 |
| RF2000v2 | 10.192 | 5.361 | 1.188 | 21.453 | 701 | 1.115 | 165 | 711 |
| RF2000-X44 | 9.240 | 4.856 | 959 | 19.437 | 735 | 1.027 | 253 | 714 |

Alle Zeitspalten in CPU-Takten. Insgesamt 37.512 Bytes, 19.474 Überläufe und 77.941 PWM-Ereignisse. Längste beobachtete durchgehende Interruptsperre 675 Takte, längster Timer1-Aufruf einschließlich Unterbrechungen 5.553. Phasenabhängige Ersetzungen von ADC-Proben wurden einzeln geprüft. Die Anzahl kann sich durch die Verschiebung ändern.

Die neun Fahrten der zweiten Schicht liefern jeweils 116 Netto-E-Schritte (112 + 4) ohne Endrückstand. Zwischen veröffentlichtem Ziel und simulierten Impulsen liegen höchstens sechs E- und fünf Z-Schritte. Die längste zusammenhängende Abweichung beträgt bei E 24.083 Takte und bei Z 196.401 Takte. Die gepaarten flachen und geneigten Strecken haben dieselben E-Richtungsfolgen und paarweise dieselbe Spitze des E-Rückstands. Die mechanische Druckqualität ist daraus nicht ableitbar.

Im Vergleich zu #2929 bleiben alle 264 Z-Ergebnisse samt Laufzeiten und die erfassten E-Rückstände und Rückstandsdauern in 136 Bewegungsketten erhalten. Im seriellen Prüfmodell ist die gesamte Warteschlange vorbereitet und Interrupts können einander nicht unterbrechen. In drei von 72 Fällen steigt die Antwortzeit auf den Extruder-Timervergleich um vier Takte. Der Höchstwert von 20.122 Takten in diesem Modell ohne Verschachtelung bleibt gleich. Die nachfolgende Rechnung für eine mögliche Unterbrechung des Timer1 hat andere Voraussetzungen. Bei 32 verschachtelten Fällen sinkt die Spitze von 439 auf 336, bei 32 stabilen Fällen bleibt sie 476. RX und UDRE benötigen weiterhin höchstens 82 bzw. 84 eigene Takte.

**Durchsatz.** Der reine Leitungstest enthält je 1.600 Kommentar- und 128 Befehlsbytes. Die neun G1-Fahrten erreichen bei angebotenen 20.000 B/s mit Kredit bis zum letzten ACK 4.820,73 bis 5.294,12 B/s. Bei 64 G1 zu je 18 Bytes stehen für 20.000 B/s 921.600 Takte zur Verfügung. Schon die G1-Ausführung ohne Interrupts benötigt 1.901.311 bis 1.920.532 Takte. Davon entfallen 584.183 bis 585.339 auf die unmittelbare Arbeit von `prepareCheckedMove`, 292.800 bis 295.254 auf `updateLookahead` und 139.979 bis 141.979 auf `extendLookahead`. Der Displayanteil beträgt über die neun Fenster 0,134 bis 0,147 %, der Tastendienst 0,113 bis 0,120 %. Die Bewegungsplanung hat damit bei einer späteren Durchsatzoptimierung Vorrang. Eine Änderung der Anzeige oder der exakten Periodenrechnung ist derzeit nicht begründet.

### Speicher und bedingte Reaktionszeiten

| Board | Flash in Byte | Bis 0x3e000 frei | Statisches SRAM | Vordergrund | IRQ zusätzlich | Bedingte Reserve |
|---|---:|---:|---:|---:|---:|---:|
| RF1000 | 245.374 | 8.578 | 5.591 | 1.672 | 143 | 786 |
| RF2000 | 252.258 | 1.694 | 5.723 | 1.686 | 144 | 639 |
| RF2000v2 | 252.218 | 1.734 | 5.743 | 1.686 | 144 | 619 |
| RF2000-X44 | 247.188 | 6.764 | 5.591 | 1.684 | 144 | 773 |

Die Rechnung bezieht sich auf 8.192 Byte SRAM einschließlich .noinit. Der neu durchlaufene Aufrufgraph umfasst beide Zweige der Interruptpfade und die Verschachtelung Timer1 plus PWM. Die geprüften Aufrufbedingungen, die begrenzte LCD-Rekursion, gültige ABI, Objekte und Zeiger und die fehlende dynamische Allokation sind Voraussetzungen. Die Stackspitzen der Fahrten werden separat erfasst.

| Board | Timer1 eigene Sperrzeit vorher → jetzt | E bis Neusetzen oder Abschalten vorher → jetzt | Überlauf bis Bestätigung | PWM bis OCR0B | PWM getrennter Fall | Lease-Reaktion |
|---|---:|---:|---:|---:|---:|---:|
| RF1000 | 1.765 → 1.657 | 3.906 → 4.774 | 7.614 | 3.620 | 3.391 | 22.423 |
| RF2000 und v2 | 1.767 → 1.659 | 4.483 → 5.357 | 8.216 | 3.925 | 3.692 | 23.275 |
| RF2000-X44 | 1.751 → 1.643 | 4.063 → 4.921 | 7.712 | 3.662 | 3.438 | 22.671 |

Alle Werte sind bedingte obere Grenzen in CPU-Takten. **Die eigene Sperrzeit von Timer1 sinkt um 108 Takte. Die konservative E-Grenze steigt.** Die zusätzliche Gelegenheit kann auch einem niederprioren Handler zugutekommen, dessen Restlaufzeit in die E-Rechnung eingeht. Beim RF2000 und v2 ergeben 9 Takte bis zur Aktivierung, 5.065 bis zur Auswahl und 283 zur Bedienung zusammen 5.357 Takte. Bis zur erneuten Gleichheit bei unverändertem OCR0A bleiben gegenüber 16.320 Takten damit 10.963. Das garantiert weder jeden gewünschten E-Abstand noch dauerhaften E-Durchsatz.

Die Rechnung setzt laufenden Betrieb bei 16 MHz, intakte Register und Objekte, ein sichtbar und freigegeben bleibendes Ziel, nur die geprüften Vektoren und ausschließlich den gegen Wiedereintritt geschützten Timer1 als unterbrechbaren Handler voraus. Reset-, End- und mechanische Sperrpfade sind gesondert zu behandeln.

- Für Timer0-Überlauf bis Bestätigung gilt strikt unter 16.384 bei höchstens zwei Timer1-, einem E- und einem PWM-Aufruf sowie höchstens einem zuvor angenommenen niederprioren IRQ. Bereits laufende und verschachtelte Aufrufe zählen mit.
- Bei zwei Timer1-, fünf E- und vier PWM-Aufrufen ergibt die breitere Rechnung beim RF2000 und v2 höchstens 14.833 Takte. Für drei Timer1-, neun E- und sechs PWM-Aufrufe sind es 16.202, wenn zusätzlich die Mindestabstände der PWM-Teilaufgaben gelten. Bei vier Timer1-Aufrufen unter sonst gleichen Annahmen steigt das Rechenergebnis auf 18.667. Dann reicht die Rechnung zum Nachweis nicht aus. Daraus folgt kein beobachteter Überlaufverlust.
- Für PWM ab sichtbarem Flag gilt 4.032 bei höchstens einem Timer1 und einem E ohne schon laufende PWM. Die kleinste Reserve beträgt 107 Takte. Der getrennte Fall setzt genau Timer1-Ende, E außerhalb von Timer1 und neuen Timer1-Anfang voraus.
- Die Lease-Reaktion läuft ab Timer3-Gleichheit bis alle vorgesehenen Heizpins LOW sind. Vorausgesetzt sind unter anderem eine bis zum Abschalten gültige und sichtbare Ablaufbedingung, fortlaufende Timer, unveränderte Zuständigkeit für OCR0B und die Prüfung durch jeden neu eintretenden maßgeblichen Handler vor einer weiteren Freigabe. Die Zeitwerte sind weder Messungen am Bett noch eine elektrische Abschaltgarantie.
- Die Vergleichsrechnung zu E, der Zeitbedarf der Heizfreigabe und die Empfangsprüfungen decken jeweils eigene Bedingungen ab. Ihre Maxima sind kein gemeinsamer Beweis für jede erreichbare Folge.

Der RF1000-Prüfer berücksichtigt seit [32ced37f](https://github.com/Nibbels/Repetier-Firmware/commit/32ced37ffaa8804e2e7c1078564237e270f1f234) auch das kurze BREQ. Das andere Layout bleibt BRNE mit anschließendem RJMP. Die bedingte Entscheidung muss allen HIGH-Ausgaben vorausgehen und der abgelehnte Zweig darf keine erreichen. Die Prüferänderung allein ließ die 20 und zwölf Firmwaredateien der beiden Builds gegenüber #2929 und #1365 identisch. [#2930](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49849664729) und [#1366](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49849664806) bestanden jeweils im zweiten Versuch, [#1886](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49849664875) im ersten.

Auf dem Stand von #297 werden acht fehlerhafte Verzweigungen zurückgewiesen. Die Pfade zur Freigabe benötigen 661/829/829/719 Takte, zu WDI jeweils 41 und bis zum letzten PWM-HIGH 189/227/227/176. Die Grenze bleibt 1.024. Je Board sind 200 Quelldateien, 86 FastIO-Pins, sechs geschützte Aufrufstellen, 115 direkte und zwei frühe Schreibstellen sowie drei Endkontexte geprüft. Die erneut berechneten C27- und C28-Ergebnisse entsprechen den unten dokumentierten Zahlen einschließlich aller 65.536 Teiler je Bild, des übersetzten Wurzeltests und der 14 Einzelprofile. Die Kurzmeldung des Prüfskripts zählt die beiden Richtungen einzeln. Die sieben Ergebniszeilen je Bild sind sieben Beschleunigungs- und Bremsprofilpaare.

### Prüfauftrag nach Punkt 4

Der folgende Auftrag beschreibt den Stand vor der [Prüfung von Punkt 5](Task0032-point5.md). Der [Serverversuch mit 1.4.18](Task0032-server-host.md) und die [Prüfung der Bestandteile](Task0039-distribution.md) sind inzwischen dokumentiert.

1. **E und Bewegungsplanung.** Zulässige Ankunftsfolgen, bedienbare E-Last, Rückstand und Toleranzen über längere und wechselnde Geometrien begründen. Am gemessenen Maximum lässt sich keine allgemeine mechanische Toleranz ablesen. Die Domänen, Gruppierung und Nachschubentscheidungen in [Task0032, E und F](Task0032.md) bleiben maßgeblich.
2. **Echtzeit.** Nachweisen, wann die für die obigen Grenzen angenommenen Aufrufzahlen tatsächlich eingehalten werden. Weitere Phasen, bereits anstehende Ereignisse, Empfang und Wiederanlauf unter Last sowie repräsentative 20.000 B/s sind offen. Die [reale Serverhistorie](Task0032-rx-recovery.md) mit Repetier-Server 1.4.18 bleibt separat zu prüfen.
3. **Freigabe.** Den P0-Nachweis für die tatsächlichen Quellen, indirekten Zugriffe, Aufrufbedingungen, Objektlebensdauern, ABI und die zeitlichen Voraussetzungen erneuern und unabhängig prüfen. Die Diagnose zum Freigabepfad ist positiv. Das formale Softwareergebnis und das Gesamtergebnis bleiben negativ.
4. **Übergabe.** Für [Task0039](Task0039.md) Herkunft, Lizenzhinweise und Verteilungspflichten abschließen. Für [Task0044](Task0044.md) die Bewegungs- und Durchsatzgrenzen mittragen. Historische Kandidaten erst nach Prüfung der verbliebenen Nutzer und Erhalt ihrer Regressionstests aussondern. Keine Ableitung einer Gerätefreigabe aus der Simulation.

### Belege zum integrierten Stand

PR-Kopf `5699bf82286ef904fca9711b3ab572d810a54ba8`, geprüfter Merge `8bd562a35a52b377ab70505ecf1fa2423234d828`. [#2934](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49867709789), [#1370](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49867709781) und [#1890](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49867710125) bestanden. Der integrierte Commit `6c5ca6c2ed42ebc1ce3c8b2361e6947076a3a880` hat denselben Git-Baum `a165b0a93cb21cb8734be6f873ab10d7ab650b9b`. Seine Push-Läufe [#2935](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49877778311) / [#1371](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49877778246) / [#1891](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49877778523) bestanden. Der anschließende Dokumentationscommit ändert nur die Aufgabenbeschreibungen und die hier aufgeführten Nachweise. Für ihn wird kein erneuter Firmwarebuild beansprucht.

Der [gemeinsame Nachlauf](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49884966025) verwendet die beiden unten genannten Push-Archive. [Workflow mit Prüfsummen, Skripten und vollständigen Aufrufen](https://github.com/Nibbels/Repetier-Firmware/blob/a5527bfc9d53f5dca548de7a2679d40293f633ce/.github/workflows/task0032-joint-closeout.yml). Zur Wiederholung die dort fixierten ZIP-Dateien verwenden. Für die Quellenprüfung den integrierten Commit auschecken. Die Diagnoseskripte stammen aus dem angegebenen Task-Zweig. Die historischen Skripte bekommen beim Aufruf nur die neuen Archiv- und Commit-Kennungen. Die gesonderte Prüfung `grant_idle.py` verlangt jetzt auch beim RF1000 eine bestätigte Diagnose.

Alle 20 Canonical- und zwölf Native-Dateien stimmen mit ihrem jeweiligen PR-Build überein, ebenso die vier jeweiligen .text- und .data-Abschnitte, Z-, Bewegungs-, Advance- und UART-Vergleiche. ZIP-Dateien und Maps unterscheiden sich zwischen PR und Push. Die Hashwerte der jeweiligen Eingaben wurden separat geprüft. Der Vergleich zwischen Canonical und Native ordnet 553/636/555/620 geänderte Bytes vollständig zu. Kein Arduino-Core-Objekt wird eingezogen. Vier CMake-Berichte, vier native Eingabeprüfungen, acht Maps, sechs Negativfälle und 393.216 Zeitstichproben über 36 Paare wurden geprüft. Jeweils 23 bzw. 39 Takte bis zur Watchdog-Deaktivierung bei Anwendungs- bzw. Wiederherstellungseinstieg, 128/151/151/149 Takte vom Hauptprogramm bis zur ersten Freigabe.

- Canonical #2935, Versuch 1, [Job 153704886817](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49877778311/job/153704886817), Artefakt 17040371434, 87.063.242 Byte. [Rücklesen bestätigt](https://github.com/Nibbels/RFx000-Evidence-Access/actions/runs/49884983751). Pfad `Repetier-Firmware-Archive/new-evidence/Task0032/main-2935-6c5ca6c2-artifact-17040371434.zip`. SHA-256 `a7d6488d5dd2bdac00bffd73adefd21d5c228613525b31022f20a1b4dd65d400`.
- Native #1371, Versuch 1, [Job 153704886798](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49877778246/job/153704886798), Artefakt 17039644097, 31.285.704 Byte. [Rücklesen bestätigt](https://github.com/Nibbels/RFx000-Evidence-Access/actions/runs/49885117568). Pfad `Repetier-Firmware-Archive/new-evidence/Task0032/native-1371-6c5ca6c2-artifact-17039644097.zip`. SHA-256 `f883b12283c7a83d2e4e6a93d20972f39a61fa66dd83712382adb342f207e184`.

Die einzelnen Bild- und Map-Prüfsummen stehen je Archiv in `summary.json` unter `targets` im jeweiligen Board-Eintrag. Der Paarvergleich verlangt die SHA-256 der tatsächlich bezogenen Canonical-ZIP im nativen Bericht `build-comparison.json`.

| Board | SHA-256 des Canonical-ELF | SHA-256 des Native-ELF |
|---|---|---|
| RF1000 | `1a27136d073f91768b38bfb38da45b01352e66243b061a04dd127dd01cfe3fac` | `e5307252b0f267ff1081fd0b0eb7cbc74608a556ee36e249495fe7e385572e1b` |
| RF2000 | `bdf5da241855e3c753f9a85553d0c17367e41534e58f35578a6963ab1dc024ad` | `3134f77181b46fd3224275e5fe5cd02e4716b625a4191720836e6fab7443a72f` |
| RF2000v2 | `8bcb7a94f56a8be5c8ba8c3f3e43106ef2008ff26c8f2716055532a2167e1035` | `12f98695c59016cdf1bd90fb11647e7c2c49244f26803ce4787133e4b304994a` |
| RF2000-X44 | `26b49dcf964589a19848b8f070c5348be8ec7dde934676bc846ac25de0422085` | `4426648c46bf9bdfa736e5990a5c17a2306d2fdced885bd7069eb7657e1976ca` |

---

## Historischer Vergleich vor #297 · #2929 und #1365

**Alle folgenden Abschnitte bis zum Dateiende beschreiben die Ausgangsbilder.** Der darin beschriebene Empfangsfehler war der Anlass für die oben geprüfte Korrektur.

Die regulären Messreihen und die Prüfung auf ungünstige Empfangszeitpunkte beantworten verschiedene Fragen. Im X44-Modell verliert die Referenz bei einem gültigen G1 nach einer Sendepause ein Byte, obwohl der Host höchstens 126 von 127 Bytes belegt. Ein grüner Test für diesen Gegenbeleg bestätigt seine Reproduktion. Der Test gibt die Firmware nicht frei.

Die folgenden Messungen gehören zu [5d4b3a18](https://github.com/Nibbels/Repetier-Firmware/commit/5d4b3a188efc128fde2696e277eb536787b5f308), Canonical #2929 und Native #1365, beide Versuch 2. Die [Quellen, Archivprüfsummen und Laufdaten](Task0032-handoff-panel.md) gelten für die unveränderten vier Ausgangsbilder. Alle Zeiten sind CPU-Takte bei 16 MHz, sofern keine andere Einheit dasteht. Die Ergebnisse stammen aus AVR-Simulationen und binärer Analyse. Es gab keinen Gerätetest.

### Übergang von der letzten Bewegung in den Leerlauf

Im beheizten X44-Lauf endet Segment 64 bei 7.581.741. Eine weitere reguläre, nummerierte Binary-V2-Zeile kommt nach einer festen Sendepause. Der erste Zeichenabschluss liegt kurz vor dem Ende der Bewegung. Das Hostlimit bleibt 127. In dem betroffenen Abschnitt folgen das Ende von Timer1, der Extruder, der nächste Timer1 und darin die PWM aufeinander. 871 eigene Takte von Timer1, 231 Extruder-, 276 PWM- und sechs Vordergrundtakte ergeben 1.384 Takte zwischen zwei möglichen RX-Eintritten. Bis zum vollständigen Lesen von UDR kommen 33 Takte hinzu.

| Board | G1 gesamt | Erstes Zeichen vollständig | Reserve in der Zwei-Byte-Prüfung | Ergebnis im Modell |
|---|---:|---:|---:|---|
| X44 | 65 | 7.581.717 | −136 | Drittes Zeichen fehlt, Überlauf wird mit dem Wert 8 (DOR) gemeldet |
| X44 | 65 | 7.581.829 | −24 | Gleichzeitiger Start vor Freigabe, Überlauf |
| X44 | 65 | 7.581.830 | −23 | 23 Takte im Schieberegister, ein Takt bis zum nächsten Start |
| X44 | 65 | 7.581.853 | 0 | Kein Verlust, strenge Prüfung verlangt positive Reserve |
| X44 | 65 | 7.581.854 | 1 | Alle 1.170 Bytes gelesen, strenge Prüfung bestanden |
| RF2000 | 33 | 8.519.679 | −8 | Alle 594 Bytes gelesen, 8 Takte im Schieberegister |

Maßgeblich ist die Zeit vom Ende des ersten Zeichens bis zum Lesen relativ zu zwei weiteren Zeichenzeiten von je 640 Takten. Die Simulation setzt die Vollständigkeit 616 Takte nach erkanntem Start an und verarbeitet gleichzeitige Peripherieereignisse zuerst. Die exakten Grenzwerte hängen von Abtastung und Busreihenfolge ab. Die Prüfung endet beim letzten ACK oder beim gesetzten Fehlerbit. Die anschließende [Wiederholung](Task0032-rx-recovery.md) und die physische Fertigstellung der zusätzlichen Zeile sind damit nicht geprüft.

Die [Zeitmessung](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49854386249) zählt die tatsächlich möglichen RX-Eintritte einschließlich der Pflichtinstruktionen nach SEI und RETI. Der Abstand allein belegt keinen Ausfall. Die [sechs unabhängigen Übertragungen](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49855288552) führen den zusätzlichen Befehl über die simulierte Leitung zu. Der letzte Test bleibt bei jeder Änderung zusätzlich mit den neu gemessenen ungünstigsten Pausen zu prüfen.

### 41 reguläre Fahrten

25 beheizte Läufe aus [Punkt 3](Task0032-active-load.md), acht separate Leitungstests und acht neue beheizte Fahrten während des Ausblendens der Bettkorrektur. Die sechs Versuche aus dem vorigen Abschnitt sind getrennt. Das erste Prüfprogramm hat [33 Fahrten](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49850444700) und das zweite [acht Fahrten](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49852652470) auf GitHub ausgeführt. Lokale und entfernte Kennzahlen stimmen überein.

| Board | Läufe | Überläufe Timer0 | Max. bis Bestätigung | PWM-Anzahl | Max. bis OCR0B | Max. bis UDR | Kleinste FIFO-Reserve | Größter beobachteter Stack in Byte |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| RF1000 | 10 | 4.627 | 1.126 | 18.521 | 750 | 979 | 301 | 697 |
| RF2000 | 10 | 4.629 | 1.173 | 18.525 | 720 | 1.183 | 97 | 711 |
| RF2000v2 | 10 | 4.628 | 1.157 | 18.521 | 686 | 1.115 | 165 | 720 |
| RF2000-X44 | 11 | 4.856 | 1.165 | 19.436 | 729 | 834 | 446 | 714 |

18.740 Überläufe und 75.003 PWM-Ereignisse ohne Zusammenfallen gleichartiger Flags. 36.360 gelesene Bytes. Absichtlich maskierte COMPA-Treffer bei ruhendem Extruder werden getrennt behandelt. Timer1 maximal 4.207 eigene und 5.553 inklusive verschachtelter Takte. Maximal belegte Zeit in gleitenden Fenstern von 640, 4.096, 16.384 und 160.000 Takten beträgt 640, 4.096, 12.809 und 109.651. Zählung mit angeschnittenen Intervallen, ohne doppelte Anrechnung verschachtelter Arbeit. Längste beobachtete durchgehende I-Sperre 733. Die engste reguläre Lücke entsteht am RF2000 durch 266 Takte Timer1, 564 PWM, 240 Extruder, 80 Überlauf und 33 bis UDR.

#### Bewegung und Extrusion

Zwei deklarierte bestätigte Schichthöhen von 600 und 1.000 Z-Schritten, 40 Schritte Relief, Ausblendspanne 800. Die zweite Schicht liegt genau in der Mitte. Gemessen wurden 32 und 64 Befehle je Board mit Advance und aktiver Heizfreigabe. Die unabhängige Ganzzahlrechnung prüft jeden veröffentlichten Z-Sollwert, die zugehörige ECMP-Quote, den Übertrag und die STEP-Richtung. Jeder Lauf liefert 112 Basisschritte und genau vier zusätzliche E-Schritte, netto 116. Der Rest unter einem ganzen Schritt bleibt entsprechend der Festkommarechnung erhalten. Advance und ganze ausstehende E-Schritte enden bei null.

Der Vergleich des jeweils veröffentlichten Ziels mit den tatsächlichen simulierten STEP-Flanken ergibt bis sechs Schritte Differenz bei E und fünf bei Z. Längste zusammenhängende Abweichung 24.089 Takte bei E (1,506 ms) und 196.724 bei Z (12,295 ms). Das ist die Dauer bis zur erneuten Deckung beider Positionen, keine Zuordnung eines Alters zu einem einzelnen Materialpunkt. Mechanische Toleranz, Schichtwechsel, Umkehr, DigitFlow und alle Kombinationen der zulässigen Geometrie bleiben gesonderte Aufgaben.

#### Durchsatz und Display

Die acht Leitungstests mit 20.000 B/s enthalten je 1.600 Kommentar- und 128 Befehlsbytes. Die acht neuen G1-Fahrten bieten ebenfalls 20.000 B/s an und erreichen mit Hostkredit 4.818–5.294 B/s bis zum letzten ACK. Im Fenster vom ersten Sendestart bis zum letzten empfangenen ACK belegt die G1-Ausführung 49,87–54,61 %, die Interrupts 26,57–32,28 %, der Displaydienst 0,134–0,147 % und der Tastendienst 0,113–0,120 %. Erfasst wird eine anfangs anstehende vierzeilige Statusseite. Die Anteile gelten für diese Fenster.

Bei 64 Befehlen mit je 18 Bytes stehen für 20.000 B/s insgesamt 921.600 Takte zur Verfügung. Die G1-Ausführung allein belegt in diesen Fenstern 1.901.213–1.921.643 Takte ohne Interrupts. Davon entfallen 584.183–585.339 auf die unmittelbare Arbeit von prepareCheckedMove, 292.800–295.821 auf updateLookahead und 139.979–141.925 auf extendLookahead. Die Teilzeiten sind disjunkt. waitForFreeLine belegt nur 2.432 Takte. Die Warteschlange erreicht 31–35 Einträge. Damit ist eine spätere Prüfung der Bewegungsplanung sinnvoller als eine Kürzung der Anzeige. Die Messung liefert keine allgemeine Leistungsgrenze.

### Bedingte Zeit- und Speichergrenzen

| Board | Flash in Byte | Bis 0x3e000 frei | Statisches SRAM | Vordergrund | IRQ zusätzlich | Bedingte Reserve |
|---|---:|---:|---:|---:|---:|---:|
| RF1000 | 245.366 | 8.586 | 5.591 | 1.672 | 143 | 786 |
| RF2000 | 252.250 | 1.702 | 5.723 | 1.686 | 144 | 639 |
| RF2000v2 | 252.210 | 1.742 | 5.743 | 1.686 | 144 | 619 |
| RF2000-X44 | 247.180 | 6.772 | 5.591 | 1.684 | 144 | 773 |

8.192 Byte SRAM einschließlich .noinit. Getrennter Kontrollflussdurchlauf beider Verzweigungen der IRQs, stärkste Kombination Timer1 plus PWM. Vordergrund ohne zusätzliche Ausschlüsse aufgrund angenommener Lebenszeiten. Die Prüfer setzen die geprüften Aufrufwächter, begrenzte LCD-Rekursion, gültige ABI, Objekte und Zeiger sowie fehlende dynamische Allokation voraus. Die größten gemessenen Stackstände sind keine garantierten Obergrenzen.

| Board | Überlauf bis Bestätigung | PWM bis OCR0B | Sonderfall PWM | Erstes RX mit laufendem TX | Erstes RX mit laufendem Timer3 |
|---|---:|---:|---:|---:|---:|
| RF1000 | 7.612 | 3.617 | 3.499 | 1.007 | 1.033 |
| RF2000 und v2 | 8.214 | 3.922 | 3.800 | 1.209 | 1.239 |
| RF2000-X44 | 7.710 | 3.659 | 3.546 | 996 | 1.017 |

Überlaufgrenze streng unter 16.384 bei höchstens zwei beteiligten Timer1-Aufrufen, einem E- und einem PWM-Aufruf sowie höchstens einem schon angenommenen niederprioren IRQ. PWM-Grenze 4.032 ab sichtbarem Flag mit höchstens einem Timer1- und einem E-Aufruf und ohne vorher laufende PWM. Der getrennte Sonderfall verlangt exakt Timer1-Ende, E außerhalb von Timer1 und neuen Timer1-Anfang. RX ab erstem sichtbaren Empfang ohne voriges Byte und ohne zusätzliche Timer1-, E-, PWM- oder Überlaufbedienung. Ein vorher angewählter TX oder Timer3 ist jeweils enthalten. Die knappen 41 Takte der letzten Spalte gelten nur in diesem Fall. Für die Mischlast gelten diese RX-Voraussetzungen gerade nicht. Das allgemeine Ankunftsmodell bleibt offen.

### Schutzfunktionen und Mathematik

Die [ergänzende Prüfung](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49851689736) behandelt je Board 200 Quelldateien, 86 FastIO-Pins, sechs geschützte Aufrufstellen, die LCD-Rekursion, 115 direkte Schreibstellen der erfassten Systemregister und zwei zusätzliche frühe Watchdog-Schreibstellen. Die Masken für Timer2 und Timer4 werden im geradlinigen Startpfad mit null beschrieben. Drei Endkontexte führen in die gleichen zwei Endstellen. Vom Eintritt in den Reset-Zweig bis zu allen inaktiven Heizausgängen vergehen 29/31/31/24 Takte in Tabellenreihenfolge. Das ist keine Zeit ab Fehlerentstehung.

Der veraltete RF1000-Prüfer erkannte die kurze BREQ-Form vor dem PWM-Ausgang nicht. [Die Gegenprüfung](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49849428479) erkennt beide zulässigen Formen und weist acht falsche Sprünge ab. Für die Freigabe ergeben sich 661/829/829/719 Takte, für WDI jeweils 41 und bis zum letzten PWM-HIGH 189/227/227/176. Die Schutzgrenze bleibt 1.024. Der alte P0-Nachweis setzt andere Quellen, Eigentümer, Start- und Sprungtabellen, Terminalkontexte und Zeitwerte voraus. Die neue Diagnose ersetzt keine formale Freigabe. Indirekte Zugriffe, Lebensdauern, Gesamtdurchsatz und unabhängige Abnahme bleiben offen.

C27 umfasst pro Bild alle 65.536 Teiler einschließlich ABI-Prüfung. Minimum, Median und Maximum in Takten ergeben für 0–511 den Bereich 47/656/674, für 512–8.191 den Bereich 87/131/136 und ab 8.192 den Bereich 78/83/86. Stack 10/7/7 Byte. C28 umfasst je Bild 7.487 schnelle und 701 weitere verknüpfte Prüfungen. Die gesonderte Übersetzung der übereinstimmenden AVR-Instruktionen auf den Host erfüllt die ganzzahlige Wurzelbedingung für alle 2.147.483.648 nichtnegativen int32-Eingaben. Schnellpfad 152–185 Takte, Rückfall 292–325. Pro Richtung ergeben sieben synthetische Profile je Bild mit insgesamt 8.884 Schritten 732.068 Perioden- und 1.517.929 Wurzeltakte. Die Spitzen betragen 972 aufwärts und 960 abwärts. Aufrufer und Interrupts sind hier ausgeklammert.

### Native AVR und Archiv

Der Paarvergleich prüft 20 Canonical- und zwölf native Bilddateien, acht Maps, vier Eingabeprotokolle und vier CMake-Berichte. In allen vier Builds sind die Unterschiede aufgelöst. Die native Anwendung zieht keine Arduino-Core-Objektdatei ein. Die 393.216 Taktstichproben über 36 Paare und die sechs negativen Vergleichsfälle bestanden. Der Bericht weist null verpackte Lizenzhinweise aus. Die Prüfung der Quellen und Verteilungspflichten bleibt separat offen.

Für den reproduzierbaren Paarvergleich benötigt das archivierte #2929 genau den nativen Versuch 2 von [#1365](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49801358654), Job 153508857344, Artefakt 17013385393. [Übertragung mit bestätigtem Rücklesen](https://github.com/Nibbels/RFx000-Evidence-Access/actions/runs/49852964165), 31.284.482 Byte, SHA-256 `8f9a99b1d83689f4b1278eba11e51cec8ff1de9f974a1fa0c4f1573a07a49443`, Pfad `Repetier-Firmware-Archive/new-evidence/Task0032/native-1365-5d4b3a18-artifact-17013385393.zip`. Die Archivierung der unveränderten Canonical-Datei wurde nicht wiederholt.

### Reproduktion

Die Aufrufe einschließlich der benötigten Eingabedateien stehen in den jeweiligen Versionen des Aufgaben-Workflows. Jeweils die angegebene Version mit dem passenden Archiv verwenden.

- [Interruptfenster, Stack, Mathematik und Buildvergleich](https://github.com/Nibbels/Repetier-Firmware/blob/5752fe8ddf7eaea55b2853a041cba443e26ebd8a/.github/workflows/task0032-joint-closeout.yml)
- [Register, Aufrufschutz und unterbrochener Vordergrund](https://github.com/Nibbels/Repetier-Firmware/blob/c20c5740f174651a95b3fb7749c7dc07f08e46ad/.github/workflows/task0032-joint-closeout.yml)
- [Beheizte zweite Schicht](https://github.com/Nibbels/Repetier-Firmware/blob/050c8fce6fac5c063c199a85cf83b606ed6f3302/.github/workflows/task0032-joint-closeout.yml)
- [RX-Gelegenheiten und disjunkte Kosten](https://github.com/Nibbels/Repetier-Firmware/blob/ded664a52efab01cb07d80ab1c187164f8c3d4b4/.github/workflows/task0032-joint-closeout.yml)
- [Später G1 mit benachbarten Phasen](https://github.com/Nibbels/Repetier-Firmware/blob/6ed11f6a7e3ee2fef1a8a5855bc97be5bdfcd788/.github/workflows/task0032-joint-closeout.yml)
