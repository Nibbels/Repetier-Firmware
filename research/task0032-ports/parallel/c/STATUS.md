# 0032-C · UART, Server, Nachschub und Wiederanlauf

Übernommen am 01.01.2027 gemäß [Aufteilung auf 971deb03](https://github.com/Nibbels/Repetier-Firmware/blob/971deb03ecd23b69f7c24f9195c0439cbcae80f4/coordination/tasks/Task0032-parallel.md).
Forschungsbasis da1be9862c0d32691a700fae8f18ca82482cea24.
Nur Prüfer und Belege in diesem Verzeichnis. A integriert, D bewertet die Interruptkosten.

## Übergabe für A und D auf f37aed6b

**16 zusätzliche Nachschublagen auf RF2000-X44 Solo geprüft.
Beide Programme liefern paarweise bytegleiche Aufzeichnungen.**
[Aufnahme, Originalarchive und Nachprüfung](current.md) mit
Arduino #3006 und Native #1442. 16 MHz, V1, 640 Takte je Byte,
fünf offene Befehle, zusätzlicher Halt des Senders vor N58.
Die Zeitangaben gelten für das Modell. Keine Mindestdatenrate.
Keine gemessene USB-Latenz und keine Freigabe für einen Gerätetest.

* [Sechs frühe Starts](current.md#alle-sechs-frühen-startzeiten-im-vergleich).
  Zwei Anschlüsse, drei Ablehnungen an der zweiten Prüfung und
  eine an der ersten. In allen sechs Fällen war N59 schon vor
  der Auswahl für die Entnahme von N55 bestätigt und aufgerufen.
  Auch die Bestätigung allein reicht als Kriterium nicht.
  Beim knappsten Fehlschlag fehlen mit Ds bedingter Untergrenze
  selbst bei zwei kurzen COMPB 92 Takte.
* In zehn weiteren Fahrten beginnt N58 erst nach der maßgeblichen
  Auswahl. Viermal läuft Z, einmal noch das letzte X. Fünfmal
  beginnt die Übertragung nach Leerstand. Das Ergebnis in diesen
  zehn Fällen ist durch zu spät verfügbare Daten erklärt.
* [Für D](current_reg.md) sind die beiden kritischen Kombinationen
  getrennt. Nach M105 treten bis zu 20 Restenden auf. Das Ende
  einen Takt nach der zweiten Heiz-CLI liegt vor der ersten
  Quittung der neuen Folge. [Ein TX vor 0x2c07a](current_x.md)
  hat keinen gleichzeitigen Heizweg. In den Ausschnitten ist kein
  Byte verloren gegangen.

**H2 bleibt offen.** Für weitere Phasen mit produktivem X,
neuer E-Anforderung und gleichzeitiger Heizfreigabe sind die
Eintrittsbedingungen am selben Schnitt weiter nachzuweisen.
Die Versuche reichen bis zur Entnahme von N59. Die früheren
vollständigen Aufträge und Fehlerwiederholungen bleiben unten
nach Programmstand getrennt. Die [Aufteilung auf 931d0719](https://github.com/Nibbels/Repetier-Firmware/blob/931d0719b7195678f52e9524e72f86b8b5d5ce16/coordination/tasks/Task0032-parallel.md)
ordnet die Übernahme für #3007 und #1443 A zu.

## Fortsetzung auf f37aed6b

* [Sendezeiten für D und 44 tatsächliche Überlappungen](current_overlap.md).
  In 13 Fällen fällt ein Ende in TX innerhalb Timer1. Alle 13 haben
  sieben Enden binnen 4.084 Takten. Die erste RX-Rückkehr liegt
  jeweils vor dem nächsten Ende. Für jede der fünf Lagen im
  Leerlauf sind die möglichen Auswahlzeiten mit einem und zwei
  Enden getrennt ausgewiesen.
* [TX vor 0x2c07a tatsächlich erreicht](current_x.md) bei
  S = 144.812.601, TX bei 146.424.939. Die Ziffer 5 von ok 85
  wird gesendet. 76 Bytes im Ring, keine fertigen Hardwarebytes.
  Erst N90 bei +3.840. Kein gemeinsamer Heiz- oder neuer E-Dienst.
* [Für D, bis zu 20 ausstehende Enden nach M105](current_reg.md#nach-entleerung-status-und-nachkredit).
  Bei S = 156.013.158 und R = 156.066.141 ist g = 63,
  der TX-Ring enthält 19 Bytes, x = 137 ohne Zusatzpause.
  Letztes RX-RETI bei R + 12.380 und erste Heiz-CLI bei +13.539.
  Kein TX direkt vor 0x2c49e. Bei S = 156.008.758 reicht das
  Sendefenster bis N64, elf Enden, x = 480.
* [Für A und D, Nachschub mit offener Z-Korrektur](current_reg.md).
  Bei S = R = 144.860.601 endet N60 einen Takt nach Beginn der
  zweiten Heiz-CLI. UDR bei +423, RETI bei +472 und nächste Ankunft
  bei +641. Zu diesem Zeitpunkt sind noch keine TX-Dienste aktiv.
  In drei anderen Lagen sind alle 95 Folgebytes schon im RX-Ring.
  [Erste Auswahl vor CLI2](current_cli.md) verschärft mit zusätzlichen
  Voraussetzungen die 84er-Ausschlussgrenze auf S ≥ 144.083.724.
* [Für D, zusätzliche Freigabe vor dem Status](current_seam.md#gegenprobe-mit-zwei-belegten-befehlsplätzen).
  Bei S = 144.024.319 ist N59 vor Aufruf von N58 im zweiten
  Befehlsplatz. ok 59 wird vor dem Aufruf veröffentlicht, das LF
  endet danach. Die 84 Statusbytes folgen hinter ok 59. N64 folgt
  lückenlos auf N63. Bis zum G1-Aufruf liegt in dieser konkreten
  Fahrt kein Reglereintritt.
* [Für A, bestätigter G1 vor abgelehntem Anschluss](current_seam.md).
  Bei S = 144.010.319 liegt LF59 vor der ersten Lesung.
  Für die zweite fehlen bei Auswahl für N55 noch 275 der beobachteten
  8.989 Vordergrundtakte bis zur Lesung. Dazwischen kein RX oder TX.
  31 Plätze nach N57, Anlauf aus Ruhe. Der Halt ist durch die
  Schutzentscheidung erklärt. Die Daten waren zu diesem Zeitpunkt
  bereits angenommen. Die künstliche Pause vor N58 bleibt
  Voraussetzung. Bei S = 144.006.319 gelingt der Anschluss.
* [Später N58 ab Reset auf beiden Bildern](current.md#späte-sendung-während-der-letzten-bewegung)
  bytegleich. Bei tatsächlichem Leerstand sind N59 vollständig und
  weitere elf Bytes im Ring. N60 Byte 12 wartet in der UART. Die
  nächste RX-Lücke beträgt 466 Takte ab der zweiten Rückkehr.
  [Unabhängige Zeitgrenze](current_cut.md) aus dem letzten bereits
  programmierten Vergleich. Bei 84 Zwischenbytes und den dortigen
  Bedingungen ist das Paar ab S = 144.086.209 ausgeschlossen.
* [Planer auf beiden Bildern](current_guard.md). Für den positiven
  N57→59-Anschluss muss die zweite CLI spätestens bei I−20 beginnen,
  die zweite LDS bei I−19. I ist die Auswahl für die Entnahme von
  N55 im selben Ablauf. Mindestabstand bei [gesunder ACK](current_floor.md)
  und Platz beim ersten Versuch von N59 ist I−S ≥ 19.390.
* [Sendefenster am Regler](credit_reg.md). Mit 67 übertragenen
  Antwortbytes hinter LF58 erlaubt der freie Start von M105 zunächst
  21 Restenden. [Mit vorangehenden RX](credit_bound.md) bleiben
  höchstens 18, für 16 genügen 930 weitere belegte Takte vor der
  ersten TX-Auswahl für ok 58 oder 1.012 Takte zusätzliche Drahtzeit
  danach. Voraussetzung ist der dort geprüfte gesunde Fünferfall.
  Für die drei späteren M105 reichen bei g = 67 die Drahtzeiten.
* [Stand 90826b4d](https://github.com/Nibbels/Repetier-Firmware/blob/90826b4d3dcf898eb095367e968201fe09729d12/coordination/tasks/Task0032-abschluss.md#abgleich-der-drei-übergaben)
  berücksichtigt die ältere Übergabe auf 0aaa5d15. A übernimmt
  die Übertragung auf die neuen Prüfwerkzeuge.

Die [Formatbindung bei der Wiederholung](https://github.com/Nibbels/Repetier-Firmware/blob/9e4bb9a5ca01bc742790c1b2c7d678f237537b6b/coordination/tasks/Task0032-abschluss.md#L487-L499)
bleibt bestehen. Die frühere Frage zum fehlenden ASCII-M400 ist damit
für den vereinbarten Umfang beantwortet. Bei nicht auflösbarem
Formatwechsel bleibt der definierte Stopp erhalten.

## Bisheriger Stand auf c48c392c

* RF2000-X44 Solo, c48c392c0f0d8cd2fa074e57079126c48d5ed70c.
  Die Originalarchive Arduino #3000 (18094033428) und Native #1436 (18094805850)
  stimmen in Größe und SHA-256 mit [den Eingaben](https://github.com/Nibbels/Repetier-Firmware/blob/971deb03ecd23b69f7c24f9195c0439cbcae80f4/coordination/tasks/Task0032-auto.md#eingaben-und-abgleich)
  überein. Simulation #1956 gehört zum selben Firmwarestand.
* 16 MHz, 640 Takte pro Byte im Drahtmodell. Die Programmzeiten
  in diesem Verzeichnis gelten ausschließlich für c48c392c, sofern
  der jeweilige Versuch keinen anderen Stand nennt.
* **Geprüfte Nachschublagen auf c48c392c abgeschlossen.** Beide
  vollständigen Fahrten sind je Start auf Arduino und Native exakt
  gleich. [Gemeinsamer Prüfer](handoff.py) und [Eingaben](refill.md).
  Die [elf kurzen Native-Fahrten](nearby.md) grenzen beide
  Planerprüfungen ein. Zu keinem der beobachteten Halte liegt eine
  rechtzeitig positiv abgeschlossene Paarprüfung vor.
* **H2 bleibt offen.** Für weitere Pausen, verschobene M105, früheren
  RX und andere Reglerlagen braucht A die gemeinsame Vorgeschichte
  und die Dienstzeiten von D. Die Versuche mit sechs offenen Zeilen
  belegen keinen universellen Kredit. Bei gemischtem Binary/ASCII
  gilt die oben bestätigte Modusgrenze vor M400. Weder beliebige
  Serverzeiten noch eine Reparatur jedes Fehlers sind belegt.
* **Geänderter Programmstand.** Die Zeitlagen und Beobachtungsstellen
  müssen mit As nächsten Bildern neu ermittelt werden. Dieselben
  ursprünglichen Starttakte können dann zu anderen Zuständen gehören.
  Die Quellprüfung unten ist davon unabhängig.

## Getrennte Quellprüfung für A

Auf [As Auftrag](https://github.com/Nibbels/Repetier-Firmware/blob/a325ddc7a888b1e85c91c3d9a564d31a96048cce/research/task0032-ports/parallel/a/STATUS.md#basiswechsel--01012027)
für [1f6acee1](https://github.com/Nibbels/Repetier-Firmware/commit/1f6acee1620b7bbcfa29eea233b76f39011e60a2)
beide Quellstände mit [demselben Prüfer](source_contract.py) bestätigt.
Ab `research/task0032-ports` erhält das Modul `parallel.c.source_contract`
ein beliebiges Git-Arbeitsverzeichnis mit beiden Commits. Assertions
aktiv, CPython 3.12 und NetworkX 3.4.2. Jeder Lauf archiviert die
gebundenen Bäume und kompiliert die Quelltests separat.

* Die 3.980 Eingabebytes samt ergänztem N232 und die Folge von fünf
  offenen Paketen bleiben Modellvorgaben. M105 belegt einen Platz.
  Mit N58–62 sind 83 Bytes freigegeben. LF58 ermöglicht die
  weiteren 19 Bytes N63, LF59 N64. Die zwei Starts sind jeweils das
  Maximum aus bisherigem Drahtende und LF + 640. wait und busy
  eröffnen in diesem Modell keinen Platz. [PTY-Ausnahmen](../../joint/solo_host_pty.md)
  mit sechs offenen Zeilen bleiben separat.
* Im Druckerquellbaum ändern sich nur StepExecutor.cpp und
  ExtrusionCompensation.h. Geprüfte ACK-, Status-, RX- und TX-Pfade
  sowie die für die [Paarentscheidung](planner.md) extrahierten
  Quellen bleiben gleich. 80 erste, 4.560 zweite, 29.600 gepaarte,
  je 40 vorbelegte, gesperrte und verspätete Prüfungen sowie 80
  Gegenproben zum Wiederanlauf bestanden je Stand.
* Je Stand 570 V1-, 381 bedingte V2-, 27 Störungs- und 443
  Serienfälle bestanden mit denselben erwarteten Ergebnissen,
  einschließlich der unten genannten Stoppfälle. Die Quelltests
  bestätigen das Protokollverhalten. Sie messen keine IRQ-Zeit
  des neuen Bildes. Die neuen Konturbeobachter koordiniert A.
  [Arduino #3002](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53157096159/job/164609065961)
  scheiterte im Z-Kettentest an der veralteten Erwartung für
  rückwärts gefahrene XY/E-Bahnen, siehe [A auf b714b0ed](https://github.com/Nibbels/Repetier-Firmware/blob/b714b0ede9354745024061aa04d510eb72ee56d7/research/task0032-ports/parallel/a/STATUS.md#nachprüfung--137bd167).
  [137bd167](https://github.com/Nibbels/Repetier-Firmware/commit/137bd1678cc3a74fe0a9a078c19d10f6c8c6aee3)
  ändert diesen Test. Die Eingaben von C in Repetier, tests und den
  beiden UART-Modulen sind gegenüber 1f6acee1 bytegleich.
  [Native #1438](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53157096172)
  und [Simulation #1958](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53157096185)
  bestanden. 1f6acee1 bleibt ein [Zwischenstand laut A](https://github.com/Nibbels/Repetier-Firmware/blob/bbbf52e86004b43ee74d3a4cdaa1f857096a21a4/research/task0032-ports/parallel/a/STATUS.md#aktueller-befund--rückkehr-nach-z-hub).
* [Zwei verzögerte V1-Fenster](recovery.md#zwei-verspätete-fenster-und-fehlerhaftes-n48).
  Je 675 zusätzliche Quellfälle. Bei 200 Originalbytes und fehlerhafter
  Prüfsumme N48 dürfen vor 64 Nullbytes und der einzelnen Wiederholung
  bis zu 172 alte Bytes verbleiben. Bei 173 ist ohne Lesevorgang
  das letzte Prüfbyte das erste verlorene. Bei 181 ist es N48 Byte 11.
  Ein zusätzlicher Besuch rettet alle neun Stoppfälle. Bei durchgehendem
  Draht genügen bereits die Verwerfungen bis zum Marker. Kein Nachweis
  eines Ausfalls ab Reset.

## Für A und D

**Beide Seiten der [letzten Planungsentscheidung](nearby.md) ab Reset,
Native #1436.** I ist die Auswahl des letzten Timer1 von N55,
W die Entnahme dieses Platzes. [Elf geprüfte Lagen](nearby.md#alle-elf-lagen).
N59 kommt elfmal vor I in die Befehls-FIFO, zehnmal ist auch das
ok fertig. Sieben Anschlüsse gelingen, zwei scheitern an der zweiten
Prüfung und zwei schon an der ersten.
N58 bei 144.042.000 ergibt einen positiven Anschluss.
Zweite Prüfung 24 Takte vor I, Veröffentlichung erst 4.572 Takte
nach W, noch vor Entnahme N56. N58 bei 144.050.000 ergibt einen
Halt trotz LF59 bereits 24.527 Takte vor I. Erste Prüfung mit drei
Plätzen, zweite mit zwei. Bis zur zweiten Prüfung nach I vergehen
2.252 Vordergrundtakte. Bei Entnahme N57 bleiben 31 Plätze belegt.
Kein Widerspruch zur [Planungsregel](https://github.com/Nibbels/Repetier-Firmware/blob/971deb03ecd23b69f7c24f9195c0439cbcae80f4/coordination/tasks/Task0032-abschluss.md#L67-L84).
Die Aufnahmen enden nach dem untersuchten Übergang.

**Zwei Nachschublagen ab Reset auf c48c392c.** Die
[frühe Fahrt](refill.md#frühe-ankunft--startbit-144000000) startet bei
144.000.000. Drahtende N59 bei +16.640, Annahme +70.349, LF +75.781.
Zweite Prüfung +110.862, Platz veröffentlicht +111.258, Timer1 für
die Entnahme N55 erst +149.042. N60 besteht trotz Belegungswechsel
4 → 3 zwischen den Prüfungen. Alle 176 inneren XY-Übergänge positiv,
kein innerer Leerstand. Längstes Lesealter 815 Takte. [Planer und
Wiederanlauf](planner_refill.md) mit Gegenprobe an 40 Ringanfängen.

**Spätere Verschiebung vor Leerstand.** [Arduino #3000 und Native #1436, späte
Fahrt](refill.md#späte-ankunft--startbit-146001721). Letzte
Vordergrundgelegenheit vor Timer1 bei 144.146.698. N58 beginnt
146.001.721. N59 endet noch 8.473 Takte vor dem tatsächlichen
Leerstand 146.026.834. Bei Entnahme von N57 stehen noch 32 Bytes
im RX-Ring, 16 im TX-Ring und zwei TX-Bytes in Hardware. Der letzte
E-Rückschritt liegt **413 Takte davor**, Z ausgeglichen. N59 wird
erst bei 146.074.143 angenommen. N60 und N61 sind vor dem Neustart
vollständig im Ring, scheitern aber an den bei Veröffentlichung sofort
geschützten Vorgängern. 218 Quittungen, maximal 740 Takte bis UDR,
netto 842 E ohne Rest. 6.402.719 Bytes der beiden Spuren sind identisch.

**Für B und A** [Paarvergleich](planner_refill.md#gleicher-weg-und-unterschiede-bei-der-e-ausgabe).
19.734 steigende XYZ-Flanken und alle 842 E-Buchungen in identischer
Reihenfolge. Sieben zusätzliche E-Paare bis zur Entnahme N63 im
späten Lauf. An 455 von 17.416 XY-Flanken unterscheiden sich die
ausgegebenen E-Zähler, lokal bis zu sieben Schritte nahe N59/N60.
Ab Entnahme N63 stimmen die E-Zustände an jeder Entnahme überein.
Keine kumulative Zähldifferenz. Materialauftrag nicht gemessen.

**Grenze am Formatwechsel N229 M400.** [Quelltest](recovery_fault.py)
und [Fälle](recovery_fault.inc) mit Nummern und Bytes der
[gepufferten Folge](../../joint/solo_host_pty.md) auf da1be986.
N228 V1 angenommen, N229 fehlt, N230 V1 trifft ein. Die Firmware
fordert N229 an, verwirft aber das intakte nummerierte ASCII-Original
selbst mit 64 Nullbytes in der binären Wiederholung. Drei Anforderungen,
danach bei abgelaufenem Antwortbudget Stopp mit Exhausted. Kein DOR.
Das erfüllt die bisherige Modusbindung. Die Modusbindung ist inzwischen durch A bestätigt. Ein solches Verhalten
des Pi bei der Wiederholung ist nicht gemessen. Keine Änderung der Firmware.

* [Alle Positionen einzeln](recovery.md#alle-positionen-der-gepufferten-folge)
  mit N14 M110 und ergänztem N232 M140 S0 im Quelltest. 215 von 218
  Prüfsummenfehlern und 213 von 217 Lücken mit bekanntem Folgebefehl
  wurden repariert. Ausnahmen nur bei N15 und um den Formatwechsel.
  Alle 218 unmittelbar wiederholten Duplikate blieben ohne Zweitannahme.
  Mit hypothetischem V2-M400 gelangen die sechs Gegenproben bei N228–230.
* [Sendeprüfung zum frühen COMPB](early_b_host.md) bei
  [D auf 9f3d6da9](https://github.com/Nibbels/Repetier-Firmware/commit/9f3d6da98c4aab4f1c8666d1d4fc0e952f5fb9a4).
  Alle fünf Freigaben vor 124.857.587. Bei Pause bis 148.082.040
  ist der Burst zulässig. Index 20 ist N59 Byte 14, erstes Byte
  des Vorschubfeldes. Keine sechste Zeile nötig. Im unveränderten
  Präfix passt die Z-Lage nicht. Gegenproben mit Pause innerhalb
  von N59 entsprechen nicht der regulären Senderegel.
* [Früher COMPB ohne TX](early_b.md) für
  [D auf e0847c53](https://github.com/Nibbels/Repetier-Firmware/commit/e0847c53e78f56ddedaf64a05ec986cbd7581c59).
  Bei den letzten 16 Byteenden von aligned, 6.698 Vordergrundtakten
  und gesunder RX-Vorgeschichte reichen zusätzlich 494 eigene Takte
  bis zur Sperre gegen das dritte Ende. Ohne diesen Zusatz bleibt
  der vierte Start ausgeschlossen. Für frühere Reglerlagen ist das offen.
* [Draht vor Schutz](planner_cut.md) bei regelmäßiger Fünferfolge.
  Bis zu 49 TX-Softwarebytes bei den Anker-ACKs genügen bedingt für
  alle 176 inneren XY-Übergänge. Bei 50 bleiben 175 nachgewiesen.
  Es folgt keine feste Zeit für den Vordergrund.
* [Früheste Aufnahme im verlinkten V1-Programm](binary.md). Ab
  erstem Startbit N58 liegen die Untergrenzen für M105 bei +4.480
  Drahtende, +5.474 FIFO und +10.016 Ende LF. Für N59 sind es
  +16.640, +17.791 und +22.333. 3.750 Zwischen- und 5.208
  Abschlussübergänge je Bild. Diese Untergrenzen begründen keine
  Höchstzeit bis zur Planung.
* [Beide Drahtrichtungen](windows_stream.md). Unter der Fünferregel
  sind alle 3.979 Byteenden **nach** dem allerersten gegen genau
  die vorbereitete Zwei-TX-Folge ohne früheren RX abgesichert.
  Entweder hätte ein RX Vorrang oder ein weiteres TX-Zeichenende
  müsste strikt zwischen Kredit-LF und LF + 640 liegen. Bei Pause
  vor N58 bleiben 3.978. Für das erste neue Byte ab I55 − 639
  ist die letzte alte Ausgabe bedingt längst beendet. Kein Ausschluss
  anderer Dienste, insbesondere mit vorgezogenem RX oder frühem COMPB.
* [Restbytes und vierter Start](windows_tail.md). Exakt der vorbereitete
  Heizpfad mit zwei TX vor dem ersten RX scheidet für innere Bytes einer
  lückenlosen Folge aus. Das vorhergehende Byte wäre bereits +33 bis +139
  nach Timer1 fällig und hätte bei +165 Vorrang. Bei TX74, Bett, Rest −15
  und x = 1 muss nach einem gesunden RX mindestens eine Lücke von 115
  Takten vorliegen. Drei Restbytes von N63 ohne neue Freigabe reichen im
  vorbereiteten Fall für eine Verletzung der strikten Frist, aber noch
  nicht für einen Verlust. Bei LF59 = TX2 + 640 kommt es auf den Beginn
  von N64 an. 2.368 USART-Vergleiche mit vorgegebener UDR-Zeit. Die
  Variante mit vorgezogenem RX und die erste Ankunft nach einer Pause
  bleiben offen.
* [Letzter Vordergrund vor N55-Entnahme](planner.md). Ab erstem
  N58-Startbit I − 639 oder später ist der Anschluss von N59 bei den
  genannten Voraussetzungen verpasst. I bezeichnet die Auswahl des
  letzten Timer1 von N55 ohne vorherigen Nachschub. Ab W − 639 bleibt
  sogar die Freigabe des Platzes bei W unverändert.
  [Zwei Modellzeiten](refill.md) für N58 vor dem Leerstand ab Reset.
  40 [vorbereitete Bildtests](planner.md#messpunkte-im-verlinkten-avr-programm)
  bestätigen auf beiden Bauwegen auch das Zurücksetzen des positiven
  Anlaufs beim zwischenzeitlichen Wechsel von drei auf zwei Plätze.
* [LF59 vor dem vierten Start](windows_ack.md). Die vorbereitete
  TX2-Dauer 74 verlangt ein weiteres bereits veröffentlichtes Zeichen
  hinter LF59. Bei leerem Ring dauert TX2 nur 61 Takte. Für das
  V1-Fünfermodell sind die Antwortfolge, das Ende von N63 und die
  Freigabe von N64 gemeinsam zu prüfen.
* [Bedingte V2-Gegenprobe](recovery.md#nur-als-gegenprobe-mit-größeren-v2-paketen)
  mit 381 zusätzlichen Quellfällen. Bei fünf G1 zu 22 Byte und voller
  Wiederholung genügen 255 Plätze nur mit mindestens sieben vorher
  verworfenen oder gelesenen Zeichen aus einem maximalen Altbestand.
  Keine solche V2-Folge am Server gemessen.
* [Regelmäßiger Nachschub](windows.md) auf beiden Bildern. Unter den
  genannten Zeitbedingungen und 640 Takten Modellreaktion endet der nächste
  G1 oder M400 mindestens 6.688 Takte vor der letzten XY-Flanke, bei
  N57 → M105 → N59 mindestens 40.732. Für Z gilt der davorliegende
  XY-Bezug. Eine längere Pause verlangt eine eigene Rechnung.
* [Planung](planner.md) braucht einen zulässigen Anschluss bei beiden
  Prüfungen und einen veröffentlichten Nachfolger bei der Reservierung.
  Beim normalen G1-Warten auf Platz wird keine weitere reguläre Zeile
  gelesen. Die FIFO kann schon vorher zwei Befehle enthalten.
* [Erste und weitere Nachforderungen](recovery.md) mit 570 Quellfällen.
  Erstes beschädigtes Fletcher-Endbyte bei zweistelligem N und gesunder
  Sitzung als Nullpunkt. Wiederöffnung frühestens +21.120 mit Diagnose,
  bei bloßer Lücke +7.040 ab deren Erkennung im Empfang. Die strikte
  Zwei-Platz-Frist bleibt eigene Voraussetzung. Für V1-N58 M105 bis N62
  reichen inklusive vorherigem Rest und sofortiger Vollwiederholung
  223 Softwareplätze selbst ohne Verwerfen oder Lesen.
* [Weitere 27 Quellfälle und zehn UART-Zeitlagen](recovery_fault.py)
  getrennt vom Ablauf ab Start. Die Folge N57, N59 mit fehlender N58
  lässt sich im selben Modus reparieren. Bei echtem Hardwarefehler bleibt
  der Stopp wirksam, auch während der Wiederholung.

Die drei push-Läufe auf c48c392c waren erfolgreich. Beide ZIPs aus #1956
(18090354435 und 18090253761) wurden auf CRC und checkout-sha geprüft.
Ihre SHA-256 stimmen mit den Angaben von B auf
[a81c0448](https://github.com/Nibbels/Repetier-Firmware/blob/a81c0448566898c3fdd00c91b1fc559a91215ad5/research/task0032-ports/parallel/b/STATUS.md)
überein. Das sind die gemeinsamen Eingaben. Die lokalen Zusatztests auf C
sind keine neue Firmware-CI.
