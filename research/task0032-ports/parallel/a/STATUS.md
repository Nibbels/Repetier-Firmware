# Chat A · Gemeinsame Zeitrechnung und Integration

Übernommen am 01.01.2027 auf [971deb03](https://github.com/Nibbels/Repetier-Firmware/commit/971deb03ecd23b69f7c24f9195c0439cbcae80f4).
Nur A integriert 0032/0039 mit den übernommenen 0044-Anteilen. [H3 erfüllt](https://github.com/Nibbels/Repetier-Firmware/commit/931d0719b7195678f52e9524e72f86b8b5d5ce16), H1, H2 und H4 offen.
Forschungsbasis da1be986. Prüfprogramme stammen von hier, Firmware aus
[c48c392c](https://github.com/Nibbels/Repetier-Firmware/commit/c48c392c0f0d8cd2fa074e57079126c48d5ed70c).
Bis 971deb03 ändern sich elf Aufgabenprotokolle. Die Push-Läufe
#3000, #1436 und #1956 sind grün. Die beiden ersten ZIPs stimmen bei
erneutem Abruf mit den [hinterlegten Prüfsummen](https://github.com/Nibbels/Repetier-Firmware/blob/971deb03ecd23b69f7c24f9195c0439cbcae80f4/coordination/tasks/Task0032-auto.md#eingaben-und-abgleich)
überein. RF2000-X44 Solo.

## H1 und H2 · Vollständige N88-Folgen und letzter Bewegungsslot

Stand 02.01.2027, 64cd6eef. [Drei vollständige Aufträge](reloc_active_end.md)
ab Reset mit N58 bei 146.449.280 und N88 bei 148.019.629,
148.070.422 oder 148.114.879. Beide Bauwege stimmen je Fall
byteweise überein. Alle acht Wiederholungsbits samt zweiter
Hälfte direkt erfasst. In allen Folgen 95 Ringbytes Spitze,
nach der N58-Pause kein weiterer Leerstand vor dem Ende, 842 E
netto und beide Heizungen aus. In der Reglerfolge kommt der
Rückpuls von Schicht 14 schon 151 Takte vor der Entnahme.
In der Folge mit der größten Wartezeit von N88 liegt der letzte
Regler zwischen den Abschaltbefehlen und erneuert nur das Bett.

Ab N88 je 2.645 Bytes. Von 7.923 Gruppen vertragen 7.913
rechnerisch einen ganzen E-Dienst bei den jeweiligen übrigen
Kosten. In zehn Gruppen ist der vorherige E-Dienst mindestens
879 Takte vorher beendet und das folgende Flag mindestens
273 Takte nach der bedingten Grenze fällig. 56 Gegenproben.

[200 zusätzliche M400-Fälle](reloc_lower_flat.md) mit
Vorhaltfreigabe schon vor der Entnahme und einem geänderten
Offset ohne Formabfrage. [Im verknüpften Programm](reloc_lower_slot.md)
muss der alte E-Vergleich nach einem Widerruf vor DIR noch
vor der nächsten Entleerungsfreigabe abgearbeitet sein.
2.720 Takte gegenüber höchstens 2.688 bis zum Flag.
Ab der wirksamen Freigabe bedingt höchstens 13.417 Takte
bis zum Rückpuls beim laufenden Vergleich oder 11.349
beim Neustart. Die Zeit für Z und den nächsten Wartebesuch
ist separat zu rechnen. 36 veränderte Stellen verworfen.

Nächster Abgleich für H1 und H2. Die späten E-Aufrufe innerhalb
des letzten Timer1-Slots mit echter Z-Veröffentlichung und der
ersten erneuten Freigabe verbinden. Für veränderte Empfangsfolgen
die übrige Arbeit und die Zahl der Dienste ab der ersten Abweichung
prüfen. Die Abschaltfolge mit getrennter Hotend- und Bettfreigabe
bei einer Verschiebung des letzten Reglers berücksichtigen.

## H1 und H2 · Richtungswahl, Regler und Wiederanlauf

Stand 02.01.2027, 64cd6eef. [Bei aktivem E-Nachlauf](reloc_lower_warm.md)
vergehen über die tatsächliche Mesh-Abfrage mindestens 2.749
Takte bis zur offenen Prüfung. Das alte Flag ist spätestens
nach 2.688 fällig. [Auch ohne Mesh-Abfrage](reloc_lower_rearm.md)
kann ein erneuter Versuch nach Z-Ausgleich keinen zweiten
Widerruf vor DIR am selben alten Vergleich ergeben. Bis zur
zweiten offenen Prüfung sind mindestens 2.737 Takte nötig.

[871 Starts mit Lüfter](reloc_thermal.md) enthalten 222
Reglerdurchläufe mit RX, TX und Hotend-Veröffentlichung.
Die reservierte Messung bleibt auch bei zwischenzeitlichem
Eintreffen der nächsten erhalten. [Sieben Wiederanläufe](reloc_thermal_resume.md)
mit zwei verschiedenen Quittungsreihenfolgen erreichen N62 ohne
weiteren Leerstand. 188 Motor, acht Vorhalt, Saldo null. In fünf
der sieben zweiten Reglerdurchläufe fällt B33632 zwischen
Reservierung und Verbrauch. E ist aktiv, noch kein neues RX-Byte.

[Mit späterem N88](reloc_active.md) erfolgt der Aufruf von N84
früher. 1.920 Starts um B33632 und 640 im zweiten Reglerdurchlauf,
97.280 UDR-Zugriffe je Bild. Die längste Zweiergruppe endet 306
Takte vor dem nächsten Byte. 82 Reglerdurchläufe mit Byteende
in der Hotend-Sperre und wartendem Byte an der E-Flanke.
Die ADC-Veröffentlichung liegt hier vor dem Reglerbeginn.

[Gemeinsame Grenzen für N58 und N88](reloc_active_budget.md)
decken 182.505 Empfangsgruppen unter den jeweiligen Annahmen ab.
Für N88 reichen in 96.691 Gruppen die vollen Kosten eines
E-Dienstes bei beliebiger Reihenfolge. In den übrigen 310
bleiben mindestens 273 Takte bis zum nächsten E-Flag ab der
jeweils berechneten Rückkehr. Bei anderer Vorgeschichte
die übrige Arbeit und die Lage der Nachbardienste neu begrenzen.

## H1 und H2 · Unterbrechung und Nachschub mit Lüfter

Stand 02.01.2027, 64cd6eef. [1.920 vorgegebene M400-Abläufe](reloc_lower_resume.md)
mit neuer Z-Korrektur vor oder nach DIR, darunter 480 mit zwei
Widerrufen vor DIR. Genau ein Rückpuls bei gegebener Bedienung.
[Die AVR-Prüfung](reloc_lower_dir.md) schließt unter den
regulären Bedingungen 720 der 960 eingesetzten Reihenfolgen
mit Widerruf vor DIR aus. Beim erneuten Start ist das Flag nach
höchstens 192 Takten fällig. Der Vordergrund braucht mindestens
279 bis zu den letzten beiden POP der Z-Berechnung. Die 240
Varianten mit einmaligem Widerruf bei laufendem Nachlauf sind
[oben gesondert betrachtet](reloc_lower_warm.md).

[46 Verschiebungen von N58](reloc_seam.md) mit M106 S128 bei N15.
16 Anschlüsse, 30 neue Anläufe, davon acht mit leerer Queue bei
N57. Bei acht Enden von N59 stehen noch ein oder zwei Rückschritte
aus. [640 aufeinanderfolgende Startzeiten](reloc_seam_phase.md)
um die Planerentscheidung auf beiden Bildern. Zwei benachbarte
Starts mit gleichem Empfangsende von N59 und gleicher Auswahl
von Timer1 trennen sich beim Laden des Ringzeigers von N58.
319 Anschlüsse, 321 Ablehnungen an der zweiten Prüfung. Bei zwei
Starts ist der Speicher beim Vergleich bereits weiter als r25.
Diese Zahlen gelten für das gewählte Fenster.

[Die acht Fortsetzungen bis N61](reloc_seam_tail.md) stimmen
bis N59 byteweise mit den ersten Aufnahmen überein. Alle dort
offenen Rückpulse liegen mindestens 42.395 Takte vor der
nächsten Grundbuchung. In N60 wird ein einzelner Gegenschritt
durch eine Grundbuchung ausgeglichen. Der folgende erreicht
bei der nächsten Verringerung des Vorhalts −2 und löst den
Richtungswechsel aus. Bei N61 jeweils 176 nominelle Schritte,
Saldo null, Vorhalt fünf. Die Queue ist weiter gefüllt.

## H1 · E-Reservierung am aktiven XY-Slot

Stand 02.01.2027 auf 64cd6eef. Bei Advance, Start mit
ausgeglichenem E und einer Spanne der Grund- und ECMP-Buchungen
bis 16.382 Schritten ist [die Reservierung immer frei](reloc_lower_reserve.md).
Das gilt für die 842 Schritte der Lüfterkontur. Auch an den
vier eingesetzten Sperrwerten wird die Reservierung in höchstens
vier Vergleichen wieder frei. 4.915.200 Fälle mit Advance,
300 ohne, 60 unterbrochene Entleerungen und 240 Mischläufe.
Zeit bis zur Folgebuchung oder Entleerung und die Auswahlfristen
bei kurzer Wiederholung bleiben gesondert nachzuweisen.

## H1 · Folgefahrt nach Lower und M400

[960 Hostfälle](reloc_lower_follow.md) auf 64cd6eef. 576 vorgegebene
Folgefahrten beginnen noch mit alter Korrektur. 480 übergeben einen
Rest ans letzte M400. Alle erreichen das neu veröffentlichte Ziel bei
gegebener Bedienung. [Auf beiden ELF](reloc_lower_tick.md)
ist die Veröffentlichung ab wirksamer Übernahme bei regulärer
Bedienung und ausbleibendem Schutzablauf auf 6.662.656 Takte
begrenzt. [Physischer Dienst bei flacher Folgefahrt](reloc_lower_clock.md)
mit den AVR-Zeitprüfungen in 1.680 Hostfällen. Bedingt
130815 + 158797 × n + 65280 × k Takte für n > 0 und höchstens
k ausgelassene Besuche. Unterbrochene Fortsetzung, neue Ziele
und Erreichbarkeit der Zeitvoraussetzungen bleiben gesondert zu prüfen.

## H2 · N197 mit laufendem Bauteillüfter

[12.160 Lagen mit M106 S128](reloc_fan.md) ab dem veränderten
Vorlauf. Je Bild 231.040 gelesene Bytes. Bei tatsächlich
folgendem Byte mindestens 22 Takte bis zum dritten Byteende
und bedingt mindestens acht mit den geprüften Timerkosten.
Am Paketende 21 und sieben Takte zum rechnerischen dritten
Byteende. Keine allgemeine Frist für andere Vorgeschichten.
[Vier Fortsetzungen bis nach M400](reloc_fan_post.md) ergeben
155.310 Takte von der vollständigen Bestätigung bis zur erhöhten
Belegung für N197. Je 16 Schichten, netto 842 E-Schritte, Z und E
am Ende ausgeglichen.

## H2 · N197 bei E-Dienst und ADC-Veröffentlichung

[2.560 Lagen mit Nachlauf](reloc_x_adc.md) auf beiden
X44-Programmen. Je 48.640 Byteenden und 47.846 vollständige
Gruppen bis zur RX-Lücke. Im engsten Fall 1.227 Takte
gemessen und 1.259 bedingt angesetzt bei 1.280 bis zum dritten
Byteende. Mit freien Lüfterzweigen allein für B42240 und
sonst gleicher Restarbeit sind es 1.276. Die neue [Lüfterfolge](reloc_fan.md)
prüft alle 19 Paketlagen um B42240 ab veränderter Vorgeschichte.
Vier dieser Starts sind bis nach M400 verfolgt.

## H1 · Erster Vordergrundbesuch nach M400

[Ausstehender Lower](reloc_drain_lower.md) wird im regulären
Processing-Besuch vor dem nächsten G-Code übernommen.
Beide X44-Bilder, zehn abgewiesene Gegenproben. Die Berechnung
des Z-Ziels steht im selben Besuch vor dem DMS-Dienst.
Ein bereits nachgezogenes Motorziel ist damit noch offen.

## H1 · Gemeinsame Frist ab letztem Queue-Eintrag

[Rest von M400](reloc_drain_bound.md) einschließlich Widerruf vor
DIR, offener XYZ-Probe und erneuter Freigabe. Unter den regulären
Timer- und Vordergrundbedingungen höchstens vier Abschnitte.
Geprüft an den beiden Programmen, den zehn bisherigen Enden und
zusätzlichen arithmetischen Gegenproben. Frist ausdrücklich bedingt
auf ausbleibenden Timer5-Ablauf, keine Zusage bei beliebigem Hosthalt.

## H2 · Vollständige Startlagen von N138 vor der Watchdog-Rückkehr

[X mit auslaufendem ok 133](reloc_x_ack.md). Beide X44-Bilder
stimmen für 21.246 dichte Starts und eine späte Kontrolle
überein. 308.256 UDR-Lesungen je Bild, 422 Zweiergruppen,
maximal 677 bis UDR, 726 bis RX-RETI und 810 bis zur zweiten
Rückkehr. Alle drei X-Schritte, beide Heizfreigaben und WDR
erreicht. Im Regler kein E-Puls und keine ADC-Publikation.
Gilt für dieses gemeinsame Präfix bis Rückkehr, H2 bleibt offen.

## H1 · Korrektur der Restarbeit bei offener Positionsprobe

[Zwischenziel S](reloc_drain_variation.md#korrektur-für-eine-noch-laufende-mesh-berechnung)
berücksichtigt eine über das Queue-Ende laufende Interpolation.
10 von 27 modellierten Folgen überschreiten die bisherige
Dreipunktrechnung, alle erreichen den richtigen Endpunkt.
Zwei negative Kontrollen. Keine nachgewiesene Maßabweichung.

## H1 · Bedingte Vordergrundgrenze bei M400

[Timer5 und Warteprüfung](reloc_drain_progress.md). Zwischen zwei
Prüfungen bei regulärem M400 kann der periodische Dienst die
Timer5-Frist höchstens einmal erneuern. Bis zur Prüfung oder zum
Ablauf des Vergleichs höchstens 6.400.512 Takte. Kein Beleg
für das Ausbleiben des Ablaufs. Beide ELF und acht Gegenproben.

## H2 · Aktive Bewegung mit auslaufender Bestätigung

[TX und Kredit](reloc_tx_credit.md) auf sechs V1-Paaren. Von 402
Reglereintritten haben drei TX-Restbytes. Bei aktiver X- bzw.
Z-Fahrt bleiben in beiden Fällen mindestens 1219 Takte zwischen
letzter TX-Rückkehr und frühestem RX-Ende mit fünf Plätzen
ab demselben Präfix. Beim dritten Eintritt läuft RX bereits,
die Bewegungsqueue ist leer. Keine Übertragung auf andere
Statusantworten und Vorgeschichten.

## H2 · Sieben RX-Randbytes tatsächlich abgeschlossen

[Nachlauf](reloc_reg_tail.md) auf beiden Bildern, sieben
identische Paar-Präfixe mit neuen identischen CPU-Nachläufen.
Timer1-RETI an alter Grenze R0+31896, durch den CALL
5 Takte bis RX-Auswahl, 87 bis RX-RETI. Maximal 170
Takte bis UDR und 219 bis RETI ab Byteende. Ring bytegenau,
FIFO leer, kein Verlust. Damit insgesamt 30.625 tatsächliche
UDR-Lesungen des gebundenen 640er-Präfixbereichs einschließlich
der sieben Nachläufe. Keine Verallgemeinerung auf später
ankommende Bytes oder Watchdog-Feed.

## H2 · Watchdog-Eigenzeit und sieben RX-Randbytes

[Watchdog-Kosten](reloc_watchdog_cost.md): 203 PC-Adressen,
keine Zyklen im direkten Aufrufgraph, auf beiden Bildern
331 eigene Takte inkl. RET, 5 für CALL. Bei wieder
zulässigem RX und keinen höheren Diensten spätestens nach
dem Folge-LDS ergibt die Rechnung für das älteste der
sieben offenen Bytes <=552 Takte bis RX-RETI. Bedingt,
nicht die beobachtete Fortsetzung oder Nachweis des Feeds.

## H2 · 13 spätere Reglereintritte ab N59-Aufruf

[Spätere Regler](reloc_reg_late.md), erneuter Paarabgleich aller
16 C-Folgen. Sechs Eintritte bei aktivem reinem Z (beide
Heiz-CLI beobachtet), sieben bei aktiver X-Fahrt mit E-Lead,
davon einer mit beiden Heiz-CLI, zwei mit einem, vier ohne
bis zum Schnitt. Kein TX am Eintritt, in allen beobachteten
Intervallen kein RX, TX, E-Buchung oder E-Puls. Ein tatsächlicher
COMPA-Dienst bei noch freigegebenem COMPA, aber p=0, Lead=2,
danach COMPA aus. Der TX-Schnitt von D fehlt auch dort. Keine
Aussage zu nicht erfassten späteren Eingangszuständen.

## H2 · Vollständige 640er-Phase an R0

[Reglerphasen](reloc_reg_phase.md): echte AVR-Wiederholungen
auf beiden ELF-identischen Bauwegen für S=R0..R0+639,
640 identische Rohdatenpaare. 30.618 UDR-Lesungen, sieben am
Watchdog-Schnitt noch nicht gelesene Bytes, kein Verlust.
Maximal 566 bis UDR und 615 bis RETI; 29.345 vollständige
Fenster mit bedingter Grenze <=900 (380 Reserve). 1.273
Randlesungen ohne 1280er Zusatzhorizont. Kein COMPA/TX,
keine neue X/E-Buchung bis zum Schnitt. Keine Verallgemeinerung
auf spätere Regler, frühere/längere Sendefolgen oder Barrieren
nach dem Watchdog-Aufruf.

## H1 · Endliche Z/E-Restarbeit nach regulärem Retirement

[Restarbeit und Gegenproben](reloc_drain_variation.md): Nach
dem letzten Queue-Eintrag ohne neue Aufträge/äußere Änderungen
keine frischen Advance- oder SenseOffset-Buchungen. Höchstens
eine wirksame Lead-Freigabe, höchstens ein noch ausstehender
SenseOffset-Lower. E-Pulse <= abs(p0)+h0, signed netto p0-h0;
ohne noch ausstehende XYZ-Probe gilt die einfache Z-Rechnung. 12.007
arithmetische und 288 Host-Fälle, zwei negative Kontrollen.
M400 wartet auf das veröffentlichte Ziel, nicht ausdrücklich
auf einen noch nicht übernommenen Reset; realer Zeitpfad und
Vordergrundversorgung bleiben offen. Kein H1-Abschluss.
Neun weitere [Host-Fälle am echten SenseOffset-Owner](reloc_drain_variation.md#ergänzung-tatsächlicher-vordergrund-owner)
prüfen den positiven Commit-Cut und den ausstehenden Lower
nach modelliertem Queue-Retirement; gezielte Guard-Mutation
wird verworfen. AVR-Vordergrundtermin weiterhin offen.

## H2 · Vollständige Fenster in den 16 C-Folgen

[Die ergänzende Kostenrechnung](reloc_reg_stream.md) bindet beide
Archivpaare, die 16 Rohdatenpaare und die zeitgleiche frühere
pause-Vorgeschichte. 9.640 vollständige Empfangsfenster ab S,
14 mit zwei RX. Unter der Bedingung unveränderter Restarbeit
und den gebundenen Timerlagen liegt jede berechnete Rückkehr
unter 1.280, höchstens 1.203 Takte (beobachtet höchstens 910).
Bei 144.018.719 kommt die RX-Auswahl bei +160 schon vor dem
Überlauf-Flag +161, damit RX-RETI bei +242. Die stumpfe
Summe 1.348 wäre zu breit. Gleichstand nicht zugelassen.
Drei Bytes mit zu kurzem Horizont am Ende der Aufnahmen
bleiben von dieser Zusatzrechnung ausgenommen. Cs Paarprüfung
hat auch ihre tatsächlichen Empfänge geprüft. Kein Transfer
der Restarbeit auf andere Auswahlfolgen.

## H1/H2 · Reglereintritt vor N59, keine neue X/E-Freigabe

[45 Eintritte der 16 C-Folgen auf beiden Bildern](reloc_reg_head.md)
mit erneut geprüften Rohdaten. Acht haben TX aktiv: drei mit
reiner Z-Fahrt N56 und fünf im Leerlauf. Bei N56 liegen mindestens
110.000 Takte bis zum möglichen Ende, gegenüber maximal 28.799
bis H₂ in den vier Eingangslagen. Die einzelne Differenz beträgt
mindestens 84.170. Die neue Planerprobe prüft die 154 Z-Schritte
bei allen 41 Belegungen. Vor N58 ab R0 = 144.860.601 ist TX aus;
unter unveränderter Vorgeschichte kann auch kein späteres
N58-Byte TX im selben Reglerdurchgang aktivieren. Die offene
Frage betrifft nun vorgezogene Eingänge mit einer anderen
Queue bei R, späteren Regler beim aktiven N57 oder nach N59
sowie RX ohne TX. Keine allgemeine Frist aus der Messung ableiten.

## H2 · Der Regler kann keinen neuen X-Auftrag veröffentlichen

[Beide Programme und alle sieben IRQs](reloc_reg_queue.md).
Zwischen R und dem Watchdog-Aufruf nach den Heizentscheidungen
kann sich die Bewegungsqueue nur leeren. Cs fünf Fälle mit bis
zu 20 Restenden nach Leerstand können dort den produktiven
X-Weg nicht erreichen. Bei vollständig fehlender nächster
Quittung frühestens 5.760 Takte bis zum ersten Ende aus neuem
Kredit. Für einen produktiven X-Weg zuerst eine bei R bereits
verfügbare Bewegung und die genaue TX-Reihenfolge nachweisen.
B d9390045, C 8602cc7f, D cba02d1b abgeglichen. Derzeit keine
weitere Aufnahme beauftragt.

## H1/H2 · Stabile Z-Korrektur und die zehn Enden bei M400

[Ab regulärer Leerlaufepoche](reloc_idle_z.md) genügen für ein
erreichbares, festes Ziel 136.178 Takte pro Z-Schritt unter den
Dienstbedingungen. Die Zeiten bis zum nächsten Vordergrundzugriff
und für einen möglichen erneuten Widerruf sind getrennt zu behandeln.
In allen zehn Aufnahmen liegen die letzten Z-Flanken schon vor
dem Leerstand. Danach ein bzw. zwei E-Rückpulse bis +355 bzw.
+2.967, Netto-Endstand 842 bzw. 896.

## H1/H2 · Kein M400-Zugriff im V2-Empfangsende

[Bis hinter N273](reloc_tail_queue.md) bleiben selbst mit nur
512 Takten je Innenabstand und ohne Nachschub mindestens
23 / 7 / 10 / 9 Plätze belegt. Auf allen vier Fahrten liegt
schon die FIFO-Veröffentlichung von N271 hinter dem Fenster.
Die Entleerung am tatsächlichen Fahrtende ist gesondert zu prüfen.

## H2 · Vier V2-Fahrten auf Native #1443

[Temperatur, Watchdog und Öffnungen](reloc_short_clock.md).
357 von 357 Erneuerungen rechtzeitig, mindestens 1.495.367
Takte vor der Timer3- und 1.457.779 vor der Timer5-Grenze.
Bei Verkürzung der 500-ms-Pause wird das erste Byte von N238
in höchstens 1.130 Takten gelesen. Die folgende Auswahl kann
abweichen. Alle vier bisherigen Rohspuren bleiben bytegleich.

## H2 · Grenze für die Übertragung auf andere Paketzeiten

[Alle vier V2-Fahrten](reloc_slack.md) bei fünf offenen Rahmen
und unveränderter Pause vor N238. Je Rahmen trifft mindestens
eine RX-Auswahl genau das Byteende. Damit erzwingt bereits ein
einziger Takt zusätzlicher Verzögerung des ganzen Rahmens
eine andere Auswahl. Die [gemeinsame Fristrechnung](reloc_stream.md)
braucht für diesen Fall eine neue Begrenzung der übrigen Arbeit
und der Timerzustände. Eine andere Auswahl für sich ist kein
Empfangsfehler.

## H2 · Gemeinsame RX-Frist der sechs V1- und vier V2-Aufträge

[Gesamter Empfang ab G28](reloc_stream.md) mit 24.179 V1- und
7.926 V2-Wartezeiten ab N15 sowie 69 und 67 aus der Einrichtung.
Der gemeinsame V2-Vorlauf und jede Einrichtung zählen einmal.
Die fünf Restfälle der ersten V2-Rechnung sind über die PWM-Phase
abgedeckt. Bei den gegebenen Timerfolgen und der jeweils angesetzten
übrigen Arbeit reicht die Grenze bis zur nächsten RX-Lücke von
1.239 bzw. 1.233 Takten. Beiden Archivpaaren ist die gleiche
Rechnung zugeordnet. Ein neuer Hostverlauf kann die erforderlichen
Eingangsbedingungen ändern.

## H2 · Reguläre COMPB-Kosten an jedem vierten Aufruf

[Beide Originalprogramme](reloc_light.md) liefern für
durch vier teilbare Aufrufnummern bei höchstens einer
TOV3-Quittierung die Grenzen 390 bzw. 776 mit Veröffentlichung.
Außerhalb der beiden WDI-Phasen sind es 322 bzw. 708.
Damit lassen sich die fünf offenen Wartezeiten ab N238 und
gleiche Konstellationen vor der Sendepause enger begrenzen.

## H2 · Gemeinsame Vorgeschichte N15 bis N46

[Neuer Schnitt nach X458](reloc_cruise.md) in fünf Abläufen je
Bauweg. B27436 läuft verschachtelt im Timer1 zu X458. Der alte
Schnitt nach X457 trifft nicht mehr zu. Bei den 704 Bytes bis
N46 erfolgen die Lesungen bis +553 und die Rückkehr bis +602.
Der Nachweis verschobener Drahtenden setzt dieselben
Interruptentscheidungen voraus.

## H2 · Bis zur nächsten RX-Lücke in 129 V2-Sendefolgen

[Gemeinsame Grenze](reloc_resume_bound.md) für 3.031 Wartezeiten
zwischen N238 und N273. Die Zeitanteile für den Regler und
Timer1 setzen die jeweils angegebenen Zustände voraus. Bei
275 und 500 ms genügen die bedingten COMPB-Kosten von D für
alle Fenster. Bei 0 und 200 ms sind für fünf Wartezeiten engere
Preise erforderlich. Der Zeitverlauf zeigt jeweils vollständigen
Empfang. Im Bericht für 500 ms sind N254-Paare und Zeitfenster
jetzt getrennte Felder. Beide Prüfer auf beiden Archivpaaren
gleich und mit gemischten Paaren abgewiesen.

## H1 · Zeit bis zum nächsten E-Schritt bei wechselndem Fluss

[Veröffentlichte Folgeaufträge](reloc_held.md) bei höchstens
375 Primärintervallen und einer offenen positiven Buchung.
Unter den Bedingungen für die Timer1-Vergleiche genügt die
Summe der verlangten Perioden plus 32.215.277 Takte. Für
die sechs gemessenen Konturen ist die zusätzliche Bedingung
bei kurzen Zielen mit mindestens 528 Takten Abstand eingehalten.
Ohne Nachschub bleibt der Zeitpunkt des Entleerungsaufrufs
maßgeblich.

## H2 · Bis zu 20 ausstehende Byteenden

[Zusätzliche Klasse nach M105](reloc_twenty.md) zu den
[fünf Verläufen von C](https://github.com/Nibbels/Repetier-Firmware/blob/8602cc7fa1dae243e10ff3ad468abf8cb02908a9/research/task0032-ports/parallel/c/current_reg.md).
Auch bei 20 Restenden können in dieser Klasse höchstens zwei
beim betrachteten Timer1 übrig sein. Die zulässige erste Phase
einschließlich Zusatzpausen beträgt 164 Takte bei X bzw. 298
im Leerlauf. Bei C sind es 137. Verlangt werden unter anderem
die übertragbaren Vordergrundöffnungen und bei 19 oder 20
Enden ein dritter Timer1-Vergleich bis +9.015. Die konkreten
Folgen von C haben bereits vor der CLI keinen Rest mehr.

## H2 · Vier V2-Wiederanläufe

[129 Sendefolgen ab N238](reloc_resume.md) auf den beiden aktuellen
Programmen. Eine neue Pause vor N244 bei 500 ms teilt die alte
erste Folge. N254 trifft jetzt vor X8170 ein. Bei 275 ms fällt
das Flag X8108 schon 63.713 Takte nach dem ersten Ende N238.
Die alten Zeitgrenzen sind damit für diese Fahrten widerlegt.
Beide Archivpaare liefern die gleiche Auswertung, das gemischte
Paar wurde abgelehnt.

## H2 · Fortschritt auf Timer5

[Sechs erneute native Läufe](reloc_progress.md) mit 793
Erneuerungen bestätigen den vollständigen Weg über die beiden
Heizkanäle bis zur Fortschrittsprüfung. Der kleinste Abstand
zur Timer5-Schutzgrenze beträgt 1.449.602 Takte. Für PA7 sind
die 2.487 fallenden Fenster aus den COMPB-Diensten abgeleitet.
Die Schätzung setzt das Rücklesen des Ausgangs voraus.
Keine direkte Messung am Pin.

## P0, V2 und periodischer Ausblendwechsel auf dem gewählten Paar

[Strenge Prüfung](reloc_pair.md#strenger-vergleich-am-original)
mit 48 erfüllten Bedingungen und 470 Gegenproben auf dem
Originalarchiv #3007 abgeschlossen. Gegenüber der separaten
Prüfung von #3006 sind ausschließlich Verweise auf temporäre
Dateipfade zusätzlich zur Eingabezuordnung verschieden. Der
LTO-Neubau reproduziert alle vier Ladebilder. [Kurze V2-Fahrten](reloc_v2_bind.md#vergleich-auf-f37aed6b)
und [beide periodischen Verläufe](refresh_bind.md#ergebnis-auf-3006-und-1442)
auf dem nativen Gegenbild wiederholt und zugeordnet.

## 0039 und gemeinsame Zeitrechnung

[Wiederholung der vier Gegenlinks und des Starts](reloc_native_pair.md)
sowie [CLI und CMake](reloc_cmake.md#x44-auf-64cd6eef) auf dem
neuen Paar bestanden. Beide [Archive sind gesichert](https://github.com/Nibbels/Repetier-Firmware/blob/e79b66ee4483fa6b14a9860da6cffc5121c2d849/coordination/tasks/Task0032-auto.md#dauerhafte-eingaben-für-den-schichtstand).
[Reglerarbeit](reloc_fg.md) in allen 402 positiven Durchgängen
6.690 bis 6.734 Takte. 6.704 ist keine allgemeine Untergrenze.
Mit den dortigen Zusatzbedingungen genügen 6.637. Die
[zusätzliche Rechnung von D](https://github.com/Nibbels/Repetier-Firmware/blob/5449b48074777ca7f955a09fc1194378ac5d1f62/research/task0032-ports/parallel/d/credit_tx.md)
mit 6.585 bei anderen Voraussetzungen und
[die erste N64-Freigabe](https://github.com/Nibbels/Repetier-Firmware/blob/5449b48074777ca7f955a09fc1194378ac5d1f62/research/task0032-ports/parallel/d/credit_next.py)
auf 5449b480 mit sieben Tests wiederholt. Beide Anwendungen
verlangen einen Nachweis der Ausgabe und Belegung am selben R.

## Für B, C und D · 64cd6eef bestätigt beide X44-Bilder

[Arduino #3007](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53179846585), [Native #1443](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53179846530)
und [Simulation #1963](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53179846626) sind grün.
[Direkter Paarvergleich](reloc_pair.md#f37aed6b-und-64cd6eef) von
#3006/#1442 zu #3007/#1443 bestätigt identische ELF, HEX und
Prüfeingaben für Bewegung und Transport. Die bisherigen Versuche
auf dem Programmpaar f37aed6b gelten damit auch für diese Binärdateien.
Bitte keine zusätzlichen Druckfahrten allein wegen des Werkzeugwechsels.
Eingebetteter P0-Bericht grün, 48 Prüfungen und 470 Gegenproben.
Die unabhängige Wiederholung und der Abschluss liegen bei A.

## Takte und Temperatur vom Start bis zum Abschalten

[Alle 793 Temperaturticks](reloc_service.md) aus den sechs V1-Fahrten
mit den beiden Heizkanälen verknüpft. 402 positive Paare,
390 frühe und ein spätes Nullpaar. Höchstens 2.223 Timer3-Ticks
bis zur Erneuerung aus dem ältesten zulässigen Chargenstempel,
27 ms ab Veröffentlichung, 131 ms seit der vorherigen Beobachtung
des Hotends. Die kalten Durchgänge 21, 42 und 63 verlieren
einzelne Berechtigungen ohne eingeschaltete Heizleistung. Timer5
wird separat nachverfolgt.

Ds [Timer0](https://github.com/Nibbels/Repetier-Firmware/blob/73b87da29d9ebb65099119d6f5fcbeca5290a069/research/task0032-ports/parallel/d/solo6.md), [letzte zwei Zeichen](https://github.com/Nibbels/Repetier-Firmware/blob/73b87da29d9ebb65099119d6f5fcbeca5290a069/research/task0032-ports/parallel/d/tail_shared.md),
[Altersgrenzen](https://github.com/Nibbels/Repetier-Firmware/blob/73b87da29d9ebb65099119d6f5fcbeca5290a069/research/task0032-ports/parallel/d/heat_age.md), [Anlauf](https://github.com/Nibbels/Repetier-Firmware/blob/73b87da29d9ebb65099119d6f5fcbeca5290a069/research/task0032-ports/parallel/d/heat_age_boot.md)
und [Einteilung der 734 ersten Positionen](https://github.com/Nibbels/Repetier-Firmware/blob/73b87da29d9ebb65099119d6f5fcbeca5290a069/research/task0032-ports/parallel/d/burst_edges.md)
mit den dort genannten Eingaben und 21 Gegenproben erneut geprüft.
Die Ergebniszeilen mit LF haben die angegebenen SHA-256. Für
die neun A-Eingaben zur Positionseinteilung gilt ab23e7fe.
Die Grenze 14.962 bis zur Timer0-Quittierung gilt ab 16 Ticks
unter den angegebenen Bedingungen einschließlich höchstens einer
TOV3-Quittierung je COMPB. Die zwei letzten Zeichen in 12.314 Takten
setzen das Ende weiterer Ankünfte voraus.

## Materialbilanz und 0044 auf #3006 und #1442

[Retract, Rückkehr und Ausblendgrenze](verify-crossing.md#reine-e-befehle-und-druckbahn-auf-f37aed6b)
bestehen auf beiden X44-Bildern. Die [1.000er-Diagonalen](diagonal.md#wiederholung-auf-f37aed6b)
mit Advance 0, 20 und 30 ms erreichen je 512 netto bei 0, 3 und 17
Rückpulsen. Auch die Paarläufe zu [Vorlauf](reloc_credit.md),
[Bedienung](reloc_capacity.md), [Rückstand](reloc_debt.md) und
[Warten](reloc_ewait.md) bestehen unter ihren angegebenen Bedingungen.
Die einzelnen Tests setzen weder eine garantierte Ankunft nächster
Befehle noch einen echten Materialfluss voraus.

## Buchungen, Intervall und kurze V2-Fahrten auf #3006 und #1442

[4.952 von 5.052 Buchungen](reloc_cover.md) haben gleich genügend
gerichtete Pulse. Die 100 übrigen sind nach höchstens 26.157 Takten
gedeckt. Bis zur folgenden Buchung bleiben dann mindestens 107.303.
Die letzte E-Flanke kommt bis +957 nach Y, N230 M114 beginnt erst
bis +38.922. [Sechs Einstellungen](reloc_cooldown.md) prüfen
einschließlich geteilter Intervalle von 255, 256 und 893.

[Zwei zusätzliche V2-Pausen](reloc_short.md) von 0 und 200 ms
mit identischen Paarergebnissen. Alle vier Dauern erreichen
7.802/0/254/896. [Sechs WDRF-Verläufe](reloc_native_pair.md) nehmen
je 127 Bytes entgegen, maximal 374 Takte bis zum Lesen.

## Sechs V1-Konturen und 6.180 E-Freigaben

[Nachprüfung auf #3006 und #1442](reloc_six.md#nachprüfung-mit-3006-und-1442)
mit dichter Prüfung der Zeitfenster bestanden. Alle 21 Grunddateien
stimmen überein. [Beobachtung von TIMSK0](reloc_arms.md#gemeinsames-ergebnis-der-sechs-fahrten)
mit 74 Gegenproben. Bei 24 Freigaben ist die Z-Korrektur offen,
bei vier davon ist auch RX oder TX beteiligt. Das fehlerhafte letzte
Byte von N91 wurde erkannt und N91 nach Wiederholung genau einmal
ausgeführt. Die [ACK-Prüfung von D auf 6fc48bbd](https://github.com/Nibbels/Repetier-Firmware/blob/6fc48bbd5a48e13667863bb1106bd6ebbd07b89c/research/task0032-ports/parallel/d/next_ack.md)
ist reproduziert. Die beiden Berichte und neun Tests stimmen.
Die weiterführenden Übergänge an N55 und N57 untersucht
[C auf 1177f68d](https://github.com/Nibbels/Repetier-Firmware/blob/1177f68d2464eea83f77460322321f187e30d30f/research/task0032-ports/parallel/c/current.md).

## Fortsetzung ab 134.770.142

[Erste geprüfte Grenze im Pilotlauf](reloc_burst.md) mit
ausstehender Z-Korrektur und neuer E-Anforderung. Ein Takt
verschiebt die Lesung vom alten Auswahlpunkt hinter die
Freigabe. Die ersten beiden Lesealter steigen dabei auf 766 und
210 Takte. Die Anschlüsse von N59 bis N61 gelingen. [Alle 127 Lagen und zwei Nachbarfälle](reloc_burst.md#anschluss-bis-zur-entnahme-von-n61)
mit 14 Gegenproben und die beiden bisherigen Nachschubversuche
bestanden. Die Heizprüfungen liegen außerhalb des betrachteten
Empfangs. Ds [Verknüpfung von C und X](https://github.com/Nibbels/Repetier-Firmware/blob/c2775f75e1cf1b2a59b3c581f9e7024d47234277/research/task0032-ports/parallel/d/credit_x.md)
auf c2775f75 mit Cs 6572c9a9, #3006 und #1442 erneut ausgeführt.
Ergebnis `791f269d5693204eb49de99a77a977d39c1f588263c94ff4fb0114a7abb0f987`
und vier Tests bestätigt. Eine Übertragung auf andere Reglerlagen
erfordert deren eigene Zeitrechnung.

## H1 · Bewegung auf beiden Programmen f37aed6b

[Arduino #3006 und Native #1442](reloc_native_pair.md) bestehen
jeweils die folgenden Prüfungen auf dem X44-Bild.

* [Versatz mit je zwei Richtungen](reloc_retract.py) ergibt bei
  0,4 und 1 mm 112 und 280 Flanken je Richtung. Der E-Saldo ist
  ausgeglichen. Die Distanz bestimmt der G-Code.
* [Drei Z-Hub-Folgen, M400 und Wiederanläufe](reloc_ewait.md)
  sowie [frühe und späte Folgeplanung](verify-crossing.md)
  stimmen überein. Nach dem Hub jeweils 36, auf der 20-mm-Bahn
  293 E-Flanken. Diese Versuche steuern die Neuberechnung gezielt.
* [E-Rampen](reloc_debt.md), [reines E](reloc_capacity.md) und
  [Arbeitsgrenzen](reloc_credit.md) stimmen auf den beiden
  Programmen unter den dort genannten Voraussetzungen überein.
  In den zwei reinen E-Fahrten mit beiden Timern liegt die Spitze
  bei zwei Schritten. Die bedingte Grenze bei I = 36 beträgt vier.
* [80-mm-Profil](reloc_speed.md) und [C27/C28](reloc_math.md)
  ergeben 58,379 mm/s bei 98 mm/s Vorgabe in der Mitte, mit
  gleichen 17.081 Beobachtungen. Die Rechenwege und der
  Einzelbetrieb bleiben erhalten.

## E, Z, Empfang und Heizung aus demselben Lauf

[Die erneuten Freigaben](reloc_arms.md) in steady und ack auf #1442
zeigen unterschiedliche Zeitlagen. Bei N91 wartet das letzte Byte
während des aktiven Reglers, die UART liest nach 66 Takten.
Bei N107 schaltet der TX-Dienst den leeren Ring ab. Das erste
Byteende ist erst 1.934 Takte nach der E-Freigabe möglich.
Die Grunddaten für steady, aligned, pause und ack stimmen mit
dem Piloten überein. Für die 127 verschobenen Ankünfte bei
laufendem E und ausstehendem Z wird die Fortsetzung geprüft.

## X44 auf f37aed6b · P0, Start und Timer

[Strenge Prüfung und Gegenlinks](reloc_native_pair.md) auf #3006
und #1442 bestanden. 48 von 48 sowie 470 Gegenproben mit 64cd6eef.
Die eingebettete alte Prüfung bleibt getrennt. X44 hat in beiden
Bauwegen 712 Byte konservative SRAM-Reserve.
[CLI und CMake](reloc_cmake.md#schichtstand-f37aed6b) reproduzieren
das native Programm. Die [Auswahl der Messpunkte](reloc_scan.md)
stimmt auf beiden Wegen mit #3000 überein.

Die [Zeitrechnung ab 16](reloc_17.md#erweiterung-ab-16-im-selben-lauf)
ergibt auf beiden X44-Programmen 3.946 und 3.453 bis OCR0B sowie
15.851 bis zur Überlaufquittung. Es gelten die dort angegebenen
Voraussetzungen für den Vorlauf, TOV3 und jedes positive autonome
Reststück. [Uhren und weitere Klassen](reloc_timer.md) wiederholt.
Für das Folgepaar bleiben Bindung und eigene Prüfung erforderlich.

## P0-Prüfwerkzeuge 64cd6eef

[64cd6eef](https://github.com/Nibbels/Repetier-Firmware/commit/64cd6eefc3847c3d96bcda732c37d0db136f45ec)
ändert sieben Prüfmodule. Seit f37aed6b zusätzlich drei Aufgabenprotokolle,
unveränderte Firmware. Die [Abhängigkeiten](link_consumers.md#aktuelles-programm-f37aed6b)
für #3006 und #1442 sind gegen die Ausgangsarchive geprüft.
[Arduino #3007](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53179846585)
und [Native #1443](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53179846530)
bestanden. [Simulation #1963](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53179846626)
ist grün. [Wiederholung](simulation.py) und beide Originalarchive stimmen
überein. 3.200.000 Operationen ohne verfrühte Freigabe.

[D auf 7bc28a60](https://github.com/Nibbels/Repetier-Firmware/blob/7bc28a6004bb531f66d9b732378776d3b13ee9c2/research/task0032-ports/parallel/d/STATUS.md)
hat den produktiven X-Weg auf #3006 und #1442 neu geprüft.
A hat die Voraussetzungen mit den vollständigen Abläufen abgeglichen
und das Folgepaar mit [reloc_pair.py](reloc_pair.py) verglichen.
Für B, C und D ist wegen der Prüfmodule keine neue Fahrt erforderlich.

## Für D · Programm und Archivpaar f37aed6b

Arduino [#3006](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53174335433),
Native [#1442](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53174335457)
und Simulation [#1962](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53174335484)
grün auf `f37aed6bc53913fe7100cc0869e352e302e53b6a`. Beide Bauarchive und
beide Simulationsarchive geprüft. Bitte den produktiven X-Weg auf
diesem Paar abschließen. Der folgende P0-Prüfstand soll nur die
Prüfwerkzeuge anpassen. A übernimmt den Nachweis der Übereinstimmung.

| Lauf | Artefakt | SHA-256 ZIP |
|---|---:|---|
| Arduino | 18417850806 | `5c63b1ab2d6d10b99a39122e63323c592317d1f545710575fd069aeb44bb58bb` |
| Native | 18417686577 | `ac7baf6c9d77d18abad124a93729c54c1a6356860be0fe0f2673af9587809c73` |

RF2000-X44 auf beiden Wegen 248.392 Flash, 5.602 statisches SRAM.
Das Arduino-HEX entspricht dem Piloten. Die ELF-Dateien haben
getrennte Prüfsummen.

* Arduino ELF `b324bad2661b31782bf024d73192efb81e17c0f8624a6db87d28c78119c7ffcb`
* Native ELF `5c704fa8b53112f81477370478699d13b00dca715f2a490010f562a0a8ae2297`

Der bisherige P0-Bericht mit SHA-256
`8bac5f790ada0772aa51d5fad50758584e077ec67710c3e6f034ca61443140c5`
erreicht 20 von 48. Strenge Wiederholung und neuer Push stehen aus.

## Für B, C und D · Neues Programm f37aed6b

[Schichtstand](https://github.com/Nibbels/Repetier-Firmware/commit/f37aed6bc53913fe7100cc0869e352e302e53b6a)
auf ai-firmware-review. [Arduino #3006](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53174335433),
[Native #1442](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53174335457),
[Simulation #1962](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53174335484)
gestartet. Simulation #1962 ist grün. Die [lokale Wiederholung](simulation.py)
am sauberen Quellstand stimmt mit den Originalarchiven 18414598240
und 18414524627 überein. 3.200.000 Uhrvorgänge ohne vorzeitige
Freigabe. Der historische Kostenvergleich ist davon getrennt.

Die Firmware enthält jetzt beide Schichtkorrekturen.
Ein Z-Hub mit stehendem Wiedervorschub bestätigt keine Schicht.
Die obere, einmal gekreuzte Ausblendgrenze erhält das letzte
betroffene Höhenpaar auch bei weiterer Vorausplanung.
Schichtzustand jetzt 24 statt 16 Byte. Keine neue Geschwindigkeitsregel.
Die 200 Sketchquellen stimmen mit dem Piloten überein.

* B [d9390045](https://github.com/Nibbels/Repetier-Firmware/blob/d9390045f541f077a711130020d97b95c3238bcf/research/task0032-ports/parallel/b/STATUS.md). A prüft die vollständige
  20-mm-Fahrt, den Z-Hub, die zwei reinen E-Längen, die Gerade,
  die Diagonale und C27/C28. Offen sind die allgemeinen Grenzen
  der E-Bedienung bei fortgesetztem Anfordern und Entleerung.
* C [0aaa5d15](https://github.com/Nibbels/Repetier-Firmware/blob/0aaa5d15ac05b2a8bbeaebefc5b02f2e609b5c9a/research/task0032-ports/parallel/c/STATUS.md). A übernimmt die Quelltests,
  die Anschlussprüfung und die sechs V1- und drei V2-Fahrten.
  Die Bindung an das geprüfte Format bei Wiederholung bleibt bestehen.
* D [b4158e80](https://github.com/Nibbels/Repetier-Firmware/blob/b4158e80e21b34e494b738421eeeebc49d2b100c/research/task0032-ports/parallel/d/STATUS.md). A führt die Timer0-Rechnung
  für die Vorgabe und den Bereich ab 17 mit geprüftem TOV3 weiter.
  Für die Verbindung von Bewegung, RX und Heiz-CLI bitte die
  produktiven X-Weggrenzen am neuen Paar prüfen. Die Pausen
  allein liefern keinen Beleg für die Kombination.
* A prüft außerdem H3/H4 einschließlich der strengen P0-Bindung.
  Kein Übertrag fremder Zeiten aus früheren ELF-Dateien.

Der Vorgänger [25b4c05f](https://github.com/Nibbels/Repetier-Firmware/commit/25b4c05f56cc565847e700b24ff268916e51787f)
besteht #3005, #1441 und #1961. Originalarchive 18415680993 und
18414443569 per SHA-256 abgeglichen. Die ELF-Dateien von Arduino
sind auf allen vier Boards mit #3004 identisch. X44 stimmt auch
nativ mit #1440 überein. Das alte Programm hat noch beide
Schichtfehler. Der CI-Erfolg belegt keine P0-Freigabe.

## Für B, C und D · 25b4c05f bleibt auf der Firmware von 28e18589

[Arduino #3004](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53163575346/job/164629419486)
schließt die drei anderen Boards in der E-Dienst-Matrix ab. Auf RF2000
beginnt das Statusbyte im ASCII-G1 **ohne E** bei 2.079.851. Bei +149
endet die Wandlung. [Native #1440](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53163575423)
und Simulation #1960 grün. Beide Originalarchive 18413385235 und
18411779851 anhand der gemeldeten SHA-256 abgeglichen.

[25b4c05f](https://github.com/Nibbels/Repetier-Firmware/commit/25b4c05f56cc565847e700b24ff268916e51787f)
prüft beide ADS-Zustände auch für die reine X-Fahrt. Am RF2000-Bild
von #3004 ergeben beide Werte 21.777 eigene Takte und 214 gelesene
Bytes. Binary V2 ist eindeutig mit 17.866 und 204. Alle neun
G1-Ergebnisse einschließlich beider OCR-Varianten und der Dauerlast
bestehen die lokale Aufteilungs- und Vollständigkeitsprüfung.
[Arduino #3005](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53168132626)
und [Native #1441](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53168132608)
gestartet. [Simulation #1961](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53168132663)
grün. [Wiederholung](simulation.py) aus 25b4c05f stimmt mit den
Archiven 18412831934 und 18412744471 überein. Kein neues
Referenzprogramm für B/C/D.

## 40a98a21 prüft unveränderte Firmware

[40a98a21](https://github.com/Nibbels/Repetier-Firmware/commit/40a98a217828e93f432119ed5cdaab15132be397)
ändert nur die Prüfer. [Arduino #3004](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53163575346),
[Native #1440](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53163575423)
und [Simulation #1960](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53163575427)
gestartet. #1960 grün. [Beide Simulationen](simulation.py) aus
dem sauberen 40a98a21 wiederholt. Verglichen mit den geprüften ZIPs
18410837867 und 18410964230. Übereinstimmung bei 3.200.000
Uhrvorgängen und dem historischen Kostenvergleich. Die Firmwareänderungen für Z-Hub und Übergang am oberen
Ausblendende sind noch in Arbeit. Noch kein neues Referenzpaar.

* RF1000 auf #3003, Binär-G1 mit E. Beide Statuswerte für den bei
  2.079.881 beginnenden Lesevorgang mit 119 Takten bis zum Wechsel
  führen für beide OCR-Regeln zu gleicher Ausgabe. Der Prüfer fordert
  nun jeden erreichbaren Zweig, auch zusammen mit einem TX-Gleichstand.
* X44 auf #3003, M112 mit anstehendem StopAfterAddressNack.
  Bei 106 ms greift der Abbruch 14.317 Takte vor Ende der
  Kopfprogrammierung. Die bisherige Eingabe bei 107 ms liegt 1.808
  Takte danach. Beide erhalten alle 20 Bytes, kontrollieren den
  EEPROM-Inhalt und lassen die RAM-Sicht unverändert. [D hat die
  Verschiebung ebenfalls nachgewiesen](https://github.com/Nibbels/Repetier-Firmware/blob/ecfad36dbbbb551aec2490058fec76dc2f93dc97/research/task0032-ports/parallel/d/powered_cut.md).
  Die frühere Eingabe muss die laufende Programmierung treffen.

## H2 · E mit 17 Timer0-Ticks auf dem Pilotprogramm

[Die bedingte Rechnung](reloc_17.md) erweitert den Bereich auf
17 bis 254 Ticks, sofern jeder betrachtete COMPB höchstens einmal
TOV3 quittiert. In den sechs Profilen reicht die nachgewiesene
Probenfolge dafür aus. Höchstens 3.967 Takte bis OCR0B und
15.851 bis zur Überlaufquittung. Die X44-Vorgabe liegt bei 36 Ticks.
Mit anderen einzeln gültigen EEPROM-Werten entstehen im Teilversuch
auch 1 bis 16. Hier fehlen eine gemeinsame Erreichbarkeitsprüfung
und die Frist. Daraus folgt kein beobachteter Ausfall.

## H1 · Geschwindigkeit der 80-mm-Gerade auf dem Pilotprogramm

[Bei F5880](reloc_speed.md) 58,379 mm/s im selben Fenster wie
#3000. Alle 694 Planerproben gleich. Die 10.190 X-Abstände kosten
18.327.822 Takte, davon 6.114.713 für Timer1 zwischen Auswahl
und X. Keine RX-Dienste im Fenster. Voller Weg 896 E netto,
höchstens zwei offen, fünf Gegenproben. Paarabgleich steht aus.

## H3 und 0039 · X44-Reproduktion auf 40a98a21

[Native #1440](reloc_cmake.md) und die beiden lokalen Wege
über CMake und das native Skript ergeben gleiches HEX und
gleiches ELF ohne Debug-Daten. 51 Übersetzungsaufrufe und
220 Abhängigkeiten geprüft. Vier Konfigurationsfehler abgewiesen.
Das rot gebliebene Bewegungsreplay #3004 und die geplante Änderung
der Schichtbestätigung sind davon getrennt.

## H3 und 0039 · Linken ohne Arduino-Core

[Drei Gegenlinks am lokalen X44-Programm](reloc_coreless.md)
bestätigen die 177 Sprungziele, den Konstruktor und 269 Einträge
der 13 Tabellen. Mit 52 Objekten und geprüft leerem Archiv alle
248.392 Ladebytes gleich. #3000/#1436 besteht alle vier Links.
#3004/#1440 besteht die Linkvergleiche und scheitert wie vorgesehen
am offenen P0. Neue offizielle Paarprüfung steht aus.

## H3 · Native-Heizpfad, Speicher und Start

[Gemeinsamer Prüfer](reloc_native.md) trennt den eingebetteten
Befund von einem späteren strengen Bericht mit eigener Archiv-
und Werkzeugbindung. Kontrolle #3000/#1436 mit 48 P0-Entscheidungen,
680 Maskenkontexten, 8.743 Stackzuständen, 720 freien Bytes,
beiden Resetwegen und 11 Marker-Gegenproben je Bild bestanden.
Beim Schichtpiloten 18 PROGMEM-Abschnitte mit 19.689 Bytes,
Reserven von 256 und 5.560 Bytes. 712 SRAM-Bytes bleiben unter
den bisherigen Stackannahmen. Strenge Paarprüfung dafür noch offen.

## H2 · V2 vor N238 und Moduswechsel am M400

[Drei vollständige Pilotfahrten](reloc_v2.md). Bei 275 ms zwei
Halte mit jeweils zwei geschützten Einträgen beim ersten Test.
Bei 500 ms vorheriger Leerstand. Endstand X/Y/Z/E jeweils
7.802/0/254/896. Alle 39 Gegenproben abgewiesen. Der gesunde
Wechsel über ASCII-M400 gelingt. Getrennt im Empfängerquelltest
alle sechs Fehler im einheitlichen V2-Strom repariert. Am Wechsel
vier unreparierbare Eingaben und eine Erschöpfung der drei
Anforderungen. Die Bindung an das geprüfte Format bleibt erhalten.
Grundlage [C auf 0aaa5d15](https://github.com/Nibbels/Repetier-Firmware/blob/0aaa5d15ac05b2a8bbeaebefc5b02f2e609b5c9a/research/task0032-ports/parallel/c/recovery.md).

## H1 · Rechenverfahren C27 und C28

Fünf Rechenroutinen und drei Tabellen der [80-mm-Fahrt](reloc_speed.md)
sind im [getrennten Vergleich mit #2995](reloc_math.md)
bis auf zwölf Adressbytes gleich. Drei Extremfälle und sieben
Profilpaare bestätigt. Die 17.081 Registerbeobachtungen lassen
die ursprüngliche Pilotspur unverändert. Von Auswahl vor dem ersten
Schritt bis zum letzten X-RETI 15.564.482 eigene Timer1-Takte
bei 14.114.208 Solltakten. Davon entfallen 557.379 Takte auf die
979 Aufrufe von `armQueuedEnergy`. Enthalten sind 70.265 für C27
und 189.612 für C28. Fünf Gegenproben bestanden. Noch kein neues
offizielles Programm.

## H2 · Wiederholbarkeit der drei V2-Fahrten

[Der Archivvergleich](reloc_v2_bind.md) prüft Maschine und
Beobachter vor der Zuordnung der V2-Spuren. Das alte Paar
#3000/#1436 scheitert unter CPython und PyPy an den verschobenen
Timer1-Grenzen. Die vier Auswertungszeilen des Piloten stimmen
bytegenau. Für jede abweichende Maschine ist eine neue Aufnahme
erforderlich.

## H1/H2 · Wiederholung am Ausblendende

Die [beiden Fahrten](periodic_crossing.md) mit regulärer
Aktualisierung der Quote stimmen auch nach vollständigem Neustart
über den gemeinsamen Einstieg jeweils bytegenau mit ihren
Erstaufnahmen überein. Alle 24 Veränderungen abgewiesen. Die
ursprünglich getrennten Profilskripte sind dafür nicht erforderlich.

## H2 · Empfänger und Planer am Quellstand f37aed6b

[Erneute Prüfung mit C auf 0aaa5d15](reloc_contract.md) bestanden.
Der aus der Firmware gebildete Planertest ist unverändert. Kein
zweiter Auftrag bei 218 Duplikaten. Neun bedingte Stopps und neun
Gegenfälle bei verzögerter Folge reproduziert. Alter Stand 25b4c05f
am abweichenden Quellbaum abgewiesen. Keine Übertragung von IRQ-Zeiten.

## H1/H2 · Zweiter Rückpuls beim späteren TX

[Alle 384 Ecken auf dem Schichtpiloten](reloc_endings.md) geprüft.
Bei den 96 Schichtenden und vier Zwischenhalten jeweils ein alter
Rückpuls bei bereits passender Richtung. Der Puls und der leere
Folgedienst sind vor der nächsten TX-Auswahl nach letzter XY-Flanke
erledigt. Abstand mindestens 1.309 Takte, bei den zehn wirklichen
Leerständen mindestens 7.923 Takte. Für diese sechs Verläufe
entfällt der vorbereitete zweite Puls. Bei früherer Störung des
Vorlaufs die Bedingungen erneut prüfen.

## H2 · Alter der Messung bis zur Heizfreigabe

[402 Paare](reloc_age.md) mit 804 positiven Freigaben ab der
ersten Heizung in den sechs V1-Spuren. Einschließlich einer jeweils
möglichen älteren Reservierung höchstens 2.223 von 6.250
Timer3-Ticks ab Blockbeginn und 27 von 100 ms ab Veröffentlichung.
Späteste Erneuerung oder Abschaltung 1.451.598 CPU-Takte vor der
Schutzgrenze. Ab Reglereintritt bei der geprüften ADC-Folge genügen
für das Alter 1.070.114 Takte bis zur Freigabe. Beobachtet höchstens
69.156. Frist bis zum Reglereintritt davon unabhängig.

## H2 · Vom Timer3-Start zu den laufenden Freigaben

[Startprüfung am Schichtpiloten](reloc_adc.md) nach [D auf b4158e80](https://github.com/Nibbels/Repetier-Firmware/blob/b4158e80e21b34e494b738421eeeebc49d2b100c/research/task0032-ports/parallel/d/adc_start.md)
und der 17-Tick-Rechnung. Höchstens 286.504 Takte bis zum Ende
der ersten 64 fristgerechten COMPB. In den sechs Spuren ist die
Quittierung des ersten TOV3 und des ersten mit beiden aktiven
Heizfreigaben über die Programmpfade und ihre Dauer belegt.
Sechs Gegenproben. [Alter und erneute Freigabe](reloc_age.md)
getrennt geprüft. Gesamtstart und beide offiziellen Programme
bleiben separat zu qualifizieren.

## H1/H2 · Dienst bei aktiver E-Achse auf f37aed6b

[Anrechenbare Timer1-Arbeit](reloc_credit.md) im lokalen Bild.
Der Rückzug kann mit umgekehrter Richtung beginnen, während
noch positive Buchungen offen sind. Teilfenster und Richtung
werden getrennt geprüft. Mindestens 801 je produktivem E-Slot.
Für die Entleerung bleiben die Bedingungen zur Auswahlzeit
und zum letzten offenen Puls maßgebend.

## H1 · Anschluss und E-Entleerung auf f37aed6b

[474 M400-Folgen, 48 Neustartfälle, 512 Varianten der letzten
Aktivierung und Z-Hub](reloc_ewait.md) aus B neu gebunden.
Alle drei Planungsvarianten liefern auf dem ersten X-Zug 36
E-Flanken und denselben Rest. Die XY-Ablage auf der oberen
Höhe bestätigt diese Schicht. Die stehende E-Bewegung lässt
die Höhe vorgemerkt. Der Vorhalt kann bei laufendem Anschluss
auch vor der nächsten Grundbuchung einen Puls auslösen.

## H2 · Heizfreigabe nach offenem TX auf f37aed6b

[Gemeinsamer TOV3-Vorlauf](reloc_heater.md) zum vollständigen
Heizweg von D. Beide TX-Kontexte kehren ohne weitere Öffnung
zurück. Unter der Einschränkung auf höchstens zwei Abschlüsse
bis zur jeweiligen ungekürzten Grenze verkürzt der Vorlauf die
breite Schranke bis RX2-RETI von 4.084 auf 3.433 Takte ab TX.
Die Häufigkeit der Byteenden und der nominale Z-Schritt sind
getrennte Bedingungen. D prüft den produktiven X-Weg auf
dem neuen Paar.

## H1/H2 · Fristen im Siebenerblock auf f37aed6b

[Auswahl binnen 3.963](reloc_timer.md#compa-für-laufende-e-bedienung)
unter regulären Timer1-Eintritten mit durchgehendem E-Angebot.
Einschließlich COMPA und erneuter Freigabe 4.234.
[Die Rampen und Richtungsfenster](reloc_debt.md) ergeben im
Normalfall wie bei dichtem Schluss 112.931 Takte Abstand zwischen
spätester Abschaltung und nächster Buchung. Das ist eine
bedingte Profilgrenze auf dem lokalen Programm.

## H1 · Reine E-Bewegungen auf f37aed6b

[Beide Richtungen](reloc_capacity.md) mit 280 Schritten/mm,
I = 36 und Vorhalt null. Unter den geprüften Warte- und
Öffnungsbedingungen bleibt die Folge bei höchstens vier
offenen Schritten je Richtung. Mit zwei laufenden Timern
erreichten beide Fahrten über je 2.800 Pulse höchstens zwei.
Die Hüllkurve ist keine Vorgabe für die Länge des Rückzugs.

## H2 · Regulärer Timer0 ab 16 im Schichtpiloten

[Ds engeres Zeitfenster](https://github.com/Nibbels/Repetier-Firmware/blob/d89b364c5ff0cdd96b0241b20f4a5a99b0e0c271/research/task0032-ports/parallel/d/pilot16.md)
ist jetzt unmittelbar [mit den Graphen von A geprüft](reloc_17.md#erweiterung-ab-16-im-selben-lauf).
Bis OCR0B 3.946 direkt oder 3.453 mit laufendem B.
Bis zur Überlaufquittung 15.851 unter den Voraussetzungen
zum Timer3-Vorlauf und zu den positiven Reststücken ab 16.
Standardintervall 36. Unter 16 erfolgt keine Übertragung.

## H1/H2/H3 · Sechs V1-Konturen auf dem lokalen Programm

[Alle sechs Verläufe](reloc_six.md) ergeben dieselben Endpunkte
und 842 E netto. N91 mit Prüfsummenfehler wird ohne Zwischenhalt
wiederholt. Bei vier Halten fehlt jeweils der vollständige Folgebefehl
bis nach dem Leerstand. Kleinste Zeit außerhalb der ISR im gleitenden
16.384-Takte-Fenster 801. Größtes Lesealter 881, Überlauf bis
Quittung höchstens 899. Ereignisrechnung und dichte Prüfung stimmen
überein. Die unabhängige Native-Wiederholung steht noch aus.

## H1/H2 · Schichtwechsel mit laufender periodischer Neuberechnung

[Zwei Aufnahmen](periodic_crossing.md) mit 9c95d83b ab G28 bestätigen
293 E netto auf 20 mm. Früh geplant mit Hotend, verzögert mit Hotend
und Bett ohne M400 im Messabschnitt. Die Firmware setzt die Quote beim
Z-Hub nach 11 bzw. 2 von 320 Schritten zurück. Bis zur ersten E-Buchung
auf der Folgebahn bleiben 1.693.308 bzw. 1.817.891 Takte. Je sechs
Buchungen mit Quote null und gleichem Rest geprüft, je zwölf Gegenproben
abgewiesen. Die unveränderte früheste Eingabe trifft im Vorlauf einen
Gleichstand beim Flaglöschen. Dieser Modellabbruch bleibt separat offen.

[Archivabgleich für den periodischen Versuch](refresh_bind.md)
vorbereitet. Der Pilot besteht die erneute Kontrolle und elf
Gegenproben zur Bildidentität. Bei abweichendem Flash, Befehlen,
Symbolen, Pins oder Anfangsdaten verlangt der Prüfer eine neue
Aufnahme für das jeweilige Bild. Die historischen Originale
#3000/#1436 scheiden bereits im Strukturvergleich aus.

## H2 · RX und Heizfreigabe nach N58

[Gemeinsame Untergrenze](reloc_grant.md) auf dem X44-Piloten.
Zwischen N58 und N59 hat aligned beim Reglereintritt vier Restenden.
Sie sind 4.745 Takte vor Ende der reinen Reglerarbeit vollständig
eingetroffen. In pause fehlt der Aufruf. Vor N58 verfehlt die
zeitliche Verschiebung der vorbereiteten Folge aus D 9ba1fcd3 beide
Verläufe um mindestens 103 Takte.

Für bis zu 16 Restenden, leeren RX am kritischen Schnitt und den
Reglerpfad mit mindestens 6.704 eigenen Takten decken zwei Klassen
alle ersten Phasen ohne Drahtpause. Vor der letzten Timer1-Sperre
mit geprüfter Z-Kadenz sind bei zwei früheren Leerlaufaufrufen
und zehn TX-Schreibzugriffen 10.271 Takte nötig, falls schon
15 Byteenden bedient sind. Bei drei früheren Leerlaufaufrufen mit
Kadenzprüfung genügen ohne TX-Annahme 10.288 als Untergrenze.
Die beiden Klassen sind bedingt. Der beobachtete Verlauf mit
vier Enden belegt keine 16.

## H2 · Erste Lücke bei verändertem letztem E-Dienst

[Graph und gemeinsame Zeitrechnung](reloc_tail.md) im Modell
9c95d83b. Beim unveränderten Leerstand von pause und aligned ist
der einzelne Rückpuls mit passender Richtung belegt. Bei Beginn
des Nachschubs ab −771 bezogen auf diese Entnahme und veränderter
Pulsbedienung beträgt das Lesealter des ersten Bytes höchstens 403,
danach bis zum zweiten Abschluss mindestens 188 Takte. Für ack mit
noch offener Z-Korrektur sind es 400 und 191. Für gap bei T = 141.615.779 mit zwei offenen Z-Schritten
sind es ebenfalls 403 und 188. Je sechs Änderungen
an den Voraussetzungen abgewiesen. Der frühere Beginn mit bereits
gefülltem RX-Ring im nächsten Abschnitt liegt außerhalb dieser
Rechnung. Keine allgemeine Aussage über die weiteren Byteenden.

## H2 · Wiederaufnahme vor dem Leerstand auf 9c95d83b

[Gemeinsamer Verlauf](reloc_refill.md) mit denselben Abständen
wie [bei C](https://github.com/Nibbels/Repetier-Firmware/blob/0aaa5d15ac05b2a8bbeaebefc5b02f2e609b5c9a/research/task0032-ports/parallel/c/refill.md).
Wiederholung bis zur Entnahme von N61. Start 143.964.319 bewahrt
den Anschluss mit zwei bestandenen Tests von N59. Start 145.966.040
führt zum Leerstand bei 145.990.375. **Jetzt ist E dort noch
offen.** Der letzte Rückschritt folgt nach 352 Takten, danach
werden zwei bereits eingetroffene Bytes von N60 in Reihenfolge
gelesen. E-Buchungen und Ringbelegung im selben Lauf überprüft,
20 Gegenproben. Keine Verschiebung von Zeitwerten aus anderen Läufen.
Beide Aussagen betreffen das lokale Modell.

## H3 und 0039 · Scan-Auswahl auf 9c95d83b

[Vergleich mit #3000](reloc_scan.md) für 65.540 Uhrwerte, 1.481
Einstellungen und 6.400 Positionsentscheidungen. Die Auswahl der
Messpunkte und ihre Laufzeit stimmen vollständig überein. Alle 16
Gegenproben greifen. Neue Originale stehen noch aus.

## H2 und H3 · Neu berechnete Timergrenzen auf 9c95d83b

[Timer0 und frühe Rückwege aus Timer1](reloc_timer.md) im lokalen
Modell. Unter den dort angegebenen Bedingungen bis 14.779 Takte
Überlaufquittung bei regulären Intervallen ab 30 einschließlich
geteilter Wartezeiten. Bei 18 bis 254 einschließlich aller
positiven autonomen Reststücke bis 15.991. Unter 16.384 in beiden
Klassen. Keine Übertragung in die unbeschränkte Gesamtlast.
32.748 Uhrphasen, 375 Überläufe und sechs Manipulationen geprüft.
Das neue offizielle Paar steht noch aus.

## 0044 und 0039 · Vorbereitung des Paarvergleichs

Der [X44-Diagonalversuch](diagonal.py) mit L30 auf 9c95d83b liefert
bei 1.000 Bewegungen wieder 529 E vor und 17 zurück, Vorhalt bis
drei und nach dem Stillstand 512 netto. Die Schlussbilanz bleibt
von den Rückzugsbefehlen des Slicers getrennt. Auch steady erreicht
bei 840 + 2 E-Buchungen und 64 Ecken einen ausgeglichenen Endstand.
[Die Schichtprobe](verify-crossing.md) berücksichtigt jetzt das
native ELF über den zugehörigen Bauvergleich. Die Eingangsprüfung
mit #1439 und #3003 besteht. Ein falsches Referenzarchiv wird abgewiesen.

Der [Speicherprüfer](native_layout.py) bindet das neue Layout mit
688 Datenbytes, Fernkopie von 0x3c798 bis vor 0x3ca48 und 4.914
BSS-Bytes. Bei 1.734 + 144 Stack bleiben 712 Byte. Beide Abstände
zum Recovery-Bereich betragen 256 und 5.560 Byte. Die 18 Bereiche
im nahen Flash bleiben bei 19.689 Bytes. Die alte Paarprüfung
mit acht Gegenproben besteht weiterhin. Abnahme am neuen Bild erst
mit bestätigtem P0 und exakten Archiven. Für einen neuen Paarlauf
erhalten Diagonal- und Speicherprüfer zusätzlich Commit und beide
Archivprüfsummen in der Reihenfolge Arduino und Native.

## H1 und H4 · Materialbilanz und Programmverweise

[Neue Rückzugsprobe](reloc_retract.py) im selben lokalen Bild
wie die [20-mm-Probe](verify-crossing.md), mit denselben Eingaben
einschließlich [Bs Fahrbefehl](https://github.com/Nibbels/Repetier-Firmware/blob/61e546562e0679ed42ed247eb7c1147041e6436b/research/task0032-ports/parallel/b/mesh_pair.py).
Der Prüfer führt M400 über den normalen Dispatcher zwischen
den G1 aus. Im aktiven Ausblendbereich wechselt der Faktor von
null auf 419.430 Q23 und zurück. 0,4 mm liefern 112 Schritte
zurück und vor, 1 mm je 280. Die beiden Wege über X35 und X55
haben je 3.048 X-Pulse, kein Saldo und kein ECMP-Zuwachs.
Es geht um wiederholte ortsabhängige Zugaben. Die Filamentlänge
bleibt eine Vorgabe des Slicers.

Der [Verbrauchervergleich](link_consumers.py) verlangt für die
fünf geänderten Gerätequellen den Aufruf von bedMeshFadeEndSteps
aus Anzeige und Bewegungsplanung. Im Pilot befindet sich der
Multiplikationsaufruf in dieser gemeinsamen Funktion bei 0xf28c.
Er war in #3000 in die Anzeige eingebettet. Alle anderen direkten
Bibliotheksverweise bleiben nach Zuordnung identisch. 75 Mitglieder
und 1.464 Verweise insgesamt. Vollständiger Altvergleich mit #3003
und #1439 erneut bestanden. Neue CI-Archive stehen aus.

## H2 und H3 · Erster Durchlauf auf 9c95d83b

[Neustart](reloc_reset.md) im Diagnosebild bei 32 Ursachen geprüft.
Drei Watchdog-Verläufe verarbeiten alle 127 Eingabebytes und erreichen
maximal 374 Takte bis zum Lesen. Der [Paarprüfer](reloc_bound.py)
erwartet die neuen SRAM- und Befehlsstellen. Er vergleicht die rohen
Konturen vor Übersetzung der beiden Adressen des TX-Rings. Bei Übernahme
eines lokalen Laufs muss das GitHub-Programm in Flash, HEX, Symbolen,
dekodierten Befehlen und Anfangsdaten übereinstimmen. Das zweite Bild
braucht einen eigenen Lauf. Bisher nur Diagnose.

Im ersten lokalen Lauf `aligned` ab Takt 120.466.718 steht der
Bewegungspuffer bei 145.990.040 leer. Der letzte E-Rückschritt folgt
355 Takte danach. N58 startet erst bei 156.002.758. Nach M400
840 + 2 = 842 E-Schritte netto. 16 Schichten, 64 Ecken.
Die größte beobachtete Verzögerung bis UDR0 beträgt 812 Takte.
Der Regler beginnt bei 156.066.079 mit 15 TX-Bytes und vier
verbleibenden RX-Abschlüssen ab +39. [Unter den Bedingungen
des Vordergrundvergleichs](grant_bound.md) liegen 6.704 eigene
Takte und 4.163 offene Stellen vor der ersten Heizfreigabe.
Die früheste Grenze bei höchstens einem erledigten Empfang
mit drei weiteren Byteenden liegt für einen erledigten Empfang
bei 7.526 gegenüber 679. Für den getrennten 16-Byte-Vergleich
mit 15 TX-Bytes beträgt der Abstand 8.510 − 8.490 = 20.
Das ist keine absolute UART-Reserve. Andere TX-Mengen, eine
abweichende Vorgeschichte oder andere RX-Preise separat prüfen.

## H1 · 20 mm Druckweg mit erhaltener Ausblendgrenze

[Versuch, Eingaben und Gegenprüfung](verify-crossing.md) nach der
[Vorlage von B](https://github.com/Nibbels/Repetier-Firmware/blob/61e546562e0679ed42ed247eb7c1147041e6436b/research/task0032-ports/parallel/b/revised_span.md).
Lokales Bild 9c95d83b mit Z-Hub-Korrektur und gespeichertem
Schichtpaar. Beide Reihenfolgen 293 E-Pulse, danach 280.
Auch die halbe Überlappung bleibt erhalten. Gezieltes Löschen der
acht Bytes reproduziert in beiden Geometrien den Ausfall.
Kurzprüfung mit den Helfern von 40a98a21 und der neuen Typbindung
erneut bestanden. Ein vorbereiteter Übergang, keine durchgehende
Zeitmessung. CI und Neuberechnung im Druck noch offen.

## H2 und H3 · Vorbereitung für das neue Schichtpaar

[Strukturprüfung](reloc_check.py), [Speicherbezüge](reloc_ram.py),
[Befehlsstellen](reloc_sites.py) und [Aufzeichnung](reloc_capture.py)
für den Layoutwechsel. Dieselben Eingaben wie bei contour_capture.py.
Für die Strukturprüfung zuerst #2992, #1436, avr-objdump und #3000,
danach Verzeichnis des X44-Versuchs oder weitere Arduino/Native-Paare.
Das Versuchsbild 9c95d83b mit 24 statt 16 Bytes in PrintLayers setzt
21 beobachtete SRAM-Objekte, zehn Stellen im Start und acht im
Konturablauf über geprüfte Symbole, Operanden und Offsets neu in Bezug.
Der Konstruktor wird direkt erreicht. Der Start bis zur ersten
Referenzfahrt gelingt. Gegenproben mit #3000/#1436 sowie #3003/#1439,
62 Änderungen insgesamt verworfen. Ein alter IRQ-Bericht liefert im
Versuch allein die relative Torstruktur. Keine Übernahme von Fristen
oder Ergebnissen auf ein geändertes Bild.

## Rückblick · 137bd167

[Arduino #3003](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53159083604)
scheitert nach dem jetzt bestandenen Z-Kettentest bei der
Statusbit-Überlappung auf RF1000. Zusätzlich scheitert der
vorbereitete M112 auf X44 an einer zeitlichen Voraussetzung
der EEPROM-Prüfung. [Native #1439](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53159083509)
und Simulation #1959 sind grün. A prüft die beiden Fehler vor
dem nächsten Gerätestand. Keine weitere Langqualifikation auf 137bd167.

[Der 20-mm-Fall von B](https://github.com/Nibbels/Repetier-Firmware/blob/61e546562e0679ed42ed247eb7c1147041e6436b/research/task0032-ports/parallel/b/revised_span.md)
wird gesondert behandelt. Im lokalen Versuch hält ein Paar
Z-Höhen den letzten anteiligen Zuschlag auch bei später geplanten
höheren Schichten fest. Beide Planfolgen liefern auf X44 je 293
E-Pulse am Ausblendende und 280 auf der nächsten Bahn. Die
Aktualisierung vor der nächsten Bahn ist dabei vorgegeben.
Acht Byte größerer statischer Speicher und versetzte Adressen.
Kein übernommener Stand. Die Zeitnachweise sind neu zu führen.

## Aktueller Befund · Rückkehr nach Z-Hub

**B, C und D beachten.** In 1f6acee1 bleibt ein zweiter
Fehler in der Schichtbestätigung. [B hat den Auslöser belegt](https://github.com/Nibbels/Repetier-Firmware/blob/6e6c18b4295d15415c0bfbf718a592f1f322c02e/research/task0032-ports/parallel/b/hop.md).
[Eigene Nachprüfung](hop.cpp) zeigt am zweiten Layer eine anhaltende
Verschiebung des Ausblendfensters. Eine kleine Änderung in
PrintLayers.h ist vorbereitet. Keine neuen Langläufe allein für
den Übergangsstand einplanen. Den Wechsel melde ich hier.

## Nachprüfung · 137bd167

Der Z-Kettentest in [#3002](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53157096159)
erwartete für rückwärts gefahrene XY/E-Bahnen noch den alten
Zuschlag. Er ist fehlgeschlagen. [Native #1438](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53157096172)
hat den Bildvergleich bestanden. [137bd167](https://github.com/Nibbels/Repetier-Firmware/commit/137bd1678cc3a74fe0a9a078c19d10f6c8c6aee3)
passt die Sollrechnung an den jeweiligen Programmstand an und prüft
bei ausgeschlossener ECMP die unveränderten acht Bytes. Nur Prüfer
geändert. [#3003](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53159083604)
und [#1439](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53159083509)
gehören zu diesem Zwischenstand. Beide Aufträge der [Simulation #1959](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53159083546)
bestanden. [Lokaler Vergleich](simulation.py) der zwei Berichte,
14 Eingangsdateien und drei historischen Git-Blobs ebenfalls bestanden.

| Eingabe | Artefakt | SHA-256 des ZIP |
|---|---:|---|
| Vergleichsuhr | 18408868127 | `ae9fbc0717ec257f38e1b7ee5df2d001007799ffa4e2b5ca9294a6805f165ca6` |
| Kosten | 18409880598 | `931c588af4fd193449f8e204f3aaab3dc307adca48ce47de2ff975984874844d` |

## Basiswechsel · 01.01.2027

Früherer [Teststand 1f6acee1](https://github.com/Nibbels/Repetier-Firmware/commit/1f6acee1620b7bbcfa29eea233b76f39011e60a2),
[Arduino #3002](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53157096159),
[Native #1438](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53157096172)
und [Simulation #1958](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53157096185).
Die Programmquellen sind identisch mit [28e18589](https://github.com/Nibbels/Repetier-Firmware/commit/28e1858993da11ef2d3a5470f8c3ee63fc26de21)
auf ai-firmware-review. Die drei ersten
Push-Prüfungen [#3001](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53155858556),
[#1437](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53155858572)
und [#1957](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53155858540)
haben #1957 bestanden, #3001 und deshalb #1437 nicht bestanden.
Bei #3001 beanstandete nur der Hosttest zur verspäteten Nachlieferung
die zwei geänderten Quellprüfsummen. Der breitere Test mit
vorzeichenbehafteten Zusatzmengen deckt das neue Verhalten mit
effektivem Verhältnis null auf ausgeschlossenen Schritten ab.
Beide Buchungen bleiben vor dem Anker. Mit dem aktualisierten
Quellbezug bestehen lokal 168 Befehlsfolgen, zweimal 21.504
Fenster und drei Gegenproben. Bis zur Prüfung der neuen Archive bleibt
c48c392c die letzte qualifizierte Vergleichsbasis.
Nur StepExecutor.cpp und ExtrusionCompensation.h sind im Gerät
geändert. Neue ECMP-Regel wie unten. Keine Änderung an Protokoll,
Planung, Advance oder E-Uhr. Die erzeugten Befehle und die
Adressen können sich auch außerhalb des geänderten Zweigs verschieben.
Die Prüfung der neuen Firmware und die Wiederholung der Konturen
koordiniert A. Keine alten Zeitlagen als neue Messung übernehmen.

* B bitte den Einfluss auf erreichbare Buchungen und die Dichteschranke
  prüfen. Die Vier-G1-Probe wiederholt A auf den neuen Bildern.
* C bitte die Host- und Quellregeln getrennt von den alten
  Zeitlagen sichern. A stellt die neuen Konturbeobachter bereit.
* D bitte Änderungen an Timer1, zweitem COMPA-Aufruf und
  Zeitgrenzen auf den neuen Programmen untersuchen, sobald verfügbar.
  A übernimmt P0, Startup, Ressourcen und die gemeinsame Vorgeschichte.

## Übergaben für den ersten möglichen Ausfall

Je Fall Bild, Eingabefolge und gemeinsamen Bezugspunkt angeben. Zeiten
in CPU-Takten bei 16 MHz, jeweils das Ereignis am Anfang und Ende eines
Intervalls benennen. V1 und bedingtes V2 getrennt halten.

* B liefert letzten alten E-Puls, Saldo und Vorhalt am Übergang,
  früheste neue Buchung aus Vorhalt oder Grundmenge und nötige Bedienung
  bis M400. Dazu gehören die Bedingungen für einen tatsächlich fälligen
  Puls und für die Fortsetzung der Fahrt.
* C liefert bei noch laufender Bewegung und ab Leerstand die frühesten
  Startbits und Byteenden, TX-Rest und Quittungen einschließlich M105,
  Freigabe des Nachfolgers und letzte sichere Planerentscheidung.
* D liefert zulässige Timerphasen, offene Flags und Dienste bis zur
  ersten UDR-Lesung und danach, einschließlich Z, Heizpaar, ADC und
  Überlaufquittung. Die 1.251 Takte im Leerlauf nicht voraussetzen,
  sobald B eine frühere E-Anforderung zulässt.

A prüft die gemeinsame Vorgeschichte, den ersten Fehler und seine
Folgen sowie Bauwege, Ressourcen, Tests und Aufbewahrung. Ein
vorbereiteter Registerzustand oder getrennte Extremwerte belegen
keinen vom Programmstart erreichbaren Fehler. Keine Gerätefreigabe.

## H3/H4 · CI und Arbeitsstand

[simulation.py](simulation.py) prüft den sauberen Quellstand c48c392c und
alle 72 Übergänge bis 971deb03. Nur elf Markdown-Dateien in
`coordination/tasks` waren betroffen, auch zwischen den Endpunkten.
Mit den beiden ZIPs von [#1956](https://github.com/Nibbels/Repetier-Firmware/actions/runs/52395577929)
stimmen die 14 Werkzeugprüfsummen und die Ergebnisse der lokal neu
ausgeführten Programme byteweise überein. Alle drei Git-Objekte der
Kosteneingaben stimmen. Die 1.440 Zeilen beruhen auf historischen
Einzelmessungen. Die 3.200.000 Modelloperationen ohne verfrühte
Freigabe ersetzen keine Interruptfrist des X44.

Der Prüfer nimmt den sauberen Quellbaum und die volle
Dokumentations-SHA, optional anschließend die unveränderten
Artefakte 18090354435 und 18090253761 in dieser Reihenfolge.
SHA-256 der nacherzeugbaren Ausgaben mit LF, zuerst Phasenprotokoll,
dann Kostenbericht:

* `4cf9963f04b8a15daa0fc9a151856541a710af51d3a200966105e46b537c9e4e`
* `e8bebb7bef53d93d0fc5915c34b12147cf4bdcc492f4e151c9776ea08b9d8056`

A prüft den ersten durchgehenden RX-Rückstand bei verschobenem N58
sowie N54 nach Antwort- und Paketverlust ab Programmstart. Die
Bauwegprüfung deckt außerdem Timer0-Uhren und Masken ab. Die erreichbare
Latenz bei geänderten Diensten bleibt bei D.

## H4 · Abdeckung des integrierten Lookahead

[14 Berichte und vier Gegenproben](consumers.md) auf #3000 und
#1436. Nur der isolierte Lookahead in einem der 14 nativen Läufe
bezieht sich auf X44. Die native CI-Diagonale bei L30 stammt von RF1000.
[Zusatzprüfung auf beiden X44-Programmen](diagonal.md) mit denselben
256 E-Schritten/mm. Bei 1.000 G1 auf der 45°-Diagonalen liefern
L0, L20 und L30 jeweils 512 Netto-Schritte. Bei L20 gehen alle drei
Rückpulse auf den letzten G1 zurück. Bei L30 folgen die 17 Rückpulse
aus der Abnahme des Vorhalts, zwölf davon innerhalb der Diagonalen.
Vorhalt und Saldo enden bei null. Diese Bewegungen sind von den
expliziten G1-Rückzügen des Slicers zu unterscheiden. Die CI-Prüfungen
einschließlich der Kapazitätskontrollen bleiben erhalten.

## H3 · Timer0 und beide 32-Bit-Uhren

[clock_pair.py](clock_pair.py) verwendet mit aktiven Assertions die
Original-ZIPs #3000, #1436 in dieser Reihenfolge. Je X44-Programm
bestehen 32.748 Eintrittsphasen der Mikrosekundenabfrage, 375
Überlaufdienste über alle 125 Restwerte einschließlich beider
32-Bit-Übergänge, 750 Millisekunden- und 1.125 weitere gesperrte
Mikrosekundenabfragen. Je sechs geänderte Operanden fallen auf.

Ab Eintritt in `micros` liegt die erste Zählerlesung bei +13,
die Flagprobe bei +14 und die bedingte Nachlesung bei +20 CPU-Takten.
Timer0 läuft mit Teiler 64. Ohne Unterbrechung dauert der Aufruf
96 bzw. 101 Takte, die Sperre 17 bzw. 21. Bei `millis` sind
es 16 und 9. Ein bereits anstehender Überlauf wird mitgerechnet.
Bei zwei künstlich zusammengefallenen Überläufen fehlen 1.024 µs.
Die richtige Rechnung setzt also weiterhin die H2-Grenze von weniger
als 16.384 Takten bis zur Quittung voraus.

## H1 · Rückzug und Wiedervorschub

[B, Stand 8498c973](https://github.com/Nibbels/Repetier-Firmware/blob/8498c9732c546c3bf21bedda7b2dee87b50b5a0d/research/task0032-ports/parallel/b/balance.md)
zeigt einen ortsabhängigen ECMP-Beitrag beim Rückzug und Wiedervorschub
ohne XY. Das bisherige Programm gewichtet auch solche Schritte.
[B, zusammenhängende G1-Folge](https://github.com/Nibbels/Repetier-Firmware/blob/60c16d1eca19c3043942773b6e27ff15f11cfa28/research/task0032-ports/parallel/b/balance.md#zusammenhängende-g1-folge-auf-beiden-bildern)
bestätigt den systematischen Versatz. Eigentümerentscheidung 01.01.2027
umgesetzt durch A. ECMP nur bei Materialablage
auf der Bahn, also positiver E-Anteil mit X oder Y im Queue-Segment.
Kein ortsabhängiger Zuschlag für Rückzug oder reinen E-Vorschub.
Kleinste einzelne Abweichungen sind kein eigenes Optimierungsziel.
Umsetzung im Kandidaten 28e18589, siehe Basiswechsel.

## H3 · Heizfreigaben, Flash und Stack

[Native #1436 direkt gegen Arduino #3000](native_heater.md).
Alle 680 Eintrittskontexte im Vordergrund und die IRQ-Berichte stimmen.
Ab Timer3-Vergleich bleiben es bedingt höchstens 22.357 CPU-Takte
bis zum Abschalten beider Heizungen, einschließlich der EEPROM-Kosten.
Der Vergleich verwirft sechs Änderungen hinter der Archivprüfung.
Die 18 PROGMEM-Abschnitte belegen 19.689 Bytes. Für Recovery bleiben
256 und 5.956 Bytes, für SRAM unter den konservativen Voraussetzungen
720 Bytes. Acht Gegenproben verworfen. Die strenge P0-Nachprüfung für
Arduino und die H2-Grenzen des gemeinsamen Betriebs bleiben getrennt.

## H2 · Gemeinsame Zeitachse der ersten Wiederaufnahme

[Zeigerprüfung und Paketgrenzen](restart_slot.md) verbinden B 9acc0190,
C 2b64cfe1 und D 4c79410f auf #3000 und #1436. Ab letztem Byte des
ersten zulässigen XY-G1 aus Ruhe und nach Erledigung des alten E-Pulses
scheidet ein **neuer** E-Puls am TX nach dem Z-Test für den genannten
Paketabschnitt aus. Das folgt aus dem aktiven Eintrag bis zur letzten
Flanke. Bei 62 Schritten, 1.072 Takten Innenabstand und fünf weiteren
Paketen à 19 Bytes genügen insgesamt bis zu 3.311 zusätzliche Takte
einschließlich der Bedingung, die volle Lesefrist vor der letzten Flanke
zu halten. Frühere Ankünfte mit altem E-Auftrag, andere Pfade bei aktiver
Bewegung und spätere Kreditfenster bleiben offen.

## H3 · Timer0 auf beiden Bildern

[timer_pair.py und Grenzen](timer_pair.md) für #3000 und #1436.
Die maximalen 14.779 Takte bis zur Überlaufquittung gelten im
regulären Raster mit E-Intervall ab 30 Timer0-Ticks einschließlich
kurzer Teilwartezeiten. Bei I = 36 und beliebiger B-Phase ohne
kurzen Altbestand sind es 15.301. Die Uhrenprobe setzt voraus, dass
nach einem schon umgeschlagenen TCNT0 das zugehörige TOV0 bei der
anschließenden Flagabfrage sichtbar ist. Die Laufzeitrechnung lässt
für die Interruptsichtbarkeit 64 Takte Reserve.

## H2/H3 · Timer0 ab 18 Ticks

[Engere Prüfung der drei ersten Öffnungen](timer_short.md)
für die unveränderten Bilder #3000 und #1436. Bei regulärem
B-Raster und autonomen Intervallen und Reststücken von 18 bis
254 Ticks ergeben sich höchstens 3.955 bzw. 3.593 Takte bis
OCR0B und 15.991 bis zur Überlaufquittung. Mit 17 Ticks trägt
der verwendete Ausschluss nicht mehr. Die kürzeren Schlussstücke
langer Wartezeiten bleiben in der getrennten Rechnung ab I = 30.

## H1 · G1-Vergleich vor und nach Begrenzung auf Druckbahnen

[retract.py](retract.py) verwendet die vier per SHA-256 gebundenen
Module aus [B vom Stand 60c16d1e](https://github.com/Nibbels/Repetier-Firmware/tree/60c16d1eca19c3043942773b6e27ff15f11cfa28/research/task0032-ports/parallel/b)
und den dort beschriebenen Start bei Z = 2,25 mm. Argumente sind
das B-Verzeichnis, der passende Firmware-Quellbaum, das ZIP mit
X44-Programm und Listings, dessen Soll-SHA-256 und `before` oder
`after`. Bei #3000 mit c48c392c ergibt die eigene Wiederholung
−280 und +293, Rest 8.388.496. Das **lokale Diagnoseprogramm**
mit den beiden neuen Firmwaredateien ergibt −280 und +280,
Rest null. Je Richtung bleiben 3.048 X-Pulse bestehen. ECMP
wird am zweiten Ort mit 419.430 Einheiten veröffentlicht.
Die Geometrie und die Möglichkeit der Korrektur bleiben erhalten.
Der Prüfer kontrolliert jeden Puls und M400 wie im Ausgangsfall.
Keine Aussage zur IRQ-Zeit oder zum Verhalten am Gerät.

Der Vergleich verwendet im lokalen Fall die Compile-Einstellungen
aus #3000, dessen Core und avr-gcc 7.3.0. Git-Blobs von StepExecutor.cpp
und ExtrusionCompensation.h sind `420f1e14643003d2037bd4f963ddef811aacf4c7`
und `a03ddc9f4796f8b4ea546708d5554a86d0d7f3ed`. Das lokale ELF
`bb90bfa85c2b983a5dda153a61bdf793168cf008658e2f97c3c783001469bc96`
ist durch die beiden CI-Originale zu ersetzen. Der Fall und der
Q23-Rest bei 20 Paaren zu 0,4 und 1 mm sind zusätzlich als
Host-Regressionen für die Integration vorbereitet.

## Kandidat 28e18589 · Simulation #1957

Beide Aufträge der [Simulation](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53155858540)
sind erfolgreich. [simulation.py](simulation.py) prüft nun auch den
sauberen Kandidaten selbst. Auf beiden Generationen sind die 14
Quellprüfsummen und die beiden reproduzierten Berichte korrekt.
3.200.000 Modelloperationen und 1.440 historische Kostenzeilen
haben dieselben Ergebnisse wie zuvor. Der neue Zeitpunkt der
ECMP-Buchung wird von diesen zwei Prüfungen nicht gemessen.

| Eingabe | Artefakt | SHA-256 des ZIP |
|---|---:|---|
| Vergleichsuhr | 18408905595 | `06e942916d8098a215e7a376f1599f4c23b88c58042824b27bc13d4a36db3585` |
| Kosten | 18407259501 | `736a508ab5db809c16a4074411cea69b554ef924f0660f6e739cd8524d6b6e56` |

## Neue Konturen vorbereiten

[Beobachtungsstellen und Prüfer](contour_sites.md) für A und C.
Der neue Zweig der zweiten E-Buchung verschiebt diese Beobachtung
um vier Bytes. Im lokalen Versuch bleiben die Zustandsadressen
unverändert. Der Werkzeugvergleich, die Einzelprüfungen der Stellen
und der vorbereitete Bootübergang sind erfolgt. Für den neuen
Kandidaten den echten Arduino-IRQ-Bericht als Referenz für beide
Bilder verwenden. Die Ausgaben von [contour_capture.py](contour_capture.py)
bleiben bis zur unabhängigen Auswertung ungeprüfte Rohspuren.

## Simulation #1958 · 1f6acee1

Beide Aufträge erfolgreich. Erneut lokaler Vergleich der beiden
Berichte samt aller 14 Eingangsdateien und drei historischen Git-Blobs
mit [simulation.py](simulation.py). 3.200.000 Modelloperationen und
1.440 historische Kostenzeilen, Ergebnisse bytegleich zu #1956 und
#1957. Die ursprüngliche IRQ-Frage bleibt davon unabhängig.

| Eingabe | Artefakt | SHA-256 des ZIP |
|---|---:|---|
| Vergleichsuhr | 18409110790 | `96a4386db6f60dcb25dd09f4b82fc7c631ac172ce0a85dec0d43c6df0493aae0` |
| Kosten | 18408063154 | `ded6b7e227986030c02dae5ff37c05610a2bab0e666ed0160bc976f369f3d446` |

## Falsche erste Schicht nach Z-Hub · 1f6acee1

[Prüfer](hop.cpp) als C++11 mit Assertions, UBSan und dem
Repetier-Include-Pfad des geprüften Baums. Argument `before`
für 1f6acee1, `after` für PrintLayers.h mit Blob
`714e1b53872b3f3b899c966fb81dc1fc02cdb93f`.
Nominale Z-Schritte, 1.280 pro mm. Erste Bahn 256, zweite 512,
Rückzug, anheben auf 768, zurück auf 512 und XY-Druck fortsetzen.
Wiedervorschub unten als Kontrolle. Bei Wiedervorschub oben oder
zusammen mit dem Hub wurde bisher erst die Hubhöhe als Schicht
und dann die zweite Schicht als neues Objekt bestätigt.
Damit bleibt bei Relief 16 und Tiefe −16 der Bereich 512…832
statt 256…576 auch für die nächste echte Lage bestehen.

| Nach Rückkehr und erneuter XY-Ablage | Unten oder geändert | Bisher oben |
|---|---:|---:|
| Z-Korrektur ohne Offset bei 512 | −3 | −16 |
| ECMP-Einheiten bei 512 | 419.430 | 0 |
| Z-Korrektur ohne Offset bei 768 | 0 | −3 |
| ECMP-Einheiten bei 768 | 104.858 | 419.430 |

Bei 512 mit eingeschalteter Kompensation, 64 Proben zu 2.500
Digits und Prüfprofil 1.000/2.000/−50/−50 wechseln die beiden
Faktoren von je 0,5 auf je 1. Es handelt sich um den Höhenvergleich
von Digit Flow außerhalb der Startlinie. SenseOffset hat eine eigene
Ausführungsreferenz. Die neue Regel bestätigt eine Höhe erst bei
positivem E mit X oder Y. Echte XYZ-Ablage und echte Abwärtsfolge
bestehen in beiden Versionen. Vertauschte Erwartungen scheitern.
Auch der neue Lebenszyklustest scheitert am alten Stand und besteht
lokal mit dem neuen. Reiner Funktionsvergleich, keine Zeitannahme,
keine Aussage über die Häufigkeit eines solchen Slicer-Ablaufs.

## Erste Folge nach Sendepause · Arduino #3000

[64.027.058 mögliche erste Byteenden](restart.md) auf drei
V1-Vorgeschichten, mit echten Folgediensten bis zur ersten Lücke.
Für 68.611 davon ist Byte zwei bei der ersten Lesung schon da.
Sein Lesealter beträgt höchstens 548 Takte. Belegte Queue,
freigegebenes COMPA und offenes Z kommen dabei in pause zusammen.
Keine Übertragung auf die Zeit nach der ersten Empfangslücke
oder auf das geänderte Programm.

## X44 mit Schichtbestätigung auf XY · Vorbereitung

[Konturpaar](contour_check.md) und [Timer0](timer_after.md)
für die gemeinsame Prüfung. Der lokale Z-Hop-Pilot besteht die
Start- und Adressprüfung mit 97.818 dekodierten Befehlen,
25 Timer0-Schreiben und 25 Änderungen als Gegenproben. Das
Bootmodell erreicht die Übergabe. Das Programm hat 247.216
Textbytes und 680 initialisierte Datenbytes im Flash. Statisch
belegt es mit BSS 5.594 Bytes SRAM. Die neuen Aufnahmen sichern
jedes abgeschlossene Profil mit eigener Quellzuordnung. Kein
Ersatz für die qualifizierten Archive und das zweite Programm.

## Gemeinsamer Regler-Vorlauf · Diagnose vor dem Schichtfix

[Messung und bedingte Gegenrechnung](grant_bound.md) zu C
99c20d43 und D fefa786e. Im lokalen ECMP-Pilot nach N58 nur noch
zehn Byteenden ab Reglereintritt, das letzte bei +5.929. Die
erste Heiz-CLI allein braucht 6.698 Vordergrundtakte. Bei
hypothetischer früherer Lage mit 16 Enden ab +170 und 17 normalen
TX-Bytes, gleichem Vordergrund und 82 Takten pro RX schließen
schon TX und RX ohne PWM und ohne Timer1-Vorlauf das dritte
Restende bei der betrachteten Auswahl aus. Die Rechnung ergibt
8.504 statt der verfügbaren 8.490 Takte. Für andere Restmengen
oder andere offene Stellen neu bewerten.

## H2 · Z-Uhr nach Entleerung

[Anwendung](quiet.md) von [D 794457b0](https://github.com/Nibbels/Repetier-Firmware/blob/794457b007604e66ec1fc874149cde38838f32ad/research/task0032-ports/parallel/d/quiet_z.md)
auf die variablen Arduino-Fenster #3000. Für 37.046.247 von
37.400.151 möglichen ersten Byteenden nach der Entleerung
scheidet eine alte Taktsperre allein aus. Die erste neue
bewachte Achsflanke setzt die Rechnung zurück. Frühe Ankünfte,
neue Ziele und gleichzeitige Unterbrechungen bleiben getrennt.

## H3/H4 · Prüfer für die nächste Bildpaarung

[Reset und Watchdog](reset_pair.md) binden beide neuen Programme
gesondert. Kontrolllauf für Reset und Marker auf #3000 / #1436,
Pilot einschließlich Z-Hub lokal auch mit allen drei Watchdog-
Verläufen. Größtes Lesealter bei jeweils 127 Bytes 88, 356 und
340 Takte. [Abhängigkeiten](link_consumers.md) über 512 Compilerlisten,
alle 75 verwendeten Bibliotheksmitglieder und die 14 nativen
0044-Berichte auf #3000 / #1436 geprüft. Die Programme ersetzen
keine Push-Prüfung. Beide Prüfungen am späteren Bildpaar wiederholen.

## H2 · Regler und erste Timer1-Auswahl vor N58

[Prüfer und Eingaben](grant_prefix.md) für den vorbereiteten frühen
COMPB von [D 482af25c](https://github.com/Nibbels/Repetier-Firmware/blob/482af25c9bf24956d4f9a8da8dedef92b14dbb84/research/task0032-ports/parallel/d/early_b.md).
Keiner der 20 Regleraufrufe vor den 32.000.001 möglichen Startlagen
von N58 in pause #3000 hat die notwendige erste Timer1-Auswahl.
Beim lokalen Pilot mit Z-Hub trifft die B-Phase einmal zu. Timer1
kommt dort 32 Takte zu früh. Das schließt diese zeitliche Verschiebung
des vorbereiteten Verlaufs aus. Für andere Präfixe und andere
Reglerwege bleibt die gemeinsame Vorgeschichte zu prüfen.

## RF2000-X44 · 137bd167 im Test

[Archivpaar und Abhängigkeitsprüfung](link_consumers.md#vollständiger-vergleich-zu-137bd167)
auf #3003 und #1439. [Vier G1 und M400](retract.py) mit
[B 60c16d1e](https://github.com/Nibbels/Repetier-Firmware/blob/60c16d1eca19c3043942773b6e27ff15f11cfa28/research/task0032-ports/parallel/b/mesh_pair.py),
dem sauberen Quellbaum von 137bd167 und je einem der beiden Archive,
Modus `after`. Gleiche Bilanz auf beiden Bildern. 3.048 X-Pulse
je Richtung, 280 E zurück und 280 vor, Rest null statt fast eines
ganzen Schritts. Die alte ortsabhängige Nettozugabe von 13 entfällt.
Die übrigen Prüfungen von #3003 bleiben davon unabhängig.

[B](https://github.com/Nibbels/Repetier-Firmware/blob/2ff0f93e59b25cef3fe4a19fbdefe489e14b47d8/research/task0032-ports/parallel/b/equivalent.md)
und [D](https://github.com/Nibbels/Repetier-Firmware/blob/4e2ac152105b7817fac6f7b65d67e753ab3566cf/research/task0032-ports/parallel/d/recheck.md)
bestätigen die Überschneidung bei +119. A prüft für den betroffenen
Planeraufruf beide Statusbitwerte separat je Protokoll und alter
E-Gleichheitsordnung einschließlich der jeweiligen TX-Fälle.
Weitere Nachstellungen des alten Abbruchs sind entbehrlich.
