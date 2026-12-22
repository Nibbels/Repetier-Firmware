# Task0032 · Extruderrückstand und Abschaltzeit am 22. Dezember 2026

**Nachtrag zu #2985.** Die hier für #2984 dokumentierten offenen P0-Prüfungen sind im [neuen Nachweis](Task0032-p0-ownership.md) abgeschlossen. Die folgenden Zahlen beschreiben den damaligen Stand.

**Entwicklungsstand, keine Freigabe.** RF2000-Single bleibt das erste Ziel für spätere Versuche. Die Änderungen betreffen nur Auswertung und Tests. Vorschub, Heizung, EEPROM und die [Kühlerzuordnung](Task0032-rf2000-single.md#was-sich-durch-die-kühlung-ändert) bleiben gleich. Der Eigentümer hat am Solo [X19 für die Wasserkühlung bestätigt](Task0032-rf2000-single.md#wasserkühlung-am-solo). Die 40 von 48 P0-Bedingungen betreffen einen Teil der Heizungsprüfung an den vier Standardprogrammen.

## Vorschub und Nachschub

Für die nächsten Softwarevergleiche sind zwei verschiedene Prüfstellen sinnvoll.

- Beim [Wiederanlauf nach 32 Befehlen](Task0032-stack-resume.md#einfluss-kleiner-tempoabstriche) ergibt 9,8 mm/s den größten gemeinsamen Mindestabstand beim ersten Byte. Gleichzeitig wächst der beobachtete E-Saldo gegenüber den bisherigen Versuchen mit 10 mm/s von sechs auf sieben Schritte. 10 mm/s bleibt als enger Grenzfall erhalten.
- Beim [kontinuierlichen Angebot mit 0,20 mm](Task0032-stack-resume.md#kontinuierlicher-nachschub-mit-020-mm-segmenten) bleibt 99 mm/s neben 100 mm/s der günstigere Vergleichspunkt für die UART-Reserve am untersuchten Befehl. Die tatsächlichen mittleren X-Geschwindigkeiten bei 99 mm/s Soll sind 30,845 und 30,473 mm/s. Die beiden Versuche haben unterschiedliche Geometrien und Datenströme. Aus ihnen folgt keine allgemeine Grenze für den Druck.

### Zwei Befehle ohne Sendelücke

Erweiterung zum [Pausentest](https://github.com/Nibbels/Repetier-Firmware/blob/2e031755e3978cf2987083313f730fc699c95b0e/tools/task0032-single-pause-phase.py). Der Vorlauf mit 32 Befehlen, 18 Byte pro Befehl und 14.400 Takten Mindestabstand zwischen den Befehlsanfängen bleibt gleich. Die letzten beiden kreditgedeckten Befehle beginnen diesmal genau 11.520 Takte auseinander. Damit kommen 36 Zeichen im Abstand von jeweils 640 Takten. Die Ankunft des ersten Zeichens von Befehl 33 wird um jeden Versatz von −320 bis +319 Takten relativ zur jeweils knappsten ersten Lesung verschoben. Die Tabelle gibt die kleinsten Abstände zwischen abgeschlossener UDR-Lesung und Abschluss des übernächsten Zeichens in CPU-Takten an. Byte 17 und 18 prüfen den Übergang zum zweiten Befehl.

| Programm | mm/s Soll | Zentrum in Takten | Byte 1 | Byte 2–34 | Byte 17–18 | Byte 19–34 |
|---|---:|---:|---:|---:|---:|---:|
| Solo | 10,0 | 6.422.182 | 21 | 259 | 1.039 | 680 |
| Solo | 9,9 | 2.883.460 | 109 | 347 | 1.243 | 831 |
| Solo | 9,8 | 5.504.861 | 214 | 535 | 1.243 | 828 |
| Solo | 9,0 | 3.014.419 | 109 | 347 | 1.197 | 831 |
| X44 | 10,0 | 8.388.554 | 291 | 736 | 1.197 | 736 |
| X44 | 9,9 | 2.883.575 | 206 | 525 | 1.243 | 819 |
| X44 | 9,8 | 5.504.878 | 202 | 523 | 1.243 | 819 |
| X44 | 9,0 | 3.014.392 | 97 | 335 | 1.197 | 820 |

Beim ersten Byte ist die Zeitreserve jeweils am kleinsten. Die 21 Takte beim Solo entsprechen rund 1,31 µs. Bei 10 mm/s Solo entstehen zwei zulässige TX-Reihenfolgen mit denselben Minima. Zusammen sind das 5.120 verschiedene Zeitlagen und 5.760 Teilversuche. Alle 36 Zeichen je Versuch wurden ohne Verlust, Fehlermeldung oder Anhalten im Schieberegister gelesen. Für die letzten beiden fehlt ein übernächstes Zeichen. Die größte Dauer bis zur Lesung beträgt dort 336 Takte.

Zur Reproduktion mit dem [Wiederanlaufmodell](https://github.com/Nibbels/Repetier-Firmware/blob/2e031755e3978cf2987083313f730fc699c95b0e/tools/task0032-single-resume.py) die 34er-Folge mit sechs Heizfreigaben verwenden. Nach 576 gelesenen Zeichen und vor dem ersten Startbit beide noch ungesendeten Befehle einschließlich der RX-Ereignisse gemeinsam verschieben. Der erste Start ist Zentrum − 616 + Versatz. Alle 34 Befehle müssen bereits eingereiht sein, die offene Kreditmenge bleibt höchstens 126 von 127 Byte. Bis zur 612. Lesung alle Statuswerte, IDs und Termine kontrollieren. Für den vollständigen Lauf am Zentrum ab 32 eingeplanten Befehlen den Mindestabstand auf 11.520 setzen und beide Befehle bis zur letzten Bestätigung ausführen. In allen neun vollständigen Ausführungen wurden alle 34 Befehle bestätigt, 123 Nettopulse ausgegeben und Saldo und Vorlauf abgebaut. Die höchsten beobachteten Werte für Timer0-Überlauf bis Quittierung und PWM-Neuprogrammierung sind 1.047 und 546 Takte. Das ist eine endliche Gegenprobe unter Heizlast.

## E-Saldo mit wechselndem Vorlauf

[Die Rechnung](https://github.com/Nibbels/Repetier-Firmware/blob/0c4d75f264aec3087db6f9a7ac23e2cc7f7457d6/tools/task0032-single-debt.py) setzt bei den ganzzahligen Schritten **nach** allen Faktoren und Rundungen an. Sie ergänzt die [bisherige Bedingung für gemischte Folgen](Task0032-speed-reserve.md#zehn-prozent-beim-extruderdienst). Für beide Ein-Hotend-Programme werden pro nomineller Buchung zwei physische Pulse berechnet. Das deckt einen gleichgerichteten ECMP-Zusatz ab. Vorzeichenwechsel und Wiederholungen sind zulässig. Der Vorlauf darf zwischen null und L wechseln.

| X-Schritte n | Betrag der E-Schritte | Mindestabstand T in Takten | Freier Anteil am E-Dienst Solo / X44 bei I = 36 |
|---|---|---:|---:|
| 8 | 0, 3 oder 4 | 10.506 | ≥ 27,5 % / 27,2 % |
| 30 oder 31 | 3 oder 4 | 2.104 | ≥ 12,7 % / 12,3 % |
| 16 oder 17 | 1 oder 2 | 3.702 | ≥ 52,0 % / 51,8 % |
| 9 oder 10 | 1 oder 2 | 6.000 | ≥ 44,5 % / 44,2 % |

Die Mischfolge enthält auch die drei Anfahrten mit (n, |e|) gleich (1.402, 4), (1.415, 2) und (1.422, 1) bei T ≥ 512. Diese Untergrenze für die Anfahrten ist eine Annahme. Die 6.000 Takte müssen ebenfalls tatsächlich eingehalten werden. Der Sollvorschub allein belegt das nicht. Die Prozente sind nach unten gerundet und beziehen sich auf die errechnete Pulsleistung. Der freie Anteil ist keine CPU-Reserve für andere Aufgaben.

| Größe in Takten oder Schritten | Solo | X44 |
|---|---:|---:|
| COMPA ab anstehendem Flag bis Rückkehr R | 4.225 | 4.253 |
| Pulsblock B bei I = 36 / einmaliger Zuschlag F | 6.657 / 11.523 | 6.685 / 11.579 |
| Übertrag / größter Überschuss W in Recheneinheiten | 38.586 / 210.312 | 39.146 / 211.992 |
| Nur 8er-Folgen, L ≤ 14, Betrag des Saldos | ≤ 20 | ≤ 20 |
| Dauer bei gleichem Vorzeichen und Betrag ≥ 2, 8er-Folgen | < 1.257.523 | < 1.263.683 |
| Vollständiger angeforderter Abbau, 8er-Folgen | ≤ 144.663 | ≤ 145.279 |
| Gesamte Mischfolge, L ≤ 18, Betrag des Saldos | ≤ 24 | ≤ 24 |
| Dauer bei gleichem Vorzeichen und Betrag ≥ 2, Mischfolge | < 1.523.803 | < 1.531.083 |
| Vollständiger angeforderter Abbau, Mischfolge | ≤ 171.291 | ≤ 172.019 |

### Voraussetzungen und Herleitung

Es gelten die [Bedingungen für den E-Dienst](Task0032-point5.md#e-dienst-bei-beliebig-langen-folgen-von-warteschlangensegmenten). Die Rechnung beginnt bei Saldo und Vorlauf null mit aktivem Advance und fester Kalibrierung I. Sie setzt einen Primärschritt pro Timer1-Aufruf und die E-Buchung vor der zugehörigen X-Flanke und nach der vorigen Flanke voraus. Ausgeschlossen sind vorgezogene Flanken, verlorene Vergleiche, Sperren, Direktbetrieb, Abbrüche und Besitzerwechsel. Die Auswertung verwendet die bedingte COMPA-Antwort einschließlich EEPROM-Zuschlag. Mit D = 42 × 64 + R, B = 64(I + 2) + R und F = R + 128 + max(0, D − B) + D + 1 ist Puls k während ununterbrochener Bedienbarkeit spätestens nach F + kB Takten erledigt. Für vollständigen Abbau muss nach Rücknahme des Vorlaufs ohne neue Buchungen die Anforderung bis zum Ende gesetzt bleiben. Ein einzelner Gegenschritt kann sonst [beliebig lange liegen bleiben](Task0032-point5.md#der-letzte-rückschritt).

1. Eine Linie bucht nach j Schritten genau ⌈j × |e| / n⌉ Basisschritte. Die Phase beginnt auch bei jeder Wiederholung bei null. Ein Puls kostet 10B Einheiten. Je Basisschritt fallen 20B an. Pro Takt innerhalb einer Linie werden neun Einheiten gutgeschrieben. Ein beliebig häufig wiederholbarer Typ muss für dieses Kriterium `20B × |e| ≤ 9T × (n − 1)` erfüllen. Das lässt zehn Prozent des bedingten Dienstes frei. Für den Linienwechsel gibt es keine Zeitgutschrift.
2. Für den größten Überschuss am Buchungszeitpunkt darf auch der letzte eingehende Flankenabstand noch nicht zählen. Bei bisherigem Übertrag x, Abstand g und Bedarf u wird deshalb zuerst x + u als Spitze berücksichtigt. Für die nächste Flanke gilt `x' = max(0, x − 9g) + u`. Eine ganze Linie bildet x auf das Maximum aus dem Ergebnis ab null und x plus der nichtpositiven Linienbilanz ab. Das größte Endergebnis ab null deckt daher jeden Übertrag bei beliebiger Verkettung. Ein zweiter Durchgang mit diesem Startwert liefert W.
3. In t Takten fallen höchstens `(W + 9t)/(10B)` Pulse für Basis und ECMP an. In einem Abschnitt mit unverändertem Vorzeichen und mindestens zwei ausstehenden Schritten werden mindestens `max(0, (t − F − B)/B)` Pulse ausgeführt. Vor dem Eintritt beträgt der Saldo in dieser Richtung höchstens eins. Änderungen des Vorlaufs summieren sich zur Differenz der Endwerte. Mit `b = 1 + floor((W + 9(F+B))/(10B))` folgt `−L−b ≤ pending−lead ≤ b` und `|pending| ≤ L+b`. Hier ist b = 6. Für die 8er-Folge ergibt sich L = 14 aus ⌈1.523 × 573 / 65.536⌉.
4. Ab `10B(L−1) + W + 10(F+B) + 1` Takten widerspräche ein weiter bestehender Saldo von mindestens zwei der Dienstuntergrenze. Der explizite Abbau erfordert höchstens `F + (L+b)B` Takte. Die Tabellenwerte gelten bei I = 36. Mit jeweils konstantem I reicht das Zehn-Prozent-Kriterium ab 36 bei den 8er-Folgen bis 61 bzw. 60, für die gesamte Mischfolge bis 39 bzw. 38. Die jeweils nächste Einstellung verfehlt das Kriterium. Daraus folgt kein nachgewiesener Schrittverlust.

### Gegenproben

Eine zweite Rechnung bildet die Präfixe durch ganzzahlige Division und prüft das Maximum über **275.184 explizite Fenster**. Sie verwendet alle Dreierfolgen aus sieben kurzen Typen bei I = 36, 40 und 254 auf beiden Programmen. Enthalten sind Nulllinie, Gegenrichtung, die jeweils kleinste hinreichende Periode und eine abgewiesene Periode einen Takt darunter für jeden Typ mit E. Ein einziger Slot mit E kann die Bedingung ohne Zeitgutschrift an Übergängen nicht erfüllen.

Der [Bilanzprüfer](https://github.com/Nibbels/Repetier-Firmware/blob/0c4d75f264aec3087db6f9a7ac23e2cc7f7457d6/tools/task0032-single-balance.py) kontrolliert die aktivierten Profile, den Phasenverlauf jeder Buchung, Vorlauf, programmierte Perioden und X-Flanken. In 19 vollständigen Wiederanläufen mit 28 TX-Verläufen bei 10 mm/s liegt `pending−lead` zwischen −13 und +1. Der größte Betrag von `pending` ist in 25 Verläufen sechs und in drei Verläufen fünf. Am Ende stimmen alle 123 bzw. 137 Nettopulse, Vorlauf und Saldo sind null. Alle 52 Negativkontrollen greifen. Bei 9,9 / 9,8 / 9,0 mm/s ist der größte Betrag jeweils 5 / 7 / 5 auf beiden Varianten. Die 15 lokalen Ausführungen der 14 durchgehenden Fälle einschließlich der [statischen Ports](Task0032-rf2000-single.md#was-sich-durch-die-kühlung-ändert) erfüllen den Abgleich von Segmenten, programmierten Mindestperioden, gemessenem Vorlauf und Saldo. Keine dieser Messungen begründet eine mechanische Toleranz.

## Adressen im Bewegungsinterrupt

Die [bisherige Einteilung](Task0032-stack-resume.md#indirekte-speicherzugriffe) fand pro Programm 23 Schreibstellen relativ zu einem `PrintLine`-Zeiger und eine relativ zum aktiven Eintrag. Der neue [Adressprüfer](https://github.com/Nibbels/Repetier-Firmware/blob/abe8584361b89abb091340a5143bb3c70771a83e/tools/task0032-single-queue.py) setzt nach dem [Abgleich von Maschinencode, Listing und Symbolen](https://github.com/Nibbels/Repetier-Firmware/blob/2e031755e3978cf2987083313f730fc699c95b0e/tools/task0032-single-stores.py) an. Die Pufferverwaltung folgt [MoveQueue](../../Repetier/MoveQueue.h) und [StepExecutor](../../Repetier/StepExecutor.cpp).

| Bild | Erster Slot | Aktiver Zeiger | Direkte Bewegung |
|---|---:|---:|---:|
| RF1000 | 0x0C5F | 0x1687 | 0x080C |
| RF2000 | 0x0CE3 | 0x170B | 0x087E |
| RF2000v2 | 0x0CF7 | 0x171F | 0x087E |
| RF2000-X44 | 0x0C5F | 0x1687 | 0x0812 |
| RF2000-Single | 0x0C5D | 0x1685 | 0x0810 |

Alle 21 direkten Schreibstellen auf die fünf Verwaltungsbytes sind erfasst. Fünf initialisieren die Werte. Sechs sind aus dem Hauptprogramm und zehn aus Timer1 erreichbar. Die übrigen Interrupts erreichen keine dieser Stellen. Auch die separat eingegrenzten 31 bzw. 34 indirekten SRAM-Zugriffe der Interrupts enden vor den Verwaltungsbytes.

Schreib- und Leseindex beginnen bei null. Veröffentlichen und Entnehmen erhöhen den jeweiligen Index bis 39 und setzen ihn danach auf null. Verwerfen übernimmt den Schreibindex als Leseindex. Beide Aktivierungen und der Nachfolger verwenden `Basis + 65 × Index`. Damit endet selbst Offset 64 des letzten Eintrags vor dem aktiven Zeiger. Die Analyse unterscheidet den direkten Auftrag von den Queue-Einträgen. Sie kontrolliert 17 Aufruf- oder Sprungstellen einschließlich der Nullprüfung des Nachfolgers, der Zeigerübergabe über gesicherte Register und der Bedingung für die Entnahme. Bei einer direkten Bewegung darf `finishMove` den Queue-Kopf nicht entnehmen.

Pro Bild werden fünf bisherige und zwölf neue Manipulationen verworfen, darunter falscher Indexumlauf, falsche Slotgröße, eine falsche Adresshälfte, umgedrehte Nullprüfung und ein als Queue-Bewegung ausgegebener Direktauftrag. Diese Aussage zu den 24 Adressbereichen setzt intakte Objekte, Initialisierung, ABI, die Selbstsperre von Timer1 und ausbleibende fremde Änderungen an den Verwaltungsbytes voraus. Sie prüft weder alle Feldinhalte noch sämtliche Zeiger im Hauptprogramm. Dort bleiben nach der bisherigen Bereichsanalyse 1.252 Stellen beim RF1000, 1.341 je Dualbild und 1.271 bei Solo und X44 offen.

## Abschaltung der vier Standardprogramme

[Der neue Prüfer](../../tools/task0034/linked_response.py) ermittelt die Zeit **ab Gleichheit des Timer3-Vergleichswerts bis zum letzten LOW am Heizerausgang**. Er liest die Befehle ab dem Vektorsprung aus dem ELF und gleicht sie mit der getrennten Listing-Auswertung ab. Kontrolliert werden die gekoppelten Abschaltwege aus Timer1, Timer0 COMPA und COMPB sowie den zwei oder drei Timer3-Kanälen, das Löschen des Nullregisters nach dem Sichern, Fehler- und Fortschrittsstatus, alle bestückten Heizpins, die Leistungsfelder und die anschließende Sperre von Timer3. Der terminale Aufruf muss dieselbe Abschaltfunktion erreichen.

Die Zuordnung erfasst 115 direkte Registerschreibstellen je Bild samt Aufrufkontext. Sie prüft die Timerinitialisierung, die sechs Übergaben der Timer0-Maske an den Extruderdienst, die drei Stopppfade und die Fortschreibung von OCR0B. Für den laufenden Timer0 bleiben COMPB und sein Flag bis zur Abschaltung geschützt, sofern keine fremden Registerzugriffe erfolgen. Die beiden indirekten UART-Zugriffe sind [gesondert behandelt](Task0032-irq-pacing.md#timer0-und-eeprom).

Die [zweite Laufzeitrechnung](../../tools/task0034/foreground-irq-masks.py) berücksichtigt bei jedem Besuch der fünf direkten EECR-Schreibstellen vier zusätzliche CPU-Takte, auch in transitiv aufgerufenen Funktionen. Grundlage ist das [ATmega2560-Datenblatt, Abschnitt EECR](https://www.microchip.com/content/dam/mchp/documents/OTH/ProductDocuments/DataSheets/ATmega640-1280-1281-2560-2561-Datasheet-DS40002211A.pdf#page=35). Der Zuschlag deckt vier Takte beim Lesen und zwei beim Schreiben ab. Die größte lokale Sperre bleibt unverändert. Für eine bereits begonnene Instruktion sind jetzt sechs Takte angesetzt. Ein zweimal besuchter Testzugriff erhöht die lokale Rechnung von 29 auf 37 und die durchgehende Grenze auf 43 Takte. Andere Verbraucher der bisherigen Zeitkurven erhalten dadurch keine neue Freigabe.

| Programm | Lokale Sperre | Bisherige Rechnung | Mit EEPROM | Frühere P0-Obergrenze |
|---|---:|---:|---:|---:|
| RF1000 | 921 | 22.149 | 22.156 | 22.509 |
| RF2000 | 1.193 | 22.994 | 23.001 | 23.329 |
| RF2000v2 | 1.193 | 22.994 | 23.001 | 23.329 |
| RF2000-X44 | 994 | 22.406 | 22.413 | 22.740 |

Alle Zahlen sind CPU-Takte. Der zweite Rechenweg betrachtet die möglichen alten Interruptzustände und verlangt Übereinstimmung mit der [Zusammensetzung der Wartezeit](../../tools/task0034/lease_response_bound.py). Beim RF2000 und RF2000v2 zählen 256 Takte bis zum sichtbaren Flag, 1.792 für einen bereits begonnenen PWM-Aufruf, 257 × 64 für einen vollen Umlauf einschließlich Sichtbarkeit, 4.403 für laufende Blockierungen und 102 bis zum letzten LOW. In den 4.403 stecken 1.792 für einen anderen Interrupt, 1.394 für Timer1, 1.205 für das Hauptprogramm und zwölf für die Wiederaufnahme nach beiden Rücksprüngen. Der Zuschlag von sieben Takten zur bisherigen Gesamtrechnung ergibt sich aus der längeren angesetzten Einzelinstruktion. Fehlende neue Daten, abweichende Ergebnisse oder Überschreitung der bisherigen Obergrenze lassen die Bedingung offen.

**Geltungsgrenze.** 23.001 Takte entsprechen bei 16 MHz rund 1,438 ms. Das gilt bei laufender CPU, intakten Timern, den geprüften Prioritäten und einem weiterhin aktivierten, anstehenden Ablauf bis zum Eingriff oder einer echten Rücknahme. Bei Verlust des Fortschritts können vorher noch zwei Freigabeintervalle von je 200 ms hinzukommen. Die [Annahmen zur Heizung](../../docs/heater-safety.md#image-specific-response-evidence), die tatsächliche Lastabschaltung, der Reset und die Hardwareprüfung bleiben eigenständig. `timerOwnershipReviewRequired=true`. Auf dem zusätzlichen Solo-Bild ergeben sich separat 22.357 Takte ohne eigene P0-Abnahme.

## Datumswechsel und Bindung an das Programm

Die [Firmware](../../Repetier/Communication.cpp) meldet mit M115 auch das Übersetzungsdatum. Die beiden regulären Workflows setzen `SOURCE_DATE_EPOCH` auf den UTC-Zeitstempel des geprüften Commits. Von [#2982 und #1418](Task0032-stack-resume.md#vier-standardprogramme) zu #2983 und #1419 hat sich auf beiden Bauwegen in jedem der vier ELF genau ein Byte geändert. Aus `Dec 21 2026` wurde `Dec 22 2026`. Die Byteadressen im Flash sind 0x1483, 0x15A6, 0x15A6 und 0x1527 in der Reihenfolge der Abschalttabelle. Nach Kontrolle der Intel-HEX-Prüfsummen und Adressen bleibt jeweils dasselbe eine abweichende Datenbyte. Die Symboltabellen der Arduino-Builds stimmen überein, ebenso je 200 Quelldateien ohne die vom Baupfad abhängige erste Zeile. Die beiden Datumsstände haben daher unterschiedliche Prüfsummen.

Bei #2983 waren alle drei Workflows erfolgreich. Die eingebettete [A73-Auswertung](../../tools/task0034/global-a73-evidence.py) meldete trotzdem nur **20 von 48** bestätigten Bedingungen und neun Negativkontrollen. Die bisherigen exakten Dateibindungen griffen für die neu gebauten Programme nicht. Das P0-Ergebnis ist bei einem Entwicklungsbau eine eigene Angabe im Prüfarchiv.

[Die überarbeitete Zuordnung](../../tools/task0034/linked_structure.py) führt für jeden der beiden geprüften Tage pro Board einen eigenen ELF-Hash und den zugehörigen Hash über Symbole und Listing. Stack und Antwortzeit verlangen die passende Kombination. Der Prüfer blendet weder ein Datumsfeld noch eine Adresse aus. Die [Negativkontrollen](../../tools/task0034/p0-release-gate.py) vertauschen für jedes Board die ELF-Identität und getrennt davon die Bindung der beiden Auswertungen. Ein neu gebautes Programm mit unbekannter Prüfsumme benötigt wieder einen Abgleich. Bei lokaler Auswertung der beiden kanonischen Archive #2982 und #2983 mit dem neuen Werkzeug ergeben sich jeweils **40 von 48** und 217 bestandene Negativkontrollen. Die ursprünglichen CI-Angaben bleiben unverändert.


### Zweiter Abgleich von Registern und Heizerausgängen

Die ältere [Gesamtprüfung für #2943 und #2946](https://github.com/Nibbels/Repetier-Firmware/blob/0e71ea8a15103c89ce9c47b9260db9541e0947a2/tools/task0032/h3_control.py) bricht bereits beim Vergleich der Sprungtabellen des RF1000 mit der dort hinterlegten Prüfsumme ab. Sie zählt nicht als bestanden. Die Bindung an die älteren Programme bleibt unangetastet.

Für den lokalen Vergleich mit #2982 haben wir die Sprungtabellen einschließlich mehrfach verwendeter Ziele, Begründungen der Grenzen und aller 269 Zieladressen je Board aus beiden Programmen neu ermittelt. Zur Wiederholung je Archiv die ELF- und Listing-Hashes aus A73 prüfen und nach der [Anlaufprüfung](../../tools/task0034/linked_structure.py) `decode_linked`, `prove_tables` und `shape_rows` anwenden. Mit `controls` und `closure` die Zielmengen, Vorgänger und die erreichbaren Ausgänge beider Programme vergleichen. Sie stimmen vollständig überein. Das geänderte Datumsbyte liegt bei jedem Programm außerhalb der so ermittelten Befehle. Auch die 115 direkten Systemregister-Schreibstellen aus A73 stimmen überein.

| Board | SHA-256 der sortierten Tabellen mit relativen Zielen | Direkte Schreibstellen für die Heizpins | Davon HIGH | Negativkontrollen der Pinprüfung |
|---|---|---:|---:|---:|
| RF1000 | `b4c7d5decc3073def5a0f3b8826eb2d5b4a749d32ce5adeaaf825d1bc8621991` | 19 | 2 | 23 |
| RF2000 | `069aae3c7cb51dde47a8bc802e2d127279c928840697d42353e65f35e67b4d5e` | 29 | 3 | 33 |
| RF2000v2 | `e42f0d97c0ca5eea7313ea0cae6e91902f3ca2b6ca67b639b8062884a41abda3` | 29 | 3 | 33 |
| RF2000-X44 | `ca5556d78a1e83c5c9765694ff02f549f9291a4881e0e1d236801bd0a4f67a32` | 14 | 2 | 18 |

Die [direkte Pinprüfung](https://github.com/Nibbels/Repetier-Firmware/blob/0e71ea8a15103c89ce9c47b9260db9541e0947a2/tools/task0032/h3_ports.py) zählt auch die Richtungskonfiguration und Zugriffe auf dasselbe Portregister, die das Heizbit erhalten müssen. Die einzigen hier gefundenen positiven Schreibstellen liegen im PWM-Interrupt. Die separaten `verify`-Funktionen von `h3_revoke`, `h3_rare`, `h3_timer35` und `h3_timer01` erhalten dieselben Operanden wie in `check_board`. Sie prüfen Rücknahme, EEPROM und Watchdog sowie 57 direkte Timer3/5- und 52 Timer0/1-Schreibstellen. Je Programm werden zusätzlich 8, 10, 35 und 10 Veränderungen verworfen. Die [Quellen- und Aufruferprüfung](https://github.com/Nibbels/Repetier-Firmware/blob/0e71ea8a15103c89ce9c47b9260db9541e0947a2/tools/task0032/ownership_2929.py) wurde mit `ROOT` auf dem geprüften Quellstand und den Funktionen `pin_contract` und `check` pro Archiv wiederholt. Sie bestätigt die 200 Quelldateien, die 86 FastIO-Pins und sechs geschützte Aufrufe je Board.

Die [Beleuchtung](https://github.com/Nibbels/Repetier-Firmware/blob/0e71ea8a15103c89ce9c47b9260db9541e0947a2/tools/task0032-p0-rgb.py) ändert PH3 bis PH5. Beim RF2000 mit zwei Hotends liegt die zweite Heizung auf PH6. Der Test prüft die Unterbrechungssperre bei der Aktualisierung, Initialisierung und Abschaltung sowie alle 256 vorherigen Portwerte mit den acht möglichen RGB-Masken. Die übrigen Bits bleiben in allen 2.048 Kombinationen je RGB-Programm erhalten. Neun manipulierte Abläufe pro Programm werden verworfen. Auf dem RF1000 fehlt die RGB-Funktion. Für das getrennte Ein-Hotend-Paar wurden `functions` und `verify` mit dem Programm und dem terminalen Abschaltnachweis aus [`analyze`](https://github.com/Nibbels/Repetier-Firmware/blob/2e031755e3978cf2987083313f730fc699c95b0e/tools/task0032-single-cut.py) für beide Profile einschließlich der neun Gegenproben ausgeführt. Dieser RGB-Test trifft keine Aussage über den Pumpenausgang X19 an PA3.

## Prüfstände und Wiederholung

Der `Repetier`-Baum ist auf allen unten genannten Ständen `00dea210577717792a7f58148a0b890bec3867f5` wie bei [78c4bc44](https://github.com/Nibbels/Repetier-Firmware/commit/78c4bc44597ed8ea0174f674d6e748c8dc36bdff). Alle ergänzenden Werkzeuge beziehen sich auf den [Prüfstand 0e71ea8a](https://github.com/Nibbels/Repetier-Firmware/tree/0e71ea8a15103c89ce9c47b9260db9541e0947a2/tools) mit NetworkX 3.4.2. Die P0-Prüfungen des Integrationszweigs gelten für die vier Standardprogramme. Der isolierte Zweig für Solo und X44 liefert ergänzende Simulationen.

### Zwei Programme mit einem Hotend

| Stand | Vergleich | Gelinktes Programm | Zeitlagen | E-Bilanz | Direkt anschließender Befehl |
|---|---|---|---|---|---|
| [0c4d75f2](https://github.com/Nibbels/Repetier-Firmware/commit/0c4d75f264aec3087db6f9a7ac23e2cc7f7457d6) | [#10](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50942663404) | [157262355550](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50942663404/job/157262355550) | [157262355260](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50942663404/job/157262355260) | [157262354853](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50942663404/job/157262354853) | – |
| [abe85843](https://github.com/Nibbels/Repetier-Firmware/commit/abe8584361b89abb091340a5143bb3c70771a83e) | [#11](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50944071017) | [157267073197](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50944071017/job/157267073197) | [157267072396](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50944071017/job/157267072396) | [157267072887](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50944071017/job/157267072887) | – |
| [2e031755](https://github.com/Nibbels/Repetier-Firmware/commit/2e031755e3978cf2987083313f730fc699c95b0e) | [#12](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50947713217) | [157279217910](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50947713217/job/157279217910) | [157279217478](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50947713217/job/157279217478) | [157279217861](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50947713217/job/157279217861) | [157279217941](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50947713217/job/157279217941) |

Die [Workflow-Datei](https://github.com/Nibbels/Repetier-Firmware/blob/2e031755e3978cf2987083313f730fc699c95b0e/.github/workflows/task0032-single.yml) bindet das [Paar mit eigenen Anwendungsprüfsummen](Task0032-rf2000-single.md#herkunft-und-wiederholung). Die Zeitbasis bleibt bei `SOURCE_DATE_EPOCH=1797850005`. `task0032-single-pause-phase.py` erhält Prüfstand, Buildverzeichnis und Profil, bei zwei lückenlosen Befehlen noch 100, 99, 98 oder 90 in Zehntel mm/s. `task0032-single-stores.py` erhält Prüfstand und ZIP. Ab #11 sind die Queue-Adressen im Paar enthalten. Die vier Standardprogramme wurden lokal mit demselben Adressprüfer auf den gesonderten Archiven geprüft.

Alle zehn Jobs der drei Vergleichsläufe waren erfolgreich. Die Anwendungsprüfsummen und die Ergebnisse für Zeitlagen, E-Bilanz und Adressprüfung stimmen mit den lokalen Wiederholungen überein. #12 bestätigt auch die neun vollständigen Läufe mit zusammen 5.760 Teilversuchen für die beiden direkt aufeinanderfolgenden Befehle. Es wurde kein Firmwarepaket freigegeben.

### Vier Standardprogramme

| Stand | Host und Arduino | Native AVR und CMake | Zusatzprüfung und aktive Jobs |
|---|---|---|---|
| [171b13c5](https://github.com/Nibbels/Repetier-Firmware/commit/171b13c50aa1262e22ad703ddd9c3a6f92254415) | [#2983](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50940131875/job/157253885598) | [#1419](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50940131977/job/157253885203) | [#1939](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50940131924) · [Kosten](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50940131924/job/157253886328) · [Phasen](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50940131924/job/157253886615) |
| [5a0979df](https://github.com/Nibbels/Repetier-Firmware/commit/5a0979df9cc2000401cfddb2f5866b6da197dd32) | [#2984](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50946138773/job/157273934534) | [#1420](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50946138739/job/157273934487) | [#1940](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50946138867) · [Kosten](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50946138867/job/157273935855) · [Phasen](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50946138867/job/157273936438) |

Git-Bäume `f16706b96c97ba904b3691c7565f7891542e60d0` und `0a213c7df79119b30bb01aa237f90d549bd0f8af`. Die erste Änderung ergänzt die Abschaltrechnung. Die zweite bindet jeden der zwei geprüften Tagesstände an das passende Programm.

| Archiv | Byte | SHA-256 |
|---|---:|---|
| [#2983 · 17499481841](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50940131875/artifacts/17499481841) | 92.171.376 | `da842dea89020efd4e0bc57032e89b716154c40352a5b61e7c4554a615eb4bfb` |
| [#1419 · 17498644405](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50940131977/artifacts/17498644405) | 31.412.914 | `bf87f3688cc7f0e799d70bb5cd4a04cb3f8d80fbabb702b318f5cb6c13c4e0d0` |
| [#2984 · 17501248728](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50946138773/artifacts/17501248728) | 92.173.590 | `f2cc1d609f82093b86fa6c90aa599997964ee06cd616b05a86945540c65ad10d` |
| [#1420 · 17501228049](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50946138739/artifacts/17501228049) | 31.412.963 | `f8d34987f241c0591c5a380d3db2a2920b37c523a632b18241f60725f99664a7` |

Alle sechs Workflows waren erfolgreich. Je Zusatzprüfung zählen die beiden aktiven Jobs. Zwischen #2983 und #2984 sowie zwischen #1419 und #1420 stimmen **alle 16 ELF- und HEX-Dateien** sowie Flash- und SRAM-Bedarf überein. Die folgenden Einzelprüfsummen gelten für beide Paare vom 22. Dezember. Die [bereits gesicherten Referenzdateien](Task0032-irq-pacing.md#prüfstände-und-gesicherte-eingaben) sind vom 21. Dezember. Für die reproduzierbare Datumsänderung wurde kein weiteres Archiv auf Nextcloud angelegt.

| Anwendung | Arduino SHA-256 | Nativ SHA-256 |
|---|---|---|
| RF1000 ELF | `f4140a2ce4210710fdfba53245b199c81b8c282415e0eb9f2e3672a8a9703885` | `7b6f458f98b9b9951744581b7f09f8b515faaacd1ff4a732ae4646a4852f002a` |
| RF1000 HEX | `c5cd6a1a9125ffbe1890fcfa7ac09503b2d4ce09c75bd73b29ce21832fcc7879` | `8ec71d97cd18a462160e0543372dda4c87e65d1c7c8e10308ecb171ed2c0ee9e` |
| RF2000 ELF | `ec06cb505f387b61ad54e8d246dfff852e3fe35625116406be625b5a28d42d1a` | `7d70f48557ae26db5611b397d55b31882601ec8b00a006e674d882ef5173b36e` |
| RF2000 HEX | `905b01f2189667684c8e03122f7baa8c09bf3b366def953b93a45aafd6e44a66` | `2200c2648c417ec257151ab248a395151fc9111cbf69fcadfcafd142f9100f01` |
| RF2000v2 ELF | `8eafad55a0311f138986beb4bff33c7ad6891ef3f1dfd361041567d5eab2823e` | `780fe6da76fbf9e1b89f41d94ebd8f2e4d864787743141dc44568ee77fd66209` |
| RF2000v2 HEX | `df804f306e88e3f8dbb43fade9486e0dc6b75c758d8c87a7ec395dbb35aa8b1f` | `c1eac5181a97cfd48926bf222462366a7b8e56736226e837c54042bc2ebfa68a` |
| RF2000-X44 ELF | `f8135f8ca24b35e1bb44a1a24c4e51d7b8e78b29fab64e671012a12bddab5603` | `9ba580d01f2d3aae5db2d99f10f223f6a4d261733f46167a9b7974217f7aa8e1` |
| RF2000-X44 HEX | `2c64eb9a814a6d452d383bc329f0e826a7821243c466b95c5f6f583800998581` | `673cc50c5ac15182db4ea30888276b1fbad3e010a5589f7adb1b15335a1aed9f` |

Je Stand wurden 259 Hostprotokolle sowie je 36 Recovery-Fälle pro Board und Bauweg kontrolliert. Der [Vergleich der Bauwege](../../tools/task0039-compare-builds.py) bestätigt alle vier Bildpaare und sechs Negativkontrollen. Die 473, 593, 631 und 602 abweichenden Bytes zwischen den Bauwegen gehören zu den überprüften Sprung- und Adresszielen. Die 14 nativen Bewegungsprotokolle von #1419 und #1420 stimmen ab der zweiten Zeile überein. Die [Prüfung der Eingaben](https://github.com/Nibbels/Repetier-Firmware/blob/0e71ea8a15103c89ce9c47b9260db9541e0947a2/tools/task0032-inputs.py) erfasst 512 Abhängigkeitsdateien und 74 oder 75 Bibliotheksmitglieder je Board. 17 von 24 Headern stimmen mit dem verglichenen Ursprungsstand überein. Für die übrigen sieben ist die Herkunft gesondert zu prüfen.

Für die Wiederholung [die angegebenen Prüfargumente](Task0032-irq-pacing.md#reproduktion) mit dem jeweiligen getesteten Commit, beiden ZIPs und deren SHA-256 verwenden. [Die getrennte IRQ-Rechnung](https://github.com/Nibbels/Repetier-Firmware/blob/0e71ea8a15103c89ce9c47b9260db9541e0947a2/tools/task0032-h3-irq.py) bestätigt die bedingten Ablaufkosten auf beiden Ständen mit zehn Gegenproben pro Board. Dabei bleiben die Grenzen der Schleifen vorausgesetzt.

Die lokale Neuberechnung von `global-a73-evidence.py` mit dem vollständigen Arduino-ZIP, dessen SHA-256, dem geprüften Commit und `--linked` stimmt bei #2984 mit dem eingebetteten Bericht überein. Ausschließlich der Hash des Eingabearchivs unterscheidet sich, da die CI zuerst ein Zwischenarchiv prüft. **Vier gemeinsame und je neun von elf Bedingungen pro Board sind bestätigt.** Alle 217 Gegenproben bestehen. `releaseProof=false`, `physicalAcceptance=false`. Die kleinste bedingte Stackreserve beträgt weiter 565 Byte beim RF2000v2. Der RF2000 hat nach Auffüllung 832 Byte Flash frei.

## Was den Abschluss noch verhindert

- **H1** ist für den Extruderrückstand nur unter den genannten Annahmen und für die beschriebenen Folgen bearbeitet. Die tatsächlich zulässigen Profile, Flankenabstände, Kalibrierungen, Impulsgruppen, Sonderbewegungen und Bereichsgrenzen müssen gemeinsam erfasst werden. Die Annahmen zur Schrittfolge müssen aus dem laufenden Programm folgen.
- **H2** verlangt den gemeinsamen Zeitnachweis unter Bewegung. Dazu gehören die während der Bewegung eintreffenden Daten, der bereits laufende Teil eines Interrupts, verschachtelte Aufrufe, ADC, Hauptprogramm, Störungen der Übertragung, Abbremsen und Wiederanlauf. Der Abstand vom Timer0-Überlauf bis zur Quittierung muss unter 16.384 Takten bleiben. Auch viele fehlerfreie Zeitlagen decken nur die untersuchten Folgen ab.
- **H3** hat pro Standardprogramm zwei offene P0-Bedingungen. `exactReviewedSourceElfMmio` erfordert eine geprüfte Zuordnung von Quellen, Programm und Registerzugriffen einschließlich indirekter Zeiger. Ohne diese Zuordnung bleibt `progressCheckToPublication` offen. Für die späteste positive Freigabe wurden höchstens 829 von 1.024 Takten berechnet, für WDI 41 und für den letzten positiven PWM-Zugriff 227. Die Zahlen sind diagnostisch. Die unabhängige Prüfung und ein Gesamtzeitnachweis stehen aus.
- **H4** umfasst den restlichen Werkzeug- und Mesh-Vergleich, die Übernahme erforderlicher Regressionen, die Schlussdokumentation und die gemeinsame Abnahme mit [Task0039](Task0039.md). Die Herkunft der Bibliotheksdateien und die Bedingungen für die Weitergabe müssen vor einer Veröffentlichung vollständig geprüft sein.

[Gemeinsame Abschlussbedingungen](Task0032.md#h-completion-gate--all-open-until-exact-image-closure) · [Punkt 5](Task0032-point5.md) · [RF2000 mit einem Hotend](Task0032-rf2000-single.md)
