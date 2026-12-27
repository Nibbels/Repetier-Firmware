# Solo · Wann der Vorlauf tatsächlich greift

**1b bleibt ein Versuch.** Der frühe Vergleich verbessert die lange Gerade. Auf 253 kurzen Linien zieht er keinen einzigen Termin vor. Allein die Bedingung kostet in diesem Abschnitt je nach Sendepause 114.043 bis 116.759 CPU-Takte. Die Geschwindigkeit schwankt stärker und der E-Motor macht bei gleicher Endposition zusätzliche Rückschritte.

## 256 G1 mit E und fünf Sendefreigaben

Der [V2-Strom](solo_endpoint_print.md#sendepause-vor-n238) beginnt nach dem Kaltstart mit G28 und der vorbereiteten Position X9,4 Z0,2. Der erste binäre G1 fährt auf X0,2 zurück, danach folgen 255 Strecken zu je 0,2 mm. Die Pause verschiebt nur den frühesten Sendebeginn von N238. Je Zeile gilt links der Wert von #2995, rechts der des [lokalen Einzelschritts 1b](solo_group_stop.md). Alle Zeitwerte außer den Spalten mit ms sind CPU-Takte bei 16 MHz.

| Pause | Kleinste Belegung bis N238 | X-Abstand N237 zu N238 | Zeit N17 bis N269 | Streuung in % | E rückwärts im Drucklauf |
|---|---:|---:|---:|---:|---:|
| 0 ms | 39 / 39 | 4.170 / 4.169 | 26.566.895 / 26.682.154 | 11,96 / 13,37 | 7 / 9 |
| 200 ms | 14 / 13 | 4.093 / 4.350 | 27.324.774 / 27.468.829 | 13,86 / 15,15 | 7 / 9 |
| 275 ms | 2 / 2 | 49.214 / 49.218 | 28.094.749 / 28.250.696 | 16,94 / 18,08 | 20 / 21 |
| 500 ms | 0 / 0 | 3.618.019 / 3.699.054 | 31.342.910 / 31.543.877 | 20,92 / 21,82 | 15 / 17 |

N17 bis N269 umfasst 7.710 steigende Flanken und 7.709 Abstände. Für die Streuung werden 245 Geschwindigkeiten aus den ersten X-Flanken von N und N+8 bestimmt. Jede Strecke verwendet ihre tatsächliche Schrittzahl. Angegeben ist die Standardabweichung der Grundgesamtheit geteilt durch den Mittelwert. Das Messfenster schließt die Unterbrechung ein. Aus der Streuung folgt keine Aussage über ein reales Druckbild.

Bei 500 ms leeren beide Varianten die Schlange nach N237 genau einmal. Bis zum ersten der vier Warteplätze für N238 vergehen 3.168.381 bzw. 3.248.540 Takte. Bei den kürzeren Pausen gibt es keinen vorzeitigen Leerlauf. Bei 1b teilen sich zusätzlich N140 und N141 einen Eintrag. Der Prüfer gleicht jedes Ausscheiden mit der erreichten X-Position ab.

## Vergleich der Messfenster

Der Weg bis zur ersten X-Flanke von N17 verkürzt sich bei 1b ab der ersten X-Flanke des Druckstroms in allen vier Fällen um 120.465 Takte. Deshalb ist die Bilanz über den gesamten Weg günstiger als im Abschnitt mit kurzen Linien. Differenzen in ms, positives Vorzeichen bedeutet mehr Zeit für 1b.

| Pause | N17 bis N269 | Erste bis letzte X-Flanke | Aufruf N15 bis Aufruf M114 | Kosten der Bedingung N17 bis N269 in Takten |
|---|---:|---:|---:|---:|
| 0 ms | +7,20 | −0,34 | −1,27 | 116.759 |
| 200 ms | +9,00 | +1,46 | +0,38 | 115.807 |
| 275 ms | +9,75 | +2,23 | +1,11 | 114.211 |
| 500 ms | +12,56 | +5,03 | +3,78 | 114.043 |

Alle acht Läufe lesen jeweils 5.734 Bytes. Bis zum Lesen des UART-Registers vergehen höchstens 948 bzw. 898 Takte, bis zur Überlaufquittung von Timer0 höchstens 1.013 bzw. 958. Die Prüfung umfasst die 259 nummerierten Bestätigungen, die EEPROM- und Mesh-Identitäten, die Heizfreigabe, die Positionen zu allen 266 Befehlsaufrufen und die Flanken von XYZ und E. Die letzten Schritte enden während M400 vor M114, auch der letzte COMPA-Dienst ist dann beendet. Der Zustand ist X 7.802, Y 0, Z 254 einschließlich −2 Korrekturschritten, E netto 896. X4 ist am Ende aus, X44 bleibt im Auto-Betrieb an. Diese vier Pausen ersetzen keine Untersuchung aller Phasen auf 1b.

## Kosten des Vergleichs

Der [Beobachter](solo_group_feed.py) zeichnet im gebundenen 1b-Bild die ausgeführten Stellen ab `0x2dc5e` bis unmittelbar vor die gemeinsame Addition bei `0x2dc8a` auf. Die Subtraktion um 320 Takte beginnt bei `0x2dc94`. Der [Prüfer](solo_group_feed_check.py) gleicht die Zweige mit dem 32-Bit-Periodenwert, dem zugehörigen X-Anstieg und der Eigenzeit nach Abzug verschachtelter Interrupts ab. Je nach Ausstieg kosten die beobachteten Wege 3, 5, 17 oder 31 Takte. Die Werte beschreiben den Block im erzeugten Programm. Eine Differenz der Gesamtlaufzeiten schließt auch andere Codeanordnung, Interruptphasen, Bewegungszusammenfassung und Nachschub ein.

Alle vier Ströme nehmen den Abzug ausschließlich nach den X-Anstiegen 490 bis einschließlich 912 des ersten G1. Jede dieser 423 Perioden hat 1.072 Takte. Zwischen der ersten Flanke von N17 und der letzten von N269 werden jeweils 7.457 Entscheidungen beobachtet, mit Perioden ab 1.561 Takten. Die Obergrenze des Versuchs liegt bei 1.280. An Segmentenden und auf anderen Rückwegen wird diese Bedingung nicht ausgeführt.

## Gegenprobe über 80 mm

Bei der [langen Bewegung mit E](solo_group_long.md) greift der Vorlauf im mittleren Bereich 10.190 von 10.190 Mal. Die Zweigprüfung samt Abzug benötigt dort 315.890 Takte. Die Eigenzeit zwischen zwei X-Anstiegen setzt sich aus dem Rest des ersten und dem Anfang des nächsten Timer1-Aufrufs zusammen. Die Zeiten außerhalb von Timer1 und alle eingeschobenen Interrupts sind abgezogen.

| Bild | Rest gesamt | Anfang gesamt | Günstigstes Intervall eigen | Anzahl dieses Minimums | Eigenzeit über 10.190 × 1.072 |
|---|---:|---:|---:|---:|---:|
| 1a | 6.516.294 | 6.110.968 | 1.229 | 8.678 | 1.703.582 |
| 1b | 6.872.944 | 6.111.396 | 1.264 | 8.490 | 2.060.660 |

Selbst der rechnerische Abzug aller 315.890 Takte vom gemessenen Timer1-Aufwand von 1b ließe noch 1.744.770 Takte über dem Soll. Das ist eine Gegenrechnung für diese Beobachtung. Ein Neuübersetzen kann auch die übrigen Kosten ändern. Die Zahlen begrenzen weder ein neu entworfenes Verfahren noch sämtliche Eingaben. Sie zeigen, warum allein ein anderer Zeitpunkt der Auslösung hier nicht genügt.

## Reproduktion

Die [Referenz samt Pausen](solo_endpoint_print.md#sendepause-vor-n238) und den [80-mm-Vergleich](solo_group_long.md#reproduktion) vorbereiten. Für jede Wiederholung ein neues Ausgabeverzeichnis verwenden, Assertions aktiv lassen. Der gemeinsame Runner nennt die Ausgabe auch beim V2-Strom `wet.json`.

```sh
set -eu
for ms in long 0 200 275 500
do
    pypy3 -B "$R/solo_group_feed.py" "$ms" "$FW" "$NEW" "$BOOT" "$OBJDUMP" \
        "$g/1b" "$g/f$ms"
done
python3 -B "$R/solo_group_feed_check.py" base "$g/1a-long/wet.json" \
    "$out/pause-0.json" "$out/pause-200.json" "$out/pause-275.json" "$out/pause-500.json"
python3 -B "$R/solo_group_feed_check.py" trial "$g/flong/wet.json" \
    "$g/f0/wet.json" "$g/f200/wet.json" "$g/f275/wet.json" "$g/f500/wet.json"
```

Der zweite Prüflauf verlangt zusätzlich elf verworfene Änderungen an den Messdaten der 500-ms-Fahrt. In der Entwicklung stimmten alle fünf beobachteten Abläufe nach Entfernen des zusätzlichen Felds `decisions` vollständig mit der jeweiligen Wiederholung ohne Instruktionsbeobachtung überein. Kein Einsatz am Gerät. `releaseProof=False`.
