# Task0032 · Gemeinsame Prüfung mit Task0039 und Task0044

## Entscheidung

Der Druckkern bleibt ein Entwicklungsstand. Die regulären Messreihen und die Prüfung auf ungünstige Empfangszeitpunkte beantworten verschiedene Fragen. Im X44-Modell verliert die Referenz bei einem gültigen G1 nach einer Sendepause ein Byte, obwohl der Host höchstens 126 von 127 Bytes belegt. Ein grüner Test für diesen Gegenbeleg bestätigt seine Reproduktion. Der Test gibt die Firmware nicht frei.

Die folgenden Messungen gehören zu [5d4b3a18](https://github.com/Nibbels/Repetier-Firmware/commit/5d4b3a188efc128fde2696e277eb536787b5f308), Canonical #2929 und Native #1365, beide Versuch 2. Die [Quellen, Archivprüfsummen und Laufdaten](Task0032-handoff-panel.md) gelten für die unveränderten vier Ausgangsbilder. Alle Zeiten sind CPU-Takte bei 16 MHz, sofern keine andere Einheit dasteht. Die Ergebnisse stammen aus AVR-Simulationen und binärer Analyse. Es gab keinen Gerätetest.

## Übergang von der letzten Bewegung in den Leerlauf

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

## 41 reguläre Fahrten

25 beheizte Läufe aus [Punkt 3](Task0032-active-load.md), acht separate Leitungstests und acht neue beheizte Fahrten während des Ausblendens der Bettkorrektur. Die sechs Versuche aus dem vorigen Abschnitt sind getrennt. Das erste Prüfprogramm hat [33 Fahrten](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49850444700) und das zweite [acht Fahrten](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49852652470) auf GitHub ausgeführt. Lokale und entfernte Kennzahlen stimmen überein.

| Board | Läufe | Überläufe Timer0 | Max. bis Bestätigung | PWM-Anzahl | Max. bis OCR0B | Max. bis UDR | Kleinste FIFO-Reserve | Größter beobachteter Stack in Byte |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| RF1000 | 10 | 4.627 | 1.126 | 18.521 | 750 | 979 | 301 | 697 |
| RF2000 | 10 | 4.629 | 1.173 | 18.525 | 720 | 1.183 | 97 | 711 |
| RF2000v2 | 10 | 4.628 | 1.157 | 18.521 | 686 | 1.115 | 165 | 720 |
| RF2000-X44 | 11 | 4.856 | 1.165 | 19.436 | 729 | 834 | 446 | 714 |

18.740 Überläufe und 75.003 PWM-Ereignisse ohne Zusammenfallen gleichartiger Flags. 36.360 gelesene Bytes. Absichtlich maskierte COMPA-Treffer bei ruhendem Extruder werden getrennt behandelt. Timer1 maximal 4.207 eigene und 5.553 inklusive verschachtelter Takte. Maximal belegte Zeit in gleitenden Fenstern von 640, 4.096, 16.384 und 160.000 Takten beträgt 640, 4.096, 12.809 und 109.651. Zählung mit angeschnittenen Intervallen, ohne doppelte Anrechnung verschachtelter Arbeit. Längste beobachtete durchgehende I-Sperre 733. Die engste reguläre Lücke entsteht am RF2000 durch 266 Takte Timer1, 564 PWM, 240 Extruder, 80 Überlauf und 33 bis UDR.

### Bewegung und Extrusion

Zwei deklarierte bestätigte Schichthöhen von 600 und 1.000 Z-Schritten, 40 Schritte Relief, Ausblendspanne 800. Die zweite Schicht liegt genau in der Mitte. Gemessen wurden 32 und 64 Befehle je Board mit Advance und aktiver Heizfreigabe. Die unabhängige Ganzzahlrechnung prüft jeden veröffentlichten Z-Sollwert, die zugehörige ECMP-Quote, den Übertrag und die STEP-Richtung. Jeder Lauf liefert 112 Basisschritte und genau vier zusätzliche E-Schritte, netto 116. Der Rest unter einem ganzen Schritt bleibt entsprechend der Festkommarechnung erhalten. Advance und ganze ausstehende E-Schritte enden bei null.

Der Vergleich des jeweils veröffentlichten Ziels mit den tatsächlichen simulierten STEP-Flanken ergibt bis sechs Schritte Differenz bei E und fünf bei Z. Längste zusammenhängende Abweichung 24.089 Takte bei E (1,506 ms) und 196.724 bei Z (12,295 ms). Das ist die Dauer bis zur erneuten Deckung beider Positionen, keine Zuordnung eines Alters zu einem einzelnen Materialpunkt. Mechanische Toleranz, Schichtwechsel, Umkehr, DigitFlow und alle Kombinationen der zulässigen Geometrie bleiben gesonderte Aufgaben.

### Durchsatz und Display

Die acht Leitungstests mit 20.000 B/s enthalten je 1.600 Kommentar- und 128 Befehlsbytes. Die acht neuen G1-Fahrten bieten ebenfalls 20.000 B/s an und erreichen mit Hostkredit 4.818–5.294 B/s bis zum letzten ACK. Im Fenster vom ersten Sendestart bis zum letzten empfangenen ACK belegt die G1-Ausführung 49,87–54,61 %, die Interrupts 26,57–32,28 %, der Displaydienst 0,134–0,147 % und der Tastendienst 0,113–0,120 %. Erfasst wird eine anfangs anstehende vierzeilige Statusseite. Die Anteile gelten für diese Fenster.

Bei 64 Befehlen mit je 18 Bytes stehen für 20.000 B/s insgesamt 921.600 Takte zur Verfügung. Die G1-Ausführung allein belegt in diesen Fenstern 1.901.213–1.921.643 Takte ohne Interrupts. Davon entfallen 584.183–585.339 auf die unmittelbare Arbeit von prepareCheckedMove, 292.800–295.821 auf updateLookahead und 139.979–141.925 auf extendLookahead. Die Teilzeiten sind disjunkt. waitForFreeLine belegt nur 2.432 Takte. Die Warteschlange erreicht 31–35 Einträge. Damit ist eine spätere Prüfung der Bewegungsplanung sinnvoller als eine Kürzung der Anzeige. Die Messung liefert keine allgemeine Leistungsgrenze.

## Bedingte Zeit- und Speichergrenzen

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

## Schutzfunktionen und Mathematik

Die [ergänzende Prüfung](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49851689736) behandelt je Board 200 Quelldateien, 86 FastIO-Pins, sechs geschützte Aufrufstellen, die LCD-Rekursion, 115 direkte Schreibstellen der erfassten Systemregister und zwei zusätzliche frühe Watchdog-Schreibstellen. Die Masken für Timer2 und Timer4 werden im geradlinigen Startpfad mit null beschrieben. Drei Endkontexte führen in die gleichen zwei Endstellen. Vom Eintritt in den Reset-Zweig bis zu allen inaktiven Heizausgängen vergehen 29/31/31/24 Takte in Tabellenreihenfolge. Das ist keine Zeit ab Fehlerentstehung.

Der veraltete RF1000-Prüfer erkannte die kurze BREQ-Form vor dem PWM-Ausgang nicht. [Die Gegenprüfung](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49849428479) erkennt beide zulässigen Formen und weist acht falsche Sprünge ab. Für die Freigabe ergeben sich 661/829/829/719 Takte, für WDI jeweils 41 und bis zum letzten PWM-HIGH 189/227/227/176. Die Schutzgrenze bleibt 1.024. Der alte P0-Nachweis setzt andere Quellen, Eigentümer, Start- und Sprungtabellen, Terminalkontexte und Zeitwerte voraus. Die neue Diagnose ersetzt keine formale Freigabe. Indirekte Zugriffe, Lebensdauern, Gesamtdurchsatz und unabhängige Abnahme bleiben offen.

C27 umfasst pro Bild alle 65.536 Teiler einschließlich ABI-Prüfung. Minimum, Median und Maximum in Takten ergeben für 0–511 den Bereich 47/656/674, für 512–8.191 den Bereich 87/131/136 und ab 8.192 den Bereich 78/83/86. Stack 10/7/7 Byte. C28 umfasst je Bild 7.487 schnelle und 701 weitere verknüpfte Prüfungen. Die gesonderte Übersetzung der übereinstimmenden AVR-Instruktionen auf den Host erfüllt die ganzzahlige Wurzelbedingung für alle 2.147.483.648 nichtnegativen int32-Eingaben. Schnellpfad 152–185 Takte, Rückfall 292–325. Pro Richtung ergeben 14 synthetische Profilpaare je Bild mit insgesamt 8.884 Schritten 732.068 Perioden- und 1.517.929 Wurzeltakte. Die Spitzen betragen 972 aufwärts und 960 abwärts. Aufrufer und Interrupts sind hier ausgeklammert.

## Native AVR und Archiv

Der Paarvergleich prüft 20 Canonical- und zwölf native Bilddateien, acht Maps, vier Eingabeprotokolle und vier CMake-Berichte. In allen vier Builds sind die Unterschiede aufgelöst. Die native Anwendung zieht keine Arduino-Core-Objektdatei ein. Die 393.216 Taktstichproben über 36 Paare und die sechs negativen Vergleichsfälle bestanden. Der Bericht weist null verpackte Lizenzhinweise aus. Die Prüfung der Quellen und Verteilungspflichten bleibt separat offen.

Für den reproduzierbaren Paarvergleich benötigt das archivierte #2929 genau den nativen Versuch 2 von [#1365](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49801358654), Job 153508857344, Artefakt 17013385393. [Übertragung mit bestätigtem Rücklesen](https://github.com/Nibbels/RFx000-Evidence-Access/actions/runs/49852964165), 31.284.482 Byte, SHA-256 `8f9a99b1d83689f4b1278eba11e51cec8ff1de9f974a1fa0c4f1573a07a49443`, Pfad `Repetier-Firmware-Archive/new-evidence/Task0032/native-1365-5d4b3a18-artifact-17013385393.zip`. Die Archivierung der unveränderten Canonical-Datei wurde nicht wiederholt.

## Reproduktion

Die Aufrufe einschließlich der benötigten Eingabedateien stehen in den jeweiligen Versionen des Aufgaben-Workflows. Jeweils die angegebene Version mit dem passenden Archiv verwenden.

- [Interruptfenster, Stack, Mathematik und Buildvergleich](https://github.com/Nibbels/Repetier-Firmware/blob/5752fe8ddf7eaea55b2853a041cba443e26ebd8a/.github/workflows/task0032-joint-closeout.yml)
- [Register, Aufrufschutz und unterbrochener Vordergrund](https://github.com/Nibbels/Repetier-Firmware/blob/c20c5740f174651a95b3fb7749c7dc07f08e46ad/.github/workflows/task0032-joint-closeout.yml)
- [Beheizte zweite Schicht](https://github.com/Nibbels/Repetier-Firmware/blob/050c8fce6fac5c063c199a85cf83b606ed6f3302/.github/workflows/task0032-joint-closeout.yml)
- [RX-Gelegenheiten und disjunkte Kosten](https://github.com/Nibbels/Repetier-Firmware/blob/ded664a52efab01cb07d80ab1c187164f8c3d4b4/.github/workflows/task0032-joint-closeout.yml)
- [Später G1 mit benachbarten Phasen](https://github.com/Nibbels/Repetier-Firmware/blob/6ed11f6a7e3ee2fef1a8a5855bc97be5bdfcd788/.github/workflows/task0032-joint-closeout.yml)

## Nächster Prüfstand

[Main 32ced37](https://github.com/Nibbels/Repetier-Firmware/commit/32ced37ffaa8804e2e7c1078564237e270f1f234) ändert nur den Prüfer für die Heizfreigabe. Der experimentelle [PR #297](https://github.com/Nibbels/Repetier-Firmware/pull/297) gegen diesen Stand ergänzt vor der Z-Korrektur ohne aktives Segment zwei Interruptgelegenheiten. Erst nach Binärvergleich, den drei Pflichtläufen und den unabhängigen Gegenproben über eine Übernahme entscheiden. Task0038 und Task0036 warten weiter.
