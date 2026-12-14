# Task0032 · RX-Empfang nach der Temperaturregelung

**Stand 14. Dezember 2026.** [PR #278](https://github.com/Nibbels/Repetier-Firmware/pull/278) ist auf `ai-firmware-review` integriert. Gegenüber [PR #277](Task0032-timer1-service.md) steigen die bestätigten Byte/s bei 64 kurzen G1 auf allen vier Boards um **18,54–19,91 %**. Beim RF2000 kommen mit 20.000 Kommentarbytes/s **49 von 66** untersuchten Lastfällen vollständig durch, vorher 22. Kein bisher erfolgreicher Fall fällt aus.

**Offene Abnahme.** 17 Lastfälle verlieren weiterhin Daten. In zwei davon tritt der Verlust früher ein. Beim absichtlichen Überziehen des Hostkredits auf RF2000v2 dauert es bis zum Terminalzustand 21.143 statt 95 Takte. Der neue Fall trifft eine laufende LCD-Wartezeit. Die beiden 200-ms-Schutzfristen, der 127-Byte-Empfangspuffer, 250.000 Baud, zwei Befehlsplätze und die 40 Bewegungsplätze bleiben unverändert. Alle nachfolgenden Zeiten sind Messungen am gelinkten AVR-Programm im Modell bei 16 MHz, sofern sie nicht ausdrücklich als Berechnung gekennzeichnet sind. Hardware- und Gesamtfreigabe bleiben offen.

## Was der Empfänger jetzt tut

- Nach einem abgeschlossenen Temperaturdurchlauf darf die äußere Schleife im Zustand `NotBusy` bei anstehenden Bytes einmal zusätzlich lesen, noch vor Tasten, DMS und LCD. Maximal 127 Bytes und ein vollständiger Rahmen pro Aufruf. Der Empfänger führt dort keinen Befehl aus. Er prüft wie bisher FIFO-Platz, Textbesitz, offene Bestätigungen und Wiederholung. Fehlerabfragen stehen vor und nach diesem Aufruf. Pausen, verschachtelte Wartezustände und der getrennte Terminalpfad erhalten keinen zusätzlichen Dienst.
- Die ASCII-Rahmenbildung schreibt verworfene Kommentare und Leerzeilen nicht mehr in den Frame. Der im Vordergrund verwaltete Replay-Zustand bleibt für den Leseabschnitt lokal verfügbar. Vor jedem Byte bleibt die Prüfung auf gemeldeten Verlust aktiv, im wartenden Replay zusätzlich die Terminalsperre. Der Überlängenpfad prüft den vollständigen Fehlerzustand erneut. Die letzte Zulassungsprüfung bleibt erhalten.
- Die Vorschau auf M112 merkt sich bei leerem Teilrahmen nur einen Präfix ohne möglichen Befehlsanfang. ASCII lässt nach M oder m Leerzeichen, Tab, Vorzeichen und Ziffern zu. Binär bleiben M mit optionalem N und die beiden Versionskennungen möglich. Ein letztes, noch unvollständiges Startbyte bleibt offen. Bei einem Treffer prüft die Vorschau alle vorausgehenden Rahmen ab dem echten Lesepunkt, einschließlich Sequenz und Prüfsumme. Die abschließende atomare Verlustprüfung bleibt bestehen.
- Bei Fletcher werden beide Summen nach jeweils höchstens 21 Bytes modulo 255 reduziert. Aus Startresten bis 254 folgen maximal 5.609 und 64.493. Beide passen in 16 Bit. Weil 256 modulo 255 gleich 1 ist, genügen die Addition von oberem und unterem Byte und höchstens eine Subtraktion. Der maximale Eingabewert verhindert eine gefaltete Summe von 510.

Die Hosttests prüfen die Reduktion für 0 bis 64.493, 93 Längen mit je 256 Nutzdatenmustern und vier fehlerhafte Endungen je Muster. Die M112-Reihe umfasst 17 Fälle, davon acht mit Ringumbruch zwischen den beiden untersuchten Bytes. Fehlerhafte Varianten müssen unter anderem beim Aufteilen eines Markers, bei einer veralteten Präfixlänge und beim Überspringen fehlerhafter Vorgänger scheitern. Die Aufruferprüfung schließt frühe Fehler, die Zustände des Schedulers und die Reihenfolge gegenüber der Temperaturregelung ein.

## 20.000 Byte/s bei laufender Bewegung

Der [Prüfaufbau](Task0032-timer1-service.md#bewegung-mit-heizung) fährt auf dem RF2000 sechs bestätigte binäre G1 mit je 512 X- und 64 E-Schritten. Ab 122 ms folgen 10.000 ASCII-Kommentarbytes in 500 ms. Je vier Bytes im 250.000-Baud-Raster beginnen alle 3.200 CPU-Takte. Ein Lauf mit Verlust endet am ersten gesetzten Verlustflag im RX-Interrupt. Er prüft die Reaktion danach nicht. Die 30 Geschwindigkeitsfälle der bisherigen Matrix bleiben erhalten. Die 36 zusätzlichen Läufe verschieben die sechs G1 um 640, 4.096 oder 16.000 Takte. Der Kommentarstrom bleibt an seinem Platz.

| Solltempo mm/s | Mit 20 ms Advance, vollständig vorher → jetzt | Ohne Advance, vollständig vorher → jetzt |
|---|---:|---:|
| 30, 32, 34, 35, 36 | 5/5 → 5/5 | 5/5 → 5/5 |
| 37 | 4/4 → 4/4 | 1/1 → 1/1 |
| 38 | 2/4 → 4/4 | 1/1 → 1/1 |
| 39 | 0/1 → 1/1 | 4/4 → 4/4 |
| 40 | 0/4 → 4/4 | 0/4 → 4/4 |
| 41 | 0/4 → 0/4 | 0/1 → 1/1 |
| 42 | 0/4 → 0/4 | 0/4 → 4/4 |
| 44 | 0/4 → 0/4 | 0/4 → 3/4 |
| 50 | 0/4 → 4/4 | 0/4 → 4/4 |
| 60 und 75 | 0/2 → 0/2 | 0/2 → 0/2 |

**Verluste bleiben phasenabhängig.** Von 66 Fällen gelingen 22 → 49. Alle bisherigen Erfolge bleiben erhalten. 27 frühere Verlustfälle laufen jetzt vollständig durch. Von den 17 weiterhin betroffenen Verläufen tritt der erste Verlust 14-mal später, einmal zum gleichen Zeitpunkt und zweimal früher ein. Beide Verschlechterungen liegen bei 41 mm/s mit Advance, bei 0 und 640 Takten Startversatz. Der erste Verlust liegt dort rund 6,20 ms früher. Ohne Advance bei 44 mm/s scheitert der um 16.000 Takte verschobene Lauf. Ein anderer erreicht bereits 127 Bytes Rückstand. Die Ringkapazität beträgt 127 Bytes. Es gibt keine nachgewiesene verlustfreie Höchstgeschwindigkeit.

**Bedienpause oder fehlende Rechenzeit.** Als Rückstand zählen alle bereits aus dem USART gelesenen Bytes bis zur Veröffentlichung des Lesepunkts im Vordergrund. Der Zeitraum beginnt beim jeweils letzten leeren Rückstand vor der ersten maximalen Belegung beziehungsweise dem ersten Verlust. Die Pause umfasst den längsten Abschnitt ohne Empfangsaufruf in diesem Zeitraum.

- Bei 38 mm/s mit Advance sinkt die Pause in der festen Startphase von 6,112 auf 5,379 ms, der Rückstand von 127 plus Verlust auf 112. Ohne Advance bei 40 mm/s sind es 6,029 → 5,448 ms und 127 plus Verlust → 114. Die kritische Pause enthält jetzt keine Bedienung der Tasten, des DMS oder der Anzeige.
- Bei 41, 42 und 44 mm/s mit Advance steigt der Rückstand in einer einzigen Pause ohne Übernahme auf 128. Bei 44 mm/s fallen bis zum Abbruch 25.285 Takte der noch laufenden Temperaturregelung an. Hier käme auch ein unmittelbar danach aufgerufener Empfänger zu spät.
- Bei 60 und 75 mm/s läuft im gesamten letzten Überlastintervall keine Temperaturregelung. Mit Advance wird einmal das Budget von 127 Bytes verbraucht. Im 60er-Lauf beansprucht der Empfang dabei 24.077 → 21.281 Takte. Trotzdem geht das nächste nicht mehr speicherbare Byte in beiden Versionen bei Takt 203.551 ab Kommentarbeginn verloren. Ohne Advance steigt die Anzahl bis zum Verlust verarbeiteter Kommentarbytes bei 60 mm/s von 800 auf 1.033, bei 75 mm/s von 184 auf 240.

In den acht langen 30-mm/s-Läufen über alle Boards gibt es innerhalb des Kommentarstroms jeweils fünf zusätzliche Leseaufrufe zwischen Temperaturregelung und Tasten. Die Zeit zwischen zwei übernommenen Bytes im selben Empfangsaufruf sinkt von durchschnittlich 184,37 auf 161,40 Vordergrundtakte. Erfasst sind 77.221 → 77.070 Byteintervalle. Das erste Byte jedes Aufrufs, Pausen zwischen Aufrufen und Interruptzeiten sind ausgeschlossen. Dies sind Kosten des verwendeten Kommentarmusters.

### Warum 50 mm/s hier besser abschneiden als 41 mm/s

Der [Timer1-Pfad](https://github.com/Nibbels/Repetier-Firmware/blob/296d8795dd86b1de70c044aa13e9c44083e11113/Repetier/HAL.cpp#L693) hängt von der angeforderten Zeit bis zum nächsten Vergleich ab. Bei normalen Intervallen unter 3.000 Takten entfällt die zusätzliche Prüfung von `correctionDeadline`. Der bestehende Grenzwert bleibt unverändert. Die folgenden Werte stammen aus dem letzten zusammenhängenden Belegungsfenster vor dem Verlust oder dem ersten Spitzenwert, jeweils bei Startversatz null.

| Advance | Soll mm/s | Vollständige innere Timer1-Aufrufe | Davon mit Korrekturprüfung | Timer1 inkl. verschachtelter IRQ im Fenster, Takte | Rückstand |
|---|---:|---:|---:|---:|---:|
| 20 ms | 41 | 31 | 31 | 65.911 | 127 + Verlust |
| 20 ms | 42 | 31 | 31 | 63.999 | 127 + Verlust |
| 20 ms | 44 | 32 | 31 | 64.637 | 127 + Verlust |
| 20 ms | 50 | 30 | 8 | 52.159 | 111 |
| aus | 44 | 30 | 30 | 61.690 | 126 |
| aus | 50 | 27 | 7 | 42.850 | 100 |

Mit Advance bei 41 mm/s liegen die Aufträge bei 3.149–3.651 Takten, bei 50 mm/s bei 2.690–3.340. Alle beobachteten Korrekturprüfungen in diesen Fenstern liefern null. Der kürzere Pfad trägt zur höheren Reserve bei. Die Fenster sind unterschiedlich lang. Angeschnittene Timer1-Aufrufe an den Zeitgrenzen sind nur in der Taktbilanz enthalten. Aus der Differenz folgt kein isolierter Preis einer einzelnen Prüfung. Auch bei 60 und 75 mm/s überwiegt der kurze Pfad, doch die hohe Anzahl der Interrupts erschöpft den verfügbaren Empfangsdienst.

## 64 kurze, bestätigte G1

Pro Lauf 64 binäre G1 mit je 18 Bytes, 127 Bytes Hostkredit und 40 mm/s Solltempo. Angegeben sind Byte/s vom Beginn der Übertragung bis zum letzten empfangenen ACK. Die Rückpulse stehen für negative E-Schritte bei 20 ms Advance. Ohne Advance gibt es in diesen acht Vergleichsläufen keine Rückpulse.

| Board | Mit Advance vorher → jetzt | Ohne Advance vorher → jetzt | E-Rückpulse mit Advance |
|---|---:|---:|---:|
| RF1000 | 3.797,0 → 4.521,8 | 3.848,8 → 4.609,5 | 7 → 9 |
| RF2000 | 3.654,7 → 4.382,6 | 3.705,0 → 4.415,2 | 7 → 8 |
| RF2000v2 | 3.672,8 → 4.385,0 | 3.725,8 → 4.416,8 | 7 → 8 |
| RF2000-X44 | 3.686,4 → 4.403,0 | 3.735,9 → 4.436,9 | 7 → 9 |

Die Steigerung beträgt 18,54–19,91 %. Die größte beobachtete Belegung der Bewegungswarteschlange steigt von 16–18 auf 19–20. Alle Läufe beenden 512 X-Schritte und 128 E-Nettoschritte ohne Zwischenstopp und ohne ausstehende E-Schritte. Der Spitzenrückstand zwischen UART-Registerlesen und Veröffentlichung des Lesepunkts bleibt bei 126 Bytes.

**Wo die Zeit bleibt.** Beim RF2000 mit Advance sinkt das ACK-Fenster von 5.043.328 auf 4.205.760 CPU-Takte. Die Vorschau wird weiter 127-mal aufgerufen. Davon benötigen 63 → 2 Aufrufe die vollständige Rahmenprüfung. Ihre 690.964 → 19.858 Takte sind in den 725.243 → 60.043 Vordergrundtakten der gesamten Vorschau enthalten. Die Prüfsummenfunktion läuft in diesem Fenster 474 → 77 Mal. Ihre 156.843 → 16.335 Takte überschneiden sich mit der Vorschau und dürfen nicht dazuaddiert werden. Bis zur Befehlsausführung ergeben sich 3.629,1 → 4.340,7 Byte/s.

**Ausführung separat gemessen.** Das letzte ACK kann vor der letzten Ausführung eintreffen. Über alle 64 vollständigen Befehle braucht `executeGCode` beim RF2000 mit Advance ohne Interrupts 1.902.126 → 1.943.973 Takte. Von den 41.847 zusätzlichen Takten entfallen 40.893 auf `updateLookahead` mit 296.809 → 337.702 Takten ohne separat erfasste Unteraufrufe. Der frühere Nachschub verändert die geplanten Raten. Im neuen Lauf entfallen allein 595.808 Takte auf `prepareCheckedMove` und 279.374 auf die Zielschritte, ebenfalls ohne separat ausgewiesene Unteraufrufe.

Bei 16 MHz, 20.000 Byte/s und 18 Byte pro G1 stehen 14.400 CPU-Takte je Befehl für sämtliche Dienste zur Verfügung. Schon die Ausführung allein kostet hier durchschnittlich 30.375. Ein größerer Empfangspuffer verschöbe bei so einer Dauerlast den Verlust. Die Ausführungskosten sind gemessene Werte für diese Folge. Sie begrenzen weder alle Befehlsformen noch die Übertragung längerer Rahmen.

## Bewegung und Heizüberwachung

Je 108 Lastfälle einschließlich der beiden 30-mm/s-Wiederholungen. 92 → 101 enden vollständig, neun Verlustfälle werden vollständig empfangen, sieben bleiben Verlustfälle. Kein zuvor vollständiger Fall fällt aus. In beiden Versionen bleibt die Fortschrittsüberwachung ohne unerwartete Abschaltung. Der neue Lauf prüft 253.522 innere Schrittintervalle und verwirft 727 veränderte Ergebnisse sowie 606 zusätzliche Änderungen am Timerprotokoll.

In allen 92 beidseits vollständigen Paaren stimmen Binäreingabe, Generation, Geometrie, Hauptachse, Beschleunigung, Advance-Faktor, X und Y sowie Nettoextrusion überein. 221.893 von 227.040 tatsächlich verbrauchten Schrittperioden sind gleich. In 54 Läufen bleiben auch alle verglichenen Plan- und Energiedaten gleich. Bei den acht kurzen G1-Folgen ändern sich die geplanten Raten. Bei den übrigen 30 Paaren mit Änderung liegt die DMS-Skalierung bei unveränderten Planwerten an anderen Schrittgrenzen an.

Die zwölf RF2000-Startphasen bei 150 mm/s Solltempo und 20 ms Advance bestehen auf beiden Ständen. Zwischen den X-Quartilen ändert sich die mittlere X-Rate von 7.815,85 auf 7.816,23 Schritte/s, die Gesamtrate von 6.789,74 auf 6.789,37. Die kleinste gemessene Timer5-Reserve nach Abzug von vier Timer-Ticks beträgt 687.843 → 690.749 CPU-Takte oder 42,990 → 43,172 ms. Beide 200-ms-Fristen bleiben erhalten.

Die acht zusätzlich erzwungenen Stillstände je Version betreffen 75 und 150 mm/s mit Advance auf allen vier Boards. In allen Fällen schaltet der simulierte Heizerausgang ab. Nach Ablauf der Fortschrittsfrist dauert es vorher 31,357–32,559 ms, jetzt 0,109–32,488 ms bis LOW. Die [Abhängigkeit von der PWM-Phase](Task0032-timer1-service.md#einfluss-der-pwm-phase) besteht fort. Alle 56 Änderungen der Stillstandsprotokolle werden verworfen. Die Versuchsextreme sind keine allgemeine Abschaltgrenze.

## Gemischte Extrusion und DMS

Die [separate Reihe](Task0032-xe-ratios.md) umfasst 16 Paare mit je 128 G1, 2.304 Eingangsbytes, wechselnden E-Verhältnissen und gleichmäßigem oder gebündeltem Nachschub. Alle 128 ACKs, die Stopppositionen, 40 belegte Bewegungsplätze in der Spitze und 288 E-Nettoschritte bleiben erhalten. Am Ende sind weder Schritte noch Advance offen. Die vier gleichmäßig versorgten Läufe mit Advance ergeben 115 → 116 E-Rückpulse. Der größte ausstehende E-Betrag über alle Läufe bleibt bei 18 Schritten.

Das ACK-Fenster wird bei gleichmäßigem Nachschub 0,82–1,18 % kürzer. Bei gebündelter Ankunft wird es um höchstens 0,08 % länger. Der gemessene IRQ-Anteil während der Fahrten liegt bei 23,77–26,16 → 24,13–26,58 %. Der zeitgleiche TX-Zugriff des früheren RF2000v2-Laufs tritt auf den neuen Images nicht auf. Die getrennten Prüfer erhalten die zwei Ereignisfolgen des alten Falls und erwarten im neuen Satz jeweils eine. Sie verwerfen insgesamt 408 → 384 veränderte Resultate.

## Fehlerreaktion und LCD

Ein unveränderter [RF2000v2-Versuch](Task0032-transport-cut.md) überschreitet absichtlich den Hostkredit. Der alte Stand bestätigt eine Zeile, der neue zwei. Der erste Kreditverstoß verschiebt sich von Zeile 14 auf 15. Beim ersten gemeldeten Ringverlust steht der frühere Lauf unmittelbar vor der Fehlerabfrage. Der neue befindet sich in der 320-µs-Wartezeit von `lcdWriteByte`. Die Tabelle beginnt jeweils beim Setzen des Verlustflags und endet bei der Veröffentlichung des Terminalzustands. Takte sind gemessene CPU-Takte bei 16 MHz. Die Flanken zählen steigende STEP-Signale ausschließlich innerhalb dieses Intervalls.

| RF2000v2 | Vordergrund | Interrupts | Gesamt | X / E0 | Terminal bis Ende der geschützten Abschaltung |
|---|---:|---:|---:|---:|---:|
| Überkredit, vorher | 70 | 25 | 95 | 0 / 0 | 717 |
| Überkredit, jetzt | 5.202 | 15.941 | 21.143 | 5 / 7 | 717 |
| UART-Rahmenfehler unter Heizlast, vorher | 66.125 | 71.965 | 138.090 | 34 / 48 | 729 |
| UART-Rahmenfehler unter Heizlast, jetzt | 66.519 | 71.725 | 138.244 | 34 / 47 | 729 |

**Die Reaktion auf Überkredit dauert in diesem Lauf 1,321 ms statt 0,006 ms.** [Ein früherer Lauf](Task0032-cu070-integration.md#counterexample-retained-rf2000v2-overcredit-admission-latency) traf ebenfalls die LCD-Ausgabe und benötigte 52.233 Takte. Das erklärt den Zusammenhang mit der Startphase. Von 5.202 Vordergrundtakten entfallen 4.850 auf die laufende LCD-Wartezeit. Es ist eine reale Verschlechterung dieses Ablaufs. Die zwei unterschiedlichen Eintrittsstellen liefern keine allgemeine Reaktionsgrenze. In allen vier Folgen wird nach dem Verlust kein weiterer RX-Lesepunkt veröffentlicht. Nach Eintritt in den Terminalzustand gibt es bis einschließlich Rückkehr des nächsten Timer1-Interrupts keine weitere STEP-Flanke. Bei aktivem Heizer liegt Hotend 0 jeweils 230 Takte nach Eintritt in den Terminalzustand auf LOW. Das ergibt 138.320 → 138.474 Takte seit dem gesetzten Fehlerflag.

Der [ergänzte Beobachter](https://github.com/Nibbels/Repetier-Firmware/tree/7fc59315edac26febfb9ad8cb9d1fd1dd0ac6a9e/tests) prüft 148 Quellbindungen vor und nach jedem Lauf. Alle vier Zulassungsprotokolle stimmen bytegenau mit den entsprechenden CI-Protokollen überein. Das vorhandene Modell erweitert die zulässigen Registerzugriffe für die nachgelagerte Abschaltung. Pro Fall werden 20 Modell-, 17 Zustands- und 8 Timer-Gegenproben verworfen, bei Heizlast weitere 15. Der Paarvergleich verwirft 16 veränderte Resultate. Je acht Takte der Heizlastfälle haben keinen eigenen, mit Größe versehenen ELF-Funktionsbereich. Sie sind in der Vordergrundsumme enthalten. Die Versuche beginnen im vorbereiteten Zustand. Weitere Phasen, andere Heizer, andere Bewegungen und dauerhaftes Ausbleiben einer Wiederfreigabe bleiben offen.

## Ressourcen und Grenzen

Die zusätzliche Flashreserve berücksichtigt den Recovery-Bereich und den vorgeschriebenen Puffer. Bedingt freier SRAM ist eine statische Diagnose. Beobachteter Stack und UART-Abstand in der Tabelle beziehen sich auf die 92 → 101 vollständigen Lastfälle der ursprünglichen Matrix. Der UART-Abstand reicht vom Ende der Registerlesung bis zum tatsächlichen Eintreffen des übernächsten Bytes.

| Board | Flash jetzt, Byte | Reserve, Byte | Statisches SRAM, Byte | Bedingt frei, Byte | Beobachteter Stack, Byte | Kleinster UART-Abstand, Takte |
|---|---:|---:|---:|---:|---:|---:|
| RF1000 | 246.302 | 7.394 | 5.456 | 926 | 437 → 424 | 342 → 339 |
| RF2000 | 253.494 | 202 | 5.590 | 777 | 455 → 432 | 166 → 202 |
| RF2000v2 | 253.454 | 242 | 5.610 | 757 | 442 → 435 | 293 → 331 |
| RF2000-X44 | 248.438 | 5.258 | 5.456 | 913 | 454 → 443 | 309 → 306 |

Mit den 36 zusätzlichen Phasen und sämtlichen bis zum Ringverlust erfassten Präfixen beträgt der kleinste beobachtete UART-Abstand 133 → 196 Takte. Auf dem neuen Stand liegt er beim RF2000 ohne Advance, 40 mm/s und 4.096 Takten Startversatz. Bei allen 288 Aufzeichnungen sind nur Bytes mit zwei tatsächlich beobachteten Nachfolgern ausgewertet. Es gab in diesen Verläufen keinen Hardware-Overrun des modellierten USART. Der spätere Überlauf des Softwarepuffers bleibt ein eigener Fehler.

**146 zusätzliche Flashbytes je Board.** Der Symbolvergleich ergibt +76 für die M112-Vorprüfung, +28 für Fletcher und +26 für den periodischen Aufrufer. Die übrigen +16 verteilen sich auf `UsbSerial::transportFailed` (+22), `GCodeInput::transportFailed` (−8), `readFrame` (+4) und `ReceiveFrame::append` (−2). Der 704-Byte-Konstruktor erhält nur eine andere LTO-Nummer. Das Recovery-Padding bleibt bei 256 Bytes. Statischer SRAM und die bedingte Stackrechnung bleiben gleich. Die 103 Bytes für Timer1 enthalten die Rücksprungadresse. Auch die bedingten Obergrenzen im verlinkten Modell bleiben gleich, beim RF2000 beispielsweise 13.172 Takte für Timer1 und 23.796 für die Timer3-Abschaltantwort. Daraus folgt keine allgemeine Echtzeitgarantie.

## Nachweis

- Die [Referenz](Task0032-timer1-service.md#nachweis) ist Canonical [#2883](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49185004966), Testmerge `a568856091fd7784fdb15e00571e445b589553cc`, Artefakt `16707761500`, SHA-256 `86c64e725f350027effd638f84af3a3688796b9dbc0ebea7d4920fe201e525a1`. Das Original liegt bereits im Projektarchiv. Die 20 Image-Dateien wurden damals gegen Main `f27cc6b3` geprüft. Bis `844644c6` änderte sich nur die Dokumentation.
- Der erste [Lauf #2885](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49263924067) auf `a8abae9e` konnte das Task0043-Modell nicht kompilieren. Dort fehlte `HAL::serialByteAvailable`. Die Korrektur ergänzt nur die fehlende Testmethode und die Akte. Der Temperaturdienst dieses Modells meldet keinen Abschluss. Ein unerwarteter Aufruf der Ergänzung bricht den Test ab. Die zehn Negativkontrollen des Modells bestehen. Die Firmware blieb dabei identisch.
- [PR #278](https://github.com/Nibbels/Repetier-Firmware/pull/278), Head `296d8795dd86b1de70c044aa13e9c44083e11113`, Testmerge `f4dad8f765894db9f072367372df688baebba87e`. Canonical [#2886](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49266274345/job/151572736087), Native [#1322](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49266274244/job/151572735547) und Simulation [#1842](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49266274295) bestanden. [Artefakt 16743901830](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49266274345/artifacts/16743901830) mit SHA-256 `c9e9ab30a25039747eb47bdfa97b97ce896982aed5ad374534bc07df8710ec6d`.
- Wegen der offenen Ringverluste und der unterschiedlichen LCD-Reaktionszeit benötigt die Wiederholung das unveränderte Originalarchiv. [Übertragung und Rückprüfung](https://github.com/Nibbels/RFx000-Evidence-Access/actions/runs/49273308667) unter `Repetier-Firmware-Archive/new-evidence/Task0032/pr278-2886-f4dad8f7-artifact-16743901830.zip` bestätigen 82.503.039 Bytes und denselben SHA-256.
- Integration [d18c5667](https://github.com/Nibbels/Repetier-Firmware/commit/d18c566781d161e33af325bde1094c7065d87fc5). Canonical [#2887](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49279547057/job/151618480118), Native [#1323](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49279547070/job/151618480406) und Simulation [#1843](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49279546929). Alle drei Prüfungen auf dem exakten Merge-Commit bestanden. [Artefakt 16750972937](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49279547057/artifacts/16750972937), SHA-256 `ebe84b52c08b1ab143c22bf8c4af086170bc8008e09b6e36247c91364bc91c77`. Die 20 Dateien aus ELF, HEX, EEP und den beiden Bootloader-Images je Board stimmen bytegenau mit dem Testmerge überein. Alle 148 Dateien des eingebetteten Quellpakets stimmen ebenfalls überein. Die Wiederholungsprüfungen der beiden Matrizen, der Extrusionsreihe und der Empfangsfenster lieferten mit den gesicherten Skripten dieselben Ergebnisse. Das identische Firmwareimage wird nur einmal extern aufbewahrt. Die folgenden Änderungen in den Akten betreffen ausschließlich Dokumentation.

### Wiederholung

1. Unveränderte Canonical-Archive, Python mit aktivierten Assertions und AVR-Werkzeuge verwenden. Die getrennten Prüfstände liegen unter `tools/task0032`. Für jedes Archiv eigene Arbeitsverzeichnisse außerhalb des Checkouts anlegen lassen. Die [Referenz](https://github.com/Nibbels/Repetier-Firmware/tree/87e64460ccda4568ac1b9faf2673509af06a2cd0/tools/task0032) führt `g1_combined_matrix.py`, `g1_rx_window.py` und `g1_ratio_matrix.py` aus. Die [Ergänzung](https://github.com/Nibbels/Repetier-Firmware/tree/5cfcf583cde9e4989875d86ad95e3c0b964545ff/tools/task0032) führt `g1_rx_phases.py` aus. Für die neuen Images stammen alle vier Skripte vom [Prüfstand zu PR #278](https://github.com/Nibbels/Repetier-Firmware/tree/40d3c285c959f0c6baa1c57f4d62f723746cfc57/tools/task0032). Jeweils `--archive ZIP --work VERZEICHNIS --jobs 4` angeben. Die Fensterprüfung benötigt das Ergebnisverzeichnis der gemeinsamen Matrix.
2. Im neuen Prüfstand vergleichen `g1_service_pair.py` und `g1_rx_cost.py` mit `--reference ALT --current NEU` die gemeinsamen Matrizen. `g1_rx_compare.py` und `g1_rx_uart.py` erhalten dazu `--reference-extra PHASEN_ALT --current-extra PHASEN_NEU`. `g1_rx_ratios.py` erhält die beiden Verzeichnisse der gemischten E-Reihe mit `--reference` und `--current`.
3. Für die [Abschaltfälle](https://github.com/Nibbels/Repetier-Firmware/tree/7fc59315edac26febfb9ad8cb9d1fd1dd0ac6a9e/tests) je Archiv und Fall `tests/task0032-transport-cut.py --archive ZIP --sha256 HASH --tested-sha TESTMERGE --case FALL --out VERZEICHNIS` separat ausführen. `tests/task0032-transport-pair.py` erwartet vier Verzeichnisse in der Reihenfolge `overcredit` alt und neu, dann `powered` alt und neu.

## Nächste Abnahmefrage

**Fortsetzung in [PR #279](Task0032-lcd-service.md).** Die folgende Frage führte zur gemeinsamen Prüfung von LCD und Temperaturmessung. Lässt sich die blockierende LCD-Wartezeit mit anderer Arbeit überlappen und so die Fehlerreaktion verkürzen? Der Mindestabstand der Schreibzugriffe, die Anzeigezustände und der Notfallpfad müssen erhalten bleiben. Beim beobachteten Überlauf läuft die Wartezeit des letzten Bytes bereits. Eine Prüfung allein nach jedem Byte erfasst diesen Teil der Verzögerung nicht. Die beiden Überkreditfälle, die beheizten Fehlerfälle und die 66 RX-Verläufe bilden die Vergleichsbasis. Für die mittlere Schrittlast bleibt die lange Temperaturbearbeitung entscheidend. Für 60 und 75 mm/s sowie den hohen Anteil der G1-Planung sind getrennte CPU-Nachweise erforderlich. Die [übergreifenden Verpflichtungen](Task0032.md) zu Bewegung, Stack, Interrupts, Heizung, Hardware und Freigabe bleiben offen.
