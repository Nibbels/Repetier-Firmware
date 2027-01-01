# 0032-D · Zeitgrenzen für RF2000-X44 Solo

Übernommen am 01.01.2027 gemäß [Aufteilung](https://github.com/Nibbels/Repetier-Firmware/blob/64cd6eefc3847c3d96bcda732c37d0db136f45ec/coordination/tasks/Task0032-parallel.md).
Forschungsbasis da1be9862c0d32691a700fae8f18ca82482cea24.
Nur Prüfungen unter `parallel/d`. Die Integration liegt bei A.

## Übergabe an A · H2 bleibt offen

### Für A und C · Entscheidung bei N55 und beide Statusfolgen

**[9.472 CPU-Takte für den beobachteten Planerweg](seam_irq.md).**
Von der ersten geschützten Lesung bis zur Timer1-Auswahl für N55
standen in [Cs späterer Fahrt](https://github.com/Nibbels/Repetier-Firmware/blob/264901115f1be948b1ebb990144fc832ab2a9346/research/task0032-ports/parallel/c/current_seam.md)
bei S = 144.010.319 nur 9.380 zur Verfügung. Selbst zwei minimale COMPB kosten 464
bei höchstens 372 verfügbaren IRQ-Takten. Es fehlen also mindestens
92. Die 275 fehlenden Takte der Spur betreffen den Weg bis zur zweiten Lesung,
weitere 19 braucht die positive Entscheidung. Die Pflicht zu zwei B
gilt für alle Phasen mit intaktem Raster und den dort belegten
8.989 eigenen Takten zwischen den Lesungen. Der Halt ist bei
dieser Zeitlage erklärt. Der G1 war zuvor schon angenommen.

**[Reihenfolge der Quittungen](credit_next.md).** Für die erste
neue E-Freigabe an der produktiven X-Stelle gilt folgende Auswahl.
RF2000-X44 Solo, f37aed6b, gesunder V1-Fünferfall ohne weitere
Hostpause, P0 und P1 bis 3.001 und reguläre Timer1-Aufrufe.
Mindestens 84 Statusbytes nach dem genannten LF bis zum Regler
veröffentlicht, davon höchstens 15 im TX-Ring und zwei in
der Hardware. Für die letzte Spalte liegen alle 84 vor der
nächsten Quittung. Die übrigen Bedingungen der verlinkten
Rechnungen gelten weiter.

| Letztes ok vor Status | Eigene Reglertakte ausreichend für höchstens zwei verbleibende Enden bei TX | Bei einem oder zwei verbleibenden Enden ab TX frühestens |
|---|---:|---|
| [58, bis N63](credit_tx.md) | 6.585 | Erstes Ende N64 ab +5.389 |
| [59, bis N64](credit_shift.md) | 6.638 | Erstes Ende N65 ab +5.558 |

Damit ist in diesen Klassen die [4.084-Takt-Grenze](x_pair.md#abschluss-auf-f37aed6b)
gegen die nächste Freigabe abgesichert. Schon 81 Zwischenbytes
schließen ein drittes Ende bis dahin aus. Die Aufteilung wurde
durch [Cs tatsächliche Umkehrung](https://github.com/Nibbels/Repetier-Firmware/blob/264901115f1be948b1ebb990144fc832ab2a9346/research/task0032-ports/parallel/c/credit_pre.md)
erforderlich. Dort fehlt ein Reglereintritt vor LF60. In den
[vier anderen Lagen mit offenem Z](credit_shift.md#welche-kombinationen-c-ab-reset-beobachtet-hat)
kommt dreimal kein Restende und einmal der Regler vor dem Status.
Ein pauschaler Mindestwert von 6.704 ist durch 6.702 widerlegt.

**[Abgleich mit A auf 89b1857e](https://github.com/Nibbels/Repetier-Firmware/blob/89b1857e14f9076eac7a0a5f9411bf32baa34f80/research/task0032-ports/parallel/a/STATUS.md).**
A hat Timer0, die letzten beiden Zeichen, Messalter, Start und
die Einteilung der 734 ersten Positionen nachgerechnet und die
gleichen Bilder für #3007 und #1443 bestätigt. In As
[sechs Fahrten mit 793 Temperaturticks](https://github.com/Nibbels/Repetier-Firmware/blob/89b1857e14f9076eac7a0a5f9411bf32baa34f80/research/task0032-ports/parallel/a/reloc_service.md)
halten alle 402 positiven Paare die geprüften Altersbedingungen
bis TIMSK3 ein. Die Fortschrittsbestätigung auf Timer5 ist
getrennt nachzuweisen.

### Für A · N58 mit offenem Z und neuem E auf f37aed6b

**[Bis zu 18 Byteenden am Reglereintritt](credit_x.md).** Bei
lückenloser N59–63-Folge im gesunden V1-Fünferfenster und mindestens
67 verstrichenen Zeichenzeiten nach LF58 liegt das letzte Ende
höchstens 11.252 CPU-Takte hinter dem Reglereintritt. Bei 18 Enden
kommt das erste binnen 372. Für höchstens zwei verbleibende Enden
bei der produktiven TX-Auswahl vor 0x2c07a genügen daher 7.377 Takte
aus reiner Reglerarbeit und getrennt belegter Zusatzarbeit. Ein
früherer vollständiger Queue-X-Aufruf ab 680 senkt die Anforderung
an den Regler auf 6.697. Die 6.704 des Leerlaufpiloten ergeben
nur bei nachgewiesener Übertragbarkeit sieben Takte Reserve.
Die RX- und B-Bedingungen des X-Weges und die N64-Freigabe
sind zusätzlich zu prüfen.

**[Erreichbarkeit in den sechs V1-Fahrten](burst_edges.md).**
Von 6.180 E-Freigaben fallen 24 auf offenes Z, vier davon mit
RX oder TX. Keine der 60 TX-Auswahlen nach einer E-Freigabe im
selben Timer1 trifft die produktive Stelle. Für den verschobenen
N58-Piloten ergeben 176 Anfangslagen einen durchgehenden Rückstand
bis RX2. Zwei weitere erreichen dieselbe Auswahl nach einer Lücke.
Nach RX2-RETI bleiben mindestens 381 Takte bis zum dritten Ende.
Das erweitert die Rechnung, ohne weitere Druckfahrten zu unterstellen.

**[Nach der ersten RX-Lücke](tail_shared.md)** zählen die Takte
ab Sichtbarkeit des letzten Bytes. Bei Intervallen und positiven
Resten von 16 bis 254, höchstens einer TOV3-Quittierung je COMPB,
zwei freien Ringplätzen und ohne weitere Enden genügen unter den
verlinkten Bedingungen 12.314 bis RX-RETI auch mit einem älteren
wartenden Byte. [Ab 15](tail_rx15.md) gelten für ein einzelnes Byte
12.353. Die Frist zur Planerentscheidung bleibt separat.

**[Erste noch wirksame Timer3-Fälligkeit](heat_age_cut.md).**
Ab Vergleichsgleichheit bis PB4 und PE2 low reichen 7.963 Takte
bei fortbestehender Fälligkeit, gültiger Vorgeschichte und nächstem
B-Flag binnen 4.096 nach Sichtbarkeit. Das umfasst auch die erste
widerrufende COMPA. Die Rechnung endet an den Softwareausgängen.

### Für A · Timer0, letzte Bytes und Temperaturtick auf f37aed6b

[Anschluss an A, ab23e7fe](https://github.com/Nibbels/Repetier-Firmware/blob/ab23e7fe76b222171d66e0271a93d3067024d883/research/task0032-ports/parallel/a/STATUS.md).
Auf den beiden offiziellen X44-Bildern neu geprüft. Gültige Heizprüfung bei
COMPA und lückenlose Timer-Vorgeschichte vorausgesetzt. In den ersten
beiden Zeilen maximal eine TOV3-Quittierung je COMPB. Zeiten in CPU-Takten.

| Frage | Bedingte Grenze |
|---|---|
| [Timer0 ab 16](solo6.md) einschließlich positiver Reste | Ab sichtbarem B bis OCR0B ohne / mit laufendem B 3.946 / 3.378. Überlauf bis Quittung 14.962 < 16.384. |
| [Ab 15](solo6.md) unter denselben Zusatzbedingungen | 3.946 / 3.935 für B, Überlauf bis Quittung 15.063. Ein veröffentlichendes B zwischen zwei A ist hier eigens eingerechnet. |
| [Letztes Byte nach erster Lücke](tail_rx.md) mit allen autonomen Abständen ab 36 | Ab eigenem Byteende bis RX-RETI 11.571, mit einem älteren wartenden Byte 11.967. Keine weiteren Abschlüsse in diesem Fenster. |
| [ACK für N+1](next_ack.md) im Fünfermodell | Steht das LF für N−4 nach TX noch aus, ist kein neues Byte daraus bis zur ersten Lücke möglich. Schreibt genau dieser TX das LF, folgt das nächste Ende frühestens bei +1.962. [Pilotlagen](next_ack_pilot.md) getrennt prüfen. |
| [Erster Temperaturtick](heat_age_boot.md) | Alle drei Positionen spätestens B255 erstmals mit Anfangsstempel, erster regulärer Tick B391. Für die erste vollständige Timer5-Erneuerung genügt +1.584.067 ab dessen sichtbarem Flag. |
| [Regler im laufenden Betrieb](heat_age.md) mit bis zu 64 B je Charge | Ab sichtbarem B-Flag des Temperaturticks die Probe bis +819.199 reservieren, nach gesperrtem Lesen binnen 547.590 auf Alter prüfen und bis +1.597.184 alle Freigaben erneuern. Für SenseOffset gilt eine zusätzliche Altwertprüfung. |

Die Heizzeiten sind Anforderungen an den realen Vordergrund. Weitere
Fahrten brauchen je Tick Lese-, Prüf- und Schreibzeitpunkte oder
entsprechende Schranken. Eine
spätere Folgeübertragung nach der ersten Lücke braucht ihre eigene
Prüfung. Das Aktualisieren der P0-Werkzeuge liegt gemäß
[Aufteilung](https://github.com/Nibbels/Repetier-Firmware/blob/90826b4d3dcf898eb095367e968201fe09729d12/coordination/tasks/Task0032-parallel.md)
bei A.

### Produktiver X-Weg auf f37aed6b abgeschlossen

[Auftrag von A](https://github.com/Nibbels/Repetier-Firmware/blob/fb7d15d81f09d7dcf3bfaae0f1b4ca9e015e5db9/research/task0032-ports/parallel/a/STATUS.md)
und [Paarprüfung von D mit Archiven und Prüfsummen](x_pair.md#abschluss-auf-f37aed6b).
Arduino #3006, Native #1442 und Simulation #1962 sind grün.
Die folgenden Zahlen wurden für die beiden X44-Programme auf
`f37aed6bc53913fe7100cc0869e352e302e53b6a` neu bestimmt.
Zum Abgleich mit dem P0-Prüfstand siehe den aktuellen Eintrag oben.

**Zuerst die Stelle zuordnen.** Der produktive X-Schritt führt
über 0x37022 zur TX-Auswahl vor 0x2c07a und anschließend zur
Heiz-CLI 0x2bcb0. As Leerlaufstelle 0x2c49e ist davon getrennt.
Bei der [Pilotfahrt von A](x_prior.md#eingänge-und-abgrenzung)
lagen vier Byteenden vor, das letzte 4.745 Takte vor Erreichen
der 6.704 eigenen Reglertakte. Die Pausenfahrt hatte dort keinen
Regleraufruf. Daraus ergibt sich kein Eintritt mit 16 Restenden.

| Was A an derselben Spur prüfen kann | Grenze in CPU-Takten bei 16 MHz |
|---|---|
| Erste E-Freigabe mit X, ab Timer1-Eintritt bis TX | Mindestens 932 für Grundbuchung, 1.008 für ECMP-Zusatzbuchung oder 901 für Vorhalt. |
| [Restzahl](x_required.md#restzahl-auf-f37aed6b) bei erster Phase samt Pausen bis 640 | Für höchstens zwei verbleibende Enden aus 16 reichen 6.529 eigene Reglertakte bis zur Heiz-CLI. Aus 17 braucht die Rechnung 7.087. |
| [Frühere Aufrufe](x_prior.md#frühere-timer1-aufrufe-auf-f37aed6b) bei P0 und P1 bis 3.001 | Erst Queue-X ab 680, dann regulärer Timer1 ab 285. Unter den dortigen Uhrbedingungen und derselben Drahtannahme reichen 6.680 Reglertakte, damit alle 16 bei TX bereits bedient sind. |
| [Erster durchgehender RX-Rückstand](x_pair.md#abschluss-auf-f37aed6b) ab TX bis zur ersten Lücke | Höchstens 4.084 mit weiterer X-Flanke, 3.876 auf regulärer aktiver E-Linie oder zugehörigem Warteweg, davon 3.846 ohne fälligen nominalen Z-Schritt. |
| [Gleichzeitiges Löschen und Setzen von OCF0A](flag_pair.md) | Je 3.064 Paare pro Bild mit gleichem lokalem Folgezustand nach der zweiten Löschung. Die Fortsetzung ab Druckbeginn bleibt gesondert zu prüfen. |

Für die RX-Zeile gelten insbesondere Intervall 36 mit Rest 0, 36
oder 40, keine erneute Aktivierung, anfangs freie Hardware, zwei
freie Ringplätze, kein älteres B- oder Überlaufflag und erstes Ende
während TX ab +1. Maximal zwei Enden bis einschließlich der Grenze,
auch bei neuer Freigabe. Die [Heizrechnung](x_heater.md) deckt
alle 16.384 Timer0-Phasen ab. Im breiten Fall verbleiben bis zur
zweiten A-Auswahl mindestens 26 Takte bei der letzten benötigten
RX-Auswahl. Nach der ersten Empfangslücke beginnt eine neue Frist.

**Nachschub vor Leerstand.** In [As V2-Pilot bei 275 ms](v2_cut.md)
lag die letzte Lesung von N238 mindestens 107.242 Takte vor der
ersten Prüfung mit zwei Einträgen. Der Zeitpunkt der nutzbaren
Planerfreigabe bleibt entscheidend. Bei mindestens 305 ganzen
Millisekunden Zusatzpause und gleichem Vorlauf beginnt der Rahmen
erst nach der Entnahme. Die Pilotdaten wurden rechnerisch geprüft.
Die Zuordnung zum Programm und ein Lauf ab Start bleiben bei A.

Die [gemeinsamen Eingaben](#noch-benötigte-gemeinsame-eingaben)
von B, C und A sind für die Erreichbarkeit erforderlich. Für die
früheren Programme gelten die folgenden standgebundenen Kontrollen.
Die Neuberechnung für f37aed6b steht oben.

### Schnellzugriff zum Kontrollpaar #3005 und #1441

Die Werte sind bedingte Grenzen in CPU-Takten für RF2000-X44
Solo bei 16 MHz. Die Zeitnull und die E-Vorgeschichte gehören
zur jeweiligen Zeile. Nur die zugehörigen Unterseiten definieren
die vollständigen Eintrittsbedingungen.

| Entscheidung | Ergebnis |
|---|---|
| [E-Freigabe im produktiven X-Schritt](x_pair.md) | Mindestens 932 Takte über die Grundbuchung, 1.008 über die ECMP-Zusatzbuchung oder 901 über Vorhalt. |
| [Restmenge bei TX](x_required.md) | Bei 16 offenen Byteenden und erster Phase samt Pausen bis 640 genügen 6.529 Vordergrundtakte bis zur Heiz-CLI für höchstens zwei verbleibende Enden. |
| [Schon vor TX vollständig](x_prior.md) | Ein früherer Queue-X-Weg, ein regulärer Folgedienst und F ≥ 6.680 reichen unter den dortigen Timerbedingungen für alle 16. |
| [Erste Empfangslücke](x_heater.md) | Bei höchstens zwei Byteenden, anfangs freiem RX und erstem Ende während TX bis zur ersten Lücke höchstens 4.084 ab TX, regulär 3.876. Der Heizweg enthält alle geprüften Synchronisierungen. |
| [Letztes sichtbares Byte](rx_early.md) | Mit höchstens einem älteren wartenden Byte bis RETI 11.555 ab 36 Timer0-Ticks, 12.366 ab 24. Bei [unbekannter ADC-Phase ab 15](rx_blocks.md) genügen 63.539. Alle positiven E-Reste müssen die jeweilige Untergrenze einhalten. |
| [Timer0 mit frühen Rückwegen](floor15.md) | Bei 15 bis 254 einschließlich positiver Reste und höchstens einer TOV3-Quittung je B bis OCR0B ohne bzw. mit laufendem B 3.946 / 3.935 < 4.032. Bis Überlaufquittung 15.063 < 16.384. |
| [ADC und Heizüberwachung](adc_start.md) | Erste 64 fristgerechte B binnen 286.504 ab Löschen von TOV3. Stempelalter bis 1.053.402. Unter den zusätzlichen Ausgangsbedingungen bis Softwareabschaltung 8.281 bei Timer3 bzw. 529.370 bei Timer5. |

**Erreichbarkeit im Pilot.** [V2 bei N238](v2_cut.md) ist bei
275 ms vollständig aus der UART gelesen, bevor der erste Test
nur zwei Einträge sieht. Bei gleichem Vorlauf und mindestens
305 ganzen Millisekunden beginnt N238 erst nach der Entnahme.
[Später N58](refill_pair.md) hat mindestens 466 Takte bis zum
nächsten Byteende nach RX2. Beide Aussagen verwenden As berichtete
Pilotspuren, keine eigenständige Wiederholung von D. Die
[Flagkollision](flag_replay.md) ist nur lokal aufgelöst.
Eine unterbrechungsfreie 640er-Folge, der Empfang bei beliebiger
Vorgeschichte, die Vordergrundabholung der Messwerte und die
physische Abschaltung bleiben gesonderte Nachweise.

### Weitere Klassen auf 1f6acee1

**RF2000-X44 Solo, 16 MHz, 640 CPU-Takte pro Byte im Drahtmodell.**
[1f6acee1 und 137bd167](recheck.md) haben pro Bauweg identische
X44-Programme. Sämtliche Grenzen in dieser Übersicht sind bedingt.
Die Unterseiten nennen die jeweilige Zeitnull und die vollständigen
Voraussetzungen. Die Zeilen dürfen nicht über verschiedene
Druckvorgeschichten hinweg kombiniert werden.

| Entscheidung für A | Nachweis in CPU-Takten |
|---|---|
| [Erste neue E-Freigabe](arm_current.md) | Beim produktiven inneren X-Schritt mit Rest null ist COMPA bei TX bereits bedient. Auch die Zusatzbuchung kann erstmals freigeben. Für I = 36, TCNT1 ≤ 1.803, Z-Basis + TCNT1 ≤ 4.805, Heizweg ≤ 537 und späte B- und Überlaufflags liegen ab TX bis zur ersten UDR0-Lesung höchstens 1.141, bis RX2-RETI 1.274. Der Empfänger ist anfangs frei. Das erste Byte endet während TX. |
| [Früher PWM-Dienst](cut.md) | Bei Z-Termin, den Obergrenzen für warme PWM, Heizweg ≤ 392 und frühester neuer Timer1- bzw. A-Auswahl ab 1.532 sind 12.132 von 16.384 Timer0-Phasen für alle ersten Abschlüsse im TX gedeckt. Für die übrigen 4.252 tatsächliche Lage und [PWM-Ereignisse](pwm_short.md) einsetzen. Das ist keine Fehlerrate. |
| [Nachschub vor Leerstand](before_current.md) | Bei Startbit ab −771 relativ zur ungestörten Entnahme genügt im Einpulsfall die ursprüngliche COMPA-Auswahl bis +401. [Bei möglichem DIR-Wechsel](old_e.md) können dagegen zwei Pulse offen bleiben. [Zweite Empfangslücke](follow_before.md) und [Fortsetzung über die Heiz-CLI](finish_arm.md) jeweils mit eigenen Zugangsbedingungen. |
| [Laufende Interruptlast](wrap_current.md) | Bei regulären Timer1-Eintritten und E-Intervallen ab 30 Timer0-Ticks einschließlich kurzer Reststücke bis OCR0B ≤ 3.946 < 4.032, Überlauf bis Quittung ≤ 14.473 < 16.384. COMPA ab freigegebenem sichtbarem Flag bis Auswahl ≤ 3.963, samt Dienst und Freigabe ≤ 4.234. |
| [Heizüberwachung](wrap_current.md#adc-und-ausgänge) | Stempelalter bis 1.053.812, Softwareabschaltung ab Vergleich unter den dortigen Zusatzbedingungen binnen 8.281 bei Timer3 bzw. 529.699 bei Timer5. Ein rechtzeitiges Abholen durch den Vordergrund bleibt nachzuweisen. |

**Erreichbarkeit.** Der [vorbereitete frühe B](early_current.md)
verdrängt im Modell ein F-Byte von N59. Die genaue Z-Lage fehlt
im unveränderten alten Pausenverlauf. [23 tatsächliche Gutschriften](quiet_z.md)
zu je 3.001 ohne neue Flanke schließen seine gespeicherte Basis
unabhängig von der Motorposition aus. Für den Reglerweg mit 6.698
Vordergrundtakten schließt [die gemeinsame Rechnung](grant_prior.md)
auch bei 16 Restenden ohne weitere Drahtpause alle ersten Phasen
für diese Verdrängung aus. Ein genereller Ausschluss aller
UART-Fehler im Druck folgt daraus nicht.

## Noch benötigte gemeinsame Eingaben

* [B auf d9390045](https://github.com/Nibbels/Repetier-Firmware/blob/d9390045f541f077a711130020d97b95c3238bcf/research/task0032-ports/parallel/b/STATUS.md)
  bitte je untersuchtem Übergang Saldo, Vorhalt, DIR, verbleibende Wartezeit,
  alten Vergleich, Zeitpunkt und Ursache der frühesten neuen
  Freigabe sowie die zulässige Folge bis zur Entleerung nachweisen. Für die
  X-Wege bitte auch die aktive Queue-Linie, nominale Z-Zulassung und
  erfolgreiche E-Aufnahme angeben. Für die zwei engeren Endlagen den Abstand von 26.508 ab d = 1 belegen.
  [D bestätigt](old_e.md) 1.378, R = 4.234 und F = 19.585 für
  die beschriebene Klasse mit fortbestehendem Bedarf. Ein gehaltener
  Gegenschritt allein hat keine allgemeine Frist.
* [C auf 0aaa5d15](https://github.com/Nibbels/Repetier-Firmware/blob/0aaa5d15ac05b2a8bbeaebefc5b02f2e609b5c9a/research/task0032-ports/parallel/c/STATUS.md)
  bitte für denselben Lauf die alten FIFO- und Ringinhalte,
  alle relevanten Byteenden, Pausen, TX-Dauer, Status und ACK,
  das erste Byteende und die aufsummierten Pausen ab Reglereintritt,
  den Zeitpunkt der nutzbaren Freigabe des Nachfolgers und die
  letzte sichere Planerentscheidung angeben. Ein G1 im Empfangsring
  allein belegt keinen möglichen Anschluss. Für
  [Cs Fünferfall auf 6572c9a9](https://github.com/Nibbels/Repetier-Firmware/blob/6572c9a95fcb93bba5cb89c29f26a87e9952becd/research/task0032-ports/parallel/c/STATUS.md)
  insbesondere die 67 Zeichenzeiten nach LF58, die Restbelegung
  bei Reglereintritt und den Schreibzeitpunkt von LF59 für N64 prüfen.
  Bei [vorgezogenem ok 59 auf 26490111](https://github.com/Nibbels/Repetier-Firmware/blob/264901115f1be948b1ebb990144fc832ab2a9346/research/task0032-ports/parallel/c/credit_pre.md)
  stattdessen ab LF59 zählen und LF60 für N65 prüfen. Die Anzahl
  zwischen den Quittungen und die Belegung bei R getrennt liefern.
* [A auf 369b9577](https://github.com/Nibbels/Repetier-Firmware/blob/369b95775afe29a0e075dbd70b8b4e542c30eb9b/research/task0032-ports/parallel/a/STATUS.md)
  verknüpft die Eingaben mit Timer1, Flaglage, PWM-Nummer,
  ADC-Veröffentlichung und Heizweg an derselben Stelle ab Start.
  [Paarprüfung für den X-Schritt](x_pair.md). Den ersten unerklärten
  Übergang mit den früheren Bedienungen prüfen. Neue Programmbytes
  oder geänderte SRAM-Adressen erfordern eine neue Zuordnung.
  P0, Ressourcen, Gesamt-CI und Geräteabnahme bleiben getrennt.

Alle 228 lokalen D-Tests bestehen. Wiederholung aus dem Forschungsordner mit
Python 3.12, Assertions aktiv und NetworkX 3.4.2.

```sh
python3 -B -m unittest discover -s parallel/d -p '*_test.py'
```

Die verknüpften Bildvergleiche und Replay-Prüfungen laufen separat
mit den jeweils angegebenen Originaleingaben. Keine Firmwareänderung,
kein Hardwareversuch und keine Freigabe durch D.

## Verlauf der Prüfung ab f37aed6b

Gemäß [Aufteilung auf 11cc5bcb](https://github.com/Nibbels/Repetier-Firmware/blob/11cc5bcbee5cdbaa47b29ec8a2131639c218b9d0/coordination/tasks/Task0032-parallel.md)
und [A auf 3fe8a44c](https://github.com/Nibbels/Repetier-Firmware/blob/3fe8a44cfb75a1355407110eebe61667f2c02a96/research/task0032-ports/parallel/a/STATUS.md)
liegt die Priorität bei der produktiven X-Flanke mit E-Freigabe
und Rückkehr zur Heiz-CLI. A prüft Timer0 für Vorgabe und ab 17.
Die Verknüpfung mit der Bewegung und beiden RX ist D zugeordnet.

[Zuordnung nach Kontrollfluss](x_topology.py), unabhängig von den
Flash-Adressen. Die Kontrolle von #3002 gegen #3005 und #1441 ergibt
7.849 verschiedene Befehlsadressen für Timer1, A, Überlauf, RX und TX.
Die Variante #3000 mit #1436 scheitert wie erwartet im geänderten
E-Weg bei 0x2d47e. [Fünf Strukturtests](x_topology_test.py) prüfen
Umordnung und Ablehnung von geänderten Masken, Zeiten, Befehlen
und Rückkehrstellen. Eine gleiche Struktur allein genügt weder
für die SRAM-Zuordnung noch für neue Laufzeitwerte.

**Kontrolllauf.** [Der gemeinsame Prüfer](x_pair.md) ist auf
#3005 und #1441 gelaufen. Die zusätzlichen Speicherprüfungen
erfassen 8.032 Befehlsadressen einschließlich der Heizfunktion.
Das zugehörige RX-Paar verwendet das vollständige Heizmaximum
und neu ermittelte Vektorpreise.

**Bedingung an die Druckspur.** [Direkte Umkehr](x_required.md)
auf #3005 und #1441. Bei 16 offenen Byteenden am Reglereintritt
und erster Phase samt Pausen bis 640 genügen 6.529 eigene
Vordergrundtakte, um höchstens zwei Abschlüsse nach TX zu behalten.
Bei 17 Enden braucht dieselbe Abschätzung 7.087. Die Zahl der
Restbytes und die Arbeit müssen zum selben Verlauf gehören.

**Zwei frühere Timer1-Aufrufe.** [Vordergrund und Draht](x_prior.md)
auf #3005 und #1441. Bei P0 und P1 bis 3.001 und einem vorherigen
Queue-X-Weg erfolgt die zweite Auswahl binnen 6.336 reinen
Vordergrundtakten. Mit zweitem regulärem Weg, F ≥ 6.680 und
höchstens 16 Byteenden bei erster Phase samt Zusatzpausen bis
640 ist keines mehr nach TX möglich. Die Pilotfahrt von A
hatte vier Enden.

## Vollständiger Heizweg und erste RX-Lücke auf 25b4c05f

[Alle untersuchten Zweige](x_heater.md) einschließlich dreier
Synchronisierungen beim Schreiben der Heizleistung. G ≤ 862 und
COMPB ≤ 1.402. Bei höchstens zwei verbleibenden Abschlüssen und
durchgehender RX-Anforderung reichen für die erste Lücke 4.084
Takte ab TX auf dem breiten X-Weg, 3.876 auf dem regulären
Folgeweg. Unabhängig von der warmen PWM-Klasse. Die zweite
A-Auswahl wird ab Ende der ersten Bedienung ausgeschlossen.
Die Grenze ersetzt keinen Nachweis für eine längere Sendefolge.

## Letzte zwei Bytes mit unbekannter Timer0- und ADC-Phase

[Periodischer Schnitt](rx_blocks.md) über alle 16.384 Phasen,
einschließlich früher Timer1-Rückwege. Ab 15 Timer0-Ticks bei
jedem wirksamen Intervall und positiven Rest, gültiger Vorgeschichte
und höchstens einer TOV3-Quittung pro B genügen ab letztem Byte bis
RETI 47.155 CPU-Takte, mit höchstens einem älteren Byte 63.539.
Beide Bytes müssen lesbar bleiben und in den Ring passen. Die
nächste Hostfreigabe darf bis dahin kein weiteres Byteende erzeugen.

## Frist für das letzte sichtbare Byte mit frühen Rückwegen

[Gemeinsame Grenze](rx_early.md) mit gültiger Timer3-Vorgeschichte.
Bei E-Abständen und allen positiven Resten ab 36 Timer0-Ticks
sind es bis RX-RETI 11.464 CPU-Takte oder 11.555 mit einem älteren
wartenden Byte. Mit einem älteren ab 24 genügen 12.366.
Ab 16 ohne älteres genügen 14.516. Alle Rechnungen gelten für
auslaufende Sendung mit Platz im Ring.

## 25b4c05f · Bestätigung am grünen X44-Paar

[Originalarchive und Laufprotokoll](revisions.md#25b4c05f) der
Push-Läufe #3005, #1441 und #1961 geprüft. Vier Boards mit je 48
abgeschlossenen Fällen. X44 stimmt je Bauweg mit #3002 und #1438
überein, einschließlich der sechs geprüften Annahmezeiten gegenüber
#3004. Die X44-Grenzen des Diagnosepaars sind damit auch auf
25b4c05f verwendbar. [f37aed6b](https://github.com/Nibbels/Repetier-Firmware/commit/f37aed6bc53913fe7100cc0869e352e302e53b6a)
ändert die Firmware und benötigt einen eigenen Abgleich.

## N238 bei spätem V2-Nachschub

[Rechnung zu As Pilot auf b6828e22](v2_cut.md). Bei 275 ms war
das letzte Byte mindestens 107.242 Takte vor der ersten
Belegungsprüfung aus UDR gelesen. Die Prüfung sieht zwei Einträge.
Für Zusatzpausen ab 305 ganzen Millisekunden liegt bei gleichem
Vorlauf schon die Entnahme von N237 vor dem ersten Bit von N238.
304 ms sind durch diese Übertragung aus der 500er-Spur nicht erfasst.
C und A benötigen weiter die letzte sichere Entscheidung bei
vorhandenen Daten.

## Aktive X-Fahrt vor der Heiz-CLI

[Anzahl restlicher Byteenden](x_wire.md) auf 1f6acee1. Für die
drei Aktivierungswege genügen mindestens 932, 1.008 bzw. 901 eigene
Takte bis TX einschließlich X-Flanke. Bei 16 Enden ab Reglereintritt
und der dort definierten früheren Mindestarbeit bleiben mit erster
Phase plus Zusatzpausen bis 809 höchstens zwei Abschlüsse nach TX,
bis 251 höchstens einer. Bei einem früheren vollständigen X-Aufruf
und höchstens 373 bleibt kein Abschluss übrig. Wiederaufnahme und
weitere Hostfreigaben gesondert beurteilen.

**Erste Lücke bei höchstens zwei verbleibenden Enden.**
[Alle 16.384 Timer0-Lagen](x_gap.md) einschließlich frühem PWM,
Überlauf, A und einem möglichen neuen Timer1 mit X-Flanke.
Bei G ≤ 537 gilt RX1-RETI bis 2.868 und bei durchgehendem
Rückstand RX2-RETI bis 3.085 ab TX. Der Abstand zur zweiten
autonomen A-Auswahl beträgt mindestens 52 bei der letzten benötigten
RX-Auswahl. Dafür muss ein neues Byte aus einer zusätzlichen
Hostfreigabe bis einschließlich +3.085 ausgeschlossen sein.
Die strenge Altersgrenze für fortgesetzte Sendung bleibt getrennt.

**Aktive E-Linie ohne weitere X-Vorgabe.**
[Bei zugelassenem nominalem Z-Schritt und E-Aufnahme](x_stores.md)
reichen für den Folgedienst fünf Öffnungen bis 516. Auch der
Wartezweig ist enthalten. Für G ≤ 537 gilt damit RX2-RETI bis
2.877 ab TX, ohne fälligen nominalen Z-Schritt bis 2.847.
Bei abgewiesenem Schritt ist im Graph die Rückkehr schon nach
vier Öffnungen möglich. B muss die Aufnahmebedingungen liefern.

## Letztes Byte nach der Lücke

[Ab sichtbarem letztem Byte](rx_last.md) reichen bei I = 36 bis
RETI 12.246 Takte, bei höchstens einem älteren Rahmen davor
12.337. Einschließlich regulärer später Z- oder E-Wiederholung,
mit den dortigen Betriebs- und Aufnahmebedingungen. Die absolute
Lage der Heizfreigabe und eine folgende X-Flanke sind dafür
entbehrlich. Bei einzelnen letzten Bytes mit Abständen ab 30 bzw.
ab 18 unter den Timer3-Zusatzbedingungen gelten 13.752 bzw. 15.086.
Gilt für endliche Folgen. Vor einem weiteren Hostfenster die
Drahtlücke und Ringreserve belegen.

## Gleichstand bei der ersten E-Freigabe

Für [As ursprüngliches Paket auf bdf566d7](https://github.com/Nibbels/Repetier-Firmware/blob/bdf566d7ee78750bfc57154b1acae820c28072fb/research/task0032-ports/parallel/a/periodic_crossing.md)
ist die Kollision bei 117.625.600 lokal auflösbar, **wenn** der erste
maskierte OUT einen natürlichen Treffer löscht. [Beide Ordnungen](flag_pair.md)
liefern am zweiten OUT nach 24, 44 oder 47 Takten denselben laufenden
Zustand. In 3.064 Paaren bestätigt, einschließlich früherer A-Flags,
gleichzeitigem B und Überlauf. Die Diagnosen bleiben verschieden.
A benötigt noch den Vergleich des Pilotbilds und die unveränderte
Fortsetzung ab diesem Punkt.

**Lokaler Adapter für A.** [flag_replay](flag_replay.md) behält den
ursprünglichen Paketbeginn bei 114.637.764. Nur der konkrete Treffer
bei 117.625.600 wird in beiden Reihenfolgen nachgerechnet. Auf #3000
bestehen zehn lokale Paarläufe. Zehn spätere Kollisionen und sieben
abweichende Eingangslagen bleiben gesperrt. Der Nachweis ab Boot mit
As Pilot-ELF und der anschließenden Bewegungsprüfung steht aus.

## Später N58 mit belegtem Ring

[An As Pilot auf bdf566d7 nachgerechnet](refill_pair.md).
Bei der Entnahme sind ein Byte in der UART und 30 im Ring. Bei der
ersten RX-Auswahl sind zwei Byteenden erreicht. Bis RX2-RETI vergehen
ab Entnahme höchstens 799 Takte, dann bleiben mindestens **466** bis
zum nächsten Byteende. Keine Wiederholung der Pilotspur durch D.
Für die dokumentierte Klasse auf #3002 mit q ≤ 252 genügt ein Alter
bis zur ersten RX-Auswahl von höchstens 1.246, wenn drei Auswahlen
durch die Schranken gedeckt sind. Das sichert eine Empfangslücke
spätestens nach RX3. Die Planungsentscheidung fällt separat.

## Für A · Pilot 9c95d83b mit 16 Timer0-Ticks

[Aus As veröffentlichten Obergrenzen auf 7543151c](pilot16.md)
folgen für den Piloten bei I = 16 unter den Bedingungen des
17er-Nachweises einschließlich aller Reststücke ab 16 und
höchstens einer TOV3-Quittierung die Werte **3.946 / 3.453 / 15.851**.
Entscheidend sind die drei Zeitlücken nach RETI und ein striktes
Hilfsfenster bis 16.000. Die [Quellen und Berichte von A](https://github.com/Nibbels/Repetier-Firmware/tree/7543151c46e834291941f5fb9332509438c41246/research/task0032-ports/parallel/a)
sind über fünf Prüfsummen gebunden. Das Pilot-ELF hat D nicht selbst
ausgeführt. Das ist eine bedingte rechnerische Erweiterung.

## Für A · 16 auf dem gebundenen Diagnosepaar

[Sechs Kurven und nach ADC getrennte B-Kosten](timer_floor.md)
auf #3002 und #1438. Mit einer TOV3-Quittierung oder weniger je B
reichen ab 16 für die drei Fristen **3.946 / 3.378 / 14.962**.
Bei zwei möglichen Quittierungen und mindestens 18 ergeben sich
3.946 / 3.518 / 15.102. Enthalten sind die frühen Rückwege.
Wesentlich ist der Ausschluss einer vierten freien A-Auswahl über
die Zeit nach RETI. Der Beleg erfordert die untere Grenze auch für
positive Reststücke. Für lange geteilte Wartezeiten bleibt der
[gesonderte Nachweis](wrap_early.md).

## Für A · Erweiterung auf 15 im Diagnosepaar

[Mit einem möglichen A, B, A am ersten Timer1-Tor](floor15.md)
genügen auf #3002 und #1438 bei höchstens einer TOV3-Quittierung
je B die belegten 992 und 632 Takte, auch ohne zusätzliche warme
Preisannahme. Für alle positiven Intervalle und Reste von 15 bis 254
gelten **3.946 / 3.935 / 15.063**. Der vierte freie A bleibt vor
dem direkten B ausgeschlossen. Bei laufendem B ist das Hilfsfenster
bis 8.063 nur um 32 Takte unterschritten. A bitte bei jeder
Programmänderung insbesondere die Endstück- und Präfixkurven
sowie die Freigabewege neu prüfen.

## Gültiger Vorlauf der ADC-Proben

[Vom Löschen von TOV3 bis zum ersten wirksamen B](adc_start.md)
reichen am geprüften Startabschnitt 18.761 Takte. Für die ersten
64 fristgerechten B sind einschließlich dieses Vorlaufs 286.504
ausreichend. Der warme Wandler und die vorherige Veröffentlichung
tragen die Bedingung danach weiter. Bei 15 bis 254 Ticks im
Diagnosepaar gelten unter den dortigen Zusatzbedingungen 1.053.402
als Stempelalter bis zur Lesung und 546.598 für den anschließenden
Verbrauch. Softwaregrenzen von 8.281 bzw. 529.370 ab Timer3- bzw.
Timer5-Vergleich. Kein Nachweis der Vordergrundentnahme oder P0.

## COMPB nach ADC-Weg getrennt

[Über alle 61.243 Zustände des verfeinerten B-Graphen](b_once.md)
von #3002 und mit Programmabgleich #1438 sind ohne Veröffentlichung
632 Takte ausreichend. Mit Veröffentlichung gelten bei null, einer
oder zwei TOV3-Quittierungen 863, 992 oder 1.132 einschließlich
Eintritt. Bei gültigem warmem ADC-Vorlauf und durchlaufendem
Timer3 /256 kann die Zahl der Quittierungen auf eine begrenzt
werden. Ohne Vorlauf die längere Grenze beibehalten.

## Überlauf und frühe Timer1-Rückwege

[Auch die frühen Rückwege](wrap_early.md) sind an beide Bilder
#3002 und #1438 gebunden. Bei 18 bis 254 Timer0-Ticks mit den
Timer3- und Speicherbedingungen reichen 3.955 bis OCR0B und
15.334 bis zur Überlaufquittung. Ab 30 mit legalen kurzen
Schlussstücken ergeben sich 3.946 und 14.779. Die Obergrenzen
umfassen mechanische und terminale Rückwege vor der ersten
Öffnung unter den angegebenen Bedingungen. Eine absichtliche
Abschaltung der Uhr ist ausgenommen.

## Kurze E-Abstände auf 1f6acee1

[Reguläre Timer1-Eintritte](wrap18.md), durchgehend 18 bis 254
Timer0-Ticks einschließlich positiver Reststücke und die dort
belegten Timer3- und Speicherbedingungen. Vom sichtbaren B bis
OCR0B höchstens 3.952 Takte, mit laufendem B 3.271. Bis zur
Überlaufquittung höchstens 15.334. Für kürzere Schlussstücke
weiterhin die [gesonderten Voraussetzungen ab 30](wrap_current.md)
beachten. Die Rechnung ist keine Freigabe beliebiger Intervalle.

## 40a98a21 · X44 im Originalprotokoll von #3004

[Archivabgleich und tatsächliche Laufzeiten](revisions.md).
Die vier lokalen Messwerte für M112 und UART-Rahmenfehler bei
aktiver Heizung stimmen mit der CI überein. Das X44-Programm
beider Bauwege und die geprüften Arduino-Berichte sind gegenüber
der vorigen Bildpaarung unverändert. Der verknüpfte X44-Test zu den
E-Rückständen läuft durch. Arduino #3004 scheitert im Planerfall
ohne zusätzliche E-Vorgabe mit ADS-Überlappung bei +149 im ersten
Bit. Native #1440 und Simulation #1960 bestanden.

## 40a98a21 · Gegenprüfung am ursprünglichen Bild

[A auf 9367c08c](https://github.com/Nibbels/Repetier-Firmware/blob/9367c08c9a30604aaa100855a8367547a91f3c04/research/task0032-ports/parallel/a/STATUS.md)
meldet eine reine Prüferänderung. [Vier X44-Kontrollen](powered_cut.md#gegenprüfung-mit-dem-geänderten-beobachter)
mit den neuen Beobachtern auf #3003 bestanden. Von der letzten
Drahtankunft bis zum M112-Einstieg 5.738 bzw. 5.863 CPU-Takte.
Bei UART-Rahmenfehler bis zur terminalen Veröffentlichung 14.865
bzw. 15.245. Die Frühfälle treffen jeweils den Schreibvorgang,
die Spätfälle die bereits fertige Seite. Keine Abschaltfrist.
Diese vier lokalen Prüfungen sind getrennt von der laufenden CI.
Noch kein neues Referenzpaar für eine Langqualifikation.

## 137bd167 · X44-Abbruch bei M112 lokal reproduziert

**Für A** – [Verknüpfter Gegenversuch und Zustandsprüfung](powered_cut.md).
Bei 107 ms stimmt der gesamte X44-Fehlerdatensatz aus #3003
mit der lokalen Ausführung überein. Abbruch in mesh_fault_linked.py
Zeile 156. Von den 20 Bytes ging keines verloren. 5.863 Takte
nach dem letzten Abschluss beginnt emergencyStop. Der EEPROM ist
dann seit 1.808 Takten fertig. Trotz freiem Bus besitzt die
Firmware noch die letzte Adressprobe im Zustand StopAfterAddressNack.
Daher scheitert auch die Annahme freier Zeiger in Zeile 121.
Der Prüfer bestätigt den vollständigen EEPROM-Inhalt unabhängig
von diesen Zeigern.

Eine Millisekunde früher erfüllt derselbe Versuch die bisherige
strenge Bedingung, Eintritt 14.317 Takte vor Schreibende. In
beiden Fällen ist die Heizung am Eintritt noch freigegeben.
Der Abschaltpfad selbst wird hier nicht ausgeführt.
[A auf 589326b0](https://github.com/Nibbels/Repetier-Firmware/blob/589326b0ea542d09cdbaf20fb2b6e11184daf24a/research/task0032-ports/parallel/a/STATUS.md)
ordnet die folgende ADS-Diagnose RF1000 zu.

## 137bd167 · Neuer Abbruch im Sensormodell

**Für A** – [Arduino #3003](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53159083604/job/164615294004)
stoppt im gemeinsamen Planerfall mit E an `AdsStatusOverlap`.
Bei 2.080.000 liegt die Fertigstellung des externen ADS1100
119 CPU-Takte im ersten Statusbit. [Kleinster Modelltest und
Gegenproben](recheck.md#abbruch-im-twi-modell) bestätigen den
Abbruch und beide alternativen Werte am selben Zeitpunkt.
Die Sensitivitätsprüfung für Dauer-RX greift bei dieser Eingabe
nicht. Kein Nachweis einer Störung im Druck.

[Alle vier Archivbindungen und der Vergleich](recheck.md) bestanden.
Beide X44-Programme gegenüber #3002 bzw. #1438 bytegleich,
auch die ausgewerteten Arduino-Berichte unverändert. Damit gelten
die lokalen Grenzen zu 1f6acee1 auch für 137bd167. Native #1439
und Simulation #1959 erfolgreich. Pflicht-CI als Ganzes offen.
Kein Übertrag auf weitere Programmänderungen.

### Zwei frühere Timer1 aus dem Vordergrundbudget

[Neuer gemeinsamer Zeitnachweis](grant_prior.md). Bei
intaktem CTC, erster Periode 3.001, erstem Leerlauf-Timer1
und Folgesoll bis 3.000 ist die zweite Timer1-Auswahl spätestens
nach 6.619 reinen Vordergrundtakten erfolgt. Der Reglerweg von
[A auf 4d246f50](https://github.com/Nibbels/Repetier-Firmware/blob/4d246f50831f7c1d623325a18ee8e262fc15ed16/research/task0032-ports/parallel/a/grant_bound.md)
braucht 6.698. Bei derselben Untergrenze vor der Heiz-CLI liegen
zwei frühere vollständige Timer1 vor, auch wenn der zweite nur
eine Korrektur fortsetzt.

Bei 16 Restenden, Mindestabstand 640 und zuvor freiem Empfänger
am betrachteten Schnitt scheidet in dieser Klasse der vorbereitete
frühe B mit drei Restenden **für alle ersten Phasen ohne Drahtpause**
aus. Kein TX-Preis nötig. Bis erste Phase plus Pausen 809 genügt
freier B oder höchstens 65 Zusatzpause vom 13. zum 14. Byte.
Bei 17 Restenden reicht die Rechnung bis 251. Die 70 lokalen
D-Tests bestehen. Andere Reglerwege und eine bereits gestörte
Vorgeschichte sind damit nicht abgedeckt.

### RX-Preis für die gemeinsame Uhr

Der [Vektorvergleich](grant_min.md#gemeinsame-rechnung) auf vier
Bildern bestätigt exakt 82 Takte bei erfolgreicher Aufnahme.
Die drei Wege mit 66, 66 und 79 Takten veröffentlichen kein Byte
im Ring. UDR0 wird auf allen Wegen nach 33 Takten gelesen.
Für die obigen Ausschlüsse zählt jede erfolgreiche Veröffentlichung
bis RETI. Ein bloßer Zugriff auf UDR0 genügt dafür nicht.

## Basiswechsel · 01.01.2027

[A am Stand a325ddc7](https://github.com/Nibbels/Repetier-Firmware/blob/a325ddc7a888b1e85c91c3d9a564d31a96048cce/research/task0032-ports/parallel/a/STATUS.md)
hat [1f6acee1](https://github.com/Nibbels/Repetier-Firmware/commit/1f6acee1620b7bbcfa29eea233b76f39011e60a2)
für die Nachprüfung benannt. **Alle weiter unten unter c48c392c
aufgeführten Messwerte bleiben an die alten Programme gebunden.**
Die 33 bisherigen D-Tests bestehen. Zu den beiden geprüften
Bildarchiven kommen beide Simulationsarchive #1956 mit korrektem
Checkout und SHA-256 wie bei
[B auf 7817afc8](https://github.com/Nibbels/Repetier-Firmware/blob/7817afc89ce3b4987ccb510b3173ec7c7145f716/research/task0032-ports/parallel/b/STATUS.md).

* [Simulation #1958](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53157096185)
  erfolgreich. Länge, CRC, Checkout und GitHub-SHA-256 beider
  Originale geprüft. Vergleichsuhr 18409110790
  `96a4386db6f60dcb25dd09f4b82fc7c631ac172ce0a85dec0d43c6df0493aae0`,
  Kosten 18408063154
  `ded6b7e227986030c02dae5ff37c05610a2bab0e666ed0160bc976f369f3d446`.
* Vorprüfung mit #3001 und #1437 nur zur Orientierung. Die beiden
  Läufe auf 28e18589 waren nicht erfolgreich. Der zweite Zugriff auf
  das E-Interruptregister wandert von `0x2d4f4` auf `0x2d4f8`.
  Der alte Abstand ab der zweiten TCNT0-Probe ist neu zu bestimmen.
  Die folgenden Nachprüfungen verwenden #3002 und #1438.
* [B](https://github.com/Nibbels/Repetier-Firmware/blob/7817afc89ce3b4987ccb510b3173ec7c7145f716/research/task0032-ports/parallel/b/STATUS.md)
  unterscheidet den Vorhalt beim fortgesetzten Übergang vom
  Start aus Ruhe. Die positive Buchung auf der Bahn kann schon
  durch ECMP den ersten Richtungsauftrag auslösen. Dazu sind
  jeweils erste Freigabe, alte Richtung und Restwort anzugeben.
  [C](https://github.com/Nibbels/Repetier-Firmware/blob/ba3e0bf34a8b3790776ef2f1beb7be610bf862f5/research/task0032-ports/parallel/c/STATUS.md)
  meldet für den früheren Native-Fall mit N58 ab 146.001.721
  den alten E-Rückschritt bereits vor Leerstand. Ein RX-Puffer mit
  32 Bytes und Rest-TX schließt die hier vorbereitete leere
  Anfangslage an diesem Schnitt aus. Neue Konturzeiten kommen von A.

### Diagnosestand 1f6acee1 · H2 offen

* **Für A** – [Arduino #3002](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53157096159/job/164609065961)
  scheitert nach den Builds im verknüpften Z-Test. Das
  [Soll in der Prüfung](https://github.com/Nibbels/Repetier-Firmware/blob/1f6acee1620b7bbcfa29eea233b76f39011e60a2/tools/task0032/current-z-compare-linked.py#L236-L246)
  zählt bei negativer Richtung mit ECMP noch aufgerundete Zusatzschritte.
  Für 23 Rückzugsschritte erwartet die Formel 29. Der
  [neue Executor](https://github.com/Nibbels/Repetier-Firmware/blob/1f6acee1620b7bbcfa29eea233b76f39011e60a2/Repetier/StepExecutor.cpp#L1009-L1020)
  bucht dafür 23. Im Log bricht Zeile 241 beim E0-Vergleich ab.
  Der konkrete Fallname ist dort nicht ausgegeben. Ein leeres
  `failures` im Buildbericht ersetzt das Ergebnis des Gesamtjobs nicht.
  [Native #1438](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53157096172)
  und Simulation #1958 erfolgreich.
* Die beiden [Archivbindungen](current.py) sind nach Größe,
  ZIP-Integrität, Checkout und SHA-256 geprüft. In Reihenfolge
  Arduino 18407884894
  `8b47f4e8edbf6537ed2f4f62ae912f1e442f9608bc302323a9fb4c83cab755c4`
  und Native 18408974721
  `bae30778c3fdd80fc294535cbef207846070944f1fc9b962dad0a75951904ee9`.
  [A auf bbbf52e8](https://github.com/Nibbels/Repetier-Firmware/blob/bbbf52e86004b43ee74d3a4cdaa1f857096a21a4/research/task0032-ports/parallel/a/STATUS.md)
  kündigt einen weiteren Wechsel wegen der Schichtbestätigung an.
  Keine neue Kontur oder Gerätefreigabe aus diesen Teilprüfungen.

### Nachschub im letzten G1 auf 1f6acee1

[Neue Rechnung und Gegenproben](before_current.md) ab dem Ende
der letzten Entnahme-STS im ungestörten Verlauf. Startbit ab
−771 CPU-Takten, erste RX-Abweichung nur durch Abschluss des Bytes.
Bei verschobener Entnahme frühester kritischer TX bei +402, sonst
+442. **Eine ursprüngliche A-Auswahl bis +401 genügt** gegen einen
alten E-Puls an diesem TX. Bei dadurch verschobener Pulszeit ist RX1
höchstens 564 Takte alt. Ab RETI bleiben mindestens 27 bis Byte zwei,
bei verschobener Entnahme 452. Alternativ genügt für den Pulsausschluss
das feste A-Flag binnen 502 ab `0x312b6`. Für A fehlen die neuen
Zeitmarken. B muss an dieser Stelle genau einen ausführbaren Puls
mit passender Richtung, Rest und Vorhalt null und unverändertem
Vergleich belegen. C muss das Startfenster, den vorher freien RX
und den unveränderten Vorlauf bis zur Abweichung belegen.

### Erste E-Anforderung auf 1f6acee1

[Neuberechnung und Gegenproben](arm_current.md). Zwischen Grund-
und Zusatzbuchung kann kein A eintreten. Eine gehaltene +1 kann
mit ECMP als +2 erstmals freigegeben werden. Hat die Grundbuchung
schon freigegeben, überspringt der zweite TIMSK0-Test den Aufruf.
Ab der letzten TCNT0-Probe bis zur TX-Auswahl an `0xe802` mindestens
337 / 335 / 235 eigene Takte für Grundbuchung / ECMP / Vorhalt.
Bei Rest null ist der erste A schon vor TX durch. Profil I = 36.

* Innerer X-Schritt, Z-Frist, TCNT1 ≤ 1.803 und Z-Basis + TCNT1
  ≤ 4.805, Heizweg G ≤ 537, B und Überlauf spät. Ab TX bis RX1
  höchstens 1.141, bis RX2-RETI 1.274 Takte. G ≤ 392 ermöglicht
  mit TCNT1 ≤ 1.650 sogar einen sofortigen regulären Folge-Timer1.
  Dann RX1 bis 1.212 und RX3-RETI bis 1.429. Erster Abschluss in TX
  ab eins, keine ältere Last, Abstand mindestens 640. Die Tabelle
  enthält auch Rest 36/40 und frühes B.
* Direkte Übernahme an `0xec26` nach stehendem Austritt, Z im
  angegebenen Bereich, alter A aus oder leer, warme PWM-Bedingungen.
  Für alle Timer0-Phasen RX1 bis 1.272 und RX3-RETI bis 1.490.
  Hier folgt die Heizsperre erst später. Für den bisherigen Beleg
  zählt jeweils der erste durchgehende Rückstand.

### Timer0 und Heizüberwachung auf 1f6acee1

[Prüfer mit Vordergrund und verschachtelten Aufrufen](wrap_current.md).
Reguläre Timer1-Eintritte, E-Intervalle ab 30 einschließlich
Schlussstück. Bis OCR0B höchstens 3.946 < 4.032 CPU-Takte, ab
Umschlag bis Quittung **14.473 < 16.384**. Reserve 1.911.
Bei I = 36 ohne kurzen Rest 10.076. COMPA ab sichtbarem dauerhaft
freigegebenem Flag mit EEPROM bis Auswahl 3.963, mit Dienst und
Freigabe 4.234. Der Archivbericht ohne diesen Zuschlag ergibt
3.960 und 4.231. Diese Zahlen sind keine RX-Altersgrenzen.

ADC-Stempelalter bis 1.053.812. Unter den zusätzlichen
Abschaltbedingungen Softwaregrenzen ab Vergleich 8.281 für
Timer3 bzw. 529.699 für Timer5 bei fehlendem Fortschritt.
A muss die P0- und Ressourcenbedingungen getrennt schließen.
Sieben P0-Punkte im Bericht offen. Mechanische Sperren außerhalb
dieser neuen Rechnung.

### Zweite Empfangslücke vor Leerstand auf 1f6acee1

[Fortsetzung nach verschobenem Puls oder verschobener Entnahme](follow_before.md).
Zusätzlich ursprüngliche A-Auswahl zwischen 0 und +401, TX
überdeckt das zweite Byteende, bis dahin kein neuer Timer1.
Der alte Puls ist vor diesem TX erledigt. Bei I = 36, G ≤ 392,
B ≤ 333 und höchstens 591 zusätzlichen Drahttakten zwischen den
Bytes ergibt sich ab diesem TX RX2 bis 1.244 und RX4-RETI bis
1.461. Der nächste Timer1 bleibt bis einschließlich +1.379 aus.
Mit sofortigem regulärem Timer1 und spätem B reichen 1.113 und
1.246 bis RX2 bzw. RX3-RETI, Zusatzpause höchstens 806.
Das ist ein weiterer Rückstand mit gesicherter Lücke unter den
genannten Bedingungen. C muss insbesondere das überdeckende TX
zeigen. B muss eine Neubuchung bis dahin ausschließen.

### Interruptpfade und Heizpreise auf 1f6acee1

[Vergleich der sieben Vektoren und Neuberechnung der Heizpfade](irq_current.md).
27.540 gleiche Timer1-Zustände außerhalb der geänderten Routine
und ihrer Rücksprünge. Verfeinerter COMPB-Graph mit 17.013
Zuständen pro Bild. Ab Heiz-CLI je nach Synchronisierung und
Voraussetzungen 392 / 501 / 516, bei freier Probe am Hotend
381 bzw. 334 bei vorheriger Leistung null. Achtung, ohne die
Vergleichs- und Reservierungsbedingungen sind selbst bei freier
Probe 394 möglich. Warme B-Obergrenzen ab Auswahl 728 / 837 /
797 / 797. Für den inneren X-Schritt mit Z-Termin und T ≥ 1.532
reichen damit wieder 12.132 der 16.384 Timer0-Phasen für alle
ersten Abschlüsse in TX. 4.252 offen. Die Zustandsannahmen
sind auf derselben Druckuhr zu belegen.

### Heizfreigabe und Nachlauf auf 1f6acee1

* **[Vorbereiteter Byteverlust erneut bestätigt](early_current.md).**
  20 Vergleiche je Bild, 373.540 gleiche Befehlsgrenzen nach
  Adressabgleich. Ohne TX oder E-Dienst bei offenem Z und B = 333
  bis zu 1.341 Takte Lesealter, Verlust des ersten F-Bytes von N59
  im Modell. Mit ausgeglichenem Z höchstens 354. [C auf 99c20d43](https://github.com/Nibbels/Repetier-Firmware/blob/99c20d43864b85e7d33d6aef2722f396207b653e/research/task0032-ports/parallel/c/STATUS.md)
  bestätigt die Zulässigkeit der Folge bei Pause im alten Fenster.
  Keine solche Z-Lage im unveränderten alten Pausenpräfix. Auf den
  neuen Programmen noch keine gemeinsame Druckvorgeschichte.
* [Nach weiteren Lücken](follow_arm.md) bis zur letzten Öffnung
  der direkten Übernahme. Ab der letzten geeigneten Auswahl P
  bis zur nächsten ersten Lesung höchstens 1.189 Takte außerhalb
  der langen Initialisierungssperre. Über diese Sperre 1.272 bei
  A aus oder bei leerem A und kurzem B ohne Synchronisierung.
  Bei leerem A und langem B reichen 1.418 erst für Byteende ab
  P + 139. Offene Bytes am Übergang in die Heiz-CLI mitnehmen.

### Ausschluss über die Z-Uhr auf beiden Ständen

[Gemeinsame Grenze und C++-Gegenkontrollen](quiet_z.md).
Seit der letzten Flanke einschließlich bewachter XY-Flanken die
**wirklich angerechneten** OCR1A + 1 addieren. 68.043 Takte
schließen Basis 2.507 an der CALL-Stelle der Gegenprobe aus.
Ab 116.552 kann bei freier Probe und beweglichem, bereitem Z die
Taktbedingung den Schritt nicht mehr verhindern. Bei 3.001 je
Periode sind das 23 bzw. 39 Gutschriften. Ein neuer Puls beginnt
die Rechnung von vorn. A kann diese Bedingung unabhängig von der
Position anwenden. Eine lange Pause allein genügt nicht.

### Anschluss an die beiden Endzustände von B

[Neue Rechnung](old_e.md) mit [B auf 20310b09](https://github.com/Nibbels/Repetier-Firmware/blob/20310b09d9a870834a8edb6c036ad2b13067e141/research/task0032-ports/parallel/b/final_arm.md).
Ab erster Öffnung P nach der letzten Vorhaltänderung kommt das
Flag in der dortigen Klasse spätestens nach 159. Bis zur folgenden
kritischen TX-Auswahl S vergehen mindestens 503. Der erste alte
Dienst ist erledigt. Bei −1 und DIR rückwärts reicht die leere
Folgeauswahl, bei −2 und DIR vorwärts können nach DIR noch zwei
Pulse fehlen. Für B sind 1.378 gesperrte Timer1-Takte, R = 4.234
und F = 19.585 unter den angegebenen Bedingungen bestätigt.

Bei I = 36, offener Z-Korrektur mit Zukunftstermin, G ≤ 392,
B und Überlauf spät, sowie den angegebenen CTC-Grenzen genügt
S − P ≤ 1.672 auch im zweiten Fall für RX1 bis 1.104.
Ab 17.981 sind beide Pulse durch und RX1 bis 1.251 gedeckt.
Dazwischen reichen alternativ der Abstand zur letzten A-Auswahl
oder ein erstes Byteende ab S + 58 für die strikte Frist.
Beide Fälle benötigen die tatsächliche Vorgeschichte ab d = 1.

### Kurze B-Dienste und Anschluss über die Heizfreigabe

* [B-Preise nach Ereignissen](pwm_short.md) auf beiden Bildern
  von 1f6acee1. Ohne ADC-Veröffentlichung, Heizrahmen, Ping und
  Tastenscan genügen 280, solange 39er- und 391er-Tick nicht
  zusammentreffen. Ohne beide Ticks und bei beiden bewiesenen
  Ungleichheiten der Heizwerte zur Phase genügen 264, mit
  Tastenscan 333. Die vorbereitete Gegenprobe nutzt genau
  diesen letzten Weg bei B Nummer 33.631.
* [Fortsetzung ab der letzten geeigneten Öffnung P](finish_arm.md)
  im Übernahme-Timer1. G ≤ 392, nächster Timer1 ab P + 1.532,
  kein TX an P und A aus. Die Klasse 264 / 333 deckt auch
  bei früherem RX vor der Heiz-CLI alle 16.384 Timer0-Phasen.
  Mit TX und breiten warmen Preisen sind 12.076 Phasen bei A aus,
  11.152 bei leerem A abgedeckt. Bei sofortigem regulärem
  Folge-Timer1, spätem B und Überlauf genügen ohne A bis RX1
  1.212 und bis RX3-RETI 1.429. Neue Rückstände nach der ersten
  folgenden Lücke haben eigene Voraussetzungen.

### Heiz-CLI bei 16 Restenden

[Mindestkosten auf vier Bildern](grant_min.md). Zum
[16-Byte-Schnitt von C auf b11710a5](https://github.com/Nibbels/Repetier-Firmware/blob/b11710a5aea7b376d91e70b502fd03f94952ecaf/research/task0032-ports/parallel/c/early_b.md)
genügt ein früherer regulärer Timer1. 285 bis RETI plus 219
im unterbrechenden Timer1 ergeben 504 statt der benötigten 494.
Bei 6.698 Vordergrund, 82 je normalem RX und mindestens 232 für
B können ab dem kritischen Schnitt keine drei weiteren Byteenden
verbleiben. Erste Phase plus Drahtpausen höchstens 180, bei zwei
früheren Leerlaufaufrufen 689. **Kein TX-Preis benötigt.**
Die Alternative von [A auf b714b0ed](https://github.com/Nibbels/Repetier-Firmware/blob/b714b0ede9354745024061aa04d510eb72ee56d7/research/task0032-ports/parallel/a/grant_bound.md)
zählt TX. Dort im neuen Pilot nur zehn Restenden. Keine allgemeine
Aussage für früheren Reglereintritt oder längere Restfolge.

### Direkte Auswertung für A

[Einzelschnitt mit gemeinsamen Eingaben](cut.md) einschließlich
[aufrufbarem Prüfer](cut.py). Bei der TX-Auswahl im inneren
X-Schritt dieselbe Zeitlage für TCNT1, Z-Basis, Freigabeursache,
E-Rest, Timer0-Phase und B-Nummer verwenden. Optional die
ADC- und Heizbedingungen für den kürzeren B angeben. Der Prüfer
verwirft widersprüchliche Timer0-Reste und unterscheidet die
strikte Frist vom Startmodell. Bei fehlender Deckung folgt keine
Fehlermeldung für den Druck.

### Verschärfung mit allen früheren COMPB

[Rastergrenze](grant_min.md#schärfere-grenze-mit-dem-gesamten-compb-raster)
für dieselbe erste Heizfreigabe. Wenn alle vor dem Schnitt
fälligen B beendet sind, genügen schon zwei reguläre frühere
Timer1 bei 16 Restenden bis Phase plus Pausen 697. Ein regulärer
reicht bis 412. Auch mit ausstehendem B genügen bei 17 Restenden
zwei frühere Leerlaufaufrufe bis 363. Das 14. Byte kann erst nach
dem zweiten B enden. Keine zusätzliche TX-Annahme. Diese Grenzen
schließen jeweils drei weitere Enden für die vorbereitete Gegenprobe
aus. Die neue Rechnung prüft alle Schnitte, auch den Übergang von
einem zu zwei PWM-Diensten. 66 lokale D-Tests bestanden.

## c48c392c · Eingänge und Arbeitsgrenze

* Programm c48c392c0f0d8cd2fa074e57079126c48d5ed70c. Die beiden
  [Originalarchive](https://github.com/Nibbels/Repetier-Firmware/blob/971deb03ecd23b69f7c24f9195c0439cbcae80f4/coordination/tasks/Task0032-auto.md#eingaben-und-abgleich)
  aus Arduino #3000 (18094033428) und Native #1436 (18094805850)
  stimmen bei Länge und SHA-256. Simulation #1956 gehört zu diesem Stand.
* H2 offen. Die bisherigen [1.251 CPU-Takte ab TX](../../joint/solo_restart_idle.md)
  setzen einen höchstens leeren COMPA und bestimmte Timerstände voraus.
  Der [Verlust am Heizaufruf](../../joint/wait_powered.md) ist vorbereitet.
  Eine gemeinsame Vorgeschichte im Druck ist noch zu zeigen oder auszuschließen.
* Geprüft sind bedingte Grenzen für den ersten neuen E-Auftrag mit Z-Rest, früheren Nachschub,
  die Priorität der Folgedienste und Überlauf bis Quittung unter 16.384 Takten.
  B liefert Saldo, Vorhalt und Richtung aus derselben Bewegung, C die
  möglichen RX-Ankünfte und noch sendbaren Bytes einschließlich Status.
  Kein Befund hier ersetzt die gemeinsame Zeitachse von A.

## Direkte Übernahme nach Stillstand

[Beleg und Gegenproben](first_e.md) auf beiden Archiven. Ab TX bei
`0xec26` mit wartendem regulärem Eintrag und direkter Übernahme,
ohne alten RX-Rückstand, x = 1 bis TX-Ende, Folgeabstand ≥ 640.
Wenn B nach dem alten Puls Saldo, Vorhalt und Restzeit null bestätigt,
beginnt die neue E-Arbeit frühestens im späteren produktiven Timer1.
RX1 bis **1.272**, RX3-RETI bis **1.490** bei fortdauerndem Rückstand
auf allen 16.384 Timer0-Phasen, selbst mit leerem A und langer
Synchronisierung in B. Mit altem Puls statt leerem A liefert
dieselbe Rechnung 1.358 bis RX1 und reicht nicht mehr für jedes x.
Dies betrifft die direkte Übernahme, weder den Wartezweig noch eine
weiterhin leere Queue. Bei zusätzlichem Endschaltertest gelten
die getrennten Werte im Beleg. Drei Gegenprüfungen bestanden.

## Früherer Nachschub am alten Ende

[Letzter Timer1](before.md) bei vier V1-Halten. Null ist das ursprüngliche
Leerschreiben. Bei unveränderter Vorgeschichte und einem Rahmen von
640 Takten ist ab Start **−771** die letzte Vorhalt-CLI bereits vor
dem ersten geänderten Byteende erreicht. Altes A-Flag bis +240,
kritischer TX bei `0xec26` frühestens +336. Ein alter E-Puls kann dort
nicht mehr vor RX anstehen. Ab −664 bleibt auch die Entnahmezeit gleich.
Für andere Halte braucht B an `0x3131c` genau einen ausführbaren Puls
und das Flag binnen 502 Takten. C muss die erste Änderung bestimmen.
Das schließt weder einen früheren RX-Rückstand noch einen kritischen
PWM-Dienst aus. Vier Tests und der Vergleich beider Bildgraphen bestanden.

## Erste neue E-Freigabe im aktiven Schritt

[Graph und Gegenproben](first_e_arm.md) für frischen Start im
inneren X-Schritt. Null ist TX bei `0xe802` vor `0xe438`.
Auf den 10.196 gemeinsamen Phasen, E-Intervall 36, Rest 0/36/40,
C = TCNT1 ≤ 1.622 und Z-Zeitbasis + C ≤ 4.805, Heizabschnitt bis
537, gelten **RX1 ≤ 1.141, RX2-RETI ≤ 1.274** bei Rückstau.
Bei Heizprobe bis 392 und C ≤ 1.465 entfällt die Summenbedingung
auch bei sofortigem weiterem regulärem Timer1. RX1 ≤ 1.214 und
RX3-RETI ≤ 1.431. Für Rest null genügen C ≤ 1.803 bzw. 1.648.
B muss die neue Aktivierung und einen inneren Schritt bestätigen,
C das freie RX-Fenster und die TX-Lage, A den gemeinsamen Uhrenstand.
Die Rechnung gilt bis zur ersten Lücke. Sieben Gegenprüfungen bestanden.

[Erste veränderte Auswahl](before_more.md). Verschiebt das erste
Byte den Puls, liegt sein Lesealter bei höchstens **403** und die
Lücke ab RX-RETI bei mindestens **188** Takten. Verschiebt es sogar
die Entnahme, gelten **139** und **452**. Sonst liefert der Schnitt
nur den Pulsausschluss. Der vorgezogene Start bei ack/gap ist
hypothetisch, solange der Host auf das zweite wait wartet.

## Timer0 und Heizüberwachung über die erste Empfangslücke hinaus

[Graph, Bildvergleich, Annahmen und Gegenproben](wrap.md).
Bei zulässigen E-Intervallen ab 30 Timer0-Ticks inklusive der
geprüften Sperrpfade genügen **14.779 < 16.384** Takte vom
Umschlag bis zur Quittung. Das COMPB-Ziel ist nach spätestens
3.946 < 4.032 Takten ab Flag fortgeschaltet. Bei durchgehend
regulärem I = 36 ohne kurzen Rest 10.076 bis Überlaufquittung,
unter zusätzlichen warmen PWM-Bedingungen 7.982. Die Kurven
wurden auf Arduino #3000 neu berechnet und der Transfer auf
Native #1436 geprüft. Neun Tests bestanden.

Im warmen ADC-Modell bleiben mindestens **546.188** Takte vom
Lesen der jüngsten abgeschlossenen Charge zur Altersprobe beim
Verbrauch. Ab Ablaufvergleich an Timer3 bzw. Timer5 bis beide
Heizausgänge low ergeben sich unter den im Beleg genannten
P0- und Timer0-Annahmen höchstens 8.281 bzw. 529.699 Takte.
A braucht weiter den Fortschritt im Vordergrund einschließlich
Abholung des Temperaturticks und vollständiger Erneuerung.

## Frühes COMPB bei leerer Queue ohne COMPA und ohne TX

**Offene Gegenprobe für A.** Auch ohne E-Puls braucht die Rechnung
eine Bedingung für B. Null ist die letzte offene CLI bei `0xec26`
im alten Timer1 vor `0xe438`. Z-Rest mit Zukunftstermin wie in
[wait_vacant](../../joint/wait_vacant.md), keine andere Auswahl
bis zur ersten RX-Auswahl außer genau einem COMPB nach der
Heizfreigabe. Für die spätere Wiederannahme gelten höchstens
595 + 392 + B + 2 + 33 CPU-Takte bis zum abgeschlossenen Lesen.
Bei freiem RX und erstem Ende x ≥ 1 während der Sperre genügt
**B ≤ 258** für jedes x. Bei B = 333 genügt x ≥ 76 für die
strenge Frist und x ≥ 44 im Modell mit 608 Takten vom erkannten
Start bis zum Ende. Die folgenden Rahmen brauchen mindestens 640
Takte Abstand. Die [Ungleichungen](early_b_window.py) und
[drei Grenztests](early_b_window_test.py) prüfen auch den
Gleichstand am vierten Start. Die spätere B-Lage der bisherigen
10.196 Phasen bleibt davon unberührt.

Bei vorbereiteten Einzelkosten 592 + 381 + 333 + 2 + 33 = 1.341
und x = 1 beträgt das Lesealter **1.340 Takte**. Bei vollem
Draht geht im Modell Byte drei des Rückstaus 28 Takte vor der
Lesung verloren. Die Rechnungsprobe gilt ab dem angegebenen
Schnitt. Gemeinsame Erreichbarkeit von Z-Rest, Timerständen,
Heizaufruf und Drahtlage im Druck offen.

[Verknüpfte Gegenprobe und Ausschluss im alten Präfix](early_b.md)
mit [Prüfer](early_b.py) auf **beiden** Originalen. Ab CALL
`0x9ed4`, E vollständig ruhig, Entspannungszähler null, Bereitschaft
beider Heizungen, N58 bis N62 als zusammenhängende V1-Folge.
Bei +13.265 gewinnt Timer1 vor `0xe438`. Nach 18 intakten Bytes
führt der **frühe COMPB ohne TX und ohne E-Dienst** im Modell zum
Verlust von Index 20 in N59. Lesealter des ältesten Bytes
**1.341 bzw. 1.339**, Verlust 29 bzw. 27 Takte vor Leseende.
DOR bei Index 21, Verlustmerker 8, Ringpräfix 20. Beide Heizfristen
und Timer5 sind trotzdem erneuert. Bei Entspannungszähler null
dauert der alte Rückweg einen Takt länger als in der separaten
Rechnung oben. 16 Durchläufe und vier Z-Gegenproben je Bild.

**Kein Erstfehler im belegten Druck.** Der Modellstart 148.082.040
liegt zwar innerhalb der N58-Pause. Die Motorposition der Probe
716 ist im unveränderten V1-Präfix ab Leerstand 146.025.721 bis
zum neuen Start ohne Z-Flanke ausgeschlossen. Mit ausgeglichener
Z-Probe höchstens 354 Takte Lesealter im Kontrolllauf. Für andere
Vorgeschichten braucht A eine echte Z-Flanke mit erneutem Rest,
die gemeinsame Lage von Tick, Timer1 und COMPB sowie von C einen
zulässigen Burst einschließlich früherer Freigaben. Der Hardwarefehler
ist von einer reparierbaren Prüfsummenabweichung zu trennen.

## Frühe Timer0-Phasen bei der ersten neuen E-Anforderung

[Gemeinsame Rechnung und vier Gegenprüfungen](phase.md).
Zeitnull TX an `0xe802`, innerer X-Schritt, Z-Probe, G ≤ 392,
C ≤ 1.464, Z-Basis + C ≤ 4.466, frische Aktivierung mit Rest null.
Von allen 16.384 Timer0-Lagen genügen **12.132** für jedes x
bis zur ersten Lücke auch mit den breiten warmen PWM-Kosten.
Bei frühem B ≤ 333 ohne Überlauf genügen abweichend C ≤ 1.529
und Z-Basis + C ≤ 4.531, streng ab x = 52 und im Modell ab
x = 20. Bei ausgeglichenem Z und B ≤ 333 gelten alle Phasen,
auch für leere Queue an `0xec26` mit A aus und T ≥ 1.532.
Dort bis zu 1.248 Takte bis RX1 und 1.465 bis RX3-RETI.
Die 333 gelten nur für entsprechend belegte B-Dienste.
