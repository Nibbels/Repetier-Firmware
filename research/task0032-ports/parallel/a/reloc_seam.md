# H1 und H2 · Nachschub mit Bauteillüfter vor N55

RF2000-X44 Solo, 02.01.2027, 64cd6eef. In zwei Verläufen steht
das letzte Byte von N59 **zum selben Takt** im Empfangsring.
Auch die Auswahl des letzten Timer1-Dienstes für N55 erfolgt
zum selben Takt. Einmal gelingt der Anschluss, einmal muss die
Firmware neu anfahren. Entscheidend ist der Stand des Planers.

## Gemeinsame Vorgeschichte und Messung

[Aufnahme](reloc_fan_seam.py) mit denselben X44-Programmen,
Eingaben für Hotend und Bett und demselben Sendefenster wie in
[Cs Nachschubprüfung](https://github.com/Nibbels/Repetier-Firmware/blob/8602cc7fa1dae243e10ff3ad468abf8cb02908a9/research/task0032-ports/parallel/c/current.md).
Beide Programme starten unabhängig ab Reset. M106 S128 ersetzt
die Positionsabfrage M114 bei N15. Dadurch ändern sich auch
Paketlänge und Antwort. Die Temperaturabfrage N58 bleibt.
Fünf offene Befehle, 640 CPU-Takte je Byte, 640 Hostreaktion und
eine zusätzliche vorgegebene Pause bis zum ersten Startbit S
von N58. Die Vorwahl 124399451 ist der früheste Versand ohne
Zusatzpause. Bei 143800001 sind 15 Lüfterflanken beobachtet,
Kickstart beendet, Ausgabewert 80. Die [Verzweigung](reloc_seam_inputs.py)
verschiebt nur noch nicht empfangene Bytes. Aus den ersten
Läufen werden weitere Startzeiten bestimmt. Die Halbierung
sucht zwei unterschiedliche Nachbarn und setzt keine globale
Monotonie voraus.

Der [Planerprüfer](reloc_seam_plan.py) übernimmt die Ring-,
Befehls-, Achsen- und IRQ-Beobachtungen von C und zählt alle
Nachfolger bei der Entnahme. Im frühen Kontrollfall ist auch
N60 bereits veröffentlicht. Die [Paarprüfung](reloc_seam_check.py)
verlangt je Start gleiche Rohdaten aus beiden Bauwegen und gleicht
die im Verhältnis zu #3007 und #1443 identischen X44-ELF ab.

| Ereignis in Takten ab Reset | Anschluss | Anlauf aus Ruhe |
|---|---:|---:|
| S | 144056820 | 144056821 |
| Letztes Byte von N58 im Ring | 144061355 | 144061357 |
| Entnahme dieses Bytes im Parser | 144061396 | 144072051 |
| Letztes Byte von N59 im Ring | 144073516 | 144073516 |
| N59 im Befehls-FIFO | 144117767 | 144124579 |
| Aufruf G1 | 144120661 | 144127282 |
| Ende der Antwort ok 59 | 144129417 | 144138539 |
| Erste Prüfung | 144145584 | 144152556 |
| Zweite Prüfung | 144155821 | 144167928 |
| Auswahl Timer1 für N55 | 144159954 | 144159954 |
| Veröffentlichung Bewegung N59 | 144156217 | 144168162 |
| Belegung nach N57 | 27 | 30 |
| Abstand der benachbarten X-Flanken | 4.893 | 49.638 |

In beiden Fällen liegen zwischen den nummerierten Antworten
66 Bytes Temperaturstatus und 18 Bytes busy. Die Berechnung
zwischen den Prüfungen kostet je 8.989 eigene Takte, der
errechnete Übergang hat den Wert 6.009. Die zweite Prüfung
muss bei Erfolg noch 19 Takte unter Sperre abschließen.
Im zweiten Fall stehen von der ersten Prüfung bis zur Auswahl
nur 7.398 zur Verfügung. 658 davon entfallen auf COMPB.
6.740 eigene sind verbraucht, 2.249 bis zur zweiten Prüfung
und 19 für die Freigabe fehlen. Der zweite Zugriff sieht
Tiefe zwei und löscht den Übergang. Der Abstand der X-Flanken
steigt von 0,306 auf 3,102 ms. Dies ist eine Messung im
AVR-Modell, keine gemessene Materialpause.

**Drei Arten des verpassten Anschlusses.** Bei 14 Starts
scheitert die zweite Prüfung, bei 15 bereits die erste an der
Tiefe, bei einem weiteren sperren vier Vorstarteinträge die
Verbindung. 16 weitere Starts verbinden. Nur acht von 46
führen bei N57 zur Tiefe null. Die Häufigkeiten hängen von
der absichtlichen Auswahl der Startzeiten ab.

* Bei S = 144059079 stehen 8.288 Takte zur Verfügung. Schon
  9.008 eigene reichen darüber hinaus. Mit 658 COMPB-Takten
  fehlen 1.378.
* Bei S = 144060820 stehen 9.920 Takte zur Verfügung. 1.168
  COMPB und 80 Überlauf lassen 8.672 eigene. Hier fehlen 336
  einschließlich Freigabe. Die Zeit allein hätte für die
  reine Vordergrundarbeit gereicht. Diese Rechnung gilt für
  die ausgeführten Dienste, ohne Änderung ihrer Reihenfolge.
* Bei S = 146019566 liegt N59 bei 146036288 vollständig im
  Ring. N57 endet bei 146036548 mit leerer Queue, N59 wird als
  Bewegungsplatz 89.231 Takte danach veröffentlicht. Die
  vorangegangene Auswahl bei 144159079 ist bereits vorbei.

## Später Bereich ohne Anschlussmöglichkeit

Im Kontrolllauf S = 146400000 liegen die letzten beiden
Y-Flanken bei 144111713 und 144159674. Der vorletzte Timer1
endet bei 144113001. Ab S + 640 > 144113001 bleibt dieser
Vorlauf unverändert. Der bereits programmierte nächste Vergleich
F ist 144159078. Es gelten die [Bedingungen für den Vorrang
von Timer1](https://github.com/Nibbels/Repetier-Firmware/blob/8602cc7fa1dae243e10ff3ad468abf8cb02908a9/research/task0032-ports/parallel/c/current_cut.md)
und reguläre Befehlsausführung ohne Eingriff in TOP und Flag.
Der letzte RX für N59 müsste vor F gewählt sein. Allein damit
ist ab S = 144142438 der Anschluss ausgeschlossen.

Bei 84 Zwischenbytes vor ACK59, ungestörtem Senden, freiem
erstem Versuch für ACK58 und der [Mindestarbeit bis zur zweiten
CLI](https://github.com/Nibbels/Repetier-Firmware/blob/8602cc7fa1dae243e10ff3ad468abf8cb02908a9/research/task0032-ports/parallel/c/current_cli.md)
ergibt sich mehr. 98 Ausgabezeichen bei 63 Ringplätzen erfordern
mindestens 35 TX-Entnahmen. Früheste Auswahl für TX35 bei
S + 27788. Zusätzlich 74 bis RETI, 115 für ACK59, 2.132 bis
zum Ende des IN vor der zweiten CLI und mindestens zwei weitere
RX zu je 82 bei lückenloser Sendung bis Byte 2 von N61.
Die erste Auswahlmöglichkeit an der zweiten CLI liegt damit
frühestens bei S + 30273. Sie muss strikt vor F liegen.

**Ab S = 144128805 ist unter diesen Voraussetzungen kein
Anschluss möglich.** Für andere Antwortreihenfolgen gelten
diese 30.273 nicht. Die Schranke entscheidet keine frühere
Startzeit. Insbesondere ist der Nachbarwechsel in der Tabelle
keine allgemeine Freigabegrenze.

## E, Z, Empfang und Schutzfristen

* In allen 46 Verläufen steht bei N55 der Motor auf 160, p = −1
  und h = 0. Die Richtung ist bereits negativ. Die Flanke folgt
  nach 273 bis 275 Takten. Bei N56 ist die nominelle E-Menge
  159 erreicht, das Z-Ziel null bei noch −2 angewandten
  Korrekturschritten. Bei N57 ist Z ausgeglichen.
* Bei Anschluss enden die 16 Abschnitte N57 mit E = 169, p = 0,
  h = 6. Die nächste Grundbuchung erfolgt nach 3.619 bis 3.817
  Takten. Ohne Anschluss steht E bei 164, p = −1, h = 0. Die
  negative Richtung ist schon gewählt. Der Puls folgt nach
  273 bis 355 Takten vor der nächsten Buchung. Das ist kein
  Widerruf vor DIR wie im [M400-Test](reloc_lower_resume.md).
* Jeweils 163 nominelle E-Schritte bei N57 und 167 bei N59.
  Mit E als Motorzähler gilt E + p − h. Bei N59 liegen
  32-mal (173,0,6), sechsmal (172,0,5), siebenmal (169,−2,0)
  und einmal (168,−1,0) vor. Offene Pulse an diesem Schnitt
  bleiben offen. Die Messung endet nach N59, vor Druckende.
* Die RX-Prüfung umfasst die empfangenen Bytes bis zum jeweiligen
  Schnitt. Höchstens 861 Takte bis UDR, keine beobachteten
  Verluste. Einschließlich gemeinsamer Abschnitte 333.886
  vollständige Timer1-Perioden ab Beginn der Binärkontur mit
  mindestens 512 Takten Reserve für Auswahlverzug plus 404
  und mindestens 17 zwischen RETI und nächstem Flag. Die letzte
  laufende ISR geht nicht als abgeschlossene Periode ein.
* Ab der Verzweigung 946 ADC-Veröffentlichungen und 62 weitere
  Timer5-Erneuerungen über alle Läufe. Mindestens 1.539.386
  und 1.536.646 Takte Reserve bis zu den angesetzten Heizgrenzen
  sowie 1.536.663 für Timer5 einschließlich des Endabschnitts.
  Timer5 setzt sein Flag einen Zählerschritt nach Gleichheit.
  Die angesetzte Grenze liegt vier Zählerschritte vor Gleichheit.
  Der erste Messabschnitt zählt ab dem zuvor programmierten Ziel.

## Wiederholung

Wie bei [N197](reloc_fan.md), mit C auf 8602cc7f im Importpfad
und frischen Ordnern A und N. Beide Archivpaare und die
Beobachter werden erneut abgeglichen. Die ersten drei Befehle
prüfen die von C verwendeten Mindestkosten auf beiden Bildern.
Die alten absoluten Zeitpunkte aus current_cli gelten nur für
den damaligen Vorlauf. Hier wird die Rechnung an F neu angesetzt.

    python3 -B -m parallel.c.current_floor 3006.zip 1442.zip
    python3 -B -m parallel.c.current_guard 3006.zip 1442.zip
    python3 -B -m parallel.c.current_cli 3006.zip 1442.zip
    pypy3 -B parallel/a/reloc_fan_seam.py "$BOOT" 2992.zip 1436.zip "$OBJDUMP" 3006.zip 3006.zip "$A"
    pypy3 -B parallel/a/reloc_fan_seam.py "$BOOT" 2992.zip 1436.zip "$OBJDUMP" 3006.zip 1442.zip "$N"
    python3 -B parallel/a/reloc_seam_check.py "$OBJDUMP" 3006.zip 1442.zip 3007.zip 1443.zip "$A" "$N"

Zwölf verworfene Änderungen an Uhren, PWM, ADC, Planer,
Übertragung und Buchungen. SHA-256 der 46 Aufnahmen je Bauweg
nach S sortiert, jeweils Grunddatei, .clock und .pwm
`7f85082ad4852d19df5baa7d5517b6f99c817e410e613c3de279c1a6db81753d`.
