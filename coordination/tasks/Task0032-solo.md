# Task0032 am RF2000 Solo

**Nachtrag zum Druckerversuch.** [Die gemeinsame Zeitprüfung](Task0032-joint-solo.md) weist auf #2992 einen UART-Überlauf nach einer Z-Korrektur im AVR-Modell nach. Den Hardwareversuch mit diesem Stand zurückstellen. Die folgenden Einzelprüfungen gelten weiterhin für ihre jeweiligen Eingaben.

**Stand 26. Dezember 2026.** Der Abschluss für das Solo-Programm hat Vorrang. RF1000, RF2000 Dual und RF2000v2 Dual folgen nach Fertigstellung der Firmware. Die automatische Integrationsprüfung bleibt bestehen. Die Ergebnisse hier gelten ausschließlich für das unveränderte Standardprogramm mit einem Hotend aus Arduino #2992. X44 Auto ist die vorgesehene Einstellung für den ersten Drucker mit Vulcano. X19 On prüft eine weitere Einstellung derselben Datei. Es gab keinen Flash und keinen Versuch am Drucker.

**Ergebnis.** Die ausgewählten UART-Fenster sind für alle Startlagen geprüft. Der Test mit kurzen Linien deckt jetzt wechselnde E-Mengen und den über Liniengrenzen mitgeführten Rundungsrest ab. Die Sollvorgabe von 98 mm/s ist ein Prüfpunkt. Die erreichte Geschwindigkeit steht weiter unten. Offen bleibt der [gemeinsame Zeitnachweis](Task0032.md#h-completion-gate--all-open-until-exact-image-closure) für das Solo-Programm.

| Prüfung | Stand für Solo |
|---|---|
| H1 · Bewegung und Extruder | Achsgrenzen, Perioden und kurze gemischte Folgen unter den angegebenen Bedingungen geprüft. Durchgängige E-Nachführung bei Wechsel des Ausgabebesitzers, zulässige mechanische Abweichung und nachhaltige Schrittgruppen bleiben offen. |
| H2 · Gemeinsame Zeitgrenzen | 18 Fenster und drei vollständige Auftragsfolgen geprüft. Noch kein lückenloser Weg vom Start unter Heizlast bis zu den kritischen Z-Korrekturen bei konkurrierendem Empfang. Die [19 künstlich erzeugten Verluste](Task0032-98-kaltstart.md#timer3-und-uart-bei-98-mms) bleiben als Gegenproben erhalten. |
| H3 · Programmstand | Der [P0-Nachweis](Task0032-98-start.md#vier-verknüpfte-programme) bleibt gültig. Für den endgültigen Stand stehen die unabhängige Gesamtprüfung und bei Änderungen die erneute Zuordnung der Binärnachweise aus. |
| H4 · Abschluss | Die bestehenden Regressionstests bleiben erhalten. Die abschließende Prüfung der Werkzeuge, Nachweise und Task0039 ist noch offen. |

**Nächster entscheidender Versuch.** Vom tatsächlichen Initialisierungspfad am X44 bis zu einer späten Z-Korrektur durchlaufen. Die Zeit seit der letzten Z-Flanke muss sich aus ausgeführten Bewegungen ergeben. Jeweils die frühere und die aktuelle ADC-Veröffentlichung, Timer3-Flag, E-Unterbrechung, Sperrzeit und die beiden UART-Pakete zusammen auswerten. Festhalten, welche Kombinationen der alten Gegenbeispiele so erreichbar sind. Die umgekehrte Vorschubreaktion bei geringer Belegung bleibt für die spätere Optimierungsrunde dokumentiert.

## UART am Timer3-Überlauf

Bei 250.000 Baud dauert ein Byte 640 CPU-Takte. Gemessen wird vom vollständigen Empfang bis zum Abschluss der Registerlesung. Das Alter muss strikt unter 1.280 Takten liegen. Pro Reihe werden 640 Startlagen von 0 bis 639, zwei unmittelbar aufeinanderfolgende Binärpakete und alle 44 Lesungen geprüft. Die Werte in der Tabelle sind die jeweiligen Maxima für Paket 1 und Paket 2 über alle Bytes und Startlagen. Die letzte Spalte zeigt die kleinste Differenz zur Frist über die ganze Zeile.

| Einstellung und Startphase | Keine Taste | Pause | OK und Zurück | Alle elf aktiv | Reserve |
|---|---:|---:|---:|---:|---:|
| X44, 0 | 920 / 684 | 920 / 623 | 920 / 621 | 920 / 612 | 360 |
| X44, 204, künstlich | 1.162 / 614 | 1.207 / 659 | 1.215 / 659 | 1.227 / 659 | 53 |
| X44, 128, spät | 938 / 605 | – | – | – | 342 |
| X19, 0 | 814 / 844 | 814 / 844 | 814 / 844 | 814 / 844 | 436 |
| X19, 204, künstlich | 1.123 / 615 | 1.168 / 660 | 1.176 / 658 | 1.188 / 663 | 92 |
| X19, 128, spät | 721 / 687 | – | – | – | 559 |

Bei den beiden ersten Startphasen trifft der Empfang nach 130 Paketen auf den ersten Timer3-Überlauf. Die Eingänge wechseln für drei PWM-Perioden, kürzer als die Entprellzeit. 0 und 204 bezeichnen Anfangsstände des Zählers. Beim untersuchten Aufruf steht er zuvor auf 254 bzw. 202. Der Heizauftrag selbst ist bei beiden gleich. Der späte Fall setzt den bereits verstrichenen Teil der Zählerlaufzeit passend zueinander an. Bei X44 stehen 223 empfangenen Paketen 222 beim Host eingetroffene Bestätigungen gegenüber. Bei X19 sind alle 256 bestätigt. In beiden Fällen steht der Heizzähler vorher auf 254. Die Z-Uhr ist nur im späten X19-Fall gesättigt.

Insgesamt **11.520 Starts mit 506.880 geprüften Byte-Lesungen**. Die früheren 486 Startfälle sind darin enthalten. Alle 21.384 zugehörigen Bytealter stimmen mit der [Stichprobe](Task0032-98-start.md#zwei-unmittelbar-folgende-pakete) überein. Im späten X44-Fenster steigt das Maximum von 921 auf 938 Takte bei Startversatz 79 und Byte 0. Die 342 Takte Abstand dort und das engste Ergebnis von 53 Takten bei künstlicher Phase 204 und allen aktiven Eingängen gelten nur für diese Versuchsreihe. Die [42 Takte eines anderen X19-Fensters](Task0032-98-uart.md) bleiben separat bestehen. Der Prüfer erkennt eine zu kurze und eine zu lange Liste, beide Überschreitungen des erlaubten Altersbereichs und eine unzulässige Lesereihenfolge.

Die Ausführung reicht in diesen Zweigen bis zur letzten Lesung im zweiten Paket. Die Testreihe bestätigt die Reihenfolge, Daten und Statusbits in diesen 18 konkreten Fenstern. Andere Hostvorgeschichten, Tastenzeitpunkte und die vollständige Verarbeitung der angehängten Pakete bleiben außerhalb dieser Aussage.

## Vollständige Folgen mit X44 Auto

Das Modell startet mit vorbereitetem Bewegungszustand und einer laufenden ADC-Wandlung. Die drei simulierten Kanäle liefern je 512. Der Heizzähler beginnt bei null, die erste positive Freigabe und das Einschalten des simulierten Ausgangs erfolgen über die Firmware. Geprüft sind 256 Befehle N15 bis N270 mit 5.632 Empfangsbytes pro Lauf sowie der anschließende Leerlauf. Bei `fixed` trifft die Bestätigung 640 Takte nach dem Sendeschluss beim Host ein, bei `batch` zur nächsten Millisekunde. `relaxed` nutzt zusätzliche Abfragen, hält den Nachschub für 275 ms zurück und fügt vier weitere Lücken von 4, 8, 20 und 15 ms ein.

| Host | PWM-Aufrufe | ADC-Blöcke | ADC-Reserve | PWM bis OCR0B | Timer0 bis Bestätigung | UART-Alter | X-Mittel N17–269 |
|---|---:|---:|---:|---:|---:|---:|---:|
| fixed | 11.524 | 360 | 1.795 | 557 | 930 | 882 | 31,88 mm/s |
| batch | 11.523 | 360 | 1.786 | 566 | 882 | 822 | 31,87 mm/s |
| relaxed | 11.524 | 360 | 1.786 | 566 | 882 | 822 | 29,11 mm/s |

Alle Zeitspalten sind in CPU-Takten angegeben. Gemessen wird jeweils das Maximum, beim ADC die kleinste verbleibende Zeit. Für alle **34.571** Abfragen vergleicht der Prüfer den ersten Statuszugriff mit dem vorherigen Neustart zuzüglich 1.792 Takten. Die anfängliche Wandlung ist bereits angefordert. Das deckt alle 128 Vorteilerphasen und beide Reihenfolgen bei einem gleichzeitigen Start im Modell ab. Solange jede Abfrage denselben fertigen Wert vorfindet und sonst kein Zugriff den Zwischenstand abfragt, bleiben die folgenden Befehlszeiten unverändert. Drei absichtlich zu knappe oder verspätete Gegenproben werden abgewiesen. Die Rechnung umfasst weder wechselnde Sensorwerte noch die reale Erwärmung.

In allen drei Reihen wurden alle 256 Befehle genau einmal ausgeführt und bestätigt. Die X-Ausgabe umfasst 9.606 Anstiege einschließlich der Vorbewegungen. Die Summe mit Vorzeichen beträgt 6.802. Es blieben bei 896 E-Nettoschritten weder ein offener Schritt noch ein Vorhalt übrig. Die 28 physischen Z-Korrekturen pro Lauf gleichen sich im Saldo aus. „Physisch“ bezeichnet hier die simulierte Ausgangsflanke. Die mechanische Position wurde nicht gemessen.

**Wiederanlauf.** In den beiden gleichmäßig versorgten Läufen stehen 903 Vorwärtspulsen sieben Rückwärtspulse gegenüber. Bei verzögertem Nachschub waren es 911 und 15. In allen drei Fällen waren höchstens zwei Schritte gleichzeitig offen. Der Millisekundenlauf zeigt die Freigabe des 224. Pakets bei Takt 24.480.000. Die alte Erwartung 24.608.000 stammt aus der künstlichen Startphase 204 und führte bei Startphase null zum Abbruch der ersten Auswertung. Der neue Test verwendet den gemessenen Ausgangspunkt 24.480.001 bei weiterhin 32 belegten Plätzen. Die zusätzliche Verzögerung von 4.400.000 Takten und die Prüfungen für den Wiederanlauf bleiben unverändert.

Der letzte X-Anstieg vor dem Stillstand lag bei 28.517.877. Nach dem Auslaufen von N237 war die Queue ab 28.518.488 für 412.437 Takte oder 25,78 ms leer. N238 wurde nach vier Warteeinträgen wieder angefahren. Bis zur ersten neuen X-Flanke bei 29.381.216 vergingen seit der letzten X-Flanke 53,96 ms. Diese Unterbrechung gehört zum absichtlich ausgedünnten Nachschub.

### Ein gemeinsamer Zeitpunkt für UART, ADC, Timer0 und Timer3

Im Millisekundenlauf und vor der Sendepause fällt ein Byte ohne Verschieben der Empfangszeit in den PWM-Dienst am ersten Timer3-Überlauf. Die letzte tatsächliche Z-Flanke davor liegt bei 12.370.903, der Überlauf bei 16.777.216 Takten. Die folgende Tabelle bezieht sich auf diesen Überlauf.

| Relativer Takt | Beobachtung |
|---:|---|
| 1 bis 81 | Timer0-Überlauf wird bedient. |
| 64 | COMPB wird fällig. |
| 83 | COMPB beginnt. |
| 250 | Das ADC-Hochbyte wird gelesen. |
| 361 | Empfangsbyte 3.204, ab null gezählt, wird fertig. |
| 398 | Das Timer3-Überlaufflag wird gelöscht. |
| 605 | Die nächste ADC-Wandlung wird angefordert. |
| 677 | COMPB endet. |
| 679 bis 761 | RX liest das Byte bis Takt 712. |

Die Lesung ist damit nach 351 Takten ab Fertigmeldung abgeschlossen und hält die strikte Grenze um 929 Takte ein. Ein Wechsel der Empfangstaktung verschiebt diese Kombination. Im Lauf mit festem Bestätigungsabstand wird während desselben PWM-Dienstes kein Byte fertig.

### Abgleich der tatsächlichen Buchungen mit der Rechnung

Der erste angenommene Hostbefehl fährt 1.402 X-Schritte zurück und bucht vier E-Schritte. Sein Rest von −0,5 wird in N16 übernommen. N16 bis N270 bestehen aus jeweils 30 oder 31 X-Schritten mit drei oder vier E-Buchungen. Der Prüfer vergleicht den angeforderten E-Wert jeder Vorbereitung mit dem übernommenen Rest, der aktivierten ganzzahligen Buchung und dem neuen Rest. Der am Schluss verbleibende rechnerische Bruchteil von rund 0,00001454 Schritt ist keine offene physische Flanke.

In jedem Lauf sind 7.517 innere X-Abstände von N16 bis N270 geprüft. Die kleinste programmierte Periode beträgt 2.104 Takte, der kleinste Abstand zwischen Flanken 2.721 Takte. Die kleinste Differenz zwischen einem Flankenabstand und der zugehörigen programmierten Periode beträgt 593 Takte. Die Minima müssen nicht im gleichen Schritt auftreten.

### Geschwindigkeitsgrenze für diese Folge bei F5880

Für N17 bis N269 ergeben 7.710 X-Anstiege genau 7.709 Abstände. Davon liegen 7.457 innerhalb eines Auftrags, die übrigen 252 überqueren eine Befehlsgrenze. Die Periodenrechnung für diese X/E-Geometrie ergibt mindestens 1.072 Takte. Für die innere X-Flanke kommen unter den [Bedingungen des Timer1-Pfads](Task0032-98-refill.md#mindestabstand-der-primärflanken) mindestens 496 Takte hinzu. Die separate Prüfung `intervals --single` bestätigt am ELF aus #2992 genau 469 Takte bis zum Setzen der Flanke und 27 bis zum frühestmöglichen Beginn der Ankerlesung als Untergrenzen. Setzt man für alle 252 Übergänge sogar **null** Takte an, benötigt die Folge mindestens 7.457 × 1.568 = 11.692.576 Takte. Mit 152,38 Schritten/mm bleiben über die 7.709 Abstände also höchstens **69,23 mm/s**. Diese bedingte Obergrenze ist weder die gemessene Geschwindigkeit noch ein Grenzwert für andere Geometrien oder Ausführungswege.

| Takte über N17 bis N269 | Fester ACK-Abstand | Millisekundenraster |
|---|---:|---:|
| Rechnerische Referenz mit konstant 1.072 Takten je Abstand | 8.264.048 | 8.264.048 |
| Summe der tatsächlich programmierten Perioden | 19.367.927 | 19.367.927 |
| Zeit zusätzlich zu den programmierten Perioden | 6.019.575 | 6.026.954 |
| Erste bis letzte X-Flanke | 25.387.502 | 25.394.881 |

Die programmierten Perioden allein entsprechen über die gleiche Strecke 41,79 mm/s. In beiden Läufen entfallen 64,8 % der Differenz zur konstanten Zeitreferenz auf die längeren Perioden. Die restliche Differenz umfasst auch die Ausführung des Schrittpfads selbst. Sie ist keine reine Interruptwartezeit. Kein Lauf mit gleichmäßigem Nachschub leerte die Queue vorzeitig. Der Unterschied der zwei Bestätigungstaktungen liegt hier bei rund 0,009 mm/s. Planung und Timergrenzen bleiben unverändert.

## Ausstehende Timer3-Überläufe

Der Prüfer `timer3_pending.py` verwendet das originale Arduino-Archiv #2992. Er betrachtet das Überlaufflag TOV3. Ein abgelaufener Heizungs-Compare gehört zum getrennten Abschaltnachweis. Voraussetzungen sind der zuvor geprüfte Start, unveränderte Zähler und Vorteiler, gültige Zugriffe, eine reguläre ADC-Einzelwandlung mit Teiler 128 nach der verworfenen Erstmessung sowie die **rechtzeitige Neuprogrammierung von OCR0B**. Der letzte Punkt setzt für jeden betrachteten Dienst weniger als 4.032 Takte ab sichtbarem Flag voraus. Die bisherigen Intervallgrenzen gelten dafür jeweils nur auf den ausgewiesenen Pfaden.

**Alter des Flags.** Nach dem Schreiben von OCR0B belastet die Rechnung vorsichtshalber nochmals den gesamten unverschachtelten Interrupt mit 1.557 Takten. Die Rückkehr liegt spätestens bei 4.031 + 1.557 = 5.588. Die neue Wandlung benötigt im Modell höchstens 14 × 128 Takte. Zusammen sind das 7.380 und damit weniger als zwei PWM-Perioden mit zusammen 8.192 Takten. Eine noch nicht fertige Wandlung kann höchstens eine Abfrage aussetzen lassen. Die nächste Veröffentlichung samt Zeitaufnahme folgt nach 32 bis 64 Aufrufen. Ein stehen gebliebenes TOV3 wird damit binnen höchstens **267.732 Takten** bearbeitet, lange vor dem folgenden Überlauf nach 16.777.216 Takten. Ein früherer Abgleich im Vordergrund verkürzt das Fenster. Insbesondere führt jeder erfolgreiche positive Heizauftrag zwischen CLI bei 0x28f3a und der Veröffentlichung bei 0x2906c zwingend die Zeitaufnahme bei 0x28f7a aus. Ein schon vor dieser Sperre gesetztes TOV3 kann danach im PWM-Dienst nicht noch einmal abgearbeitet werden. Ein neuer Überlauf nach der letzten Abfrage bleibt möglich.

**Heizphase bei Ziel OCR0B = 0.** Bei Einhaltung der PWM-Frist seit Start fällt kein ganzer Timer0-Umlauf aus. Für den h-ten Timer3-Überlauf und den B-Aufruf n = 4.096h + d liegt das B-Flag relativ zum Überlauf bei F = q + (d − 1) × 4.096. Dabei ist q die erste nutzbare Compare-Zeit zuzüglich der ursprünglichen Vorteilerphase. Die bereits geprüften 765 möglichen Zusatztakte ergeben 64 ≤ q ≤ 17.408 in Schritten von 64. Bei Veröffentlichung mit TOV3-Bearbeitung gilt F + 5.588 ≥ 0. Der vorige veröffentlichende Dienst lag g Aufrufe davor. Sein Flag muss spätestens beim Überlauf liegen, also F − g × 4.096 ≤ 0. Andernfalls hätte bereits er TOV3 gesehen.

- Bei jeder Abfrage mit fertigem ADC seit Start sind d und g Vielfache von 32. Übrig bleiben d = 0 oder 32 und die alten Heizphasen **254 oder 62**. Letztere fehlt bei einer ausschließlichen Prüfung unmittelbar um den frischen Überlauf. Die konservativen Alter beim Löschen betragen höchstens 18.900 bzw. 136.660 Takte.
- Auch nach beliebig vielen früheren ADC-Lücken bleibt Phase 74 am Ziel null ausgeschlossen. Für Phase **126** ist ausschließlich d = g = 64 möglich. Im letzten Block muss auf jeden ausgelassenen ungeraden Aufruf ein erfolgreicher gerader folgen. Diese eine der 2³² rechnerischen Lückenfolgen ist eine notwendige Bedingung, keine Wahrscheinlichkeit.
- Die letzte erfolgreiche TOV3-Abfrage der vorigen Veröffentlichung bei d = 0 muss spätestens am Überlauf liegen. Bis zum Start der Wandlung verbleiben höchstens 207 Takte. Der nächste ADC-Status wird frühestens bei q + 145 abgefragt. Für die notwendige erste Lücke gilt q + 145 ≤ 207 + 1.792 und wegen des 64er-Rasters **q ≤ 1.792**. Das Alter beim Löschen liegt im verbleibenden Modellfenster bei 258.112 bis 265.428 Takten.
- Von den geraden d zwischen 2 und 62 haben alle 31 weder Heizrahmen noch Veröffentlichung. Bei höchstens einer Kompensation in diesem Abschnitt bleiben mindestens 30 Fälle mit höchstens 167 Takten vom OCR0B-Schreiben bis zum ADC-Neustart. Die folgende Lücke verlangt daher in mindestens 30 dieser 31 Fälle eine Verzögerung bis zum OCR0B-Schreiben von **mindestens 2.282 Takten** ab Flag. Mit 2.281 wäre die Wandlung selbst vor der frühesten Folgeabfrage fertig.

Eine ausgelassene ADC-Abfrage lässt die PWM-Zähler weiterlaufen. Ein ganz verpasster Timer0-Umlauf verändert hingegen die absolute Phasenzuordnung. Bei 16 früheren Umlaufverlusten könnte der Wert 254 auf 126 fallen. Deshalb ist die Bedingung ab Start für die Phasenaussagen wesentlich. Die Rechnung beweist weder eine allgemeine PWM-Frist noch die Erreichbarkeit der verbleibenden Kombinationen oder die UART-Frist.

**Empfang vor dem betrachteten Dienst.** Um Heizphase 126 beim TOV3-Abgleich mit OCR0B gleich null zu erreichen, müssten ab d = 0 jeweils eine erfolgreiche und eine ausgelassene ADC-Abfrage wechseln. Im Modell hat ein sichtbarer, freigeschalteter B-Interrupt Vorrang vor RX. B lässt keine Verschachtelung zu. Der RX-Vektor 25 liest genau das anstehende Byte. Die Rechnung setzt voraus, dass allein der RX-Interrupt die Bytes in Reihenfolge liest und kein früherer Verlust vorliegt.

Wird ein neues Byte 1 bis 1.024 Takte nach einem solchen geraden B-Flag fertig und in weniger als 1.280 Takten gelesen, muss der B-Dienst bei der Lesung beendet sein. Spätestens 1.024 + 1.279 + 1.792 = 4.095 Takte nach dem Flag wäre damit die Wandlung fertig. Die direkt folgende Abfrage könnte sie nicht auslassen. Für ein lückenloses 22-Byte-Paket genügt unabhängig von den 28 verbleibenden q-Werten eine Fertigmeldung von Byte 0 zwischen −15.743 und +250.944 Takten relativ zum Timer3-Überlauf, sofern die jeweils relevante frühere Lesung nachweislich rechtzeitig erfolgte. Daraus lässt sich keine Frist für diese frühere Lesung selbst ableiten. Bei leer gelaufener Hostleitung kann der Beleg fehlen.

## Kurze XY-Folgen mit wechselndem Materialfluss

**RF2000 Solo, Arduino #2992.** Bei 256 absoluten X-Zielen ab null im Abstand von 0,0625 mm und E im Abstand von 1/256 mm ergeben die Rundungsfunktionen 2.438 X- und 280 E-Basisschritte. Zwölf Linien haben nur neun X-Schritte und trotzdem zwei E-Buchungen, die erste bei i = 6. Bei 98 mm/s Soll reicht die bisherige [Einzelbedingung](Task0032-98-refill.md#extruderdienst-bei-98-mms) dafür selbst mit 1.568 Takten nicht. Die Rundung, die einer Linie einen zusätzlichen Schritt gibt, nimmt ihn einer anderen wieder weg. Nutzt man den fortlaufenden Rest, ist auch diese Folge unter den folgenden Bedingungen abgedeckt.

Für die Rechnung gelten 32 XY- und E-Mikroschritte, 152,38 XY- und 280 E-Schritte/mm, E-Grenze 25 mm/s, Advance L20 und die [Dienstannahmen](Task0032-e-tracking.md) mit R = 4.225, B = 6.657 und F = 11.523. Die Prüfung umfasst normale geplante XY-Linien mit n Primärschritten, ohne nominelles Z. Für 98 mm/s gilt ein ECMP-Zuschlag bis 419.431 von 8.388.608 Einheiten pro Basisschritt, für 45 mm/s bis zu einem ganzen Zusatzschritt. Die wirksame Quote kann sich mit jeder Buchung ändern. Die Tabelle nimmt beliebige Folgen aus 0,05, 0,0625, 0,11 und 0,20 mm mit n aus 7/8, 9/10, 16/17 bzw. 30/31 an. Der Betrag der E-Anforderung **nach** Flow und DigitFlow ist je Linie auf Länge × 280/16 × Tabellenfaktor plus 1/256 Schritt begrenzt, aufgerundet auf 2⁻²⁰ Schritt. Zulässig sind auch Null, verringerter Fluss und Vorzeichenwechsel.

| Soll in mm/s | Faktor bis | Vorhalt bis | Offener Saldo im Betrag bis | Nachführung / Abbau in Takten |
|---|---:|---:|---:|---:|
| 98 | 1,00 | 42 | 49 | 331.059 / 337.716 |
| 98 | 1,30 | 48 | 56 | 377.658 / 384.315 |
| 45 | 1,00 | 19 | 29 | 197.919 / 204.576 |
| 45 | 1,30 | 22 | 33 | 224.547 / 231.204 |

**Rechnung.** Sei a der tatsächlich vorbereitete vorzeichenbehaftete E-Wunsch in Schritten, e die ganzzahlige Buchung, w die Differenz aus eingehendem und ausgehendem Rundungsrest. Dann gilt e = a + w + δ mit |w| < 1 und |δ| ≤ 2⁻²⁰. Bei den hier kleinen Anforderungen ist der nächste ganze Schritt exakt darstellbar. Die Subtraktion dieses Schritts und die Normalisierung bei ±0,5 sind exakt, die Addition der beiden halben Reste hat höchstens den Rundungsfehler einer binary32-Addition um eins.

Für beide Prüfrichtungen s = ±1 gilt vor der ECMP-Restübernahme bei einer maximalen Zusatzquote ρ die Obergrenze s·e + ρ·max(0,s·e). Abzüglich (1+ρ)·s·w verbleibt bei s·e ≥ 0 höchstens (1+ρ)·(|a| + 2⁻²⁰), bei s·e < 0 höchstens −1 + (1+ρ) = ρ. Beide Werte müssen in 0,9·(n−1)·T/B passen. Bei e = 0 genügt alternativ 1+ρ. T ist der geprüfte innere Mindestabstand, bei 98 mm/s 1.480 ohne und 1.568 Takte mit gesetztem E-Bit, bei 45 mm/s 2.742 bzw. 2.830. Über Segmentgrenzen wird keine Zeit gutgeschrieben.

Über alle ganzen Innenlinien bleibt so nur einmal die Differenz ihrer äußeren Rundungsreste. Der Prüfer berechnet Anfangs-, End- und innere Teilstücke mit ⌈j·|e|/n⌉. Für ein Endstück ab i zählt er n−i Abstände, bis j im Anfangsstück max(0,j−2) und innerhalb einer Linie max(0,j−i−1). Ein ECMP-Rest wird einmal für das ganze Fenster addiert. Die Vorhaltgrenze berücksichtigt auch die Projektion kleiner E-Wünsche mit höchstens 9/8 des nominellen Verstärkungsfaktors und 2⁻¹⁶ relativer Rechenreserve. Das Halten eines Bruchteils beim Freigeben erhöht den vorherigen Vorhalt nicht. Die Zeit bis auf einen Schritt gilt nur für einen weiter geforderten Stand, der vollständige Abbau ab expliziter Anforderung ohne Neubuchung.

**Umfang und Gegenproben.** Pro Sollwert 3.752.238 Kombinationen der Periodenbildung einschließlich e = 0 und aller 41 Belegungen. Die weiter gefasste Rechnung bis zur jeweiligen nachgewiesenen Anforderungsgrenze deckt n = 2…64 bei 98 und n = 7…64 bei 45 ab. Sie prüft 505.612 bzw. 481.843 Teilstücke und begrenzt den Saldo dort auf 67 bzw. 37. Ein separater Hosttest umfasst 65.536 E-Vorbereitungen mit 18.674 Vorzeichenwechseln zwischen von null verschiedenen Buchungen und 18.090 Linien ohne Buchung. Bei 32 Linien mit n = 9 und a = 1,5 ergeben sich einschließlich ECMP 50 Anforderungen. Absichtlich gelöschter Rundungsrest ergibt 67, volle statt ungefähr fünf Prozent Zusatzquote 96. Beide verletzen die angenommene Ankunftsgrenze. Ein physischer Schrittverlust folgt daraus nicht.

Die Eingaben und Rechenfunktionen sind an #2992 gebunden. Die Bewegung muss die geprüften inneren Abstände, Timerannahmen und Vorhaltgrenzen einhalten. Erforderlich sind derselbe E-Ausgabebesitzer, durchlaufende Basis- und ECMP-Reste, anfangs kein Saldo und kein Vorhalt. Keine ausgelassenen Änderungen des Rundungsrests durch reine Nullbefehle, keine Unterdrückung von Schritten, Direktfahrt, Sperre oder Wechsel der Kalibrierung. Die tatsächliche DigitFlow-Regelung, das Erreichen der Sollgeschwindigkeit und die mechanische Toleranz sind hier nicht nachgewiesen.

## Einzelachsen am RF2000 Solo

**Der X32-Prüfpunkt von 98 mm/s entspricht in den untersuchten Fahrten 1.072 Takten pro nominalem Schritt.** Das ergibt sich am verknüpften Arduino-Programm #2992 mit 8, 30 oder 31 X-Schritten, 10 oder 24 belegten Plätzen und ohne aktive Nachschubbegrenzung. Der Planer speichert 14.939 Schritte/s, rechnerisch 98,038 mm/s. Die aufgerundete Periode entspricht 97,948 mm/s. Weder ein vollständiger Geschwindigkeitsaufbau noch die physische Einhaltung unter Interruptlast sind damit bewiesen.

### Werkskalibrierung und Rundung

Die Tabelle gilt für reine Einzelachsen mit auf die gewählten Mikroschritte umgerechneter Werkskalibrierung und ohne aktive DMS-Reduktion. Der Host-Mindestwert von einem Primärschritt/s gilt nach M220 und vor den Achsgrenzen. Die Spalte zum Mindestwert übersetzt ihn in mm/s. Für die Obergrenze fordert der Test nach M220 gezielt 1.000 mm/s bei 24 belegten Plätzen an. Die Plateauperiode ist die Rückgabe von `queuedEnergyPeriod(2 × vMax)` für gleich hohe Randgeschwindigkeiten. Die letzte Spalte rechnet nur diese Periode in mm/s um.

| Achse | Mikroschritte | Schritte/mm | Mindestwert | vMax in Schritten/s | Takte | Rechnerische mm/s |
|---|---:|---:|---:|---:|---:|---:|
| X oder Y | 16 | 76,19 | 0,013125 | 11.428 | 1.401 | 149,894 |
| X oder Y | 32 | 152,38 | 0,006563 | 22.857 | 701 | 149,787 |
| X oder Y | 64 | 304,76 | 0,003281 | 31.250 | 512 | 102,540 |
| Z | 16 | 1.280 | 0,000781 | 11.527 | 1.389 | 8,999 |
| E | 16 | 140 | 0,007143 | 3.472 | 4.609 | 24,796 |
| E | 32 | 280 | 0,003571 | 6.944 oder 6.947 | 2.305 oder 2.304 | 24,791 oder 24,802 |
| E | 64 | 560 | 0,001786 | 13.888 oder 13.900 | 1.153 oder 1.152 | 24,780 oder 24,802 |

Bei XY64 begrenzen die 512 Takte bereits vor der Lastrechnung. 31.250 Schritte/s bleiben eine darstellbare Obergrenze. Bei Z wird die Achsvorgabe von 9 mm/s zunächst auf 1.388 Takte abgeschnitten und die Periode anschließend aufgerundet. Bei E setzt die verknüpfte Werkzeuginitialisierung für 16, 32 und 64 Mikroschritte jeweils 72, 36 und 18 Timer0-Ticks und begrenzt die eingestellten 25 mm/s auf rund 24,80159 mm/s. Für E32 liefert der Achsterm je nach Schrittzahl 2.303 oder 2.304 ganze Takte. Sieben und 128 Schritte treffen jeweils einen der beiden Fälle. Die physische E-Ausgabe hat eine eigenständige Sperrzeit von mindestens 64 × I + 1 Takten pro Flanke. Eine kürzere Planerperiode darf daher nicht als nachhaltige E-Förderung gelten.

### Nachschub und Faktoren

Bei 30 reinen X-Schritten und XY32 bleibt die umgekehrte Vorschubreaktion bei geringer Belegung im Solo-Programm nachweisbar. Die Werte sind vorbereitete Obergrenzen in Primärschritten/s ohne tatsächliche Fahrzeit. Die Belegung ist ein Eingabewert des Planers. Ein tatsächlicher Start mit Warteeinträgen kann eine andere Belegung verwenden.

| Angefordert | 0 Plätze | 1 Platz | 2 Plätze | 9 Plätze | 10 oder 24 Plätze |
|---|---:|---:|---:|---:|---:|
| 60 mm/s | 744 | 1.376 | 1.920 | 4.295 | 9.142 |
| 98 mm/s | 700 | 1.337 | 1.920 | 4.923 | 14.939 |
| 150 mm/s | 677 | 1.316 | 1.920 | 5.351 | 22.857 |

M220 wirkt mit 25 bis 500 % auf den Vorschub. M221 mit 33 bis 300 % und DigitFlow mit 30 bis 100 % verändern die E-Menge vor der Primärachsenwahl. Bei einem DMS-Mengenwert von 30 % lässt die gekoppelte Einstellung frühestens 17 % Geschwindigkeit zu, bei 100 % frühestens 5 %. Nur eine X- oder Y-Primärachse verwendet den geschwindigkeitsbezogenen Q10-Faktor. Bei maximaler Reduktion mit Q10-Faktor 20.480 ergeben die drei XY-Maxima 571, 1.142 oder 1.562 Zielschritte/s. Unter 20 nominalen Schritten/s kann das ganzzahlige Ziel null sein. Für den Einzelschritt aus und in Ruhe bei einem nominalen Schritt/s erlaubt die Rechnung 640.000.000 Takte. Die Konstante 31.250 in dieser Rechnung steht für 2 × 16 MHz / 1.024. Sie bleibt unabhängig von der Wahl der Geschwindigkeitsgrenze.

### Kalibrierung und Nachweisumfang

Bei unveränderten übrigen Werksfeldern akzeptiert die Blockprüfung für XY 5 bis 170.666,65625 Schritte/mm und für Z rund 12,4 bis 50.412,30469. Für E beträgt das Minimum in den drei geprüften Fällen 2 Schritte/mm. Die Maxima betragen bei 6.000, 10.000 und 62 mm/s² jeweils 170.666,65625, 102.399,9921875 und 262.141,984375. Diese numerischen EEPROM-Grenzen lassen sich nicht auf Mechanik oder sinnvolle Einstellungen übertragen. Die separate Prüfung des E-Zeitgebers mit dem gespeicherten Partnerwert bleibt erforderlich. Beide Mikroschrittgruppen behalten die Modi 16, 32 und 64, Z bleibt auf 16.

Der Hosttest prüft je Gruppe alle 256 Moduscodes, die Nachbarn der Kalibriergrenzen, 6.816 DMS-Prozentpaare und 156.250 Kombinationen aus Rate und Q10-Skalierung. Für sieben Kalibrierungen durchläuft er je 2²³ Mantissen des positiven Primärzählers. Dessen Exponent skaliert die gerundeten Faktoren N × mm/Schritt und 16 MHz / N gegenläufig um Zweierpotenzen. Bei Werkswerten bleiben alle Zwischenwerte normal. Die Mantissen decken damit den Achsterm im binary32-Modell bis zum auf 2³¹ gerundeten Zähler ab.

Der AVR-Test führt die echten Funktionen für Geometrie und Vorbereitung in 694 Fällen aus, darunter 50 abgewiesene Werte am Planereingang und alle neun Kombinationen aus XY- und E-Auflösung. Er setzt eine vorbereitete Maschine, gültige Einstellungen und ganzzahlige Bewegungsgeometrie voraus. Gemischte Fahrten, die vollständige Befehlskette, die allgemeine IRQ-Frequenz und die nachhaltig erreichbare Geschwindigkeit bleiben offen.

## Reproduktion

[Prüfer und Aufrufreihenfolge](https://github.com/Nibbels/Repetier-Firmware/blob/9550fad4ba1c2be85bb0a1304d5277080b344bf1/research/task0032-ports/README.md#solo-verification-on-arduino-2992) · [Herkunft der Programme](Task0032-98-start.md#reproduzierbare-eingaben)

- Firmware `357988099d0d52480b8ea785bb44b8549069eb46`, Beobachter `0e71ea8a15103c89ce9c47b9260db9541e0947a2`
- Arduino #2992 SHA-256 `12c017339219d0682102cfa3cb3b3b8d0138366c6fbb161957244952fe1542a1`
- RF2000-X44 ELF SHA-256 `5a61a5cf499e61e3be886b259613d2255e41f6de6c5faec9df590e7309bd25d8`
- Binärfolge mit F5880 SHA-256 `0262606d11c0fd8ca2093642265d6eacfccb26ecd7d1d676843e103e8150f613`
