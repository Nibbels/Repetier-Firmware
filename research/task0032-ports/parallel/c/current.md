# Nachschub mit Heizfreigabe auf f37aed6b

Auftrag aus [D, benötigte gemeinsame Eingaben](https://github.com/Nibbels/Repetier-Firmware/blob/7bc28a6004bb531f66d9b732378776d3b13ee9c2/research/task0032-ports/parallel/d/STATUS.md#noch-benötigte-gemeinsame-eingaben).
[A](https://github.com/Nibbels/Repetier-Firmware/blob/fd2a440b35046fb747cb38e318a848c4638519a1/research/task0032-ports/parallel/a/STATUS.md)
übernimmt die Standardkonturen. Hier geht es um die Übergänge
an N55 und N57 und den gleichzeitigen Regleraufruf. RF2000-X44,
ein Hotend, beide Heizkanäle, fest vorgegebene ADC-Eingänge.
Alle Zeitpunkte ab Reset im Modell bei 16 MHz. Die Befehlsfolge
ist vom [Serverversuch](../../joint/solo_host_pty.md) abgeleitet.
Ergänztes N232, N58 M105 an fester Stelle, fünf offene Befehle,
640 Takte pro Byte in beiden Richtungen. Reaktionszeit 640 Takte
nach vollständigem nummeriertem ok. Diese Zeit und die zusätzliche
Pause vor N58 sind Vorgaben. Kein Nachweis einer USB-Latenz.

## Gebundene Eingaben

[Programm f37aed6b](https://github.com/Nibbels/Repetier-Firmware/commit/f37aed6bc53913fe7100cc0869e352e302e53b6a).
Die drei Push-Läufe sind erfolgreich. Alle vier ZIPs wurden abgerufen,
gegen die gemeldeten SHA-256 verglichen und auf ZIP-Integrität geprüft.
Die Simulation ist eine getrennte Eingabe. Sie liefert keine der hier
gemessenen UART-Zeiten.

| Lauf | Artefakt | SHA-256 |
|---|---:|---|
| [Arduino #3006](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53174335433) | 18417850806 | `5c63b1ab2d6d10b99a39122e63323c592317d1f545710575fd069aeb44bb58bb` |
| [Native #1442](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53174335457) | 18417686577 | `ac7baf6c9d77d18abad124a93729c54c1a6356860be0fe0f2673af9587809c73` |
| [Simulation #1962, Uhren](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53174335484) | 18414598240 | `e52d22dc40b6e79e38b7ebb13485d0c1e8d6bb7bdb24c812f78af572f31d5774` |
| [Simulation #1962, Kosten](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53174335484) | 18414524627 | `7a5608e1f0ee5d54768f15c3ccdd98ff3f114b0ddcd883db6dac019ca9192578` |

## Nachprüfung

[Aufnahme](current_capture.py) als Modul `parallel.c.current_capture`
unter Linux mit PyPy 3.11 v7.3.20, NetworkX 3.4.2, Assertions aktiv.
Getrennte Arbeitsverzeichnisse für C und
[A auf fd2a440b](https://github.com/Nibbels/Repetier-Firmware/tree/fd2a440b35046fb747cb38e318a848c4638519a1/research/task0032-ports/parallel/a).
Ab `research/task0032-ports` von C die Verzeichnisse dieses Stamms,
`parallel/c`, dann bei A `parallel/a` und dessen Stamm im Suchpfad.
Die gemeinsamen Hilfen stammen aus der Forschungsbasis da1be986.
Parameter in dieser Reihenfolge wie bei As
[Aufnahme](https://github.com/Nibbels/Repetier-Firmware/blob/fd2a440b35046fb747cb38e318a848c4638519a1/research/task0032-ports/parallel/a/contour_capture.py).

1. Quellbaum 357988099d0d52480b8ea785bb44b8549069eb46 und ZIP #2992
   für das vorbereitete EEPROM.
2. ZIP #1436 für Bootloader und Werkzeuge, avr-objdump mit avr-nm
   und avr-objcopy daneben.
3. ZIP #3006 mit dem aktuellen IRQ-Bericht für beide Bauwege.
4. Einmal ZIP #3006, separat ZIP #1442 als zu untersuchendes Programm.
5. Je ein neuer Ausgabeordner außerhalb von Git.

Das Programm läuft je Bauweg ab Reset. SRAM, Maschinenbefehle der
Beobachter und Startpfad werden mit den Prüfern von A gebunden.
Die erste Verzweigung bei 143.800.000 oder der unmittelbar folgenden
Befehlsgrenze liegt vor dem ersten Byte der neuen Sendung. Nur der
Zeitpunkt der vorgemerkten N58–62 wird verändert. Aus dem späten
Zweig wird die absolute Zeit R des Regleraufrufs im Vorlauf vor
N58 gelesen. Im weiterlaufenden Elternprozess werden weitere
Startzeiten relativ zu R gewählt. Kein CPU-Zustand wird zurückgeladen.
Der tatsächliche Reglereintritt kann sich im jeweiligen Zweig
verschieben. Die dritte Gruppe liegt nach dem ursprünglichen
Leerstand im Bereich des früheren aligned. Jedes ok nach der
Verzweigung wird im jeweiligen Zweig am tatsächlichen TX verfolgt.

Die Fahrt endet nach der Entnahme der ersten X-Fortsetzung N59 und
mindestens 340.000 Takten nach S. Eine zusätzliche Zeitgrenze bei
S + 3.400.000 hält unerwartete Abweichungen zur Diagnose fest.
Eine so beendete unvollständige Fahrt darf nicht als Nachweis zählen.
Die Fahrten reichen nicht bis M400. Die bisherigen
[kompletten Aufträge](refill.md) gehören zu c48c392c.

## Späte Sendung während der letzten Bewegung

Bytegleicher Ausschnitt auf Native #1442 und Arduino #3006, S = 145.966.040,
SHA-256 `985c4a3dde1fc9974343f5563b93739f0714c5a9b920918ed068f419560600b5`.
Die Auswahl I für N55 lag bei 144.113.997. Damals hatte der Host
N58 noch gar nicht begonnen. Kein erreichbarer Paaranschluss von
N57 zu N59 in diesem Ablauf. Der Timer1-Dienst für das Ende von N57
wurde erst bei 145.988.598 ausgewählt.

| Ereignis | Takt ab Reset |
|---|---:|
| N59 vollständig auf der Leitung | 145.982.680 |
| Letzte Lesung aus UDR / RX-Ring vollständig | 145.982.714 / 145.982.736 |
| Letztes X von N57 / Entnahme N57 | 145.989.608 / 145.990.375 |
| N59 vom Parser vollständig entnommen | 146.036.419 |
| Aufnahme in die Befehls-FIFO / ok 59 veröffentlicht | 146.037.496 / 146.038.659 |
| G1 aufgerufen / LF59 auf der Leitung fertig | 146.041.097 / 146.043.192 |
| Erste Prüfung abgelehnt / Bewegungsplatz veröffentlicht | 146.072.390 / 146.072.647 |
| Auswahl für Wiederanlauf / erstes X von N59 | 146.074.708 / 146.122.852 |

Am Leerstand liegen die 19 Bytes von N59 und 11 Bytes von N60
im Ring. N58 ist noch in der Befehls-FIFO. 15 TX-Bytes warten im
Ring. In der Empfangshardware liegt N60 Byte 12 (0x1c), fertig bei
145.990.360. Byte 13 (0x3f) endet bei 145.991.000. Die beiden
Lesungen folgen bei 145.991.042 und 145.991.125, die Rückkehr bei
145.991.091 und 145.991.174. Nächste TX-Auswahl 145.991.175.
Der letzte E-Schritt erfolgt bei 145.990.727 in negativer Richtung.
Die RX-Belegung erreicht tatsächlich zwei, beide Werte gelangen
unverändert in den Ring. Die beiden Empfänge sind kein Resend.

Die [Auswertung](current_check.py) verwendet dieselben Suchpfade wie
die Aufnahme, CPython 3.12 mit NumPy und NetworkX. Parameter sind
avr-objdump, ZIP #3006, ZIP #1442 und der Native-Ordner. Für einen
Einzelfall folgt `--starts 145966040`. Für die Paarprüfung folgt
stattdessen der Arduino-Ordner. [Ereignisabgleich](current_ledger.py),
[Stichproben](current_samples.py), [Anschluss](current_join.py)
und [Regler](current_reg.py) arbeiten auf derselben Aufzeichnung.
Die letzte Speicherung kann auf die letzte Modellzeit fallen. Ein
noch laufender Interrupt am Ende ist keine abgeschlossene Rückkehr.

### Erste Empfangslücke

[Prüfer](current_tail.py), Bezugspunkt T = 145.990.375. Bei T
stehen E-Netto, Saldo und Vorhalt auf 164/−1/0. Ende Timer1 bei
T + 235, Auswahl COMPA bei +237, E-Flanke bei +352. Die nächste
Timer1-Auswahl bei +469 geht beiden RX-Auswahlen bei +634 und +717
voraus. Die folgende Tabelle trennt die einzelnen Schritte.

| N60 | Ende | RX-Auswahl | UDR | Ringkopf | RETI | Alter bis UDR |
|---|---:|---:|---:|---:|---:|---:|
| Byte 12 | −15 | +634 | +667 | +689 | +716 | 682 |
| Byte 13 | +625 | +717 | +750 | +772 | +799 | 125 |

Nach RX1 steht Byte 13 schon an. Nach RX2 sind es bis zum nächsten
Ende bei +1.265 noch **466 Takte**. Bei +800 beginnt TX. Die
466 sind eine Lücke beim Empfang, keine freie Prozessorzeit.
Damit lässt sich [Ds Folgerung auf Pilotwerten](https://github.com/Nibbels/Repetier-Firmware/blob/012266020c78108b7f858612a3e8d1c61a6ea9de/research/task0032-ports/parallel/d/refill_pair.md)
an den neuen Messpunkten nachprüfen.

### Gegenproben

[16 Änderungen](current_test.py) einzeln gegen den Prüfer, jeweils
mit Wiederherstellung. Dazu gehören die Verwechslung von UDR und
RETI, ein zu früher Sendekredit, vertauschte E-Richtung, eine
fehlende Flanke und ein beschädigtes busy. Die erste busy-Ausgabe
liegt schon im Startdialog. Der erste Versuch, nur diese Ausgabe zu
verändern, fiel der ab N15 beginnenden TX-Rechnung nicht auf.
Deshalb werden zusätzlich die 258 Startbytes und alle fünf
Anfangszustände über ihre SHA-256 gebunden. Die Gegenprobe für das
busy hinter der M105-Antwort ist davon getrennt. Das Modul
`parallel.c.current_test` erhält die vier ersten Parameter der
Paarprüfung und benötigt die frühe und die späte Aufnahme.

## Alle sechs frühen Startzeiten im Vergleich

Die [Detailrechnung für zwei Nachbarn](current_seam.md) und die
[bedingte Untergrenze von D auf f2d973a](https://github.com/Nibbels/Repetier-Firmware/blob/f2d973a8eb0707bed15f80ec895990ad394789c7/research/task0032-ports/parallel/d/seam_irq.md)
lassen sich auf fünf der sechs Startzeiten gemeinsam anwenden.
In allen sechs Fällen liegt LF59 vor I und der G1-Aufruf hat
bereits begonnen. Die letzte Spalte bezieht sich auf den frühesten
positiven Abschluss bei **demselben Rechenweg**. a steht für die
erste Lesung. Zeiten und Differenzen in CPU-Takten.

| S | N59 im Ring | N59 angenommen | Aufruf | I − a | Ergebnis | I − a − 9.472 |
|---:|---:|---:|---:|---:|---|---:|
| 143.964.319 | 143.981.022 | 144.035.720 | 144.038.086 | 52.368 | Anschluss | +42.896 |
| 144.006.319 | 144.023.015 | 144.074.280 | 144.077.137 | 13.339 | Anschluss | +3.867 |
| 144.010.319 | 144.027.014 | 144.078.451 | 144.081.234 | 9.380 | Zweite Prüfung abgelehnt | −92 |
| 144.014.319 | 144.031.014 | 144.083.609 | 144.086.345 | 3.656 | Zweite Prüfung abgelehnt | −5.816 |
| 144.019.319 | 144.036.014 | 144.080.051 | 144.083.547 | 6.508 | Zweite Prüfung abgelehnt | −2.964 |
| 144.024.319 | 144.041.014 | 144.049.242 | 144.100.631 | −16.967 | Erste Prüfung abgelehnt | – |

Bei den fünf doppelten Prüfungen sind bei beiden Lesungen dieselben
95 Bytes ungelesen. Zwischen den Lesungen kostet der Vordergrund
jeweils 8.989 Takte. Das berechnete Ergebnis ist jeweils 6.009.
Kein RX oder TX dazwischen. Die erfolgreiche Übernahme benötigt
anschließend 19 Takte. Unter Ds Bedingungen für Timer0 und die
Sperren sind zwei COMPB mit je mindestens 232 Takten unvermeidlich.
Das ergibt 9.472. Beim knappsten Fehlschlag fehlen mit den
beobachteten Kosten 275 bis zur Lesung und einschließlich Übernahme
294. Selbst mit den kürzesten beiden COMPB fehlen noch 92.

Bei der letzten Startzeit wird schon die erste Lesung nach der
Entnahme von N55 erreicht. Eine zweite findet nicht statt. Der
spätere Start bei 144.019.319 hat einen früheren Aufruf als bei
144.014.319. Eine monotone Grenze allein aus S wäre unbegründet.

Die [Serienprüfung](current_overlap.py) vergleicht alle Zeitlagen.
Die drei separaten Tests von D in `parallel.d.seam_irq_test`
laufen auf f2d973a durch. Die Untergrenze für die PWM stammt von D.
Sie gilt nur bei wirksamen COMPB, den dort genannten Bedingungen
für die Vordergrundabschnitte und derselben eigenen Arbeit.

## Verifizierter Paarlauf und Umfang

**Alle 16 Zeitlagen auf beiden Programmen bestanden.** Ausgewertet
wurden 32 Ausschnitte. Sie sind beim selben S jeweils bis zum
letzten aufgezeichneten Ereignis bytegleich. Die Aufnahme verzweigt
aus einem gemeinsamen Resetlauf je Bauweg. Ein abgebrochener erster
Native-Lauf wurde vollständig durch einen neuen Lauf mit reduziertem
GC-Wachstum ersetzt. Der erste zuvor fertige Ausschnitt stimmt
ebenfalls überein. Kein Zusammenfügen von Teilaufzeichnungen.

| Sendung und Entscheidung | Zahl | Ergebnis N57 → N59 |
|---|---:|---|
| Vor I, Übergang erfolgreich übernommen | 2 | Direkter Anschluss |
| Vor I, N59 aufgerufen und bestätigt | 3 | Zweite Prüfung verwirft den Übergang |
| Vor I, beide Befehlsplätze verwendet | 1 | Erste Prüfung erst nach I |
| Erst während N56 | 4 | Erste Prüfung bei zwei verbleibenden Plätzen |
| Erst gegen Ende N57 | 1 | Alle G1-Bytes vor Leerstand im Ring, Aufruf danach |
| Erst nach Entleerung | 5 | Vier Vorstarteinträge und Neustart |

Die 16 Zeiten wurden gezielt gewählt. Die Anteile sind keine
Fehlerraten. Alle Befehle im geprüften Bereich kommen in der
vorgegebenen Reihenfolge an. Die separat [geprüfte Reparatur](recovery.md)
ist von diesen gesunden Sendefolgen zu unterscheiden. Für die
[sechs Standardfahrten und den Fehler an N91](https://github.com/Nibbels/Repetier-Firmware/blob/9c8d6ca408d46b053f197be6ea998badfef38fbd/research/task0032-ports/parallel/a/STATUS.md)
liegt die Nachprüfung bei A.

Zur Wiederholung der Paarprüfung das Modul
`parallel.c.current_check` mit aktiven Assertions und dem obigen
Suchpfad verwenden. Eingaben in dieser Reihenfolge sind avr-objdump,
#3006, #1442, Native-Ausgabeordner, Arduino-Ausgabeordner und
`--detailed`. Jeder Ordner muss die von seiner Aufnahme erzeugten
Dateien enthalten. Sortierung numerisch nach S. Die fünf
Ausgangszustände, die Startausgabe, die ELF-Zuordnung und die
Beobachter werden mitgeprüft. CPython 3.12, JSON-Zeilen mit LF.

| Quelle | SHA-256 |
|---|---|
| 16 Rohdateien je Bauweg ohne zusätzliche Trenner | `89ad7c16aa8e7fd70c2cb1b4982635038517a2744e975ecaa299aa0fafa9ba85` |
| Detailausgabe, 16 Zeilen und 2.177.824 Bytes | `ab56ac8ed4d354fafd7d5e22c6c34796fcb0f78455cc63ead8b1df87dde4f6b8` |

Die Rohdaten bleiben außerhalb von Git. Die [Spalten und Einheiten](current_seam.md#wiederholung-für-a-und-d)
stehen mit den Vergleichsfällen bereit. 16 manipulierte Proben
wurden abgewiesen, zusätzlich bestanden 38 bestehende Tests von C.
