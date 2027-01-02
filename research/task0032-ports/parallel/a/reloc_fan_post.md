# H1 und H2 · Vier Lüfterfälle bis zum Ende von M400

Stand 02.01.2027, RF2000-X44 Solo, 64cd6eef. [Vier Starts](reloc_fan_post.py)
aus dem [vollständigen Bereich um B42240](reloc_fan.md) ab dem
gleichen Vorlauf erneut ausgeführt und über die Watchdog-Rückkehr
hinaus bis nach M114 und dem Ausschalten beider Heizungen fortgesetzt.
Jeweils vollständige Gleichheit der Arduino- und Native-Aufzeichnung.
Die ersten zwei Starts sind die engsten Zweiergruppen am Paketende
und im Paketinneren. Es folgen der späteste Reglerausgang und die
Startzeit des früheren Engpasses ohne Lüfter.

## Wann die Bewegung verfügbar wird

Die Tabelle zeigt absolute CPU-Takte. Die [Auswertung](reloc_fan_post_check.py)
verfolgt das Befehls-FIFO, die Verarbeitung und jeden Belegungswechsel
der Bewegungsqueue. Der Sender gibt fünf Pakete frei. Vier weitere
Befehle stehen vor N197 im Ring. N197 selbst tritt mit 40 belegten
Bewegungsplätzen in die Verarbeitung ein.

| Start N197 | Letztes Byteende | Befehl im FIFO | Aufruf | Ende ok 197 | Bewegungsqueue +1 |
|---:|---:|---:|---:|---:|---:|
| 183328959 | 183341119 | 184469503 | 184475736 | 184477758 | 184633068 |
| 183330879 | 183343039 | 184469503 | 184475736 | 184477758 | 184633068 |
| 183328574 | 183340734 | 184469678 | 184475911 | 184477933 | 184633243 |
| 183334698 | 183346858 | 184469678 | 184475911 | 184477933 | 184633243 |

Der FIFO-Store 0x2db14 liegt in diesen vier Fällen 1.122.820 bis
1.128.944 Takte nach dem letzten Byte. 6.233 Takte später beginnt
der Aufruf. Das letzte LF der Bestätigung ist 2.022 Takte nach dem
Aufruf übertragen. Erst weitere 155.310 Takte später erhöht 0x151ba
die Bewegungsbelegung von 39 auf 40. Das sind 9,707 ms ab Ende
der Bestätigung. Der Belegungswechsel ist ein beobachteter
Veröffentlichungspunkt. Ob eine bestimmte Verbindung des Planers
noch änderbar ist, hängt auch von der vorherigen Reservierung ab.

Bei den ersten beiden Starts tritt Timer1 für verschiedene
Fälligkeiten 183354965 und 183354984 zum selben Takt 183355050
an und kehrt bei 183357510 zurück. Alle weiteren erfassten
IRQ-Zeilen, Befehle, Materialbuchungen, Flanken, Heizvergaben und
Bestätigungen stimmen überein. Das betrifft die beobachteten
Ereignisse. Ein vollständiger SRAM-Vergleich liegt nicht vor.

## Bewegungsende und Zeitgrenzen

Je Fahrt 218 bestätigte Binärpakete, mit Vorlauf 4.056 gelesene
Bytes. Kein Resend oder Verlust. Ab Reglereintritt 34 Veröffentlichungen
und 74 Entnahmen. Die einzige Entnahme auf null liegt am Schluss.
Alle 64 Ecken und 16 Schichten geprüft. 840 Grundbuchungen und zwei
ECMP-Buchungen ergeben bei 1.194 physischen E-Pulsen exakt 842
Netto-Schritte. Minimale Anstiegsdistanz 2.555 Takte, HIGH jeweils 31.
826 Buchungen sind unmittelbar dauerhaft gedeckt, 16 spätestens nach
26.107 Takten. Bis zur folgenden Buchung bleiben mindestens 157.367.

M400 tritt mit 40 belegten Plätzen ein. Bei der letzten Entnahme
steht E auf 843 mit Saldo −1 und Vorhalt null. Der Rückpuls folgt
nach 352 oder 355 Takten. Nach 3.169 oder 4.897 Takten erreicht
der M400-Zweig 0x20910 mit ausgeglichenem E und Z. M114 folgt
14.102 oder 15.197 Takte nach der Entnahme. Endposition
X/Y/Z = 5054/194/2560 Schritte. Beide Heizfreigaben sind widerrufen.

Je 62 Heizpaare und 20 weitere Timer5-Erneuerungen ab dem
Reglereintritt. Mindestabstand zu den konservativen Timer3-Grenzen
1.499.351 für das Hotend und 1.488.860 für das Bett. Für Timer5
ab Eintritt mindestens 1.503.811 Takte. Für diese Zeitprüfung
zählen auch die restliche Ausführung und der Nachlauf bis zum
Ende der Aufnahme. Bis zum Ende wurde kein Timer5-Vergleich beobachtet.

Die vier Fortsetzungen decken weder alle 12.160 Druckenden noch
einen Engpass bei leerer Queue ab. Der letzte Z-Rest ist null.
Sie sind keine Geräteabnahme.

## Wiederholung

Wie [im Phasenlauf](reloc_fan.md), mit dessen A und N sowie zwei
neuen Ausgabeverzeichnissen PA und PN außerhalb von Git.

    pypy3 -B parallel/a/reloc_fan_post.py "$BOOT" 2992.zip 1436.zip "$OBJDUMP" 3006.zip 3006.zip "$PA"
    pypy3 -B parallel/a/reloc_fan_post.py "$BOOT" 2992.zip 1436.zip "$OBJDUMP" 3006.zip 1442.zip "$PN"
    python3 -B parallel/a/reloc_fan_post_check.py "$OBJDUMP" 3006.zip 1442.zip 3007.zip 1443.zip "$A" "$N" "$PA" "$PN"

Zehn verworfene Gegenproben. SHA-256 der vier vollständigen
Aufnahmen je Bauweg in STARTS-Reihenfolge
`05b1d43a37b8153a2cce3f6978a685566c17c4790c3e340d4ab5bd30fbb66589`.
