# 0032 und 0039 gemeinsam abschließen

**RF2000 Solo · 02.01.2027 · H3 erfüllt · H1, H2 und H4 offen · Kein Druckerversuch.**
Erstes Ziel ist das Standardprogramm RF2000-X44 mit einem Hotend.
X44 Auto mit Volcano ist die erste Konfiguration, X19 On eine Einstellung
desselben Programms. Die [Abnahmekriterien in 0032](Task0032.md#h-completion-gate)
bleiben verbindlich. Die Varianten RF1000 und Dual folgen getrennt.
Die gemeinsamen Builds und Regressionstests laufen wie bisher.

Die [frühere Aufteilung der Prüfaufträge](Task0032-parallel.md) trennt
Bewegung, Transport und Interrupts. Seit dem Abend des 01.01. arbeitet
ein einziger Chat auf dem A-Forschungsbranch und führt 0032/0039 zusammen.
Die drei übrigen Branches bleiben als Eingaben erhalten.

## Gewähltes Paar auf 64cd6eef

[Arduino #3007, Native #1443 und Simulation #1963](Task0032-auto.md#rf2000-x44-auf-64cd6eef)
sind grün. Die X44-Programme sind je Bauweg bytegleich mit
#3006 und #1442. Die [Aufbewahrung](Task0032-auto.md#dauerhafte-eingaben-für-den-schichtstand)
umfasst beide neuen Original-ZIPs. [H3](Task0032-solo-audit.md#h3-für-rf2000-x44-auf-64cd6eef)
ist für diese Programme erfüllt. Alle nachfolgenden historischen
Zwischenstände behalten ihre jeweiligen Eingaben und Grenzen.

### Abnahmeentscheidung für Solo

| Kriterium | Belegt | Rest bis zur Abnahme |
|---|---|---|
| **H1 offen** | [Rückzug und Schichtübergang](https://github.com/Nibbels/Repetier-Firmware/blob/687eefb2977a9cb8be52cda8f449418c4f0293c0/research/task0032-ports/parallel/a/verify-crossing.md#reine-e-befehle-und-druckbahn-auf-f37aed6b) korrigiert. Sechs V1-Konturen und vier V2-Fahrten erreichen ihre jeweiligen XYZ- und E-Ziele. Die [0044-Entscheidung](Task0032-motion-domain-working.md#rf2000-x44-on-arduino-3006-and-native-1442) behält Einzelpulse und die vorhandene Planung bei. 58,379 mm/s im mittleren 80-mm-Messabschnitt bei 98 mm/s Soll sind durch die Timer1-Arbeit begrenzt. | Bei geändertem Fluss und unterbrochener Fortsetzung die Dienstzeit bis zur nächsten wirksamen E-Anforderung oder [Entleerung](#ende-der-bewegung-und-m400) begrenzen. Bei neuem Z-Ziel vor DIR die Voraussetzungen der erneuten Freigabe und des Vordergrundfortschritts entlang der Fahrt prüfen. Grenzen der [Schichtregel](#schichtstand-f37aed6b) beachten. |
| **H2 offen** | [32.241 RX-Wartezeiten](#empfang-ab-g28-auf-den-aktuellen-programmen) in den festgelegten Folgen. [Heizdienst und Watchdog](#gemeinsame-zeitachse-der-sechs-v1-aufträge), [V2-Pausen](#temperaturdienst-und-veränderte-sendepause-in-v2) und [Halte](#nachschub-bis-zur-letzten-planerentscheidung) sind auf derselben Uhr ausgewertet. Für die [Wiederholung beim Formatwechsel](#entscheidung-zur-wiederholung-am-formatwechsel) gilt die dokumentierte Begrenzung. | Für eine geänderte Auswahl die Kosten von Timer1, TX und Vordergrund sowie die Timerphasen ab der ersten Abweichung bis zur erneuten Aufnahme oder zum geschützten Stopp begrenzen. Den vorbereiteten Verlustfall nur mit einer zusammenhängenden erreichbaren Vorgeschichte bewerten. |
| **H3 erfüllt** | [Beide Bauwege, Start, P0, Stack und Ressourcen](Task0032-solo-audit.md#h3-für-rf2000-x44-auf-64cd6eef) auf den ausgewählten Bildern. 48 von 48 Kriterien, 470 Gegenproben, 712 Byte rechnerisch frei. | Bei geändertem Bild oder geänderten Voraussetzungen die betroffenen Nachweise neu führen. |
| **H4 offen** | [Verwendung und Aufbewahrung geprüft](Task0032-solo-audit.md#h4-auf-dem-ausgewählten-paar). Alte Prüfungen mit eigenem Deckungsbeitrag bleiben erhalten. | Nach H1 und H2 die endgültigen Eingaben und Dokumente mit [0039](Task0039.md) abgleichen, dann gemeinsam entscheiden. Geräteabnahme bleibt getrennt. |

### Arbeitsweise für H1 und H2

Zuerst die offene Abnahmefrage und die dafür nötige Grenze benennen.
Vorhandene Prüfer und Belege für dasselbe Programm wiederverwenden.
Für alle Zustände mit denselben Voraussetzungen eine gemeinsame
Schranke suchen. Belegt sie die geforderte Eigenschaft für die ganze
Gruppe, dort aufhören. Eine zu grobe Schranke lässt die Frage offen.
Nur nach dem Merkmal aufteilen, das die Entscheidung ändern kann.

1. **H2 zuerst.** Für [N58 und N88](#gemeinsame-rx-grenzen-für-n58-und-n88)
   ab der ersten abweichenden Interruptauswahl die Anzahl der Dienste
   einschließlich laufender und bereits fälliger Arbeit sowie die
   Restzeit U für Timer1, TX, Vordergrund und Rückkehrlücken begrenzen.
   Unter den [Bedingungen der RX-Rechnung](https://github.com/Nibbels/Repetier-Firmware/blob/e252dc8040ff2ebc86e880c3a5ce6f2d92207fcc/research/task0032-ports/parallel/a/reloc_active_budget.md)
   gilt als hinreichender Test `U + 164 + 85 + A + B ≤ 1279` Takte.
   Bei A (COMPA) mit 262 und B (COMPB) mit 536 Takten bleiben für U
   höchstens 232 Takte. Das gemessene Maximum von 229 in dieser Gruppe
   ist keine Garantie für andere Abläufe. Wo der volle E-Dienst A
   nicht hineinpasst, seine Überschneidung anhand beider Nachbartermine
   prüfen. Empfang, Ringpuffer und
   rechtzeitige Planerübernahme getrennt bewerten. Die Fortsetzung
   bis zur Wiederaufnahme oder zum geschützten Stopp einschließen,
   auch den [Regler zwischen den Abschaltbefehlen](#von-n88-bis-zum-abschalten).
2. **H1 am letzten Bewegungsslot.** Für einen späten Vorwärtspuls
   in Timer1 bei offener Z-Veröffentlichung beide
   [Wege zur Richtungswahl](#letzter-bewegungsslot-vor-m400) zulassen. Prüfen,
   ob die [M400-Restfrist](#endliche-restarbeit-nach-regulärem-queue-retirement)
   beide abdeckt. Z-Ausgleich, nächsten Wartebesuch und wirksame
   E-Freigabe auf derselben Uhr belegen. Den vorausgesetzten
   Fortschritt vor Timer5-Ablauf unabhängig prüfen. Den ersten
   Widerruf nur genauer lokalisieren, wenn davon die Entscheidung
   abhängt. Bei neuer E-Buchung die
   Mischfahrt separat bis zur nächsten wirksamen Anforderung prüfen.

Für unentschiedene Gruppen die erste offene Grenze gezielt nachrechnen.
Ein Gegenbeispiel braucht eine zusammenhängende erreichbare Vorgeschichte.
Im Einstieg nur Geltungsbereich, Ergebnis, offene Voraussetzung und
Verweis auf den Nachweis pflegen. [Prüftiefe](#prüftiefe), Pflichtprüfungen
und [Abnahmekriterien](Task0032.md#h-completion-gate) bleiben unverändert.

### Gemeinsame Zeitachse der sechs V1-Aufträge

Auf den [beiden X44-Programmen](https://github.com/Nibbels/Repetier-Firmware/blob/94e8b6c2f2a0d49f29d2ed6c1322576319540e15/research/task0032-ports/parallel/a/reloc_native_pair.md)
gilt die [Paarprüfung](https://github.com/Nibbels/Repetier-Firmware/blob/94e8b6c2f2a0d49f29d2ed6c1322576319540e15/research/task0032-ports/parallel/a/reloc_bound.py)
für die sechs Folgen steady, fault, aligned, pause, ack und gap.
Die nachstehende Tabelle trennt Messfenster, Bedingungen und
Fristen. Eine Taktangabe bezieht sich jeweils auf 16 MHz.

| Größe | Ergebnis auf diesen sechs Folgen |
|---|---|
| [Material und Bewegung](https://github.com/Nibbels/Repetier-Firmware/blob/94e8b6c2f2a0d49f29d2ed6c1322576319540e15/research/task0032-ports/parallel/a/reloc_six.md) | Je 840 Grundschritte und zwei ECMP-Schritte. Alle 64 Ecken je Folge geprüft, Netto-Enddifferenz null. 16,83 bis 14,31 mm/s im Mittel einschließlich Wechseln und Wartezeiten. |
| [E-Bedienung](https://github.com/Nibbels/Repetier-Firmware/blob/94e8b6c2f2a0d49f29d2ed6c1322576319540e15/research/task0032-ports/parallel/a/reloc_cover.md) | 4.952 von 5.052 Buchungen sofort dauerhaft gedeckt. Bei den übrigen 100 fehlt ein Schritt, er folgt spätestens nach 26.157 Takten vor der dritten XY-Flanke. Bis zur folgenden Buchung bleiben mindestens 107.303. Mindestens 2.553 zwischen zwei E-Anstiegen, 31 HIGH. |
| [CPU und Überlauf](https://github.com/Nibbels/Repetier-Firmware/blob/94e8b6c2f2a0d49f29d2ed6c1322576319540e15/research/task0032-ports/parallel/a/reloc_six.md#gemeinsame-uhr) | Mindestens 801 Takte außerhalb der Dienste in jedem betrachteten Fenster von 16.384. Längste zusammenhängende ISR-Zeit 5.290. Timer0-Überlauf bis zur Quittung höchstens 899. |
| [Unterbrechbarkeit](https://github.com/Nibbels/Repetier-Firmware/blob/94e8b6c2f2a0d49f29d2ed6c1322576319540e15/research/task0032-ports/parallel/a/contour_check.py) | Ab Konturvorbereitung bei 120.466.718 bis zur letzten beobachteten Öffnung vergehen höchstens 675 zwischen global offenen Stellen. Für RX unter Berücksichtigung der höheren Prioritäten sind es 1.126. |
| [Temperaturdienst](https://github.com/Nibbels/Repetier-Firmware/blob/94e8b6c2f2a0d49f29d2ed6c1322576319540e15/research/task0032-ports/parallel/a/reloc_service.md) | 793 periodische Paare, davon 402 unter Last. Späteste Bettfreigabe 163.250 nach Tickflag. Mindestens 1.451.598 Reserve vor der Timer3-Schutzgrenze bis zur nächsten Freigabe oder Abschaltung. |
| [Fortschritt](https://github.com/Nibbels/Repetier-Firmware/blob/94e8b6c2f2a0d49f29d2ed6c1322576319540e15/research/task0032-ports/parallel/a/reloc_progress.md) | Alle 793 Erneuerungen auf dem nativen Programm bis WDR abgedeckt, mindestens 1.449.602 vor der Timer5-Schutzgrenze. Aus COMPB und der modellierten Rücklesung von PA7 folgen höchstens 512.683 zwischen fallenden Flanken. |

Die zusammenhängende ISR-Zeit enthält auch verschachtelbare
Timer1-Abschnitte. Sie beschreibt daher eine andere Größe als
die längste durchgehende Sperre. Für das erste geänderte Byte
auf unveränderter Vorgeschichte mit freiem Empfänger folgen aus
[den RX-Öffnungen](https://github.com/Nibbels/Repetier-Firmware/blob/94e8b6c2f2a0d49f29d2ed6c1322576319540e15/research/task0032-ports/joint/solo_focus_admit_check.py)
höchstens 1.126 + 32 = 1.158 bis UDR. Bei den tatsächlich empfangenen
Bytes sind es höchstens 881. Neue Ankünfte nach der ersten
abweichenden Auswahl verändern die weitere Interruptfolge.

Die [allgemeinere Timer0-Rechnung](https://github.com/Nibbels/Repetier-Firmware/blob/94e8b6c2f2a0d49f29d2ed6c1322576319540e15/research/task0032-ports/parallel/a/reloc_timer.md)
liefert für die dort definierten regulären Intervalle und positiven
Reststücke von 18 bis 254 höchstens 15.991 vom Überlauf bis zur
Quittung. Das liegt unter der strikten Grenze 16.384. Die
Voraussetzungen für Timer3, Speicher und Zeitbasis bleiben dabei
wesentlich. Für den [gehaltenen E-Schritt](https://github.com/Nibbels/Repetier-Firmware/blob/94e8b6c2f2a0d49f29d2ed6c1322576319540e15/research/task0032-ports/parallel/a/reloc_held.md)
bei wechselndem Fluss und bereits freigegebener Folge genügen in
der dortigen Klasse die verlangten Primärperioden plus 32.215.277
Takte für bis zu 375 Intervalle. Die sechs Aufnahmen halten bei
kurzen Timer1-Zielen die nötige Bedingung mit mindestens 528 Takten
Reserve ein. Bei ausbleibendem Nachschub ist der Zeitpunkt der
nächsten Buchung oder Entleerung gesondert zu behandeln.

### Empfang ab G28 auf den aktuellen Programmen

[Die gemeinsame Fristrechnung](https://github.com/Nibbels/Repetier-Firmware/blob/42af46a8f13557a82ee5692a54caa5f6d6c041fc/research/task0032-ports/parallel/a/reloc_stream.md)
gilt für die sechs V1-Aufträge und die vier V2-Aufträge auf beiden
Bauwegen. Gemessen wird ab dem ersten sichtbaren Byteende bei
freiem Empfänger bis zur ersten Rückkehr aus RX ohne wartendes
Byte. Ein früheres Byte ist vollständig berücksichtigt. Das dritte
Ende ist bei 250.000 Baud frühestens nach 1.280 CPU-Takten möglich.

| Abschnitt | Wartezeiten | Davon zwei Lesungen | Bis zur Rückkehr beobachtet | Obergrenze |
|---|---:|---:|---:|---:|
| V1 mit Einrichtung bis vor N15 | 69 | 3 | 945 | 1.223 |
| V1 ab N15 | 24.179 | 22 | 1.014 | 1.239 |
| V2 mit Einrichtung bis vor N15 | 67 | 1 | 1.030 | 1.233 |
| V2 ab N15 | 7.926 | 20 | 968 | 1.196 |

Die Einrichtung zählt einmal je Protokoll und der gemeinsame
V2-Vorlauf bis N237 einmal. Die sechs V1-Fahrten zählen ab N15
einzeln, einschließlich Wiederholungen und verworfener Daten.

* Der Prüfer verknüpft die Kalender der drei Timer0-Dienste mit
  deren Kosten und mit Timer1, Vordergrund und TX-Rest jeder
  Wartezeit. Zwei RX zu je 82 sind angesetzt, auch bei nur einer
  Lesung. Der [COMPB-Graph beider Programme](https://github.com/Nibbels/Repetier-Firmware/blob/42af46a8f13557a82ee5692a54caa5f6d6c041fc/research/task0032-ports/parallel/a/reloc_light.md)
  begrenzt jeden vierten regulären Aufruf ohne bzw. mit
  ADC-Veröffentlichung auf 390 bzw. 776. Ohne WDI reichen 322
  bzw. 708. Die Timer3-Überläufe fallen in diesen Kalendern
  zwischen die Aufrufe.
* Damit sind auch die fünf [zu weit geschätzten Fälle](https://github.com/Nibbels/Repetier-Firmware/blob/42af46a8f13557a82ee5692a54caa5f6d6c041fc/research/task0032-ports/parallel/a/reloc_resume_bound.md)
  der ersten V2-Rechnung abgedeckt. In zwei Fenstern der
  Gesamtrechnung ist wesentlich, dass ein späteres Flag erst
  nach der berechneten Rückkehr wirksam werden kann.
* Die übrige Arbeit je Intervall ist an der Spur bestimmt. Die
  Rechnung setzt die jeweilige Freigabe, Phasenfolge und
  rechtzeitige Wiederaufnahme voraus. Ein anderes Byte kann die
  Auswahl und damit die verfügbare Zeit ändern. Die gemeinsame
  Schranke ist deshalb auf diese Eingänge und nachgewiesen
  gleichartige Verläufe beschränkt.

### Ergänzende Empfangsfenster beim Nachschub

[Cs 16 zusätzliche Sendefolgen](https://github.com/Nibbels/Repetier-Firmware/blob/98870323bc19698ee4240eff58b27c11c72a87aa/research/task0032-ports/parallel/a/reloc_reg_stream.md)
ergeben ab S weitere 9.640 vollständige Empfangsfenster bei
9.654 Bytes, davon 14 mit zwei RX. Die Bindung an die unveränderte
pause-Vorgeschichte stellt das Timer3-Raster sicher. Unter den
vorherigen Timerbedingungen und der jeweils angesetzten Restarbeit
beträgt die größte berechnete Grenze 1.203 Takte, beobachtet
höchstens 910. Drei letzte Bytes liegen zu nah am abgeschnittenen
Spurende für die vollständige Fristrechnung, sind aber in Cs
Paarprüfung tatsächlich fehlerfrei gelesen. Gemeinsame Abschnitte
mit den früheren Spuren werden nicht als neue unabhängige
Zeitlagen gewertet.

Bei 144.018.719 ergibt die Addition aller in den nächsten
1.280 Takten fälligen Timer0-Kosten 1.348. RX wird jedoch bei
+160 vor dem Überlauf-Flag +161 ausgewählt und läuft gesperrt
bis +242. Das erste Fenster endet somit vor dem nächsten
Byteende +640. Die spätere Timer0-Arbeit zählt im nächsten
Fenster. Die Bedingung muss bei Gleichstand und anderer
Restarbeit neu begründet werden.

### V2 und die 256 kurzen Druckbewegungen

[Bei N45](https://github.com/Nibbels/Repetier-Firmware/blob/42af46a8f13557a82ee5692a54caa5f6d6c041fc/research/task0032-ports/parallel/a/reloc_cruise.md)
liegt B27436 im Timer1 zu X458, der frühere Schnitt X457 trifft
nicht mehr zu. Alle 704 Byte N15 bis N46 sind nach höchstens 553
Takten gelesen und nach 602 ist RX zurückgekehrt.
[Für N238 bis N273](https://github.com/Nibbels/Repetier-Firmware/blob/42af46a8f13557a82ee5692a54caa5f6d6c041fc/research/task0032-ports/parallel/a/reloc_resume.md)
gelten 129 zusammenhängende Sendeabschnitte. Bei 500 ms beginnt
N244 nach 6.377 Takten Abstand einen neuen Abschnitt.

| Pause vor N238 | Belegte Plätze mindestens bis N238 | X-Abstand vor N238 in Takten | Streuung der Geschwindigkeit | Verhalten |
|---|---:|---:|---:|---|
| 0 ms | 39 | 4.166 | 11,89 % | Anschluss |
| 200 ms | 14 | 4.157 | 13,77 % | Anschluss |
| 275 ms | 2 | 49.281 | 17,00 % | Zwei geplante Halte |
| 500 ms | 0 | 3.651.035 | 20,84 % | Leerstand nach N237 |

[Auswertung der 245 Geschwindigkeitsfenster](https://github.com/Nibbels/Repetier-Firmware/blob/42af46a8f13557a82ee5692a54caa5f6d6c041fc/research/task0032-ports/parallel/a/reloc_short.md)
und [beider Halte](https://github.com/Nibbels/Repetier-Firmware/blob/42af46a8f13557a82ee5692a54caa5f6d6c041fc/research/task0032-ports/parallel/a/reloc_v2.md).
Alle vier Fahrten erreichen nach M400 dieselben X/Y/Z/E-Schritte
7.802/0/254/896. Bei 275 ms ist X8108 schon 63.713 Takte nach
dem ersten Byteende N238 fällig. Bei 500 ms folgt das erste
Warmup-Flag 87 Takte nach Veröffentlichung von N238. Das erste
Ende von N254 liegt vor X8170. COMPA hat nach den beiden ersten
Pulsen bereits 6.635 Takte vorher abgeschaltet. Die früheren
Bedingungen zu X8108 und X8171 sind für diese Bilder überholt.

### Temperaturdienst und veränderte Sendepause in V2

[Die vier neuen Aufzeichnungen auf Native #1443](https://github.com/Nibbels/Repetier-Firmware/blob/1812336867ae2820fd5a2ef80fda8ae66b3832ce/research/task0032-ports/parallel/a/reloc_short_clock.md)
stimmen in allen schon erfassten Daten mit den ursprünglichen
Fahrten überein. Das Hotend hat 96 positive Freigaben, das Bett
bleibt aus. In 357 Temperaturdurchgängen bleiben bis zur jeweiligen
Schutzgrenze mindestens 1.495.367 Takte bei Timer3 und 1.457.779
bei Timer5. PA7 fällt im Modell 1.123 Mal mit höchstens 512.196
Takten Abstand. Die global offenen Stellen liegen höchstens 661
Takte auseinander, die für RX nutzbaren höchstens 1.098.

Damit ist bei freiem Empfänger und der unveränderten Vorgeschichte
bis zur ersten abweichenden Auswahl **jede Verkürzung der 500-ms-Pause
vor N238 für die erste Lesung** abgedeckt. Bei 16 MHz sind das
8.000.001 mögliche erste Byteenden. Bis UDR genügen 1.130 der 1.280
Takte vor dem frühesten dritten Ende. Voraussetzung ist insbesondere,
dass ausschließlich der Treiber auf die USART-Register zugreift.

[Für einen ganzen Rahmen](https://github.com/Nibbels/Repetier-Firmware/blob/1812336867ae2820fd5a2ef80fda8ae66b3832ce/research/task0032-ports/parallel/a/reloc_slack.md)
trifft dagegen bei jeder der 4 × 259 Sendungen wenigstens eine
Auswahl genau das Byteende. Schon ein zusätzlicher Takt Verzögerung
des Rahmens ändert die Auswahl. Bei Vorziehen der Folge N238–243
begrenzen die bekannten TX-Auswahlen den möglichen Spielraum
bei 200, 275 und 500 ms auf höchstens 89, 57 und 164 Takte.
Das sind notwendige Bedingungen für dieselbe Auswahlfolge.
Eine andere Folge kann ebenfalls rechtzeitig bedient werden.
Ab der ersten Änderung müssen die übrige Arbeit und die neuen
Timerlagen für die weiteren Bytes begrenzt werden.

### Ende der Bewegung und M400

Beim [V2-Empfang N271 bis N273](https://github.com/Nibbels/Repetier-Firmware/blob/687eefb2977a9cb8be52cda8f449418c4f0293c0/research/task0032-ports/parallel/a/reloc_tail_queue.md)
ist die Queue über beide Sendelücken bis 1.919 Takte nach dem
letzten Byteende belegt. Schon aus den vorher veröffentlichten
Wegen bleiben mindestens 23 / 7 / 10 / 9 Plätze bei 0 / 200 /
275 / 500 ms. Dafür genügen je 512 Takte zwischen den inneren
Schritten. Der Kopf darf sofort entnommen werden. Damit kann
M400 hier noch keine Entleerung freigeben. In den Aufzeichnungen
erreicht der Befehl auch erst danach die Befehlswarteschlange.

Am [tatsächlichen Ende aller zehn Fahrten](https://github.com/Nibbels/Repetier-Firmware/blob/687eefb2977a9cb8be52cda8f449418c4f0293c0/research/task0032-ports/parallel/a/reloc_idle_z.md)
läuft M400 bereits, wenn die Bewegungsqueue leer wird. Die
letzte Z-Flanke liegt vorher. In V1 folgt ein E-Rückpuls bis
+355, in V2 folgen zwei bis +2.967. M114 beginnt spätestens
nach 38.320 bzw. 23.795 Takten mit dem korrekten E-Endstand.

Wenn im Leerlauf noch Z-Korrekturschritte erforderlich sind,
genügen ab einer sauberen Timer1-Rückkehr mit bereitem Motor
unter den verlinkten Dienstbedingungen 136.178 Takte pro Schritt.
Ein unbekanntes Anfangsalter kann einmalig weitere 108.196 kosten.
Das Ziel muss erreichbar und stabil sein. Bis zur E-Entleerung
zählt zusätzlich die Zeit bis zur nächsten erfolgreichen
Vordergrundprüfung. Bei Vorhalt null und fortgesetzter Freigabe
genügen ab `drain()` für n ≥ 1 offene E-Pulse 18.530 + (n − 1) ×
6.922 Takte. Solländerungen vor der Richtungswahl können eine
erneute Freigabe erfordern. Die Zeit bis zur Rückkehr des
Befehls hängt auch dann vom Vordergrund ab.

### Nachschub bis zur letzten Planerentscheidung

[Die 16 zusätzlichen Folgen von C](https://github.com/Nibbels/Repetier-Firmware/blob/8602cc7fa1dae243e10ff3ad468abf8cb02908a9/research/task0032-ports/parallel/c/current.md)
verwenden dieselben X44-Programme wie die [sechs Grundverläufe](https://github.com/Nibbels/Repetier-Firmware/blob/d17b11fd836d6e6b262f6b4625e7af523d892d26/research/task0032-ports/parallel/a/reloc_native_pair.md).
Beide Bauwege liefern je Folge gleiche Aufzeichnungen. Es gelten
16 MHz, V1, fünf offene Befehle, 640 CPU-Takte pro Byte und
640 Takte angesetzte Hostreaktion nach der nummerierten Antwort.
Verändert ist der Beginn S von M105 an N58.

* Bei den sechs frühen Starts läuft G1 N59 schon vor der Auswahl
  für N55 und die Antwort ist auf der Leitung abgeschlossen. Zwei
  Anschlüsse gelingen, drei scheitern an der zweiten und einer an
  der ersten Prüfung. Für S = 144.010.319 reichen die verbleibenden
  9.380 Takte selbst unter günstiger Interruptlage für den bereits
  betretenen Weg nicht aus. [D](https://github.com/Nibbels/Repetier-Firmware/blob/cba02d1b960f84ca32a2f83df1a748c66e188fcc/research/task0032-ports/parallel/d/seam_irq.md)
  benötigt 8.989 eigene Takte, mindestens zwei COMPB zu je 232 und
  19 für die positive Entscheidung. Damit fehlen mindestens 92,
  im [beobachteten Ablauf](https://github.com/Nibbels/Repetier-Firmware/blob/8602cc7fa1dae243e10ff3ad468abf8cb02908a9/research/task0032-ports/parallel/c/current_seam.md) des Modells 294.
* In den übrigen zehn Fällen beginnt die Sendung erst hinter der
  relevanten Auswahl. Selbst bei [N59 im Ring vor Leerstand](https://github.com/Nibbels/Repetier-Firmware/blob/8602cc7fa1dae243e10ff3ad468abf8cb02908a9/research/task0032-ports/parallel/c/current.md)
  ist der Anschluss dann nicht mehr möglich. Bei der Entnahme
  von N57 sind dort schon 19 Bytes von N59 und elf von N60
  veröffentlicht. Die zwei folgenden Bytes werden trotz voller
  Empfangshardware intakt gelesen. Die zweite Rückkehr liegt 466
  Takte vor dem nächsten Ende.

### N55 bis N59 mit früher Lüfterfreigabe

[46 Starts je X44-Programm](https://github.com/Nibbels/Repetier-Firmware/blob/07d1be177f415a214214cf8a3c621e676c3b631e/research/task0032-ports/parallel/a/reloc_seam.md)
mit M106 S128 statt der Positionsabfrage N15. Damit ändern
sich Lüfterbetrieb, Antwort und Dauer des Vorlaufs. Der
Sendestart von M105 an N58 wird nach einer absichtlichen
Pause verschoben. 16 Anschlüsse gelingen, 14 scheitern an der
zweiten Belegungsprüfung, 15 schon an der ersten wegen zu
geringer Tiefe. Ein später Start stößt auf vier Vorstarteinträge.
Von den 30 Wiederanläufen haben acht bei der Entnahme von N57
eine leere Bewegungsqueue. Keine Häufigkeitsangabe für den
normalen Serverbetrieb.

Bei S = 144056820 und 144056821 ist N59 jeweils bei 144073516
vollständig im Ring. Auch die Auswahl von Timer1 zur Entnahme
von N55 ist mit 144159954 identisch. Im ersten Fall gelingt
die zweite Prüfung bei 144155821. Im zweiten fehlen bei der
Auswahl noch 2.249 eigene Takte bis zur Prüfung und 19 für
die Freigabe. Die zweite Prüfung sieht nur zwei Einträge.
Der Abstand der X-Flanken steigt von 4.893 auf 49.638 Takte,
obwohl nach N57 noch 30 Bewegungsplätze belegt sind.

Bei Start 146019566 steht N59 genau 260 Takte vor dem Leerstand
im Ring. Der Bewegungsplatz wird 89.231 Takte danach veröffentlicht.
Für den späten Abschnitt ist der letzte Timer1-Vergleich für N55
bereits bei 144113001 auf 144159078 programmiert. Bei unverändertem
Vorlauf, 84 Zwischenbytes vor ACK59, lückenloser Eingabe bis
Byte 2 von N61 und den verknüpften Freigabebedingungen ist ab
S = 144128805 kein Anschluss mehr möglich. Diese einseitige
Grenze gibt keinen früheren Start frei.

Alle 46 Aufzeichnungen stimmen zwischen beiden Bauwegen überein.
Bei N57 sind 163, bei N59 einschließlich E-Saldo und nach
Abzug des Vorhalts 167 nominelle Schritte gebucht. In den
30 Wiederanläufen ist die Rückrichtung bei N57 schon gesetzt,
der Puls folgt nach 273 bis 355 Takten. Die vier unterschiedlichen
E-Zustände beim Ende von N59 enthalten acht Fälle mit noch
einem oder zwei offenen Rückpulsen. Diese acht Fälle werden
[bis N61](#e-buchungen-von-n59-bis-n61) weiterverfolgt.
Z ist bei N59 ausgeglichen. Bis UDR höchstens 861 Takte,
keine beobachteten Verluste. Einschließlich gemeinsamer
Teilstücke 333.886 vollständige Timer1-Perioden ab Beginn der
Binärkontur. Ab Verzweigung 946 ADC-Veröffentlichungen und
62 Timer5-Erneuerungen. Zu den konservativen Fristen für
Hotend, Bett und Timer5 verbleiben jeweils über 1,53 Mio. Takte.

### Das letzte Byte von N58 im Parser

[640 aufeinanderfolgende Startzeiten](https://github.com/Nibbels/Repetier-Firmware/blob/07d1be177f415a214214cf8a3c621e676c3b631e/research/task0032-ports/parallel/a/reloc_seam_phase.md)
von 144056502 bis 144057141, jeweils ab gleichem Zustand bei
144056501. Bei 319 Starts sieht der Parser das siebte Byte von
N58 im ersten Anlauf. Bei 321 kehrt er zunächst zurück. Für
die erste Gruppe gelingt der Anschluss, für die zweite kommt
die zweite Belegungsprüfung zu spät. Je Bild 77.440 Lesungen
des Datenregisters mit höchstens 626 Takten Verzögerung.

Der Wechsel liegt zwischen 144056820 und 144056821. In beiden
Fällen vergleicht der Parser bei 144061384 zwei Register. Beim
früheren Start bedient RX den letzten Empfang vor dem Laden des
Schreibzeigers, beim späteren unmittelbar danach. Im zweiten
Fall ist der Speicher beim Vergleich bereits auf 100, r25
enthält noch 99. Die Entnahme verzögert sich um 10.655 Takte.
Das Byte bleibt erhalten. Nur die beiden Starts 144056821 und
144056822 zeigen diesen Unterschied von Register und Speicher
beim Vergleich. Diese lokale Entscheidung begründet keine
allgemeine Annahmefrist.

### E-Buchungen von N59 bis N61

[Alle acht Fortsetzungen](https://github.com/Nibbels/Repetier-Firmware/blob/acad84272da9b178c927afeeae9880392f0b172e/research/task0032-ports/parallel/a/reloc_seam_tail.md)
stimmen bis zur Entnahme von N59 byteweise mit der vorigen
Aufnahme überein. Mit schon gesetzter Rückrichtung folgt die
Flanke nach 274 Takten. In den sieben Fällen mit Saldo −2
wechselt die Richtung nach 281 bis 285 Takten. Der zweite
Rückpuls folgt spätestens bei 5.693. Mindestens 42.395 Takte
bleiben vom letzten Anstieg bis zur ersten Grundbuchung von N60.

Während N60 wird ein einzelner Gegenschritt nach 6.233 oder
6.234 Takten mit der nächsten Grundbuchung verrechnet. Beim
nächsten Abbau des Vorhalts bleibt −1 für 82.187 bis 82.937
Takte stehen. Dann erreicht der Saldo −2 und die Richtung
wechselt. Der neue Rest −1 am Ende von N60 führt nach 273
oder 274 Takten zum Rückpuls. Bei N61 sind in allen Fällen
176 nominelle E-Schritte gebucht, der Motor steht auf 181
bei fünf Schritten Vorhalt und Saldo null. Z bleibt ausgeglichen.

Die Queue ist im beobachteten Abschnitt gefüllt. Bis zum Ende
von N61 bleiben gegenüber den bei N59 bereits geltenden Fristen
für Hotend, Bett und Timer5 jeweils über 1,61 Mio. Takte.
Das belegt die Bedienung in diesen acht Fällen. Die Wartezeit
bis zu einer neuen Buchung bei fehlendem Nachschub oder einer
Unterbrechung vor DIR bleibt eine eigene Frage.

### Regler und Empfang bei B33248

[871 Startzeiten für N58 mit Lüfter](https://github.com/Nibbels/Repetier-Firmware/blob/5a5f7cea2715171183cc589f2785a1d6c5a9916b/research/task0032-ports/parallel/a/reloc_thermal.md)
ergeben je Bild 85.852 UDR-Zugriffe und 348 Zweiergruppen.
In 222 Reglerdurchläufen treffen ein neues Byteende, produktiver
TX-Dienst und die Veröffentlichung B33248 zusammen. 82-mal
liegt die neue Hotend-Messung vor der Reservierung, 125-mal
zwischen Reservierung und Verbrauch, 15-mal danach. Verbraucht
wird jeweils der reservierte Zeitstempel.

Bei den benachbarten Starts 146.449.371 und 146.449.372 wechselt
die Reihenfolge von COMPB und Überlauf. Im ersten Fall beginnt
die Sperre zwei Takte vor dem Überlaufflag und der reservierte
Wert 5.638 bleibt bestehen. Der neue Wert 7.174 bleibt frisch.
Im zweiten Fall wird 7.174 direkt reserviert. Beide Heizfreigaben
und Timer5 behalten mindestens 1.540.193 Takte Reserve. Die
längste Wartezeit bis UDR beträgt 808 Takte. Das dritte Byte
endet mindestens 340 Takte nach der zweiten RX-Rückkehr. In
diesem Ausschnitt ist E in Ruhe.

### Wiederanlauf bis N62 und zweiter Heizdienst

[Sieben Fortsetzungen ab Reset](https://github.com/Nibbels/Repetier-Firmware/blob/6ad64c355be428ba19fec98e36a47b6d220ec5f1/research/task0032-ports/parallel/a/reloc_thermal_resume.md)
zeigen zwei Quittungsreihenfolgen. Sechsmal stehen 84 Statusbytes
zwischen den Quittungen zu N58 und N59. Bei 146.472.320 ist N59
bereits vor dem Aufruf von N58 aufgenommen und wird vor der
Statusausgabe quittiert. Bei 146.449.093 wird der erste von vier
Anlaufeinträgen 716 Takte vor Veröffentlichung der Geraden N59
entnommen. Drei Einträge bleiben. Kein neuer Leerstand bis N62.

N61 und N62 nutzen die Wiederholung im selben Queueplatz.
Zweimal 62 Y-Schritte mit je vier E-Grundbuchungen führen zu
188 Motorschritten, Saldo null und acht Schritten Vorhalt.
Das ergibt 180 nominelle E-Schritte bei noch 24 Einträgen.
Im zweiten Reglerdurchlauf liegt jeweils eine positive E-Flanke.
Fünfmal kommt B33632 zwischen Reservierung und Verbrauch,
zweimal schon vor der Reservierung. In diesen sieben Fenstern
endet während des Reglers kein neues RX-Byte.

### N88 während der Extrusion

[Späterer Sendestart des bereits erlaubten N88](https://github.com/Nibbels/Repetier-Firmware/blob/e252dc8040ff2ebc86e880c3a5ce6f2d92207fcc/research/task0032-ports/parallel/a/reloc_active.md)
bei S = 146.449.280 für N58. Der Aufruf von N84 rückt von
148.133.187 auf 148.058.211 vor. Seine Quittung erlaubt dem
Host, N89 unmittelbar hinter N88 zu senden. Der Regler beginnt
später. Pro Bild 2.560 Starts mit je 38 Byteenden, kein Verlust.

* 1.920 Starts um B33632. In 295 Fällen wartet sowohl bei
  der ADC-Veröffentlichung als auch bei einer positiven E-Flanke
  ein Byte. Bei Start 148.070.422 stehen während der
  Veröffentlichung zwei Bytes aus. Das erste wird nach 841
  Takten gelesen. Die zweite RX-Rückkehr liegt 306 Takte vor
  dem ersten Byteende von N89.
* 640 weitere Starts im zweiten Reglerdurchlauf. In 346 Fällen
  endet ein Byte ab dem CLI und vor der Hotend-Freigabe. Einmal
  fällt das Byteende genau auf die Freigabe. 82 der 346 Fälle
  haben auch ein wartendes Byte bei der E-Flanke. Hier liegt
  B33632 bereits vor dem Reglereintritt. Eine neue Veröffentlichung
  während desselben Reglers mit RX und E ist damit nicht belegt.

Je Ausschnitt 22 positive Y-Flanken und drei positive E-Flanken.
Die nominelle Menge steigt mit einer Grundbuchung von 174 auf
175. Der Motor steht auf 181 bei sechs Schritten Vorhalt und
Saldo null. Beim Schnitt nach dem Watchdog-Dienst verbleiben
23 Einträge und 95 Bytes von N85 bis N89 im Ring. Beide Heizfreigaben
und Timer5 behalten jeweils über 1,58 Mio. Takte Reserve.

### Von N88 bis zum Abschalten

[Drei vollständige Aufträge auf beiden Bauwegen](https://github.com/Nibbels/Repetier-Firmware/blob/6ca88e57ad9b97dcdd3d3f5fe8ac68ae4db2aef1/research/task0032-ports/parallel/a/reloc_active_end.md)
prüfen die 95 belegten Ringbytes nach dem größten RX-Verzug,
den Empfang im zweiten Regler und den Vergleich ohne zusätzliche
Pause. Je 4.056 Bytes ab G28, davon 2.645 ab N88. Nach dem
durch die N58-Pause verursachten Leerstand erfolgt die nächste
vollständige Entnahme erst am Auftragsende. 209 Queue-Einträge,
16 Schichten, M400 und beide Abschaltbefehle. Die vollständigen
Aufzeichnungen sind für jeden Start auf den beiden Bildern bytegleich.

| Start N88 | Letztes Byteende | LF der Quittung | Wiederholung eingetragen | Gemeinsame Entnahme |
|---:|---:|---:|---:|---:|
| 148.019.629 | 148.031.789 | 148.528.234 | 148.581.027 | 159.183.838 |
| 148.070.422 | 148.082.582 | 148.504.292 | 148.558.781 | 159.187.871 |
| 148.114.879 | 148.127.039 | 148.504.119 | 148.558.608 | 159.183.869 |

Durch den vorgezogenen N84-Aufruf wird N88 in den beiden
verzögerten Folgen früher übernommen. Das gesetzte Wiederholungsbit
am Eintrag von N87 und die Umschaltung auf die zweite Hälfte
sind jetzt gemessen. Alle acht Paare einschließlich N61/N62
ergeben jeweils zweimal 62 Y-Schritte und zweimal vier E-Buchungen.
Von 7.923 Empfangsgruppen ab N88 vertragen unter den gemessenen
übrigen Kosten 7.913 einen vollen COMPA-Dienst. In den übrigen
zehn liegt die letzte E-Rückkehr mindestens 879 Takte vorher
und das nächste Flag mindestens 273 Takte nach der bedingten
Grenze. Eine andere Timerlage braucht einen eigenen Nachweis.

Im dritten Verlauf liegt der Rückpuls der 14. Schicht bereits
151 Takte vor der Entnahme. Dort gilt 737 + 0 − 0, in den
anderen beiden Folgen 738 − 1 − 0. Die nominelle Menge stimmt
überein. Alle drei enden auf 842 E netto ohne Rest. Beim Start
148.070.422 endet der leere E-Nachlauf 302 Takte nach dem
M400-Ausgang, vor M114. Die Pulsflanken liegen vor dem Ausgang.
Der letzte Temperaturdienst liegt in dieser Folge zwischen
M104 S0 und M140 S0. Nur das Bett erhält eine weitere Freigabe.
Am Ende sind beide Ausgänge aus und beide Freigaben gelöscht.
56 Gegenproben verworfen. Die drei vollständigen Verläufe
stehen getrennt von den 2.560 Ausschnitten.

### Gemeinsame RX-Grenzen für N58 und N88

[182.505 Empfangsgruppen](https://github.com/Nibbels/Repetier-Firmware/blob/e252dc8040ff2ebc86e880c3a5ce6f2d92207fcc/research/task0032-ports/parallel/a/reloc_active_budget.md)
je Programm. Bei 96.691 der 97.001 Gruppen unter Bewegung
passen zwei RX-Dienste, ein Überlauf, der jeweilige COMPB-Weg
und ein voller COMPA-Dienst in beliebiger Reihenfolge in
weniger als 1.280 Takte. Für die übrigen 310 ist die vorherige
COMPA mindestens 838 Takte vor dem ersten Byteende zurück.
Vom berechneten Ende der Gruppe bis zum nächsten E-Flag bleiben
mindestens 273 Takte, jeweils aus demselben Verlauf gerechnet.

Bei den 85.504 Gruppen um N58 ruht E. Das ist bei einer
Übertragung wesentlich. Mit pauschal zusätzlicher COMPA wäre
die Rechnung für 1.038 Gruppen zu weit. Die 241 Gruppen
am Aufzeichnungsende sind vor dem zweiten möglichen Byteende
abgeschlossen. Bei geänderten Fahrten sind insbesondere
die Dienstanzahl, Timerphasen und die übrige Arbeit einschließlich
Timer1, TX, Vordergrund und Rückkehrlücken neu zu begrenzen.

### Empfang während der Statusausgabe

[Auf beiden X44-Programmen](https://github.com/Nibbels/Repetier-Firmware/blob/72c929996f2d7334a0eda285c845fa13ce903db5/research/task0032-ports/parallel/a/reloc_reg_queue.md)
kann ab Reglereintritt bis zum Watchdog-Aufruf nach den beiden
Kanalentscheidungen weder eine neue Bewegung noch eine Quittung
veröffentlicht werden. Der Prüfer verfolgt die direkten Wege im
Regler und alle sieben IRQs. Gültige indirekte Speicherzugriffe,
Stack und Queue-Besitz sind vorausgesetzt. Damit bleibt eine leere
Queue hier leer, auch wenn ein G1 bereits in der Befehls-FIFO
wartet. Vorhandene E-Dienste, Z-Korrektur, RX und TX können laufen.

Fehlt die nächste nummerierte Quittung beim Eintritt noch vollständig,
benötigt das erste Byteende aus diesem Kredit selbst ab einer
TX-Auswahl vor der Heiz-CLI mindestens 5.760 Takte. Das setzt sieben
Antwortbytes für ok 59 oder ok 60, eine Zeichenzeit Reaktion und
eine Übertragung voraus. Ein lediglich ausstehendes LF reicht
für diese Folgerung nicht. Bei schon teilweiser Veröffentlichung
gelten die getrennten Grenzen unten.

R ist der Eintritt in den Regler, H₁ und H₂ sind die ersten
Interruptsperren zur Heizfreigabe von Hotend und Bett. In
[fünf Verläufen nach Leerstand](https://github.com/Nibbels/Repetier-Firmware/blob/8602cc7fa1dae243e10ff3ad468abf8cb02908a9/research/task0032-ports/parallel/c/current_reg.md)
stehen bei R noch 4, 11, 17, 20 bzw. 9 Byteenden aus. Beim
längsten Rest liegen 19 Bytes im TX-Ring und zwei in der Hardware.
Die letzte RX-Rückkehr liegt bei R + 12.380 und damit 1.159 Takte
vor H₁. Die nächste Sendung beginnt in allen fünf Fällen mehr als
18.000 Takte nach H₂. Eine pauschale Grenze von 16 Restenden ab R
ist widerlegt.

Bei [44 Enden in laufendem TX](https://github.com/Nibbels/Repetier-Firmware/blob/8602cc7fa1dae243e10ff3ad468abf8cb02908a9/research/task0032-ports/parallel/c/current_overlap.md)
erfolgt die erste RX-Rückkehr mindestens 355 Takte vor dem
nächsten Ende. Bei 13 davon ist auch Timer1 aktiv. Die [einzelne
TX-Auswahl vor 0x2c07a](https://github.com/Nibbels/Repetier-Firmware/blob/8602cc7fa1dae243e10ff3ad468abf8cb02908a9/research/task0032-ports/parallel/c/current_x.md)
überträgt die Ziffer 5 von ok 85 ohne gemeinsamen Heizweg und
neue E-Freigabe. Damit ist die Kombination aller drei Dienste
in diesen 16 Ausschnitten nicht belegt.

Für einen anderen Verlauf mit dieser Kombination gilt [Ds
bedingte Rechnung](https://github.com/Nibbels/Repetier-Firmware/blob/cba02d1b960f84ca32a2f83df1a748c66e188fcc/research/task0032-ports/parallel/d/STATUS.md). Sie verlangt
unter anderem reguläre Timer1-Perioden bis 3.001, mindestens
84 veröffentlichte Statusbytes hinter der maßgeblichen Antwort,
davon höchstens 15 im Ring und zwei in der Hardware. Ohne weitere
Drahtpause oder Fehler genügen für höchstens zwei verbleibende Enden
bei der produktiven TX-Auswahl [6.585 eigene Reglertakte nach ok 58](https://github.com/Nibbels/Repetier-Firmware/blob/cba02d1b960f84ca32a2f83df1a748c66e188fcc/research/task0032-ports/parallel/d/credit_tx.md)
bzw. [6.638 nach ok 59](https://github.com/Nibbels/Repetier-Firmware/blob/cba02d1b960f84ca32a2f83df1a748c66e188fcc/research/task0032-ports/parallel/d/credit_shift.md).
Bei einem oder zwei Restenden und allen 84 Statusbytes vor der
nächsten Antwort liegt das erste Ende des neuen Pakets frühestens
bei +5.389 bzw. +5.558, jeweils hinter +4.084.
[Gemessen](https://github.com/Nibbels/Repetier-Firmware/blob/d17b11fd836d6e6b262f6b4625e7af523d892d26/research/task0032-ports/parallel/a/reloc_fg.md)
sind 6.690 bis 6.734 bei 402 positiven Paaren. Ob der jeweilige
Reglerweg und die Sendevoraussetzungen zusammentreffen, ist für die
Anwendung entscheidend. Der Leerlauf vor 0x2c49e ist ein anderer Weg.

Die [erweiterte Rechnung bis 20 Enden](https://github.com/Nibbels/Repetier-Firmware/blob/94e8b6c2f2a0d49f29d2ed6c1322576319540e15/research/task0032-ports/parallel/a/reloc_twenty.md)
benötigt den dritten Timer1-Vergleich bis +9.015, die übertragbaren
Vordergrundöffnungen und die dort angegebenen Mindestkosten. Bei
20 Enden darf die erste Phase einschließlich Zusatzpausen für X bis
164 und für den geprüften Leerlauf bis 298 betragen. Dann bleiben
bei der jeweiligen offenen Stelle höchstens zwei alte Enden. Im
längsten gemessenen Rest sind es bei R zunächst 20 mit erster Phase
137. Die Zeit allein belegt den hypothetischen Timer1-Eintritt nicht.

### Reglerkopf vor N59

[Der gemeinsame Prüfer](https://github.com/Nibbels/Repetier-Firmware/blob/ec855dad7b5b17ff5d5777c330a7e672dbe6a7ac/research/task0032-ports/parallel/a/reloc_reg_head.md)
wiederholt Cs Paarvergleich für alle 16 vollständigen Anfangsgeschichten
ab 143.800.000 bis zum Aufruf N59. Unter den mehrfach gezählten
45 Eintritten sind zehn mit aktivem N56 (reines Z F300) und 35
mit leerer Bewegungsqueue; drei bzw. fünf davon haben TX aktiv.
Mit Saldo und Vorhalt null sowie gesperrtem COMPA kann N56
keinen neuen E-Auftrag erzeugen. Das ist bis H₂ in allen zehn
Vorkommen auch beobachtet. Auf beiden Bildern ergeben die
verknüpften Planerversuche für 0…40 belegte Plätze mindestens
2.500 Takte pro nominalem Z-Schritt. Selbst wenn der erste
restliche Schritt sofort erfolgt, verbleiben in den vier
aktiven Lagen mindestens 110.000 bis N56-Ende. Gegenüber
den jeweils beobachteten H₂-Zeitpunkten sind das mindestens
84.170 Takte Reserve, unter den regulären Bewegungsbedingungen.
Bei veränderter Auswahl gilt die Ausschlussgrenze nur soweit
H₂ noch vor dem entsprechenden frühesten Ende liegt.

Unabhängig von TX-Restlängen findet der Regler-/IRQ-Graph bis
zum Watchdog-Aufruf keine neue TX-Freigabe. Vorausgesetzt
gültige indirekte Speicherzugriffe und der alleinige USART-Treiber.
Bei R0 ist TX in der unveränderten Vorgeschichte vollständig aus.
Für jede erste N58-Sendung ab R0 scheidet daher der kombinierte
TX-Schnitt in diesem ersten Reglerdurchgang aus. Neu eintreffende
Bytes können dennoch die IRQ-Folge verändern. Das ist weder eine
universelle RX-Frist noch ein Nachweis für spätere Regler.

### Vollständige 640er Startphase an R0

[Neue echte AVR-Wiederholungen](https://github.com/Nibbels/Repetier-Firmware/blob/86b466f59783315ef3934853682f53e201f01871/research/task0032-ports/parallel/a/reloc_reg_phase.md)
auf beiden X44-ELFs: Abzweig aus unveränderter pause-
Vorgeschichte, nur Senderstart S = R0 bis R0+639 verlegt.
640 identische Rohdatenpaare. Bis zum ersten Watchdog-Aufruf
30.618 UDR-Lesungen, maximal 566 Takte bis UDR, 615 bis
RX-RETI, kein Byteverlust. Sieben empfangene Bytes am Schnitt
noch nicht gelesen. 29.345 vollständige Zusatzfenster mit
bedingter Grenze <=900 Takte, 380 Reserve. Beide Heiz-CLI-
Einstiege erreicht, kein TX/COMPA und keine neue X/E-Fahrt.
1.273 gelesene Randbytes ohne 1280er Rechenhorizont. Kein
Nachweis der Fortsetzung hinter dem Watchdog-Aufruf oder für
andere Regler-/Eingangslagen. H2 offen.

### Reglereintritte ab N59-Aufruf

[Die restlichen 13 Eintritte](https://github.com/Nibbels/Repetier-Firmware/blob/21c94b14e65c41f2e2d8f27d2f1a545db417d675/research/task0032-ports/parallel/a/reloc_reg_late.md)
in Cs 16 gepaarten Aufzeichnungen haben alle TX aus.
Sechs mit reinem Z (beide Heiz-CLI), sieben mit aktivem X und
Vorhalt 2..6 (einmal beide CLI, zweimal einer, viermal keiner
bis zum jeweiligen Aufzeichnungsende). Der aktive X-Eintritt
146479138 enthält eine tatsächliche COMPA-Auswahl bei
p=0, h=2; anschließend COMPA aus. Bis zum zweiten CLI
keine neue E-Buchung und kein E-Puls. Auch in diesem
Fall fehlt der kombinierte TX-Schnitt. Keine Behauptung,
die sechs gekürzten X-Aufnahmen hätten beide Heiz-CLI
vollständig beobachtet. Andere Eintrittszustände offen.

### Watchdog-Eigenzeit nach dem Reglerschnitt

[Verknüpfte CPU-Kosten](https://github.com/Nibbels/Repetier-Firmware/blob/a18cb3b9bfd154d2a0b899019d42efdac60709d7/research/task0032-ports/parallel/a/reloc_watchdog_cost.md):
203 erreichbare PC-Adressen, direkter azyklischer Aufrufgraph
auf beiden Bildern. Durchgehend höchstens 331 eigene Takte
einschließlich RET, zusätzlich 5 für CALL. Bei gesicherter
erneuter RX-Zulassung spätestens nach dem ersten Folge-LDS
und ohne höherpriorisierten Dienst reicht damit für die
sieben ältesten RX-Randbytes die bedingte Grenze 552 Takte
bis RETI. Nicht aus dem Eigenzeitpreis auf tatsächlichen
WDR-Feed oder Wiederherstellung der Interruptfreigabe
schließen. Die Fortführung der konkreten sieben Phasen wurde
anschließend auf beiden AVR-Bildern neu ausgeführt:
[sieben identische Nachlaufpaare](https://github.com/Nibbels/Repetier-Firmware/blob/8180d397c32c85cddad6d19208dc1cedbf00bbfa/research/task0032-ports/parallel/a/reloc_reg_tail.md).
Der letzte Timer1-RETI liegt exakt am alten Watchdog-CALL.
Nach dem CALL (5 Takte) erfolgt RX, Rückkehr nach 87
Takten ab altem Schnitt. Ab Byteende höchstens 170 bis
UDR, 219 bis RETI. Alle sieben offenen Randbytes korrekt
im Ring, FIFO leer, kein Verlust. Insgesamt 30.625 tatsächliche
UDR-Lesungen im gebundenen Präfixbereich mit diesen Nachläufen;
Maxima 566/615 unverändert. Kein Nachweis der späteren
Watchdog-Funktion oder weiteren Sendefolge. H2 offen.

### N138 bei aktiver X-Fahrt

[Die drei TX-Restlagen](https://github.com/Nibbels/Repetier-Firmware/blob/7e46bc2f15f807bef802ee04703b3f3d86b5a197/research/task0032-ports/parallel/a/reloc_tx_credit.md)
der 402 heißen V1-Durchgänge liegen in aligned bei leerer Queue
und in ack bzw. gap bei 40 belegten Plätzen. Bei den letzten
beiden liegt die TX-Rückkehr 1.219 Takte vor dem frühesten
neuen Byteende im Fünferfenster. Das gilt bei unverändertem
Präfix und Antwort frühestens ab LF-Ende. In aligned kommen
schon Restbytes von N63 an.

[21.246 Varianten von N138](https://github.com/Nibbels/Repetier-Firmware/blob/da50c4e9212a9b6966920e8427d27ee965ffeb34/research/task0032-ports/parallel/a/reloc_x_ack.md)
im aktiven X-Abschnitt von ack, dazu eine späte Kontrolle je
ELF. Alle ganzzahligen Reaktionszeiten 0…21.245 Takte nach
ok 133 bei 19 dicht gesendeten Bytes bis zur Rückkehr des
Watchdog-Aufrufs. 308.256 tatsächliche UDR-Lesungen je Bild.
422 Gruppen mit zwei RX. Längste Zeit bis UDR 677 Takte,
bis RX-RETI 726 und bis zur zweiten Rückkehr 810. In 177 Fällen
liegt bereits das nächste Byteende spätestens bei der Lesung.
Kein Verlust, beide Heizfreigaben und WDR stets erreicht.
286.618 vollständige bedingte Kostenfenster mit höchstens 1.082
Takten, 21.216 weitere Gruppen ohne vollen Rechenhorizont.
Drei X-Schritte, kein E-Puls oder neuer ADC-Wert in diesem
Ausschnitt. H2 für andere Vorgeschichten und die Fortsetzung offen.

### N197 mit E-Dienst und ADC

[Beide X44-Programme bis zum Ende von N197](https://github.com/Nibbels/Repetier-Firmware/blob/4b63acdca68f10d6b190448ccdc16cf1460e637e/research/task0032-ports/parallel/a/reloc_x_adc.md)
ab ok 192 aus steady. Vier Startbereiche zu je 640 Takten
um Reglereintritt, Heizfreigaben und COMPB 42240. Die tatsächliche
Ausführung ab dem verschobenen Paket enthält je zwei neue
E-Buchungen, drei E-Pulse, eine ADC-Publikation, beide
Heizfreigaben und WDR. Bei der Watchdog-Rückkehr sind noch
362 Bytes in 126 Lagen offen. Der vollständige Nachlauf prüft
auch fünf bereits fällige Timer1, jeweils 15 Takte bis zur Auswahl.
Je Programm 48.640 Bytes vollständig im Empfangsring, 47.846
RX-Gruppen, davon 794 mit zwei RX. Kein beobachteter Verlust.

Bei Start 183334698 liegen zwischen Byteende und UDR 1.039
Takte, bis zur ersten RX-Rückkehr 1.088 und bis zur zweiten
1.227. Bis zum dritten Byteende bleiben 53 Takte. Für die
287 mit gröberen Kosten offenen Gruppen werden die tatsächlichen
COMPA-Wege und die B-Phase herangezogen. Bedingt höchstens
1.259 von 1.280 Takten auf den geprüften Spuren. Mit allen
Lüfterzweigen allein für B42240 höchstens 1.276 bei sonst
gleichbleibenden Voraussetzungen. Das belegt keine allgemeine
Reserve für einen Druck mit aktiver Bauteilkühlung. Die übrigen
Paketpositionen und die Weiterverarbeitung nach dem Empfang
sind durch diesen Versuch nicht erfasst.

### N197 mit laufendem Bauteillüfter

[Neuer Vorlauf ab M106 S128 statt M105 an N160](https://github.com/Nibbels/Repetier-Firmware/blob/8fac5980391cc1a81d32184cb5d2bcd191ea5569/research/task0032-ports/parallel/a/reloc_fan.md)
auf beiden X44-Programmen. Damit ändern sich auch Antwort und
Paketlänge. Am Reglereintritt 183302821 sind neun Lüfterflanken
beobachtet, X steht bei 5125, Z ist ausgeglichen. Der Prüfer
verschiebt N197 über alle 19 Bytepositionen und alle 640 Phasen
bei B42240. Je Programm 12.160 Starts und 231.040 gelesene
Bytes ohne Verlust. Die Aufzeichnungen stimmen zwischen den
beiden Bauwegen überein.

Von 5.565 Zweiergruppen haben 5.250 ein tatsächlich folgendes
Byte. Bis zu dessen Ende bleiben im engsten Fall 22 Takte,
mit den bedingten Timerkosten acht. Die 315 übrigen Gruppen
liegen am Paketende. Dort bleiben 21 bzw. sieben Takte bis
zu einem rechnerischen dritten Byteende. N198 ist zu diesem
Zeitpunkt noch nicht freigegeben. Die Grenzen setzen die
geprüften Dienstwege und Phasen voraus.

[Vier vollständige Fortsetzungen](https://github.com/Nibbels/Repetier-Firmware/blob/8fac5980391cc1a81d32184cb5d2bcd191ea5569/research/task0032-ports/parallel/a/reloc_fan_post.md)
einschließlich beider engster Gruppen erreichen je 218 bestätigte
Pakete, 64 Ecken und 16 Schichten. Vom letzten Byteende bis zum
Befehls-FIFO vergehen 1.122.820 bis 1.128.944 Takte. Weitere
6.233 bis zum Aufruf, 2.022 bis zum Ende von ok 197 und 155.310
bis zur erhöhten Bewegungsbelegung von 39 auf 40. Während des
Aufrufs ist die Queue anfangs voll. Aus dem Zeitpunkt der
Bestätigung folgt keine letzte Planerentscheidung.

Je Fahrt netto 842 E-Schritte bei 1.194 Pulsen. Nach letzter
Entnahme fehlt ein Rückpuls. Er folgt nach 352 oder 355 Takten,
M400 erreicht den Ausgang nach 3.169 oder 4.897 Takten ab
Entnahme mit ausgeglichenem E und Z. In jeder Fortsetzung
62 Heizpaare und 20 weitere Timer5-Erneuerungen ab Reglereintritt.
Die vier Enden enthalten keinen offenen Z-Rest.

### Endliche Restarbeit nach regulärem Queue-Retirement

[H1 Restarbeit](https://github.com/Nibbels/Repetier-Firmware/blob/725d3b5fafeb269baa377f385605f371aebc2827/research/task0032-ports/parallel/a/reloc_drain_variation.md):
Ohne neue Queue-Einträge oder äußere Änderungen kein neues
Advance-Lead und keine neue positive SenseOffset-Lernbuchung.
Höchstens eine wirksame Lead-Freigabe und ein noch ausstehender
Lower. E-Restpulse <= abs(p0)+h0, signed netto p0-h0. Die erste
Rechnung prüft 12.007 arithmetische und 288 modellierte Fälle.
Zwei absichtlich falsche Varianten werden erkannt.

**Korrektur der Z-Grenze.** Zwischen dem Lesen von XYZ und
der Veröffentlichung des Mesh-Ergebnisses kann die letzte
Bewegung enden. Für bereits angewandte Korrektur A0, bisheriges
Ziel T0, noch offene Berechnung S, Endpunkt T1 und Endpunkt
nach Lower T2 genügt konservativ
`abs(A0-T0)+abs(S-T0)+abs(T1-S)+abs(T2-T1)` für die erfolgreichen
Z-Restpulse. Ohne offene Probe ist S gleich T0, ohne wirksamen
Reset ist T2 gleich T1. In [10 von 27 Host-Fällen](https://github.com/Nibbels/Repetier-Firmware/blob/cb4f3c8658a5280c0dbcf9a8ed41db9b29035d2d/research/task0032-ports/parallel/a/reloc_drain_variation.md)
ist die alte Schranke zu klein. Alle erreichen die korrekte
Endlage. Das belegt eine Lücke der Rechnung. Ob die Einschubstelle
in genau diesem Zeitverlauf auf dem AVR erreichbar ist, bleibt offen.

[Zwischen zwei regulären Warteprüfungen](https://github.com/Nibbels/Repetier-Firmware/blob/abc79028278e98172ff30b5c639b1011297386c8/research/task0032-ports/parallel/a/reloc_drain_progress.md)
kann die Timer5-Frist höchstens einmal verlängert werden.
Bis zur Prüfung, dem Ausgang oder dem Vergleich sind es höchstens
6.400.512 Takte. [Die gemeinsame Restfrist](https://github.com/Nibbels/Repetier-Firmware/blob/d98494e9749ea6ae62325dc920f2908edb85ab82/research/task0032-ports/parallel/a/reloc_drain_bound.md)
ab letztem Queue-Eintrag bei bereits wartendem M400 umfasst
bis zu vier Abschnitte mit konstantem Ziel, eine erneute
Sperre vor DIR und die erneute Freigabe. Sie setzt intakte
Uhren und insbesondere das Ausbleiben des Timer5-Ablaufs
voraus. In den zehn vollständigen Fahrten vergehen bis zum
Aufruf des nächsten M114 nur 13.058 bis 38.320 Takte. Dort
fehlt der offene Z-Rest. M400 wartet nicht ausdrücklich auf
einen noch nicht übernommenen Lower. H1 bleibt offen.

[Neun weitere Host-Fälle am echten SenseOffset-Owner](https://github.com/Nibbels/Repetier-Firmware/blob/45eb8e3fb81bc91dfc798cd724c8bcb6cd288689/research/task0032-ports/parallel/a/reloc_drain_variation.md#ergänzung-tatsächlicher-vordergrund-owner)
bestätigen die Übernahme eines einzelnen noch ausstehenden
Lower, das Ausbleiben neuen Lernens bei leerer Queue und
den finalen Commit-Guard bei Retirement. Die gezielt
entfernte Guard-Bedingung lässt den vorbereiteten Inkrement-
Commit fälschlich zu und wird verworfen. Keine Aussage über
den tatsächlichen AVR-Vordergrundtermin.

[Erster regulärer Vordergrundbesuch nach M400](https://github.com/Nibbels/Repetier-Firmware/blob/4b63acdca68f10d6b190448ccdc16cf1460e637e/research/task0032-ports/parallel/a/reloc_drain_lower.md)
auf beiden X44-Programmen. Ein noch ausstehender Lower wird
nach der Rückkehr vor dem nächsten G-Code übernommen. Bei
gültiger Umrechnung ist der Sense-Anteil danach null. Unter
den bisherigen Betriebsbedingungen mit ausbleibendem
Timer5-Vergleich genügen ab 0x20910 weitere 6.400.512 Takte
bis zur Übernahme. Die periodische Z-Berechnung liegt im
selben Besuch vor dem DMS-Dienst. Die Frist gilt daher nicht
für die Veröffentlichung und Ausführung des neuen Motorziels.

### Folgefahrt nach Lower und M400

Nach der Übernahme eines tieferen Minimums braucht der neue
SenseOffset noch eine Neuberechnung. Auf [beiden X44-Programmen](https://github.com/Nibbels/Repetier-Firmware/blob/8fac5980391cc1a81d32184cb5d2bcd191ea5569/research/task0032-ports/parallel/a/reloc_lower_tick.md)
genügen bei regelmäßiger COMPB-Bedienung bis zum Setzen des
CMP-Bits 262.144 Takte. Ab dann kann bei den geprüften
Vordergrundwegen höchstens eine Timer5-Erneuerung die Berechnung
überholen. Ab Übernahme sind es höchstens 6.662.656 Takte bis
zur Veröffentlichung oder zum Timer5-Vergleich. Die Rechnung
setzt u. a. stabile Freigaben und einen einzigen Erneuerungsweg
voraus. Das Ausbleiben des Schutzablaufs bleibt zu belegen.

In [960 vorgegebenen Hostfällen](https://github.com/Nibbels/Repetier-Firmware/blob/8fac5980391cc1a81d32184cb5d2bcd191ea5569/research/task0032-ports/parallel/a/reloc_lower_follow.md)
beginnen 576 Folgefahrten noch mit alter Korrektur. 480 geben
einen Rest an das nächste M400 weiter. Alle erreichen bei
gegebener Bedienung das neue Ziel. Der gelernte Versatz benötigt
17 Z-Pulse, der größte vorgegebene 230. In [1.680 weiteren
Fällen mit AVR-Zeitprüfung](https://github.com/Nibbels/Repetier-Firmware/blob/8fac5980391cc1a81d32184cb5d2bcd191ea5569/research/task0032-ports/parallel/a/reloc_lower_clock.md)
beginnt die Korrektur 703-mal während XY und endet nach XY.
Die eingespeisten Phasen sind keine Häufigkeiten im Druck.

Ab einem festen, erreichbaren Ziel mit n > 0 Korrekturschritten
und höchstens k ausgelassenen Besuchen nach Fälligkeit gilt
bedingt `130815 + 158797 × n + 65280 × k` in CPU-Takten.
Das setzt eine bereite Achse, flache XY-Bewegung oder Leerlauf,
gültige Zeitgutschriften und die geprüften Timer1-Fristen voraus.
Der Auswahlverzug plus 404 muss unter der alten Periode bleiben.
Im Lüfterlauf einschließlich der vier Fortsetzungen bleiben hier
mindestens 422 Takte Abstand. Der künstliche Lower-Versatz
ist in diesen Aufzeichnungen nicht enthalten.

[Die E-Reservierung](https://github.com/Nibbels/Repetier-Firmware/blob/8fac5980391cc1a81d32184cb5d2bcd191ea5569/research/task0032-ports/parallel/a/reloc_lower_reserve.md)
kann bei Advance und ausgeglichenem Start innerhalb einer Spanne
von 16.382 Grund- und ECMP-Schritten keinen Besuch verhindern.
Das schließt die 842 Buchungen der Lüfterkontur ein. An den vier
eingesetzten Sperrwerten genügen höchstens zwei Pulse und vier
Vergleiche. 4.915.200 Hostfälle mit Advance und 300 ohne.
Bei unverändertem aktivem XY-Slot, ausschließlich dieser Sperre
und fortbestehenden Timerbedingungen einschließlich kurzer
Wiederholungen genügen `130815 + 294265 × n` Takte. Ausgeschöpfte
Segmente, neue Ziele und Wiederanlauf bleiben gesondert zu prüfen.
Ein gehaltener Gegenschritt kann bei freier Reservierung nach
einer abgebrochenen Entleerung weiter auf die nächste wirksame
Anforderung warten. 60 Unterbrechungen und 240 Mischläufe
prüfen die Buchungen, ohne einen Termin für diese Anforderung
vorauszusagen.

### M400 mit neuer Z-Korrektur

[1.920 vorgegebene M400-Abläufe](https://github.com/Nibbels/Repetier-Firmware/blob/07d1be177f415a214214cf8a3c621e676c3b631e/research/task0032-ports/parallel/a/reloc_lower_resume.md) mit
einem offenen Rückschritt nach Freigabe des Vorhalts.
Die erste Z-Änderung liegt 960-mal vor der Richtungswahl,
480-mal zwischen Richtungswahl und Flanke und 480-mal danach.
In 480 der ersten 960 Fälle widerruft auch die zweite
Veröffentlichung die Entleerung vor DIR. Mit den vorgegebenen
Bedienungen erreicht M400 in allen Fällen das Z-Ziel und
gibt insgesamt genau einen Rückpuls aus. Kein offener E-Saldo
bei Rückkehr. Drei gezielte Gegenproben schlagen an.

Der Hosttest mit UBSan prüft die Firmwarefunktionen bei
eingesetzten Dienstreihenfolgen. Die bis zu 721 vorgegebenen
Besuche ergeben keine AVR-Laufzeit.

[Auf beiden verknüpften X44-Programmen](https://github.com/Nibbels/Repetier-Firmware/blob/1ab709f3f802b14139e61a66f6d4b767ad326069/research/task0032-ports/parallel/a/reloc_lower_dir.md)
lässt sich ein Widerruf vor DIR bei erneut aktivierter COMPA
ohne weitere Wartezeit ausschließen. Nach dem Einschalten ist
das Flag spätestens nach 192 Takten fällig. Von 0x18378 in
drain bis vor die letzten beiden POP der regulären Z-Berechnung
braucht der Vordergrund mindestens 279 Takte. Bei intakten
Freigaben öffnet auch ein vorher ausgewählter regulärer Timer1
rechtzeitig für die Richtungswahl. Die nächste Warteprüfung
kann anschließend noch vor der E-Flanke liegen.

Von 960 vorgegebenen Reihenfolgen mit Widerruf vor DIR beginnen
480 mit abgeschaltetem Vergleich. Weitere 240 verlangen nach
einer ersten Ablehnung einen erneuten Widerruf bei inzwischen
abgeschaltetem Vergleich. Beide Gruppen scheiden unter diesen
Voraussetzungen aus. Die 240 übrigen Varianten setzen einen
einmaligen Widerruf bei laufendem Nachlauf ein. Auch dort reicht
ein Rest von höchstens 256 Takten bis zum Flag ab 0x18378 zum
Ausschluss. Die eingesetzten Reihenfolgen sind keine Häufigkeiten
im Druck.

[Bei tatsächlichem Mesh-Zugriff](https://github.com/Nibbels/Repetier-Firmware/blob/411247b4909b311155b39ff05a8b0e5d5ee80528/research/task0032-ports/parallel/a/reloc_lower_warm.md)
entfallen auch die längeren Reste als Ursache. Ab der TCNT0-Probe
des letzten Vorwärtspulses bis zur offenen nächsten Prüfung
braucht der reguläre Weg mindestens 2.749 Takte. Das Flag wird
bei den geprüften E-Intervallen 36 bis 40 spätestens nach 2.688
Takten fällig. Ohne Formabfrage reichen zusätzlich 1.288 Takte
vom vorigen RETI bis zum ersten Warte-CLI. Kleinere Abstände
beweisen keinen Widerruf.

[Bei erneuter Freigabe](https://github.com/Nibbels/Repetier-Firmware/blob/6dfa6dda974f210b359be1031b481f66e6a65e0e/research/task0032-ports/parallel/a/reloc_lower_rearm.md)
kann derselbe laufende Vergleich auch ohne Formabfrage höchstens
einen Widerruf vor DIR zulassen. Hat COMPA schon abgelehnt,
ist der Vergleich abgeschaltet und die Neustartrechnung gilt.
Andernfalls bleiben mindestens 1.401 plus 1.336 Takte bis zum
zweiten möglichen Widerruf. Das sind 49 mehr als bis zum
spätesten Flag. Voraussetzung sind je ein regulär veröffentlichtes
Z-Ziel nach ausgeglichenem Z, keine neue E-Buchung und die
genannten intakten Freigaben. Die Dauer bis zum erneuten
Z-Ausgleich ist davon getrennt.

### Letzter Bewegungsslot vor M400

[200 Fälle mit flacher Korrektur](https://github.com/Nibbels/Repetier-Firmware/blob/6ca88e57ad9b97dcdd3d3f5fe8ac68ae4db2aef1/research/task0032-ports/parallel/a/reloc_lower_flat.md)
verwenden einen schon gelöschten SenseOffset bei noch altem
Z-Ziel. Im regulären Endzweig gibt Timer1 den Vorhalt vor der
Queue-Entnahme frei. Bei eingesetzten Diensten stimmen alle
E- und Z-Bilanzen, auch wenn erst die Endpunktberechnung in
M400 das neue Ziel veröffentlicht.

[Der verknüpfte Zeitnachweis](https://github.com/Nibbels/Repetier-Firmware/blob/6ca88e57ad9b97dcdd3d3f5fe8ac68ae4db2aef1/research/task0032-ports/parallel/a/reloc_lower_slot.md)
betrachtet p = h − 1 bei positivem Vorhalt unmittelbar vor
dieser Freigabe. Danach p = −1, h = 0 und DIR vorwärts.
War der letzte Vorwärtspuls vor dem letzten regulären
Bewegungsslot abgeschlossen, genügen auch ohne Formabfrage
die unter den genannten Timerbedingungen mindestens 2.723
Takte bis zur offenen Auswahl. Das bisherige Vergleichsflag
wird spätestens nach 2.688 Takten fällig.

Bei späterer Verschachtelung bleibt ein erster Widerruf vor
DIR je nach Eintritt offen. Erfolgt er, sind vor der nächsten
Freigabe schon mindestens 2.720 Takte vergangen. Das alte
COMPA-Ziel wurde abgewiesen. Ab der wirksamen Freigabe gelten
für den einzelnen Gegenschritt bedingt höchstens 13.417 Takte
beim fortlaufenden Vergleich oder 11.349 Takte beim Neustart.
Die Zeit bis zum Z-Ausgleich und dem nächsten Wartebesuch
ist separat zu berücksichtigen. Beide X44-Programme und
36 Gegenproben. Kein allgemeiner Nachweis für Mischfahrten.

## Schichtstand f37aed6b

[Integriert](https://github.com/Nibbels/Repetier-Firmware/commit/f37aed6bc53913fe7100cc0869e352e302e53b6a) für den RF2000-X44 Solo.
Erst eine positive E-Bewegung auf einer X- oder Y-Bahn bestätigt
nach einem Z-Hub die neue Schichthöhe. Ein zusätzliches Paar aus
zwei Z-Höhen erhält den letzten teilweise korrigierten Auftrag,
wenn der Planer schon die nächste Schicht kennt. Acht statische
SRAM-Bytes zusätzlich. Bei einer absteigenden bestätigten Schicht
oder Rücksetzung wird das Paar verworfen. Die genaue Zuordnung
steht in [PrintLayers](../../Repetier/PrintLayers.h) und der
[Beschreibung des Materialauftrags](../../docs/first-layer-control/z-compensation-and-ecmp.md).

Die Entscheidung gilt für die aufsteigende Schichtfolge mit
bekanntem Ausblendbereich. Eine vorab geplante Rückkehr zu einem
tiefer beginnenden weiteren Objekt und die rechtzeitige periodische
Neuberechnung in jedem beliebigen Profil bleiben gesonderte
Fragen. Bei positiver E-Bewegung auf XY kann der Slicer einen
Wiedervorschub mit der Ablage verbinden. Es gibt im Segment keine
getrennte Angabe des dafür verwendeten Anteils.

[Arduino #3006](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53174335433)
und [Native #1442](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53174335457)
sind grün. [Simulation #1962](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53174335484)
grün und [beide Berichte reproduziert](https://github.com/Nibbels/Repetier-Firmware/blob/20e403a231155df3e771c62289ee92412264e893/research/task0032-ports/parallel/a/simulation.py).
[Der neue Quelltest mit C](https://github.com/Nibbels/Repetier-Firmware/blob/20e403a231155df3e771c62289ee92412264e893/research/task0032-ports/parallel/a/reloc_contract.md) bestätigt
den unveränderten Planerausschnitt, die Empfängergrenzen und die
675 Fälle mit verzögertem Eingang. Der eingebettete P0-Bericht
in #3006 erfüllt 20 von 48 Bedingungen. Die erneute
[strenge Prüfung mit 64cd6eef](Task0032-solo-audit.md#p0-und-h3-für-den-übergang-am-oberen-ausblendende)
erfüllt alle 48 mit 470 negativen Kontrollen. Die Paarung des
neuen CI-Laufs und die gemeinsame Zeitrechnung bleiben getrennt.

### Abgleich der drei Übergaben

* [B d9390045](https://github.com/Nibbels/Repetier-Firmware/blob/d9390045f541f077a711130020d97b95c3238bcf/research/task0032-ports/parallel/b/STATUS.md) hat die Unterschiede am
  Rückzug und der Schichtgrenze eingegrenzt. [A auf beiden
  X44-Programmen](https://github.com/Nibbels/Repetier-Firmware/blob/ab23e7fe76b222171d66e0271a93d3067024d883/research/task0032-ports/parallel/a/STATUS.md#h1--bewegung-auf-beiden-programmen-f37aed6b)
  bestätigt die Korrekturen und die bedingten E-Grenzen. Für das
  [80-mm-Profil](https://github.com/Nibbels/Repetier-Firmware/blob/ab23e7fe76b222171d66e0271a93d3067024d883/research/task0032-ports/parallel/a/reloc_speed.md) stimmen die beiden
  Fahrten einschließlich der Periodenrechnung überein.
* [C 0aaa5d15](https://github.com/Nibbels/Repetier-Firmware/blob/0aaa5d15ac05b2a8bbeaebefc5b02f2e609b5c9a/research/task0032-ports/parallel/c/STATUS.md) trennt Draht, Ring,
  vollständige Annahme und nutzbaren Anschluss. [Der von A neu
  geprüfte Transport](https://github.com/Nibbels/Repetier-Firmware/blob/ab23e7fe76b222171d66e0271a93d3067024d883/research/task0032-ports/parallel/a/reloc_contract.md) behält diese
  Unterscheidung bei. Das Fünferfenster in den folgenden
  V1-Fahrten ist jeweils durch die konkreten Quittungen bestimmt.
* [D 7bc28a60](https://github.com/Nibbels/Repetier-Firmware/blob/7bc28a6004bb531f66d9b732378776d3b13ee9c2/research/task0032-ports/parallel/d/x_pair.md)
  bestätigt die bedingte Grenze von 4.084 Takten auf dem
  produktiven X-Weg bis zur ersten Empfangslücke. Hier müssen
  insbesondere die Hardware leer und bis zur Grenze höchstens
  zwei Byteenden möglich sein. Die Eingangslage ist an genau
  dieser Stelle zu prüfen. Der Leerlaufweg des späten N63 hat
  eine andere Rückkehrstelle.

Zwei [neue E-Freigaben mit offener Z-Korrektur](https://github.com/Nibbels/Repetier-Firmware/blob/ab23e7fe76b222171d66e0271a93d3067024d883/research/task0032-ports/parallel/a/reloc_arms.md)
zeigen, warum die Eingangslage zählt. Bei N91 wartet das letzte
Byte während des Reglerlaufs 66 Takte bis zur Lesung. Für das
nächste muss der Server die Quittung N87 abwarten. Bei N107
läuft der Sendeinterrupt 14 Takte nach der E-Freigabe an. Er
schaltet den leeren Sendering ab. Erst 1.934 Takte nach der
E-Freigabe kann das erste neue Byte vollständig sein. Der
Regler ist dann außerhalb des betrachteten Abschnitts.
[Bei N58](https://github.com/Nibbels/Repetier-Firmware/blob/ab23e7fe76b222171d66e0271a93d3067024d883/research/task0032-ports/parallel/a/reloc_burst.md) kann eine geänderte
Ankunft die Reihenfolge von E und RX umkehren. Die ersten
beiden Bytes und die Fortsetzung nach der ersten Lücke werden
separat ausgewertet.

### Gemeinsame Rechnung zum Schichtstand

[Ausgangsbild 9c95d83b](https://github.com/Nibbels/Repetier-Firmware/blob/686c508044d01d72e50906301c048a71469c9fab/research/task0032-ports/parallel/a/STATUS.md) ist ein lokaler X44-Bau
der 200 Sketchquellen von f37aed6b. Alle Zeiten in diesem Abschnitt
sind CPU-Takte bei 16 MHz. Die Abläufe mit laufenden Timern und
die bedingten Obergrenzen haben unterschiedliche Voraussetzungen.

* [Versatz und Wiedervorschub](https://github.com/Nibbels/Repetier-Firmware/blob/686c508044d01d72e50906301c048a71469c9fab/research/task0032-ports/parallel/a/reloc_retract.py) bei 0,4 und 1 mm
  ergeben 112 und 280 Flanken je Richtung. Der Rückzug dient dem
  Druckabbau während der Fahrt zur nächsten Bahn. Seine Länge ist
  materialabhängig und kommt in diesen Fällen aus dem G-Code.
  [Alle drei Z-Hub-Folgen](https://github.com/Nibbels/Repetier-Firmware/blob/686c508044d01d72e50906301c048a71469c9fab/research/task0032-ports/parallel/a/reloc_ewait.md) halten beim stehenden
  Vorschub dieselbe Schicht und liefern auf der Bahn 36 Flanken.
  [Der 20-mm-Versuch mit periodischer Neuberechnung](https://github.com/Nibbels/Repetier-Firmware/blob/686c508044d01d72e50906301c048a71469c9fab/research/task0032-ports/parallel/a/periodic_crossing.md)
  trifft bei frühem und spätem Folgeauftrag zuerst 293 netto.
  Die Neuberechnung liegt jeweils vor dem ersten E-Zugriff oben.
* [Reines E bei I = 36](https://github.com/Nibbels/Repetier-Firmware/blob/686c508044d01d72e50906301c048a71469c9fab/research/task0032-ports/parallel/a/reloc_capacity.md) bleibt unter den
  genannten Bedingungen zwischen −4 und +4 offenen Schritten.
  Bei regulären Timer1-Eintritten und anstehendem, freigegebenem
  COMPA gelten [3.963 bis zur Auswahl und 4.234 einschließlich
  Bedienung und Freigabe](https://github.com/Nibbels/Repetier-Firmware/blob/686c508044d01d72e50906301c048a71469c9fab/research/task0032-ports/parallel/a/reloc_timer.md). Damit trennt die
  [Rampenrechnung](https://github.com/Nibbels/Repetier-Firmware/blob/686c508044d01d72e50906301c048a71469c9fab/research/task0032-ports/parallel/a/reloc_debt.md) die 70 Rückbuchungen beider
  Mischfolgen vom anschließenden Vorschub mit mindestens 112.931
  Takten Reserve. Die [Arbeitsgrenzen](https://github.com/Nibbels/Repetier-Firmware/blob/686c508044d01d72e50906301c048a71469c9fab/research/task0032-ports/parallel/a/reloc_credit.md)
  behandeln auch die Fälle ohne feste globale Auswahlfrist.
* [Gerade über 80 mm](https://github.com/Nibbels/Repetier-Firmware/blob/686c508044d01d72e50906301c048a71469c9fab/research/task0032-ports/parallel/a/reloc_speed.md) bei Vorgabe 98 mm/s.
  Im mittleren Messabschnitt 58,379 mm/s. 12.631.007 von
  18.327.822 Takten benötigt Timer1 selbst. Vor- und Nachlauf
  sowie [Planerkosten und C27/C28](https://github.com/Nibbels/Repetier-Firmware/blob/686c508044d01d72e50906301c048a71469c9fab/research/task0032-ports/parallel/a/reloc_math.md) sind getrennt
  ausgewiesen. Die Schrittfolge bleibt unverändert.
* [Sechs V1-Konturen](https://github.com/Nibbels/Repetier-Firmware/blob/686c508044d01d72e50906301c048a71469c9fab/research/task0032-ports/parallel/a/reloc_six.md) ab Reset enden mit
  übereinstimmenden XYZ und 842 Nettoflanken einschließlich
  zweier ECMP-Schritte. An [100 Abschlüssen](https://github.com/Nibbels/Repetier-Firmware/blob/686c508044d01d72e50906301c048a71469c9fab/research/task0032-ports/parallel/a/reloc_endings.md)
  ist der einzelne noch offene Rückpuls vor der nächsten TX-Auswahl
  erledigt. [Beim späten N59](https://github.com/Nibbels/Repetier-Firmware/blob/686c508044d01d72e50906301c048a71469c9fab/research/task0032-ports/parallel/a/reloc_refill.md) liegt der Befehl
  bei 145.982.736 vollständig im Ring. Der Aufruf erfolgt erst
  bei 146.041.097 nach dem Leerstand bei 145.990.375. Der frühe
  Verlauf schließt dagegen bei laufender Bewegung an.
* [Alter der Messwerte](https://github.com/Nibbels/Repetier-Firmware/blob/686c508044d01d72e50906301c048a71469c9fab/research/task0032-ports/parallel/a/reloc_age.md) bis 2.223 von 6.250
  Timer3-Ticks in diesen Fahrten. [ADC ab Start](https://github.com/Nibbels/Repetier-Firmware/blob/686c508044d01d72e50906301c048a71469c9fab/research/task0032-ports/parallel/a/reloc_adc.md)
  und [der gemeinsame Timer3-Vorlauf](https://github.com/Nibbels/Repetier-Firmware/blob/686c508044d01d72e50906301c048a71469c9fab/research/task0032-ports/parallel/a/reloc_heater.md) begrenzen
  die Folge TX, Heizfreigabe und Empfang, sofern höchstens zwei
  Byteenden im angegebenen Fenster liegen. Die vier tatsächlich
  verbleibenden [Enden von N63](https://github.com/Nibbels/Repetier-Firmware/blob/686c508044d01d72e50906301c048a71469c9fab/research/task0032-ports/parallel/a/reloc_grant.md) liegen vor der
  ersten Heizsperre. [D](https://github.com/Nibbels/Repetier-Firmware/blob/d89b364c5ff0cdd96b0241b20f4a5a99b0e0c271/research/task0032-ports/parallel/d/STATUS.md) bearbeitet den produktiven
  X-Weg auf der neuen Paarung. Bei mehr gleichzeitig eintreffenden
  Bytes ist die gemeinsame Vorgeschichte weiter entscheidend.

## Entscheidung zum Materialauftrag am 01.01.2027

**Die Korrektur ist im [Kandidaten 28e18589](https://github.com/Nibbels/Repetier-Firmware/commit/28e1858993da11ef2d3a5470f8c3ee63fc26de21) enthalten.** Im
[G1-Versuch auf beiden Programmen](https://github.com/Nibbels/Repetier-Firmware/blob/60c16d1eca19c3043942773b6e27ff15f11cfa28/research/task0032-ports/parallel/b/balance.md)
folgen auf 280 Schritte Rückzug an einer hohen Stelle nach einem
E-freien Versatz 293 Schritte Vorschub im Tal. Nach M400 bleiben
13 zusätzliche Filamentschritte und ein fast voller ECMP-Rest
bei logischer Summe null. Bei 20 gleichen Paaren sind es rechnerisch
279 Schritte. Das Verfahren gewichtet den Druckabbau und den
Wiedervorschub mit zwei örtlichen Faktoren. Dieser systematische
Anteil ist von der Wahl der Rückzugslänge zu trennen.

Nach Entscheidung des Eigentümers korrigiert ECMP künftig nur
positive Materialablage mit X oder Y im Queue-Segment. Ein Rückzug
auch während einer XY-Bewegung und ein reiner E-Vorschub lassen
den ECMP-Rest bestehen. Basisschritte, Fluss und Advance behalten
ihre eigenen Regeln. Ein Retract reduziert den Düsendruck für die
Versatzfahrt. Der Vorhalt verändert die Ansteuerung bei wechselnder
Förderrate. Wie groß der jeweilige Effekt ist, hängt von Material,
Profil und Einstellung ab. 0,4 mm ist eine Testeingabe.

Bei der [einzelnen Abweichung am Ausblendende](https://github.com/Nibbels/Repetier-Firmware/blob/60c16d1eca19c3043942773b6e27ff15f11cfa28/research/task0032-ports/parallel/b/contour.md)
erklärt der Vorlauf der Schichtplanung die 35 statt 36 Flanken
der kurzen Testkontur. Alle Buchungen wurden bedient. Für diesen
kleinen Einzelunterschied allein war kein Umbau begründet.

### Nachtrag zum Ausblendende

[B hat die zeitliche Abweichung auf 20 mm Druckweg erweitert](https://github.com/Nibbels/Repetier-Firmware/blob/74ab37b2f35be59a2827a6b40acf970c02f08e28/research/task0032-ports/parallel/b/revised_span.md).
Diagnose auf Arduino #3001. Bei F150, Z2,25 und X65 bis X85
mit E1 im ebenen Tal ändert allein die frühe Planung der folgenden
Druckbahn auf Z2,50 den ECMP-Faktor für 279 der 280 Grundschritte.
Das Ergebnis sind 280 statt 293 E-Flanken. Der Vorhalt bleibt
bei diesem Profil null. Der Planer ersetzt das Schichtpaar, das
für die letzte Überlappung mit dem Ausblendbereich benötigt wird.
Der Unterschied wächst mit der noch ausstehenden Ablage auf
dieser Schicht. Die Trennung von Rückzug und Ablage behebt das
nicht. Für gleichmäßig steigende Schichten enthält der
[Schichtstand f37aed6b](#schichtstand-f37aed6b) die zusätzliche
Korrektur. H1 bleibt offen.

### Z-Hub über der zweiten Schicht

[B zeigt einen eigenen Auslöser](https://github.com/Nibbels/Repetier-Firmware/blob/6e6c18b4295d15415c0bfbf718a592f1f322c02e/research/task0032-ports/parallel/b/hop.md).
Bei reinem Wiedervorschub oben bestätigt der Planer die Hubhöhe
schon vor Ausführung des Rückzugs. Die erste Korrektur im Timer1
ändert daran nichts. [A hat den Effekt unterhalb eines Millimeters
verfolgt](https://github.com/Nibbels/Repetier-Firmware/blob/bbbf52e86004b43ee74d3a4cdaa1f857096a21a4/research/task0032-ports/parallel/a/STATUS.md#falsche-erste-schicht-nach-z-hub--1f6acee1).
Nach 0,2 und 0,4 mm mit Hub auf 0,6 mm gilt die Wiederaufnahme bei
0,4 mm fälschlich als neues Objekt. Bei Relief 16 verschiebt sich
das Ausblendfenster von 256…576 auf 512…832 Z-Schritte. Die lokale
Z-Korrektur ist im Tal −16 statt −3 Schritte und der Zuschlag
entfällt. Auch auf der nächsten Schicht unterscheiden sich die
Werte noch. Die Freigabe von Digit Flow nutzt dieselbe Grenze.

Damit liegt eine dauerhafte Fehlzuordnung vor. Für die Bestätigung
ist ebenfalls eine Bahn mit positiver E-Bewegung und X oder Y
erforderlich. Die vorgeschlagene Höhe bleibt bis zur Druckbahn oder
Rückkehr auf die bisherige Höhe offen. Echte XYZ-Ablage und ein
neuer Druck in geringerer Höhe bleiben erkennbar. Ein neuer
Regressionstest scheitert am bisherigen Planer. Die Korrektur ist mit dem [gespeicherten Übergang](#schichtstand-f37aed6b) integriert.

### Nachprüfung des Kandidaten

Im [Vergleich derselben vier G1](https://github.com/Nibbels/Repetier-Firmware/blob/a27e428065615cd06b26527f9e7b8aba818e9ded/research/task0032-ports/parallel/a/retract.py)
liefert das lokale X44-Diagnoseprogramm 280 Schritte in jeder
Richtung bei erneutem M400 und unveränderten 3.048 X-Pulsen je
Richtung. Am Ende sind ECMP-Rest, Vorhalt und Saldo null.
Der [Hosttest](../../tests/task0043-positive-demand.cpp) prüft
auch 20 Paare mit 0,4 und 1 mm in beiden Ortsrichtungen. Ein fast
voller Rest bleibt während der Paare erhalten und liefert erst auf
der nächsten Bahn wieder einen Zusatzschritt. Beide Zeitpläne des
gemischten Tests ergeben bei konstant 5 % ECMP und 1.750
ablagernden Grundschritten 87 Zusatzschritte, die 70 Schritte
Rückzug bleiben unverändert. Die beobachteten Flanken im Druckbild
sind unabhängig von der Prüfung der Buchungen zu bewerten.

**Nachweisstand.** Die [Push-Simulation #1957](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53155858540)
ist grün. Die [lokale Wiederholung](https://github.com/Nibbels/Repetier-Firmware/blob/a27e428065615cd06b26527f9e7b8aba818e9ded/research/task0032-ports/parallel/a/simulation.py)
stimmt mit beiden Berichten byteweise überein. [Arduino #3001](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53155858556)
und [Native #1437](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53155858572) scheiterten.
Zwei alte Quellprüfsummen blockierten die Nachschubprüfung und
damit den Bildvergleich. Der Test erlaubt für die betroffenen
Schritte bereits einen Zuschlag von null. Nach Prüfung des Modells
wurden [nur die Quellbindungen erneuert](https://github.com/Nibbels/Repetier-Firmware/commit/1f6acee1620b7bbcfa29eea233b76f39011e60a2).
Lokal bestanden 168 Folgen, 43.008 Fenster und drei Gegenprüfungen.
[Simulation #1958](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53157096185) ist grün,
[beide Berichte wurden reproduziert](https://github.com/Nibbels/Repetier-Firmware/blob/bbbf52e86004b43ee74d3a4cdaa1f857096a21a4/research/task0032-ports/parallel/a/simulation.py).
[Arduino #3002](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53157096159) und
[Native #1438](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53157096172) gehören zum
Zwischenstand vor der Änderung der Schichtbestätigung.
#1438 ist grün. #3002 scheiterte im verknüpften Z-Test an einer
alten Erwartung für negative E-Schritte. Die [unabhängige Prüfung](https://github.com/Nibbels/Repetier-Firmware/blob/74ab37b2f35be59a2827a6b40acf970c02f08e28/research/task0032-ports/parallel/b/deposition.md)
auf beiden erzeugten Bildern bestätigt für 32 Fälle einschließlich
Z/E ohne XY den unberührten ECMP-Rest außerhalb positiver XY-Ablage.
[137bd167](https://github.com/Nibbels/Repetier-Firmware/commit/137bd1678cc3a74fe0a9a078c19d10f6c8c6aee3)
korrigiert den Test und erhält die Prüfung des alten Verhaltens
für frühere Programme. Lokal bestehen die Ketten mit je 66 Profilen
auf allen vier Bildern. [Simulation #1959](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53159083546)
ist grün. [Neuer Vergleich](https://github.com/Nibbels/Repetier-Firmware/blob/b79f89ffa76799fa9b202b190acc60ce8564efbb/research/task0032-ports/parallel/a/simulation.py)
beider Berichte und der zugehörigen Eingaben bestanden.

**137bd167.** [Native #1439](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53159083509)
und Simulation #1959 haben bestanden. [Arduino #3003](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53159083604/job/164615294004)
besteht die vier Builds und die Z-Kette, scheitert jedoch in den
späteren gemeinsamen Läufen. [B](https://github.com/Nibbels/Repetier-Firmware/blob/2ff0f93e59b25cef3fe4a19fbdefe489e14b47d8/research/task0032-ports/parallel/b/equivalent.md)
reproduziert die RF1000-Eingabe Binary V2 mit vier E-Schritten.
[D](https://github.com/Nibbels/Repetier-Firmware/blob/4e2ac152105b7817fac6f7b65d67e753ab3566cf/research/task0032-ports/parallel/d/recheck.md)
bestätigt die Überlappung der ADS1100-Wandlung mit dem ersten
Statusbit bei +119 Takten. Die Dauer-RX-Prüfung kennt beide
Bitwerte, die reguläre Planerprüfung bisher nicht. Unabhängig
davon erreicht der vorbereitete M112 auf X44 die Rücksetzstelle
bei 1.724.239. Die Programmierung des EEPROM-Headers war bei
1.722.431 fertig, die Freigabe des TWI-Transfers steht noch aus.
[Die neue Prüfung auf 40a98a21](https://github.com/Nibbels/Repetier-Firmware/commit/40a98a217828e93f432119ed5cdaab15132be397)
fordert für die Überlappung beide Statuswerte und bei gleicher
TX-Zeit alle Kombinationen. Auf #3003 liefern die beiden
Statuswerte in beiden OCR-Fällen dasselbe Ergebnis. Der
[EEPROM-Vergleich](https://github.com/Nibbels/Repetier-Firmware/blob/9ba1fcd3ffa4f0ec5063ce81da873b265f6b9774/research/task0032-ports/parallel/d/powered_cut.md)
behält die frühere Eingabe bei 107 ms. Der zusätzliche Lauf bei
106 ms muss den noch laufenden Schreibvorgang treffen. Beim M112
auf #3003 liegt der Eintritt 14.317 Takte vor bzw. 1.808 danach.
Die Auswertung erfasst den gesamten EEPROM, die alte RAM-Sicht und
das noch ausstehende Ende des letzten NACK. [Simulation #1960](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53163575427)
ist auf dem neuen Prüfstand grün. Die [lokale Wiederholung](https://github.com/Nibbels/Repetier-Firmware/blob/28b727665bb8f538be793b40cf8d47acb118437f/research/task0032-ports/parallel/a/simulation.py)
liefert beide Berichte unverändert.

[Arduino #3004](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53163575346/job/164629419486)
schließt die drei anderen Boards in der E-Dienst-Matrix ab. RF2000
erreicht die ADS-Grenze im **ASCII-G1 ohne E** bei 2.079.851 + 149.
[Native #1440](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53163575423)
ist grün. [25b4c05f](https://github.com/Nibbels/Repetier-Firmware/commit/25b4c05f56cc565847e700b24ff268916e51787f)
bindet die beiden Sensorzustände für alle drei G1-Gruppen an
dieselbe kontrollierte Überlappung. Das strenge OCR-Verhalten ohne
E bleibt erhalten. [Lokal auf #3004](https://github.com/Nibbels/Repetier-Firmware/blob/8a99d3a2df6b174102f48d1f848743c3a69d37e3/research/task0032-ports/parallel/a/STATUS.md)
ergeben beide Zweige 21.777 eigene Takte und 214 übernommene Bytes.
[Simulation #1961](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53168132663)
ist grün und beide Berichte sind reproduziert.
[Arduino #3005](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53168132626)
und [Native #1441](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53168132608)
sind ebenfalls grün. Die vier Arduino-ELF sind identisch mit
#3004, das native X44-ELF mit #1440. Der geänderte Prüfer
deckt die zuvor fehlende ADS-Kombination ab.

Für den Schichtwechsel bestehen [zwei durchgehende Versuche](https://github.com/Nibbels/Repetier-Firmware/blob/bdf566d7ee78750bfc57154b1acae820c28072fb/research/task0032-ports/parallel/a/periodic_crossing.md)
auf dem lokalen X44-Piloten mit gespeichertem Übergang. Der frühe
Fall benutzt das Hotend, der verzögerte zusätzlich das Bett und
keinen M400 im Messabschnitt. Der Regler setzt die Quote nach 11
bzw. 2 der 320 Z-Schritte auf null. In beiden Fällen zuvor 293 E
netto, danach noch über 100 ms bis zum ersten Auftrag für E auf der
Folgebahn. Der unveränderte früheste Start trifft vor der Messung
einen ungeklärten Timer0-Gleichstand. Kein allgemeiner Nachweis
für kurze Hübe, absteigende Objekte oder andere Zeitlagen.

Das erste Prüfprogramm für die [neuen Beobachtungsstellen](https://github.com/Nibbels/Repetier-Firmware/blob/a27e428065615cd06b26527f9e7b8aba818e9ded/research/task0032-ports/parallel/a/contour_sites.md)
verschiebt den zweiten E-Beobachter im lokalen X44-Programm um
vier Bytes. Hinter der Normalisierung steht eine andere Verzweigung
am Timer0-Aufruf. Die alten Schranken und Messungen sind nur Vergleiche.

### Einordnung der 0044-Diagonale

Auf den [beiden X44-Vergleichsprogrammen](https://github.com/Nibbels/Repetier-Firmware/blob/a27e428065615cd06b26527f9e7b8aba818e9ded/research/task0032-ports/parallel/a/diagonal.md)
von c48c392c liefern 1.000 Befehle mit den historischen 256
E-Schritten/mm bei L0, L20 und L30 je 512 E-Schritte netto.
Die 17 Rückpulse bei L30 stammen aus Änderungen des Vorhalts.
Die zwölf inneren Rückpulse verteilen sich auf sechs Segmentpaare,
fünf entstehen am Ende. Bei L20 entstehen nur drei am Ende.
Die modellierten Fahrten enden ohne offene Buchung. Das sind keine
Rückzugsbefehle des Slicers und kein Grund zur Änderung des
Advance-Werts. Das Modell hat keinen Draht oder Heizbetrieb.

## Gemeinsame Zeitachse auf c48c392c

[Die erste Wiederaufnahme ab Ruhe](https://github.com/Nibbels/Repetier-Firmware/blob/23e8245fa8c46a18051fd766ed17b8d5e551c3ac/research/task0032-ports/parallel/a/restart_slot.md)
verbindet die erste zulässige E-Buchung mit der frühesten letzten
XY-Flanke und den V1-Fenstern. Im untersuchten Fenster mit erledigtem
Altauftrag kann der TX-Pfad nach dem Z-Test bei leerem Eintrag keinen
neuen E-Puls aus dem ersten XY-G1 antreffen.
[Beim vorbereiteten Verlustpfad](https://github.com/Nibbels/Repetier-Firmware/blob/8fad04166ff51989688b6a107baed7722fd11dcb/research/task0032-ports/parallel/c/windows_tail.md)
würde bei lückenloser Ankunft das Vorgängerbyte den ersten TX
verdrängen. Für einen Paketbeginn nach einer Pause gilt das nicht.
[Die aktive erste Buchung](https://github.com/Nibbels/Repetier-Firmware/blob/00c60dbcfb2beb40cbfc0b673d620efae7b2a663/research/task0032-ports/parallel/d/first_e_arm.md)
braucht eigene Bedingungen an Timer1, Restzeit und Heizdienst.
Die gemeinsame Vorgeschichte bei schon laufender Bewegung und die
Folgedienste bleiben offen. Nach der Pfadänderung sind die
Zeitgrenzen an den neuen Programmen zu prüfen.

### Zeitlage von N59 vor und nach dem Leerlauf

[C vergleicht zwei N58-Starts auf beiden Bauwegen](https://github.com/Nibbels/Repetier-Firmware/blob/0aaa5d15ac05b2a8bbeaebefc5b02f2e609b5c9a/research/task0032-ports/parallel/c/refill.md).
Die Rohspuren stimmen zwischen #3000 und #1436 je Start überein.
Bei 146.001.721 endet N59 schon 8.473 Takte vor der Entleerung
bei 146.026.834. Dennoch beginnt die Verarbeitung von N59 erst
nachher. N58 belegt noch die Befehls-FIFO. Für N60 und N61 sind
die Vorgänger bereits geschützt. Rechtzeitig auf dem Draht allein
genügt daher nicht. Bei 144.000.000 sehen beide Prüfungen von N59
drei belegte Plätze und der Anschluss gelingt. Beide Fahrten
enden mit 842 E-Schritten netto. Die elf kurzen Nachprüfungen
auf Native begrenzen die beobachteten Übergänge. Ein unerklärter
Halt trotz rechtzeitig bestandener Paarprüfung liegt hier nicht vor.

Im späteren Fall folgt der letzte E-Rückschritt 413 Takte **vor**
der veränderten Entleerung. Schon 32 Bytes liegen ungelesen im
RX-Ring. Beim Leerstand ist Z ausgeglichen.
Die [vorbereitete Überlast bei frühem COMPB](https://github.com/Nibbels/Repetier-Firmware/blob/482af25c9bf24956d4f9a8da8dedef92b14dbb84/research/task0032-ports/parallel/d/early_current.md)
erreicht unter anderen Bedingungen bis 1.341 Takte ab Byteende.
Sie setzt ein noch wartendes Z und eine bestimmte Timerphase
voraus. Der Drahtbeginn allein belegt diese Kombination nicht.

[Von A geprüfte variable erste Byteenden](https://github.com/Nibbels/Repetier-Firmware/blob/4d246f50831f7c1d623325a18ee8e262fc15ed16/research/task0032-ports/parallel/a/restart.md)
umfassen 64.027.058 Lagen auf #3000. In 68.611 davon ist das
zweite Byte beim Lesen des ersten bereits eingetroffen. Bei der
zweiten Entnahme beträgt sein höchstes Alter 548 Takte. Bis zur
ersten Lücke im Empfänger folgt kein drittes belegtes Byte.
[Die Z-Uhr nach dem Leerstand](https://github.com/Nibbels/Repetier-Firmware/blob/4d246f50831f7c1d623325a18ee8e262fc15ed16/research/task0032-ports/parallel/a/quiet.md)
schließt bei 37.046.247 von 37.400.151 Lagen nach Entleerung eine
alte Taktsperre allein aus. Die nächste bewachte Flanke oder eine
andere Vorgeschichte braucht eine neue Rechnung. Diese Zahlen sind
getrennte bedingte Nachweise. Für die spätere Reglerphase bleibt die
Entwicklung nach der ersten Lücke zu prüfen.

[Für die Zeitverschiebung des konkreten COMPB-Falls](https://github.com/Nibbels/Repetier-Firmware/blob/8d327241e9088cc62f774a61786082752bb343c5/research/task0032-ports/parallel/a/grant_prefix.md)
müssten der Regler und die erste Auswahl von Timer1 bereits vor
N58 genau 1.244 Takte auseinanderliegen. Von den 20 passenden
Regleraufrufen in pause auf #3000 erreicht keiner diesen Abstand.
Die kleinste Abweichung ist 41 Takte. Das schließt diese Übertragung
des vorbereiteten Falls auf das Pausenfenster aus. Andere relative
Phasen bleiben offen.

### Verknüpfung der Übergaben auf den Folgeständen

[D schließt auf 1f6acee1 und 137bd167 eine weitere Kombination aus](https://github.com/Nibbels/Repetier-Firmware/blob/9ba1fcd3ffa4f0ec5063ce81da873b265f6b9774/research/task0032-ports/parallel/d/grant_prior.md).
Der betrachtete Reglerweg benötigt 6.698 eigene Vordergrundtakte.
Bei regulärem Leerlauf, Startperiode höchstens 3.000 und den
dortigen Interruptgrenzen muss Timer1 zum zweiten Mal spätestens
nach 6.619 Vordergrundtakten gewählt worden sein. Die verbleibenden
79 Takte setzen seine Rückkehr voraus. Damit reicht bei 16
ausstehenden Byteenden ohne weitere Drahtpause in keiner der
640 ersten Phasen die Restmenge für den vorbereiteten Verlust.
Offener RX, andere Pausen und neuer ACK-Kredit bleiben getrennt.

[Die beiden E-Endlagen von B](https://github.com/Nibbels/Repetier-Firmware/blob/d9390045f541f077a711130020d97b95c3238bcf/research/task0032-ports/parallel/b/STATUS.md)
und [die Grenzen von D](https://github.com/Nibbels/Repetier-Firmware/blob/9ba1fcd3ffa4f0ec5063ce81da873b265f6b9774/research/task0032-ports/parallel/d/old_e.md)
erfordern bei einem Richtungswechsel eine eigene Betrachtung.
Die Frist für anhaltenden Bedarf gilt nicht für einen einzeln
gehaltenen Gegenpuls. Bei einer frühen Ankunft sind DIR, Restzeit,
Saldo, alter Vergleich und erster neuer Bedarf im Moment der
TX-Auswahl mit genau der FIFO- und Planerfolge von C zu prüfen.
Die spätere Entleerung von N59 oben liefert dafür keinen Beleg.

[Für einen inneren X-Schritt auf 1f6acee1](https://github.com/Nibbels/Repetier-Firmware/blob/ea5398f46936458ea911b8b888ac61f09df1f9c7/research/task0032-ports/parallel/d/x_wire.md)
hat A die Mindestkosten von D an #3002 und #1438 wiederholt.
Vom Timer1-Eintritt über die TCNT0-Probe und die X-Flanke bis
zur offenen Grenze vor TX vergehen mindestens 932 Takte mit
Grundbuchung, 1.008 mit ECMP-Zusatz und 901 mit Vorhalt.
Mit 6.698 eigenen Reglertakten, anfangs 16 Restenden, intaktem
B-Raster, gesundem RX-Verlauf und erster Phase samt Zusatzpausen
bis 809 bleiben bei TX höchstens zwei Enden. [D begrenzt dann
die Zeit bis zur ersten Empfangslücke](https://github.com/Nibbels/Repetier-Firmware/blob/ea5398f46936458ea911b8b888ac61f09df1f9c7/research/task0032-ports/parallel/d/x_gap.md)
unter den dortigen Zusatzbedingungen auf 3.085 Takte. Entscheidend
sind zwei freie Hardwareplätze und bis dahin kein weiteres Ende aus
neuer Sendefreigabe. Die Zahl 16 ist eine Voraussetzung. Sie ist
aus der realen Vorbelegung und den Quittungen zu prüfen.

[Beim Schichtpiloten](https://github.com/Nibbels/Repetier-Firmware/blob/645b711c8a9611f40b77da54c7342049ee589523/research/task0032-ports/parallel/a/reloc_grant.md) erreicht nur
aligned zwischen N58 und N59 den Regler. Beim Eintritt stehen
vier Enden aus. Sie sind nach 1.959 Takten eingetroffen. Bereits
die eigene Arbeit vor der ersten Heiz-CLI verbraucht 6.704 Takte.
Das nächste Paket N64 beginnt erst nach ACK59. Damit entfällt
die vorbereitete Überlagerung hier unabhängig von der Wahl des
letzten Timer1-Weges. Die bedingte Rechnung auf 1f6acee1 wird
dabei nicht auf das neue Programm übertragen.

## Ergebnis für den Solo-Referenzdruck

Für die sechs geprüften V1-Fahrten ist die Auswertung abgeschlossen.
[Arduino #3000 und Native #1436](Task0032-solo-audit.md#h3--sechs-druckverläufe-auf-beiden-bauwegen)
liefern im AVR-Modell je Fahrt dieselbe Rohspur. Über 16 Schichten
stimmen die 64 Ecken und die [E-Bilanz](#e-dienst-bis-m400-in-allen-sechs-fahrten)
je Fahrt. Die Wiederholung nach Prüfsummenfehler gelingt während der
Extrusion. Bei beiden Pausen vor N58 und in den [zwei Verlustfällen](#verlust-eines-ganzen-sendefensters)
war die Bewegung schon leer, bevor das erste neue Bit eintraf.
Für diese Befunde ist keine Firmwareänderung erforderlich.

Von N15 bis vor N230 bleiben dem Hauptprogramm in jedem gleitenden
Fenster von 16.384 Takten mindestens 801 Takte. Seine längste
Unterbrechung dauert 5.298 Takte, einschließlich verschachtelter
Interrupts. Zwischen globalen Interrupt-Auswahlmöglichkeiten liegen
höchstens 674 Takte. Ab Start dauert es vom Byteende bis zum Lesen
höchstens 820 Takte und vom Timer0-Überlauf bis zur Quittung höchstens
896 Takte. Die jeweiligen Grenzen sind 1.280 und 16.384 Takte.
Die [Rechnung für einen veränderten Empfangsbeginn](https://github.com/Nibbels/Repetier-Firmware/blob/082b2cca541ef3ad2134d46c874d6a28b3bd31d8/research/task0032-ports/joint/solo_native_contours.md)
gilt für das erste neue Byte bei freiem Empfänger.

Für die gemeinsame Abnahme fehlen vor allem Grenzen für andere
Mischfahrten und für gleichzeitigen Empfang, Heizfreigabe und
E-Dienst bei ausstehender Z-Korrektur. Die [nächsten Entscheidungen](#nächste-entscheidungen)
richten sich nach diesen Lücken. Zusätzliche Wiederholungen derselben
Kontur sind erst bei geändertem Programm oder neuem Befund sinnvoll.

## Maßstab für den Solo-Abschluss

**Vorgabe vom 31.12.2026.** Entscheidend ist, ob der RF2000 mit
einem Hotend am Repetier-Server unter realistischen Bedingungen
zuverlässig druckt. Es gibt **keine Mindestdatenrate**. 20.000 B/s
war eine diagnostische Last und ist kein Abnahmewert. Die bisherige
Community-Firmware dient als Praxisvergleich. Für den neuen Stand
bleiben die eigenen Brems-, Zeit- und Schutzgrenzen maßgeblich.

### Bewegung und Maßhaltigkeit

* **Geschwindigkeit erklären, Optimierung zurückstellen.** Je Profil
  Soll, erreichte Geschwindigkeit und Ursache der Begrenzung angeben.
  Bei 98 mm/s Soll erreichen Arduino #3000 und Native #1436 mit
  Extrusion im mittleren Teil der [80-mm-Fahrt](https://github.com/Nibbels/Repetier-Firmware/blob/1d46370b13dab51454a8eb7fe5d01e128ef60f9d/research/task0032-ports/joint/solo_speed_pair.md)
  jeweils **58,46 mm/s** im AVR-Modell. Timer1 benötigt dort allein
  12.627.262 Takte bei einer Periodensumme von 10.923.680. Der
  Queuepfad setzt den nächsten Termin ausgehend von der aktuellen
  Flanke. 82,81 % der Mehrzeit gegenüber der Periodensumme entfallen
  auf die eigene Arbeit von Timer1 zwischen Auswahl und nächster
  X-Flanke. Im Ausschnitt läuft kein Empfangsinterrupt.
  Bei der [20-mm-Fahrt](Task0032-solo-profile.md#vollständige-beschleunigung-und-bremsung)
  sind es 58,45 mm/s. Bereits Timer1 allein braucht dort in der
  Konstantfahrt 2.565.477 Takte bei 2.219.040 verfügbaren Solltakten.
  Daraus folgt keine allgemeine Höchstgeschwindigkeit des Druckers.
  Die bestehende Schrittausführung bleibt für den Abschluss die Referenz.
* **Bei einem Halt zählt die letzte sichere Planungsentscheidung.**
  Ohne rechtzeitig nutzbare Fortsetzung darf die Bewegung bis zum
  Stillstand abbremsen. Für Durchfahrt braucht der Planer einen
  geprüften Folgeauftrag, solange er den Anschluss noch ändern darf.
  UART-Bytes oder ein quittierter, noch ungeplanter G1 reichen dafür
  nicht. Der [Planer](../../Repetier/MotionPlanner.cpp) prüft den
  Anschluss vor Veröffentlichung des neuen Eintrags zweimal. Eine
  zusätzliche Vorhersage aus dem UART-Füllstand ist nicht beauftragt.
* **Die beiden Halte bei 275 ms getrennt vom Leerlauf bewerten.**
  Bei N238 und N239 fiel die Belegung von drei auf zwei. Damit
  gehörte der Vorgänger bereits zum geschützten Teil der Queue.
  [Bis zur ersten Prüfung](https://github.com/Nibbels/Repetier-Firmware/blob/10a5126835c2d792382c24f4e9667039332c440e/research/task0032-ports/solo_dual_cost.md)
  fehlten 6.430 bzw. 6.489 Takte des Hauptprogramms. Das erklärt den
  Halt im aktuellen Verfahren. Ob ein anderes Verfahren durchfahren
  könnte, bleibt offen. Bei 500 ms war die [Queue leer](Task0032-auto.md#vier-eingänge-ab-n238).
  Untersuchen, wenn trotz rechtzeitig planbarer Fortsetzung ein
  unerklärter Halt auftritt, die Bremsreserve fehlt oder der
  Wiederanlauf die Bahn oder Extrusion verändert.
* **Über viele Schichten vergleichen.** Eine wiederholte geschlossene
  Kontur mit kurzen Segmenten und Richtungswechseln bei stetigem und
  unterbrochenem Nachschub prüfen. An denselben Ecken je Schicht
  Sollposition und ausgegebene, vorzeichenrichtige X/Y/Z-Schritte
  vergleichen. Z-Schichthöhe und BedMesh getrennt bilanzieren.
  Für E Grundmenge, Vorhalt und Rest nach Entleerung trennen.
  Auf wachsenden Versatz und wiederkehrende lokale Verformung prüfen.
  Ein korrekter Endpunkt allein kann gegenläufige Fehler verdecken.
  [32 Modellfahrten mit korrekten Summen](Task0032-solo-groups.md#beide-übergänge-bis-zum-druckende)
  sind ein Ausgangspunkt. Mechanische Schrittverluste und reale
  Bauteilmaße bleiben der späteren Geräteprüfung vorbehalten.

### Repetier-Server und Empfang

Der [Abgleich mit Repetier-Server 1.4.18](Task0032-server-host.md#rf2000-x44-mit-einem-hotend-am-31122026)
am virtuellen Anschluss ist für das X44-Testprofil erfolgt. Der Server
sendete die 209 G1 der Kontur als Binary V1. Mit Ping-Pong blieb
bei fehlender Quittung N48 ein Befehl offen, bei gepuffertem Senden
im kurzen Versuch fünf mit 95 Byte. Nach längerer Wartezeit
kam M105 als sechster Befehl dazu, zusammen 102 Byte. Eine Meldung `busy: processing` gab dabei keinen
zusätzlichen Platz frei. Nach Anforderung kamen 64 Nullbytes und
N48 bis N52 bytegleich erneut. Einen zusätzlichen Mechanismus zur
Meldung der freien Bewegungsplätze brauchen diese Fälle nicht.

In den [drei AVR-Fahrten](Task0032-server-host.md#ausführung-der-drei-befehlsfolgen-auf-2995)
blieb die Queue bis zum Ende belegt. Mit Einzelquittung, gepuffert
und nach einem Fletcher-Fehler an N48 stimmten alle 192 Ecken und
die E-Endbilanzen. Die Wiederholung endete noch während der Anfahrt.
Die 16 Schichten ergaben jeweils rund 16,83 mm/s im Mittel.
Erst die Installation am Gerät kann zeigen, welche Einstellungen
und USB-Laufzeiten dort tatsächlich gelten.

* Bei regulären G1 gibt das vollständige `ok` im Hostmodell
  Sendekredit zurück. Sind beide Befehlsplätze belegt, nimmt die
  Firmware keinen weiteren regulären G1 an. Bereits freigegebene
  Bytes können noch eintreffen. Das [V2-Modell](Task0032-ack-phase.md#640-verschiedene-empfangsverzögerungen)
  erlaubt bei 127 Byte fünf offene Pakete zu 22 Byte.
  [`busy: processing` und `wait`](../../Repetier/GCodeInput.cpp)
  melden laufende Arbeit bzw. helfen nach Empfangsruhe bei leerem
  Befehlspuffer. Die [Prüfung mit voller Queue](Task0032-print-flow.md#volle-queue-empfang-und-wiederholung)
  deckt Rückstau und die Reihenfolge der Antworten bereits ab.
  Am 01.01. bestand der [lokale Protokolltest](../../tests/serial-protocol.py)
  auf `c56201a0` erneut. Bei belegten Puffern und beschädigter N3
  verlangte die Firmware die Wiederholung. N1 bis N7 wurden jeweils
  einmal übergeben. Im getrennten Überlauffall stoppte sie.
* [Binär](../../Repetier/BinaryFrame.h) gilt Fletcher-16, für
  [ASCII mit Prüfsumme](../../Repetier/ResendEnvelope.h) XOR.
  Bei eindeutig zuordenbaren Fehlern im etablierten nummerierten
  Strom gibt es [höchstens drei Nachforderungen](../../Repetier/ResendPolicy.h).
  Bei UART-Überlauf, Verlust im Empfangsring, unklarer Zuordnung
  oder ausgeschöpften Versuchen bleibt der [Transportstopp](../../docs/communication.md)
  erforderlich.

### Entscheidung zur Wiederholung am Formatwechsel

Die [Modusbindung](../../docs/communication.md) bleibt erhalten.
Für eine automatische Wiederholung müssen das etablierte Format,
die Nummer und die Prüfsumme passen. Ein Formatwechsel im gesunden
Strom bleibt zulässig. Geht genau der Befehl verloren, der das Format
wechselt, lässt sich sein Format aus der Lücke nicht feststellen.
Eine Reparatur über diesen Wechsel hinweg wird nicht vorausgesetzt.
Die letzte gültige Nummer darf dabei nicht vorgezogen werden.

* [C auf 0aaa5d15](https://github.com/Nibbels/Repetier-Firmware/blob/0aaa5d15ac05b2a8bbeaebefc5b02f2e609b5c9a/research/task0032-ports/parallel/c/STATUS.md) prüft die gepufferte
  V1-Folge. Fehlt das nummerierte ASCII-M400 N229 zwischen zwei
  V1-Befehlen, werden drei Anforderungen gesendet. Auch das korrekte
  ASCII-Original nach 64 Nullbytes beendet die binäre Wiederholung
  nicht. Bei ausgeschöpftem Antwortbudget folgt Transportstopp.
  Alle 218 unmittelbar wiederholten Duplikate bleiben ohne Zweitannahme.
* [A mit der kurzen V2-Folge](https://github.com/Nibbels/Repetier-Firmware/blob/5b426a409e402879260aa2f01b21bfec7d02f0ca/research/task0032-ports/parallel/a/reloc_v2.md) prüft dasselbe
  Problem an N271 getrennt vom AVR-Zeitversuch. Die sechs einzelnen
  Eingriffe an N270 bis N272 werden im einheitlichen V2-Strom
  repariert. Mit ASCII-N271 bleiben vier Fälle ohne sichere Zuordnung.
  Bei fehlender N271 endet die dritte Wiederholung erfolglos.
  Nur die falsche Prüfsumme an N270 ist dann reparierbar.

Die 14 V2-Quellfälle einschließlich der zwei gesunden Folgen sind
kontrollierte Empfängereingaben. Ob der reale Server bei einer
solchen Störung dieselben Wiederholungen sendet, bleibt offen.

### Verlust eines ganzen Sendefensters

Beim [Serverversuch mit längerer Pause](Task0032-server-host.md#was-ok-busy-und-wait-beim-wiederanlauf-bewirken)
bewirkte `busy: processing` keinen Nachschub. Nach dem zweiten
`wait` trafen in beiden gepufferten Fällen weitere Befehle ein.
Das [AVR-Modell auf #3000](https://github.com/Nibbels/Repetier-Firmware/blob/b6981084a948d17048b49cc4fbddb12b29f57c7f/research/task0032-ports/joint/solo_window.md)
zeigt den Unterschied zwischen verlorenen Antworten und verlorenen
Befehlen. Beim ersten `wait` waren noch neun bzw. fünf Bewegungsplätze
belegt. Die Queue lief jeweils einmal leer. Bis zum nächsten Startbit
fehlten dann noch 826 bzw. 864 ms. Ein Blick in den UART hätte den
Halt nicht verhindert.

Bei verlorenen Antworten geht es mit N54 weiter. Fehlen N48 bis
N53, fordert die Firmware N48 nach und verwirft die vorzeitig
eingetroffenen N54 bis N59. Die Wiederholung kommt vollständig an.
In beiden Fällen folgen 218 nummerierte Quittungen von N15 bis N232
und jeder angenommene Befehl kommt einmal zur Ausführung. Alle 64
Ecken je Fahrt stimmen. In Schicht drei gibt es zwei bzw. vier
zusätzliche E-Schritte in jede Richtung. Netto bleiben 54. Alle
übrigen Schichten stimmen einzeln in beiden Richtungen überein.
Mit dem Halt sinkt das XY-Mittel von rund 16,83 auf 14,46 bzw.
14,31 mm/s. Die weiteren USB- und Gerätefragen bleiben unverändert.

Im [Empfängerquelltest](Task0032-server-host.md#wenn-beide-sendefolgen-zusammen-ankommen)
passen auch beide nur verspätet eintreffenden Folgen zusammen in den
Ring (200 von 255 Byte). Bei echter Lücke passen die verbliebenen
Altbytes und der Wiederholungsanfang ebenfalls hinein (höchstens 174).
Damit ist die Speicherfrage für diese Fenster geklärt. Bei der
Nachforderung sind noch 70 Eingangsbytes unterwegs. Die beobachtete
Lage der Sendeinterrupts reicht für diese Fahrt. Die [Bedingungen
bei verschobener Zeitlage](https://github.com/Nibbels/Repetier-Firmware/blob/69a0be95943fc2b0d9e592fbd7841ddc62770be0/research/task0032-ports/joint/solo_restart_six.md)
bleiben davon getrennt.

### Gepufferte Kontur mit Hotend und Bett

Der [gemeinsame Modelllauf](https://github.com/Nibbels/Repetier-Firmware/blob/bea13cb4ff6a5573065188d6da748b9e86aa741e/research/task0032-ports/joint/solo_heated.md)
auf #2995 verwendet dieselben 209 G1 und vier M105 wie die
gepufferte V1-Folge. Der Vorlauf fordert auch Bettheizung an.
Zum Schluss werden beide Ziele zurückgenommen. Die Temperaturen
sind feste Modelleingänge. Alle 3.980 Auftragsbytes kamen bei
gemeinsamer Freigabe an, davon 3.918 bei beiden Ausgängen HIGH.
Das größte Lesealter lag bei 719 Takten. Alle vier M105 erhielten
Temperaturdaten. 16,83 mm/s im Mittel, alle 64 Ecken korrekt,
keine Zwischenentleerung und keine offene Extrusion nach M400.

**Was der Versuch für den kritischen Empfangsfall zeigt.** Beim
Reglereintritt war einmal ein Byte im Software-Sendering, sonst
keines. Bei allen 124 positiven Heizaufrufen war er leer. Viermal
war dort der E-Interrupt freigegeben, jedes Mal bei voller
Bewegungsqueue. Von 754 Sendeinterrupts in Timer1 traf keiner
die vorbereitete Stelle. Damit fehlt in diesem Lauf schon die
Voraussetzung für den [vorbereiteten Verlust](https://github.com/Nibbels/Repetier-Firmware/blob/bea13cb4ff6a5573065188d6da748b9e86aa741e/research/task0032-ports/joint/wait_powered.md).
Die Werte begrenzen andere Zeitlagen nicht.

### Prüfsummenfehler während der Extrusion und echte Sendepause

Die [vier Fahrten mit Heizlast](https://github.com/Nibbels/Repetier-Firmware/blob/eed23dd6bceca8ceb4a8e1ff927a1cea14de9f16/research/task0032-ports/joint/solo_focus.md)
grenzen eine Wiederholung mitten im Druck vom fehlenden Nachschub ab.
Der [direkte Vergleich auf Arduino #3000](https://github.com/Nibbels/Repetier-Firmware/blob/0d5d078fa4ece4b4f5ac43b280c34d5fa8879577/research/task0032-ports/joint/solo_focus_pair.md)
liefert für alle vier Fahrten bytegleiche Rohdaten zu #2995, vom
Start bis nach der letzten Antwort. Das Hostmodell folgt dem am
virtuellen Serveranschluss beobachteten Fenster. Der [gesonderte
native Lauf](Task0032-solo-audit.md#h3--sechs-druckverläufe-auf-beiden-bauwegen)
bestätigt die vier Verläufe. Die eigene USB-Strecke bleibt offen.

* Nach dem beschädigten N91 fordert die Firmware N91 erneut an.
  Während der 120,087 ms bis zum Ende des wiederholten N95 laufen
  Bewegung und Extrusion weiter. Jede der fünf Entnahmen lässt 39
  Plätze belegt. Von den 79 verglichenen Abschnitten dauert keiner
  mehr als 0,108 ms länger als in der ungestörten Fahrt.
* Bei zwei Sekunden Pause vor N58 kommt `wait` noch mit zwölf
  Bewegungsplätzen. Beim Leerstand fehlen bis zum ersten Bit des
  nächsten Pakets weitere 647,080 ms. Auch beim gezielten Wiederanlauf
  nahe dem Regleraufruf fehlen dort noch 625,706 ms. Ein Blick in den
  UART hätte in beiden Fällen nichts geändert. In allen vier Fahrten
  stimmen die 64 Ecken, die E-Endbilanz und alle 218 Quittungen.
* Bei 498 positiven Heizfreigaben im Auftrag ist UDRIE0 aus, darunter
  28 bei leerer Bewegung. In 26 dieser Fälle reicht unter den
  [Voraussetzungen für neun Plätze](https://github.com/Nibbels/Repetier-Firmware/blob/15887bbcb447e898caff0f58c2039c9333d0b0f3/research/task0032-ports/joint/solo_txturn.md)
  schon der Weg ab der letzten Ausgabe. Zweimal gab es bei Leerstand
  eine neue Ausgabe. Die Temperaturregelung begann mit 17 Bytes im
  Ring. Der letzte Sendeinterrupt endete 1.617 Takte vor der ersten
  Heizfreigabe. Andere Zeitlagen bleiben offen.

Die [Zeitzerlegung](https://github.com/Nibbels/Repetier-Firmware/blob/eed23dd6bceca8ceb4a8e1ff927a1cea14de9f16/research/task0032-ports/joint/solo_focus_cpu.md)
findet je 16.384 Takten mindestens 801 Takte außerhalb der Interrupts
von N15 bis vor N230. Die längste Unterbrechung des Hauptprogramms
umfasst 5.295 Takte, davon 903 verschachtelt. Der Timer0-Überlauf ist
ab Start in höchstens 893 Takten quittiert. Diese Messung gilt für
die vier Fahrten und begrenzt keine anderen Ankunftsfolgen.

### Welche Pause vor N58 abgedeckt ist

Ab freiem Empfänger und gleichem Vorlauf bis N57 ist das
[erste Byte von N58](https://github.com/Nibbels/Repetier-Firmware/blob/bf2e5524811e11f322d5521bd79e394c8bf14aba/research/task0032-ports/joint/solo_focus_admit.md)
für alle 32.000.001 Startzeiten von null bis zwei Sekunden zusätzlicher
Pause auf Arduino #3000 spätestens 1.070 Takte nach Byteende gelesen.
Die 5.295 Takte ohne Hauptprogramm sind keine gleich lange RX-Sperre.
Für das nächste Byte kann der neue Interrupt den Ablauf schon ändern.

Für die [17 Bytes beim Wiederanlauf](https://github.com/Nibbels/Repetier-Firmware/blob/c1f8fae0bfe287185a1d19f696c4010744379ec4/research/task0032-ports/joint/solo_restart_gate.md)
reicht eine zweite, unabhängige Bedingung. Bei fünf offenen Befehlen,
lückenlosem Empfang bis N63 spätestens 9.770 Takte ab Reglereintritt
und später Veröffentlichung von `ok 59` bleiben im geprüften Timer1-Weg
höchstens zwei neue Byteenden ab der kritischen TX-Auswahl. Dafür
genügen beim angegebenen COMPB-Raster 6.497 eigene Takte bis zur
ersten Heizfreigabe. Gemessen wurden 6.698. Der vorbereitete Verlust
braucht drei Byteenden. Ein sechster offener Befehl oder frühere
Quittung kann diese Rechnung verändern.

### Letzter E-Schritt bei verschobener Ankunft

Für beide Pausen vor N58 und beide Verluste ab N48 gilt auf
Arduino #3000 dieselbe [Grenze für den Wiederanlauf](https://github.com/Nibbels/Repetier-Firmware/blob/da1be9862c0d32691a700fae8f18ca82482cea24/research/task0032-ports/joint/solo_restart_idle.md).
Beim Leerstand fehlt ein Rückschritt. Nach höchstens 471 Takten
ist sein Interrupt beendet. Das früheste Byteende
bei einem Sendebeginn genau zum Leerstand liegt bei 640 Takten.
Selbst ein Start 168 Takte davor lässt noch einen Takt Abstand.
Vorausgesetzt sind der unveränderte Vorlauf, ein freier Empfänger
und ein Start spätestens zum ursprünglichen Zeitpunkt.

Bis zur neuen Bewegung bleiben im regulären Leerlauf E-Saldo und
Vorhalt null. Es kann nur noch ein leerer E-Dienst folgen. Damit
entfällt der frühe E-Puls aus dem vorbereiteten Verlustfall an der
Heizfreigabe. Bei der untersuchten TX-Auswahl und freier Heizprobe
genügen bis zur ersten Lesung bedingt **1.143 Takte mit ausgeglichenem
Z** oder **1.251 mit offenem Z**. Im zweiten Fall reichen TCNT1
bis 1.609 und Z-Zeitbasis plus TCNT1 bis 4.611. Die jeweiligen
Timerbedingungen gelten bis zur ersten Empfangslücke. In den
vier Fahrten war Z beim Leerstand ausgeglichen. Der zweite Wert
beschreibt die zusätzliche Rechnung bei ausstehender Korrektur.

### Abgleich mit dem früheren Serverprofil

Der damalige Server lieferte G1 mit X, E und F als Binary V1.
Im Versuchsprofil mit sechs offenen Befehlen passen 6 × 19 = 114
Byte ins 127-Byte-Fenster. Die ursprüngliche Konturprüfung verwendet
Binary V2 mit 5 × 22 = 110 Byte je vollem Fenster aus Druckzügen. Die [lokale
Erweiterung der Empfängerprüfung](https://github.com/Nibbels/Repetier-Firmware/blob/b4c784df738ea967fb73cc3cd65e94ab0a2ade12/research/task0032-ports/joint/solo_server_window.md)
bestätigt für sechs offene V1-Befehle den Rückstau bei voller Queue.
Nach beschädigter N3 passten 64 Nullbytes und die sechs Originale
gemeinsam in den Empfangsring. N1 bis N8 wurden in Reihenfolge
je einmal übergeben. Die Zeitwerte der V2-Fahrten gelten separat.

Die [früheren acht AVR-Läufe unter Heizlast](Task0032-point5.md#fünf-offene-befehle-unter-heizlast)
decken fünf offene V1-Befehle, Verlust, falsche Prüfsumme, falsche
Wiederholungsnummern und verzögerte Antwort im Modell ab. Das neue
Testprofil bestätigt das Format der G1. Nur abweichende oder bisher ungedeckte Fälle
brauchen weitere Prüfung.

Für die kürzesten Druckzüge der neuen Kontur mit 0,41 mm ergäben
sich selbst bei konstant 98 mm/s rund 239 Befehle/s. Das wären
bei 22 Byte pro Befehl 5.259 B/s, bei 19 Byte 4.541 B/s.
Die reine Leitung hat bei 250.000 Baud mit 8N1 Kapazität für
25.000 B/s je Richtung. Der Vergleich erklärt, warum eine
pauschale Datenrate wenig über die Druckgeschwindigkeit aussagt.
Verarbeitung, ACK-Laufzeit und tatsächlich rechtzeitiger Nachschub
sind getrennte Fragen.

### Rückstau und Halte in der kurzen V2-Folge

Die beiden [X44-Fahrten mit Pause vor N238](https://github.com/Nibbels/Repetier-Firmware/blob/691746940c2655e19ca0abe35d190f5ad00b71ee/research/task0032-ports/joint/solo_credit.md)
teilen sich die Vorgeschichte. Je Fahrt gab es 83 Zeitfenster mit
voller Bewegungsqueue, darin 68 G1-Aufrufe. Die eigene Quittung war
jeweils schon zur Ausgabe freigegeben. Die nächste folgte immer
erst nach dem Freiwerden eines Bewegungsplatzes. In 47 der 68 Fälle
waren bis dahin bereits fünf Folgepakete vollständig eingetroffen.
Das erklärt den Platzbedarf für schon erteilten Sendekredit.

Der [Ortsvergleich bei 275 und 500 ms](https://github.com/Nibbels/Repetier-Firmware/blob/907f2a478ebc996ed7826135d10b36d71e03bfee/research/task0032-ports/joint/solo_continuity.md)
zeigt an allen 40 geprüften Zeilenenden das richtige X. An 23 Stellen
unterscheidet sich die Nettoausgabe von E zwischen den Fahrten um bis
zu sechs Schritte einschließlich Vorhalt. An vier Stellen unterscheidet
sich Z um einen Schritt. Nach M400 bleibt in beiden Fällen X 7.802,
Z 254 und E 896. Die zwei Halte bei 275 ms fallen an das Ende von
N237 und N238. Bei der späteren Entnahme waren sechs bzw. zwölf
Einträge belegt. Für den Anschluss zählt die frühere Entscheidung
beim Einplanen von N238 und N239.

### Neue Vergleichsfahrten mit Schichtkorrektur

Im [lokalen Schichtpiloten](https://github.com/Nibbels/Repetier-Firmware/blob/5b426a409e402879260aa2f01b21bfec7d02f0ca/research/task0032-ports/parallel/a/reloc_v2.md) sind es
82 Intervalle mit voller Queue und 68 G1-Aufrufe. In 43 der 68
Fälle liegen schon alle fünf Folgepakete vor. Bis zur Freigabe
des ersten Platzes folgt keine weitere Quittung. Alle 259 Aufrufe
mit ihren nummerierten Antworten sind je Fahrt abgeglichen.

Bei 275 ms trifft die erste Anschlussprüfung für N238 und N239
jeweils bei zwei geschützten Einträgen ein. Austritt und Eintritt
liegen bei null. Die späteren Belegungen von sechs und 13 beim
Entfernen der Vorgänger können diese Entscheidung nicht mehr
verändern. Die X-Flanken liegen 49.281 bzw. 48.887 Takte auseinander.
Bei 500 ms läuft die Queue nach N237 leer. Nach vier Anlaufeinträgen
gelingt der Anschluss von N238 an N239 bei 2.947 Schritten/s.
In beiden Fahrten sowie bei intaktem ASCII-M400 anstelle des
V2-M400 endet die Fahrt auf X/Y/Z/E 7.802/0/254/896.
Der lokale Vergleich liefert keine Aussage zu anderen Sendern.
Die Zuordnung zum neuen Programmpaar steht aus.

### Kontur über 16 Schichten

Der [Vergleich von sieben X44-Fahrten](https://github.com/Nibbels/Repetier-Firmware/blob/7a2203be2344440b9e9826bc7437c4f49999cc0f/research/task0032-ports/joint/solo_layers.md)
auf #2995 erfüllt das Teilziel für diese Kontur. An 448 Ecken passen
X, Y, nominelle Z-Höhe, angewandte BedMesh-Korrektur und E-Buchung.
Je Fahrt bleiben nach M400 840 E-Grundschritte und auf der geneigten
Stelle zwei durch ECMP erklärte Zusatzschritte. In den sieben Fahrten
wurden 31.912 V2-Bytes und 1.482 Quittungen korrekt zugeordnet.

* Die 89,28 mm XY-Weg mit 64 kurzen Seiten und 15 Schichtwechseln
  ergeben ohne Sendepause im Mittel 16,83 mm/s. Die Z-Fahrten
  belegen 1,14 von 5,30 s. Ohne diese Abschnitte ergibt sich auf
  der ebenen Stelle ein Mittel von 21,45 mm/s für XY. Für lange
  Geraden gilt die getrennte Messung der Konstantfahrt.
* Bei 500 ms Pause vor N119 blieben bei den Freigaben während der
  Pause mindestens 25 Einträge übrig. Eine Sekunde vor N39 ließ
  noch einen Eintrag. Der Unterschied von einem E-Schritt an der
  siebten Ecke ist durch Vorhalt und offenen Saldo erklärt.
  Der [Zeitvergleich über 79 Abschnitte](https://github.com/Nibbels/Repetier-Firmware/blob/8ef7dce4388f7ea3bbdef11595b373c31dcae5af/research/task0032-ports/joint/solo_host_sections.md)
  erklärt auch das Abbremsen. Schon das erste Bit von N39 kam
  34,167 ms nach dem Übergang auf zwei geschützte Einträge.
  Am Ende von N38 waren wieder drei Folgeeinträge vorhanden.
  Vor und nach dieser Ecke entstehen zusammen 33,505 der 34,051 ms
  Mehrzeit. Ein früherer Blick in den UART hätte hier nicht geholfen.
  In den drei V1-Fahrten dauerte kein einzelner Abschnitt mehr als
  0,341 ms länger als in der ungestörten V2-Fahrt.
* Eine Sekunde vor N30 ließ die Queue nach dem ersten Anheben
  tatsächlich leerlaufen. Motor-Z stand bei 403 statt 406.
  Die drei offenen Z-Schritte folgten binnen 9,452 ms bei ruhendem
  X, Y und E. Bis zum Sendestart blieben danach 140,432 ms.
  Das ist ein belegter Wiederanlauf ab Reset für diesen Auftrag.
* Bei 852 ms vor N30 wird die Queue am selben Punkt leer. Während
  der offenen Korrektur werden 154 weitere Bytes gelesen. Beim
  ersten X-Schritt fehlt noch ein Z-Schritt (0,781 µm). Er folgt
  158,69 µs später, vor dem zweiten X-Schritt und der ersten neuen
  E-Flanke. [ZMotion](../../Repetier/ZMotion.cpp) und
  [StepExecutor](../../Repetier/StepExecutor.cpp) erlauben die
  parallele Nachführung. Die anfängliche Annahme der Prüfung,
  vor jeder XY-Fortsetzung müsse Z vollständig ausgeglichen sein,
  war zu streng. Der Prüfer erfasst die Überlappung getrennt von
  der Bilanz an der nächsten Ecke.

### Prüftiefe

Vorhandene Belege bei gleichen Eingaben nutzen. Zuerst gemeinsame
Zeitgrenzen, Bahnverlauf und Schichtbilanzen auswerten. Einzelne
Schritte oder Paketpositionen nur weiter auflösen, wenn ein konkreter
Fehler, eine auflaufende Abweichung oder eine offene harte Frist
davon abhängt. Keine vollständige Aufzählung aller Einzelschritte
als eigenes Abnahmeziel. Schutzfunktionen, zulässige Pulsabstände,
Datenintegrität und korrekte Bremsung gelten auch beim einmaligen
Ereignis. Die folgenden Einzelbefunde zeigen, wo bei Bedarf
weiterzuprüfen ist.

## Stand der bisherigen Prüfungen

**Entscheidung für den aktuellen Programmstand.** Die erreichbare
Geschwindigkeit, die Ursachen der beobachteten Halte und die
Schichtbilanz sind für die beschriebenen Fahrten geklärt. Die
Wiederholung bei laufender Extrusion gelingt im Modell. Daraus
folgt aktuell keine Firmwareänderung. Eine feste Bytezahl pro
Sekunde, weitere Schichten derselben Kontur und ein gesonderter
Soll-Ist-Vergleich jedes Motorpulses sind keine nächsten Aufgaben.
Vor dem Abschluss bleiben vor allem die Bedingungen für dauerhaften
E-Dienst sowie die Zeitgrenzen bei gleichzeitigem Senden, Empfangen
und Heizen über den Wiederanlauf hinweg zu klären. Die gemeinsame
Abnahme mit 0039 bleibt offen.

**Gemeinsame Zeitgrenzen.** Beim langen
inneren X-Schritt ist der volle Transportstopp auch mit sofort
wieder fälligem Timer1 und offener Z-Korrektur als erster Fehler
im geprüften V2-Profil ausgeschlossen. Das gilt ab intaktem N14,
bei gültiger Timer5-Frist und unter den unten verlinkten Bedingungen
für reguläre Bewegung, UART und Referenzhost. Für die Gleichheit
von Z-Ziel und Z-Ist gilt weiterhin die eigenständige Zeitrechnung.

Die [vier vollständigen Druckfahrten](Task0032-auto.md#empfang-von-g28-bis-zum-letzten-v2-paket)
auf Arduino #2995 und #3000 zeigen keinen früheren Empfangsverlust.
Auf #2995 bestanden auch alle 640 verschobenen Starts des zweiten
ASCII-Blocks. Für den festen Start ist das [Teilziel ASCII](https://github.com/Nibbels/Repetier-Firmware/blob/b5cadc5e51939cb93001fea837df8431fe9421e6/research/task0032-ports/joint/wait_rxprefix.md)
erreicht. Alle vier G28-Bytes und alle 64 weiteren Bytes sind im
jeweils geprüften Profil abgedeckt. Bei den letzten fünf Positionen
als erstes wartendes Byte genügen höchstens 1.276 Takte.

**Die erste V2-Sendefolge ist abgedeckt.** Unter den [Bedingungen
der Übergabe](https://github.com/Nibbels/Repetier-Firmware/blob/b5cadc5e51939cb93001fea837df8431fe9421e6/research/task0032-ports/joint/wait_rxhandoff.md) und mit ausgeglichener Korrektur
halten die [110 Bytes N15 bis N19](https://github.com/Nibbels/Repetier-Firmware/blob/b5cadc5e51939cb93001fea837df8431fe9421e6/research/task0032-ports/joint/wait_rxnext.md) die Lesefrist ein.
Die [Fortsetzung](https://github.com/Nibbels/Repetier-Firmware/blob/a7cf9a321e9b412f3aa4c7d6a7e9ed47bdaea4da/research/task0032-ports/joint/wait_rxwaiting.md) verwendet zusätzlich
den Timer1-Verlauf bis zum Ende von N19. Sie reicht einschließlich
Temperaturtick bis zum ersten regulären Vergleich. Der
[Wecknachweis](https://github.com/Nibbels/Repetier-Firmware/blob/d27b297022b73a16081946e54ef2c177379547b8/research/task0032-ports/joint/wait_rxsettle.md) erfasst N29. Mit dem veröffentlichten
X/E-Segment N15 und abgeschlossener Temperaturverwaltung reicht die
[Aktivierung](https://github.com/Nibbels/Repetier-Firmware/blob/d27b297022b73a16081946e54ef2c177379547b8/research/task0032-ports/joint/wait_rxengage.md) bis zum Byteende C + 942.889, in den vier
Sendefolgen bis Ende N35. Mit dem belegten Ring und den
gebundenen DMS- und Temperaturwerten erweitert sich die
[gemeinsame Rechnung](Task0032-auto.md#beschleunigung-von-n15-und-empfang-bis-n44)
bis C + 1.973.082. Das sind 660 V2-Bytes bis Ende N44.
Mit [Konstantfahrt, Bremsung und Richtungswechsel](Task0032-auto.md#gemeinsame-lesefrist-von-n45-bis-n61)
sind weitere 374 Bytes abgedeckt. Bei N45 reichen selbst mit dem
ADC-Termin B27456 und dem Überlauf O7493 für die erste Lesung
1.259 von 1.279 Takten. Die [nächsten 88 Bytes](Task0032-auto.md#empfang-im-raster-von-n17-bis-n19)
fallen in die Bewegungen N17 bis N19. [Ab N66](Task0032-auto.md#temperaturdienst-und-empfang-von-n66-bis-n106)
sind weitere 902 Bytes bis N106 abgedeckt. Die
[131 folgenden Pakete](Task0032-auto.md#gemeinsamer-empfang-von-n107-bis-n237)
bringen den bedingten Nachweis auf Arduino #2995 bis zum
[Ende des gemeinsamen Abschnitts bei N237](https://github.com/Nibbels/Repetier-Firmware/blob/9e2f0b8f64f4eabef1b2a635e8c1bdc379744531/research/task0032-ports/joint/wait_rxlastspan.md).
Zu den 4.906 gemeinsamen Bytes kommen ab N238 je 760 hinzu.
Damit sind **alle 5.666 V2-Bytes je Referenzfahrt** unter den
[jeweiligen Eingangsbedingungen](Task0032-auto.md#vier-eingänge-ab-n238)
erfasst. Im letzten Abschnitt ist N269 bei 200 ms mit vier
Takten Reserve am engsten. Die alternative Rechnung mit früherem
Temperaturdienst bei 275 ms erreicht die Grenze von 1.279 Takten.
Bei [500 ms ab N238](Task0032-auto.md#wiederanlauf-aus-dem-zustand-vor-n238)
genügt im geprüften Profil ein Eingang für alle 330 Bytes bis
N252. Die Rechnung lässt dort 52 Takte bis zur ersten Lesefrist.
Der [Übergang über B34604](Task0032-auto.md#verschobene-starts-bis-n243-und-erster-x-puls-nach-n253)
deckt unter einer weiteren Zeitbedingung auch N253 und die erste
steigende X-Flanke ab. Bei 275 ms sind alle 640 Startlagen
einschließlich der 95 frühen X8108-Fälle bedingt abgedeckt.
Der Ausschluss früherer Transportfehler über den gesamten Auftrag
bleibt offen.

| Bereich | Was bereits belegt ist | Woran der nächste Schritt gemessen wird |
|---|---|---|
| A · H2 · Zeitverhalten | [Beide direkten Sperren](Task0032-auto.md#zwei-direkte-sperren) bei TX an `0xe802` sind bedingt abgedeckt. Im Profil entfällt der Einstellungsfehler. Für den [Transportstopp](Task0032-auto.md#wann-ein-transportstopp-den-ersten-fehler-erklären-kann) sind die drei Auslöser bis zum ersten Fehler getrennt. | Die Erreichbarkeit des [vorbereiteten Empfangsfehlers](https://github.com/Nibbels/Repetier-Firmware/blob/6f3cbf840e8b77c43e691f8d4e201b11eb9a6398/research/task0032-ports/joint/wait_powered.md) im Druck prüfen. Die [128 Folgen](Task0032-auto.md#vier-eingänge-ab-n238) über gemeinsame Eingangsbedingungen abdecken. Nur entscheidende Lücken einzeln verfolgen. |
| B · H1 · Bewegung und Extruder | [Advance bei wechselndem Fluss](Task0032-auto.md#e-grundmenge-bei-wechselndem-fluss) begrenzt den Rückstand der Grundmenge auf elf Schritte. Für den gehaltenen Einzelschritt ist die Strecke bis zur Deckung bei fortgesetztem Profil begrenzt. Die vier E-Grundschritte von N15, [zwei Vorhaltspulse beim Richtungswechsel](https://github.com/Nibbels/Repetier-Firmware/blob/9d74f59de87b3301d059eef69725bbf35ecc082d/research/task0032-ports/joint/wait_rxjoinservice.md) und [sieben Freigaben in N16](https://github.com/Nibbels/Repetier-Firmware/blob/9d74f59de87b3301d059eef69725bbf35ecc082d/research/task0032-ports/joint/wait_rxn16.md) sind für die geprüfte Fahrt belegt. Am [stehenden X-Ende](Task0032-auto.md#e-pulse-am-stehenden-x-ende) sind ausführbare Schritte in 52.881 Takten erledigt. Alle sechs Referenzfahrten erfüllen die [Ratenbedingung am Linienende](Task0032-auto.md#letzter-e-schritt-bei-neutralem-fluss) bei neutralem Fluss. | [Schichtbilanzen und Halte](#bewegung-und-maßhaltigkeit) bei geänderten Eingaben erneut bewerten. Die [sechs V1-Konturen](#e-dienst-bis-m400-in-allen-sechs-fahrten) sind bis M114 geprüft. Für andere Mischfahrten die Verzögerung bis zur E-Entleerung, den fortgesetzten E-Dienst und die zulässigen [Bewegungsgrenzen](Task0032-motion-domain-working.md#rf2000-x44-on-arduino-3000-and-native-1436) belegen. |
| C · H3 · Bauwege und Start | [P0, Stack, Recovery, vier Linkläufe und sechs Watchdog-Neustarts](Task0032-solo-audit.md) sind an #3000 und #1436 nachgeprüft. Der [lokale Neubau](Task0032-solo-audit.md#h3--lokaler-neubau-zu-native-1436) über das native Skript und CMake reproduziert das X44-HEX aus #1436. 720 Byte rechnerische SRAM-Reserve unter den geprüften Annahmen. | Die gesicherten Eingaben beibehalten und am Ende abgleichen, welche Aussagen das tatsächlich gewählte Bild tragen. |
| C · H4 · Aufräumen und Übergabe | [Alle 255 Python-Einstiege, 512 Abhängigkeitslisten und 75 Bibliotheksmitglieder](Task0032-solo-audit.md#h4--welche-prüfungen-erhalten-bleiben) sind geprüft. Beide Originalarchive sind gesichert. | Benötigte Tests und Belege erhalten, jede Ablösung einzeln prüfen und die gemeinsame Abnahme mit [0039](Task0039.md) dokumentieren. |
| D · Kaltstart vorbereiten | [Start, Bedienung und Sicherungsgrenzen](https://github.com/Nibbels/Repetier-Firmware/blob/a004b764656af50fcb8c1368e579310c5bfbe67a/research/task0032-ports/joint/wait_coldpair.md) im Modell geprüft. | T0 am konkreten Gerät und Entscheidung über T1 bleiben offen. |

### Nächste Entscheidungen

Dieser historische Arbeitsplan bezieht sich auf #3000 und #1436.
Für das ausgewählte Paar gilt die [Abnahmeentscheidung für Solo](#abnahmeentscheidung-für-solo)
mit 129 V2-Sendefolgen ab N238 und den übernommenen Ergebnissen
von B, C und D.

1. **Empfang unter Heizlast.** Bei neuer Statusausgabe kurz vor
   oder nach dem Leerstand zuerst klären, wann Sendeinterrupt und
   neuer Empfang noch mit einem Heizabschnitt zusammenfallen können.
   Für bis zu sieben ältere Bytes gelten die [bestehenden Bedingungen](https://github.com/Nibbels/Repetier-Firmware/blob/bea13cb4ff6a5573065188d6da748b9e86aa741e/research/task0032-ports/joint/wait_column.md).
   Die [17 Bytes im konkreten Wiederanlauf](#welche-pause-vor-n58-abgedeckt-ist)
   sind abgearbeitet. Bei den [vier Halten](#letzter-e-schritt-bei-verschobener-ankunft)
   entfällt der frühe E-Puls für Nachschub ab Leerstand. Als Nächstes
   den Nachschub bei noch laufender Bewegung und die erste erneute
   E-Anforderung bei offenem Z betrachten. Den ersten abweichenden
   Empfang und seine Folge bis zur Erholung trennen.
2. **Programmstand.** [Arduino #3000 und Native #1436](Task0032-auto.md#eingaben-für-die-gemeinsame-abnahme-von-0032-und-0039)
   sind als Kandidaten gesichert. Die belegten [Bau-, Start- und
   Ressourcenprüfungen](Task0032-solo-audit.md) bei unveränderten
   Eingaben wiederverwenden. Vor dem gemeinsamen Abschluss benennen,
   welche H1/H2-Grenzen tatsächlich für das gewählte Bild gelten.
   Den [direkten Vergleich beider Bauwege](#ergebnis-für-den-solo-referenzdruck)
   nur für die nachgeprüften Eingaben verwenden.
3. **Gerät später.** Den [virtuellen Serverversuch](Task0032-server-host.md)
   nur bei abweichenden Einstellungen oder neuem Befund ergänzen.
   Bei der späteren Geräteprüfung Profil, tatsächlichen Druck über
   USB und das Umschalten des X43-Lichts beim Verbinden beachten.

Für die geprüfte Rechteckbahn ist keine weitere Schichtzahl oder
Variation der Sendepause vorgegeben. Erneut aufrollen, wenn eine
andere Eingabe eine neue Fehlerklasse zeigt oder sich das Programm
ändert.

### Offene Detailfragen für H2

**Einordnung auf 64cd6eef.** Die folgenden drei Punkte beschreiben
den früheren Auftrag. [Zeitpunkte, Halte und Paketgrenzen auf dem
gewählten Programm](#v2-und-die-256-kurzen-druckbewegungen)
ersetzen die früheren Einzelfristen. [Für die vollständigen
Aufzeichnungen](#empfang-ab-g28-auf-den-aktuellen-programmen)
ist der Empfang bis zur jeweils nächsten Lücke durchgerechnet.
Offen ist die Übertragbarkeit bei anderer Auswahl von Interrupts,
einschließlich der Arbeit nach dieser Abweichung. Alte Zeitpunkte
und die frühere Zahl von 128 Sendefolgen sind keine Sollwerte.

1. Die [automatische Rechnung für N238 bis N273](https://github.com/Nibbels/Repetier-Firmware/blob/e6a73e0e2c54247b83e054476ece5414fb4c40d7/research/task0032-ports/joint/wait_rxforkcheck.md)
   umfasst alle vier Wiederanläufe. Die [Zeitgrenzen](Task0032-auto.md#verschobene-starts-bis-n243-und-erster-x-puls-nach-n253)
   bei 275 ms für X8093, X8103, X8106 und X8108 aus dem früheren
   Verlauf herleiten. Bei X8108 zuerst die untere Grenze relativ
   zum verschobenen Byteende prüfen. Bei 500 ms den Zeitpunkt der
   ersten Warteentnahme begrenzen und von der ersten X-Flanke bis
   zum [Eingang vor X8171 bei N254](https://github.com/Nibbels/Repetier-Firmware/blob/10a5126835c2d792382c24f4e9667039332c440e/research/task0032-ports/joint/wait_rxforkidleup.md)
   insbesondere E-Vorhalt und Abschalten herleiten. Die übrigen
   Sendelücken einschließlich der Fälle mit offener Z-Korrektur
   weiter absichern.
2. Die Eingangsbedingungen für andere Zeitlagen prüfen. Für N45
   entfällt die frühere Zusatzannahme von höchstens 512 TX-Diensten
   durch die [beobachtete Rückkehr nach X457](https://github.com/Nibbels/Repetier-Firmware/blob/9d74f59de87b3301d059eef69725bbf35ecc082d/research/task0032-ports/joint/wait_rxcruisecut.md).
   Für abweichende Abläufe bleiben die
   [Voraussetzungen des ersten Fehlers](https://github.com/Nibbels/Repetier-Firmware/blob/9d74f59de87b3301d059eef69725bbf35ecc082d/research/task0032-ports/joint/wait_rxreview.md)
   und die [direkte Rechnung mit TCNT1 und Z-Zeitbasis](https://github.com/Nibbels/Repetier-Firmware/blob/38e961aa4bf781154acafbf703b9b5ff0c88fe22/research/task0032-ports/joint/wait_activepair.md)
   relevant. Die vollständige Dienstgeschichte
   und die tatsächlichen Sendezeiten der konkreten Installation
   bleiben offen.
3. Empfang über Temperaturverwaltung, Anzeige und Rückkehr in frühere
   Aufrufer hinweg prüfen. Für die leere Queue mit offener
   Z-Korrektur sind [zwei Wiederanläufe](#kontur-über-16-schichten)
   mit und ohne Empfang während der Korrektur belegt. Andere
   Zeitlagen und Heizprofile weiterhin getrennt beurteilen. Den
   Status erst anhand des gesamten
   [Abnahmekriteriums](Task0032.md#h-completion-gate)
   ändern.

Für diesen historischen Vergleich gilt
[`c48c392c`](Task0032-auto.md) mit Arduino #3000, Native #1436 und
Simulation #1956. Der [Kandidat mit geändertem Materialauftrag](#nachprüfung-des-kandidaten)
braucht eigene Zeitbelege. Die [gemeinsame ASCII-Prüfung](https://github.com/Nibbels/Repetier-Firmware/blob/b5cadc5e51939cb93001fea837df8431fe9421e6/research/task0032-ports/joint/wait_rxprefix.md)
bindet 14 Berichte. Im [Vergleich der Z-Eingänge](https://github.com/Nibbels/Repetier-Firmware/blob/b5cadc5e51939cb93001fea837df8431fe9421e6/research/task0032-ports/joint/wait_rxcurrent.md)
stimmen auf #2995 und #3000 die Lesezeiten aller 73.728 Pfade
überein. Der [Speichervergleich](https://github.com/Nibbels/Repetier-Firmware/blob/b5cadc5e51939cb93001fea837df8431fe9421e6/research/task0032-ports/joint/wait_rxstate.md) bestätigt im
Referenzlauf auf #2995 die 149 Planerbytes und die erste Entnahme.
Die statischen Grenzen bleiben bildgebunden. Die [frühere Auswertung der sieben Fahrten](https://github.com/Nibbels/Repetier-Firmware/commit/de42bd6eb2abc4232cf2fac324de171d53304227)
lieferte bei Wiederholung denselben Bericht.

Am 01.01. bestanden 2.129 lokale Tests in `joint`, 27 in `advance`
und 58 in `solo_auto`. Auf der Integration bestand der Quellentest
[serieller Empfang](../../tests/serial-protocol.py) bei `c56201a0`.
Bei `3a0e3b63` bestanden die drei Prüfungen
[Anschlussplanung](../../tests/task0032-queue-junction.py),
[Queue-Beobachter](../../tests/task0032-g1-queue-witness.py) und
[Grenzen der Scanprüfung](../../tests/recovery-scan-boundary.py).
Darunter sind volle Bewegungs- und Befehlspuffer, geordnete
Wiederholung, UART-Überlauf und 320 zeitliche Varianten der beiden
Planerprüfungen. Firmware und gemeinsame Prüfquellen sind gegenüber
`c48c392c` unverändert.

Die Integration verantwortet weiterhin allein 0032/0039. Kleine zusammenhängende Commits sichern
Zwischenergebnisse. Änderungen an der Firmware nur bei belegtem Bedarf,
dann die vorgeschriebene CI am genauen Integrationsstand auswerten.
Neue Funktionen, allgemeine Aufräumarbeiten und weitere reine
Geschwindigkeitsversuche warten.

## Letzter E-Schritt an der Schichtgrenze

Am 01.01.2027 sind die [getrennten Richtungszahlen](https://github.com/Nibbels/Repetier-Firmware/blob/376359b93471600152685d624bbb375d9972d964/research/task0032-ports/joint/solo_focus.md)
aller 16 Lagen auf #3000 verglichen. Der Prüfsummenfehler an N91 ändert
keine der beiden Summen. In beiden Pausenläufen entstehen ausschließlich
in Lage vier vier zusätzliche Vor- und Rückschritte. Mit 68 vorwärts und
15 zurück bleiben netto dieselben 53 wie mit 64 und 11. Die folgenden
Lagen stimmen auch in beiden Richtungen einzeln überein. Das Modell
kann einen Materialaustritt im Stillstand nicht beurteilen.

Am Ende jeder Lage ist die Richtung für den jeweils letzten Rückschritt
schon richtig eingestellt. Der getrennte [M400-Nachweis](Task0032-auto.md#letzter-gegenschritt-bei-m400)
begrenzt auch den Fall eines nötigen Richtungswechsels unter den genannten
Bedingungen. Der Zeitbedarf bis zur ersten passenden Prüfung ist damit
noch nicht allgemein begrenzt.

### E-Dienst bis M400 in allen sechs Fahrten

Auf Arduino #3000 sind die [5.052 E-Buchungen und 14.146 COMPA-Aufrufe](https://github.com/Nibbels/Repetier-Firmware/blob/e97d2b16d0b516909433d9d7629df3aff6318cd1/research/task0032-ports/advance/solo_finish.md)
im normalen Lauf, beim Prüfsummenfehler, nach den beiden Sendepausen
sowie bei Antwort- und Befehlsverlust geprüft. Der Vergleich zieht
auch spätere Rückschritte ab. 4.952 Buchungen sind sofort dauerhaft
gedeckt. Bei den übrigen 100 fehlt zunächst ein Schritt. Das ist jeweils
die erste Buchung der 96 Lagen und der vier zusätzlichen Wiederanläufe.
Der Vorhalt wird mit der zweiten XY-Flanke wirksam. Der fehlende
Schritt folgt vor der dritten und vor der nächsten Buchung. Die längste
Zeit bis zur Deckung beträgt 26.198 Takte (1,638 ms).

N229 M400 wartet schon vor der letzten Y-Flanke. Von dieser Flanke
bis zum letzten E-Schritt vergehen höchstens 957 Takte (60 µs).
Bei der ersten Prüfung mit leerer Queue sind Z ausgeglichen und das
E-Soll erreicht. Die Wartefunktion kehrt binnen 0,351 ms zurück,
die folgende Positionsabfrage M114 beginnt binnen 1,066 ms. Die
E-Timer-Nachlaufzeit erzeugt keine zusätzliche Flanke.

Damit sind die E-Versorgung und der Abschluss für diese sechs
Konturfahrten geklärt. Andere Mischfahrten und Flussverläufe brauchen
weiterhin eine gemeinsame Grenze für das nächste E-Angebot oder
den Eintritt in die Entleerung. Die Zeitwerte setzen das bereits
eingetroffene M400 voraus.

## Wann ein Punkt erledigt ist

* Für jeden Befund das betroffene H-Kriterium, Programm, Eingaben,
  Voraussetzungen, Beleg und Restfrage angeben. Zwischen Messung,
  bedingtem Nachweis und allgemeiner Aussage unterscheiden.
* Bei Zeitfragen zuerst den gemeinsamen Ausführungspfad prüfen. Kann
  der Zustand entstehen, die Frist belegen oder einen reproduzierbaren
  Gegenfall sichern. Weder ein grüner Einzeltest noch ein im Modell
  vorbereiteter Byteverlust entscheidet die Erreichbarkeit ab Start.
* Für H2 bleibt nach der ersten Empfangslücke der weitere Verlauf offen.
  Dazu gehören Z- und E-Übergänge, Vorgänger und Verschachtelung,
  ADC, PWM, Vordergrund, Heizfreigaben, Watchdog, Puffergrenzen und
  Wiederanlauf. Timer0 muss seinen Überlauf in weniger als 16.384
  Takten quittieren. Die längste zusammenhängende Sperrzeit und das
  Verhalten bei aussetzendem Host gehören in denselben Nachweis.
* Vor Wiederholung prüfen, ob Programm, Werkzeuge, Eingaben und
  Annahmen gleich geblieben sind. Bei Änderungen betroffene Nachweise
  neu führen. Ferner gelten die [CI-Regeln](../TASKS.md#firmware-pr-checks).
  Ein Abschlussbericht nennt geschlossene Kriterien, verbleibende
  Bedingungen und nächste Entscheidung. Paar- und Testzahlen beschreiben
  den Umfang einzelner Prüfungen.

## Erster Test am Gerät

Der [bisherige Vorbehalt](Task0032-98-start.md#entscheidung-für-den-ersten-kaltversuch)
bleibt bestehen. Die Stufen sind Planung und geben keine Geräteaktion frei.

| Stufe | Umfang | Stand |
|---|---|---|
| T0 | Rückkehr zur bisherigen Firmware, interne Einstellungen und externe Bettgitter getrennt sichern und prüfen. Board, Bootloader, X4, freies X8, Sensor und Kühlung abgleichen. | Offen. Der frühere 4-KiB-Leseversuch erreichte am Referenzloader nur 2.048 Adressen. Zwei andere Lesefolgen erreichten alle 4.096. Im Modell mit leerem internem EEPROM wurden alle zehn externen Format-10-Kennungen vor der ersten Hosteingabe entwertet. |
| T1 | Beaufsichtigter Kaltstart mit Startmeldungen, Anzeige, Identität und Messwerten, ohne automatische Hostverbindung, Heizauftrag oder Bewegung. | Im Modell geprüft. X44 startet auf Off. Nach Speicherung blieb Auto beim Neustart erhalten. T0, Prüfung des gewählten Programms und gesonderte Zustimmung zum Geräteversuch stehen aus. |
| T2 | Verbindung mit Repetier-Server, ohne Altauftrag oder Wiederaufnahme. | Zurückgestellt |
| T3 | Beaufsichtigte Bewegung. | Zurückgestellt |
| T4 | Heizbetrieb und Extruder. | Zurückgestellt |
| T5 | Erster Testdruck. | Zurückgestellt |

Die Reparaturprüfung auf #3000 erreichte nach drei Durchgängen keine
neuen Speicherbilder mehr. Alle 315 Zustände blieben gesperrt, X44
blieb aus. Die getrennte Hostprüfung deckt 646.656 Varianten mit einem
zuletzt veränderten Byte ab. Das belegt keine Wiederherstellung am Gerät.

Keine Stufe gibt die folgende automatisch frei. Auch ein abgeschlossener
Solo-Nachweis ersetzt weder die spätere Geräteabnahme noch 0036.
