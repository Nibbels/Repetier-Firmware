# Solo · Vorlauf und fehlende Zeit für die Heizungsüberwachung

**Die Variante mit drei Schritten je Timer1-Aufruf bricht die einteilige E-Fahrt ab. Bei vier Schritten brechen beide E-Fahrten ab.** In allen drei Fällen lief die Fortschrittsfrist von Timer5 ab. Die vom Hauptprogramm zu erneuernde Frist beträgt 12.500 Ticks zu je 256 CPU-Takten, bei 16 MHz also 200 ms. Die separate Timer3-Freigabe für den Heizer war beim Abschalten noch gültig.

## Gleicher Vergleich mit Vorlauf

Die [vier lokalen Versuche](solo_group_prefix.md) beginnen den nächsten Timer1-Aufruf bei unveränderter X-Periode von 1.024 bis 1.280 Takten mit einem Solltermin 320 Takte früher. Bei 2b bis 4b beginnt die innere Prüfung 120 Takte ohne E bzw. 200 mit E früher. Sonst gelten die [Versuchsbedingungen ohne Vorlauf](solo_group_run.md). Bei 1b gibt es keine innere Wiederholung. Die Angaben in mm/s beziehen sich auf die gleichen 2.070 X-Abstände wie bei der Referenz. Für abgebrochene Fahrten wird keine Geschwindigkeit hochgerechnet.

| Bild | Flash in Byte | Ohne E | E | E geteilt | Takte gesamt mit E | Timer1 eigen | Außerhalb aller IRQ |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1a Referenz | 247.996 | 64,38 | 58,45 | 58,44 | 3.718.457 | 2.565.607 | 798.231 |
| 1b | 248.062 | 78,25 | 69,08 | 68,97 | 3.146.324 | 2.638.093 | 199.574 |
| 2b | 248.596 | 76,91 | 69,44 | 69,21 | 3.129.934 | 2.765.654 | 56.666 |
| 3b | 248.410 | 80,25 | Abbruch | 76,36 | – | – | – |
| 4b | 248.410 | 81,63 | Abbruch | Abbruch | – | – | – |

Alle Bilder benötigen 5.594 Byte statisches SRAM. Für die E-Fahrt gewinnt 2b gegenüber 1b nur 16.390 Takte zwischen den X-Flanken. Gleichzeitig fehlen dem Vordergrund weitere 142.908 Takte. Bei der geteilten Fahrt von 3b bleiben nur 12.711 von 2.846.563 Takten außerhalb der Interrupts. Dieser Anteil sagt nichts über die längste einzelne Lücke aus.

Nur 1b besteht die [lokale Prüfung des Interruptbudgets](solo_group_prefix.md). Für 1b und 2b bestehen die [zusätzlichen Empfangsfenster](solo_group_rx.md). Alle neun vollständig beendeten Fahrten der vier Vorlaufbilder erfüllen die Positions-, Schritt-, E- und Zeitkontrollen des [Gruppenprüfers](solo_group_check.py). Es gibt keinen Beleg für dauerhafte Bedienbarkeit aus drei 20-mm-Fahrten.

## Auflösung des gleichzeitigen Timer0-Ereignisses

Bei 3b mit E fällt das erste Löschen des A-Flags im maskierten Anlauf mit dem natürlichen Ereignis des alten OCR0A zusammen. Der normale Prüfer beendet die Fahrt dort mit einer Modellgrenze. Der [separate Beobachter](solo_group_tie.py) untersucht ausschließlich diese Stelle. Er führt beide vorhandenen Timerordnungen parallel. Der AVR-Code ist derselbe.

In Takten seit dem Timer0-Ursprung liegt das Ereignis bei 123.430.833. Der Zähler ist von 158 auf 159 gewechselt. Nach 22 Takten steht das neue OCR0A auf 161. Nach 24 Takten löscht der zweite Schreibzugriff den Unterschied. Bis dahin blieben globale Interrupts und die A-Freigabe gesperrt. Es gab keinen Zugriff zum Lesen der Flags und kein neues A-Ereignis. Zähler, Register, ausstehende Ereignisse und künftige Termine sind wieder gleich. Beide Löschverläufe bleiben separat gespeichert. Die nächste A-Flanke liegt bei 123.431.025. Der spätere Abbruch ist von dieser Wahl unabhängig.

## Abbruchfolge

Der [Fehlerbeobachter](solo_group_stop.py) hält bei der ersten vollständigen thermischen Fehlerzeile an. Er bewahrt einen fehlgeschlagenen Lauf getrennt von erfolgreich abgeschlossenen Fahrten. Der [Prüfer](solo_group_stop_check.py) berechnet die Fristen aus den tatsächlichen Timerursprüngen, den letzten OCR-Schreibwerten und der gemeinsamen Vorteilerphase neu. Zeiten gelten ab Anwendungseintritt.

| Fall | Timer5-Flag | Timer3-Termin des letzten Grants | X-Anstiege bis Sperrbit | Weitere X-Anstiege | Takte bis letztem X-Anstieg ab Sperrbit |
|---|---:|---:|---:|---:|---:|
| 3b E | 124.075.008 | 126.572.800 | 1.537 | 231 | 424.599 |
| 4b geteilt | 124.075.520 | 126.536.192 | 1.537 | 245 | 450.413 |
| 4b E | 124.075.264 | 126.902.016 | 1.541 | 261 | 480.984 |

1. Der Hauptablauf hat die Fortschrittsfrist nicht mehr rechtzeitig erneuert. Zwischen den beiden beobachteten Eintritten in die Hauptschleife um das Sperrbit liegen 4.094.759 bis 4.165.787 Takte. Innerhalb dieser Lücke kann Vordergrundarbeit stattfinden, etwa während M400. Timer0 veröffentlicht für jeden ADC-Kanal weiterhin spätestens nach 393.513 Takten einen Wert. Es gibt keinen protokollierten ADC-Verlust.
2. In allen drei Spuren setzt der PWM-Dienst in Timer0 COMPB bei Takt 124.116.552 das Sperrbit `heaterLeaseFailed`. Die Timer3-Freigabe wird 14 Takte später entfernt. X4 ist zu diesem Zeitpunkt bereits niedrig und bleibt bis zur Fehlerzeile niedrig. Es folgt kein E-Puls mehr.
3. Der Eintrag im thermischen Fehlerprotokoll folgt 423.978 bis 480.388 Takte nach dem Sperrbit. Der erste Grund ist jeweils `LeaseExpired` (8) auf Systemkanal 2. Noch ein X-Anstieg liegt nach dem Schreiben des Grundes. Das Schreiben des Grundes und die verriegelte Druckabschaltung sind verschiedene Ereignisse. Zwischen dem Sperrbit und dem letzten X-Anstieg vergehen im längsten Fall 30,0615 ms.
4. Alle 134 bzw. 146 Bytes der Eingabe wurden gelesen. Es liegen Bestätigungen bis N17 vor, aber kein Aufruf von N18 M114. Die Ausgabe endet in der Beobachtung mit `RequestStop:` und `Error: THERMAL EMERGENCY`.

Die drei Fälle sind Gegenbeispiele auf lokalen Versuchsabbildern. Die Gegenproben verändern je sechs Felder. Alle 18 werden verworfen. Die Versuche messen weder das elektrische Abschalten am Gerät noch den mechanischen Nachlauf. Der Simulator modelliert Timer3/5-Flags bei Zugriffen, keinen gesonderten Timer3-Vektoreintritt und keinen physischen Watchdog-Neustart. Die Tabellen belegen keine allgemeine Reaktionsgrenze, auch nicht auf #2995.

## Reproduktion

Nach der [Vorbereitung](solo_group_run.md#wiederholung) mit leeren Zielverzeichnissen ausführen. Für 3b bleiben die getrennten Ergebnisse von dry und split vor dem erwarteten Modellhalt erhalten. 4b speichert die beiden Abbrüche als Fehlerfälle. Diese Dateien dürfen nicht als bestandene Bewegungsfahrten gezählt werden.

```sh
set -eu
for count in 1 2 3 4
do
    python3 -B "$R/solo_group_build.py" "$CURRENT" "$CLI" "$g/${count}b" "$count" prefix
done
python3 -B "$R/solo_group_prefix.py" "$OBJDUMP" "$g/1b" "$g/2b" "$g/3b" "$g/4b"
for count in 1 2
do
    pypy3 -B "$R/solo_group_rx.py" "$FW" "$NEW" "$BOOT" "$OBJDUMP" \
        "$g/${count}b" "$g/${count}b-run"
    python3 -B "$R/solo_group_rx_check.py" "$g/${count}b" "$g/${count}b-run"
    for case in dry wet split
    do
        python3 -B "$R/solo_group_check.py" "$count" "$g/${count}b-run/$case.json"
    done
done
if pypy3 -B "$R/solo_group_run.py" "$FW" "$NEW" "$BOOT" "$OBJDUMP" \
    "$g/3b" "$g/3b-run" >"$g/3b.log" 2>&1
then
    exit 1
fi
grep -F "('coincident same-bit event/clear outside model', 123430833, 2, 'W1C')" "$g/3b.log"
python3 -B "$R/solo_group_check.py" 3 "$g/3b-run/dry.json" "$g/3b-run/split.json"
pypy3 -B "$R/solo_group_tie.py" "$FW" "$NEW" "$BOOT" "$OBJDUMP" "$g/3b" "$g/3b-tie"
pypy3 -B "$R/solo_group_stop.py" "$FW" "$NEW" "$BOOT" "$OBJDUMP" "$g/4b" "$g/4b-run"
python3 -B "$R/solo_group_check.py" 4 "$g/4b-run/dry.json"
python3 -B "$R/solo_group_stop_check.py" "$g/3b-tie" "$g/4b-run"
```
