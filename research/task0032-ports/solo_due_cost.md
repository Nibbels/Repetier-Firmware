# Solo · Was die nächste X-Flanke verzögert

Im lokalen X44-Bild `level` benötigt Timer1 auf der 80-mm-Fahrt 562.308 Takte **weniger** als das Soll der Bewegung. Trotzdem dauert das Messfenster 6.550.040 Takte **länger** als geplant. Der größte Posten sind die 5.443.514 eigenen Takte vom Eintritt in Timer1 bis zur jeweils nächsten X-Flanke. Das Vorziehen des Vergleichs in `ahead` greift genau dort an.

## Vom X-Anstieg zum nächsten X-Anstieg

Der [Prüfer](solo_due_cost.py) verwendet die 2.070 Abstände der 20-mm-Fahrt bei voller Geschwindigkeit und die mittleren 10.190 Abstände der 80-mm-Fahrt. Alle Zeiten sind CPU-Takte. Die erste Tabelle addiert die Anteile des gemessenen X-Abstands.

| Anteil | level 20 mm | ahead 20 mm | level 80 mm | ahead 80 mm |
|---|---:|---:|---:|---:|
| Soll mit 1.072 Takten pro Abstand | 2.219.040 | 2.219.040 | 10.923.680 | 10.923.680 |
| Abtastung und Vergleich | 60.030 | 60.030 | 295.510 | 295.510 |
| Vorziehen des Vergleichs | 0 | −662.080 | 0 | −3.260.800 |
| IRQ vor Abtastung | 3.758 | 4.752 | 19.596 | 36.271 |
| Spätere Fälligkeit durch Mindestabstand zum TOP-Schreiben | 706 | 65.646 | 3.818 | 320.862 |
| IRQ ab Fälligkeit bis zur Auswahl | 36.046 | 26.298 | 183.596 | 138.344 |
| Sonstige Zeit ab Fälligkeit bis zur Auswahl | 4.604 | 5.147 | 19.457 | 21.796 |
| Timer1 selbst bis zum nächsten X-Anstieg | 1.105.936 | 1.105.686 | 5.443.514 | 5.442.866 |
| Verschachtelte IRQ bis zum nächsten X-Anstieg | 121.043 | 68.259 | 584.549 | 305.450 |
| **Gesamtdauer** | 3.551.163 | 2.892.778 | 17.473.720 | 14.223.979 |

Der Termin ergibt sich aus dem späteren von zwei Zeitpunkten. Der erste liegt beim X-Anstieg plus 1.072 und 29 Takten sowie dem IRQ-Anteil vor der geschützten Zählerprobe. Bei Wiederverwendung des Intervalls zieht `ahead` 320 Takte ab. Auf der 20-mm-Fahrt gilt das erstmals im zweiten Abstand. Der andere Zeitpunkt liegt 148 Takte nach dem abschließenden Schreiben von OCR1A. Den tatsächlich fälligen Vergleich und die spätere Auswahl des Vektors prüft das Skript für jeden Abstand getrennt.

## Wo die CPU-Zeit verbraucht wird

Diese zweite Aufteilung erfasst dieselbe Dauer. Jeder Takt zählt nur einmal, auch wenn ein verschachtelter Interrupt über den nächsten Fälligkeitszeitpunkt hinausläuft.

| Anteil | level 20 mm | ahead 20 mm | level 80 mm | ahead 80 mm |
|---|---:|---:|---:|---:|
| Timer1 selbst | 2.105.616 | 2.177.788 | 10.361.372 | 10.717.374 |
| Alle anderen IRQ | 341.103 | 288.486 | 1.680.610 | 1.421.416 |
| Außerhalb aller IRQ | 1.104.444 | 426.504 | 5.431.738 | 2.085.189 |
| **Gesamtdauer** | 3.551.163 | 2.892.778 | 17.473.720 | 14.223.979 |

Bei `level` auf 80 mm beanspruchen alle Interrupts zusammen 12.041.982 Takte. Das übersteigt das Soll bereits um 1.118.302 Takte. Die Werte hängen von der beobachteten IRQ-Last ab. Eine geänderte Dauer verschiebt auch die Zahl und Lage der Interrupts.

Bei `ahead` greift die Untergrenze für den nächsten Vergleich auf 80 mm in 2.314 von 10.190 Abständen. Von den 320.862 zusätzlichen Takten entfallen 2.980 auf den eigenen Timer1-Ablauf und 317.882 auf die Überschreitung durch verschachtelte Interrupts nach der Zählerprobe. Die beiden modellierten Reihenfolgen des Timer0-Ereignisses und der gleichzeitigen Löschung bei Takt 134.272.241 stimmen nach 24 Takten wieder überein. Für diese Fahrt wird die [separat aufgezeichnete Spur](solo_due_tie.py) verwendet.

## Prüfung und Grenzen

Die festgelegten Pfade im Timer1-Kontrollflussgraphen ergeben beim gewöhnlichen Schritt ohne E-Buchung und ohne Z-Fehler 1.004 Takte für `level` und 1.039 für `ahead`. Beide benötigen 522 Takte bis zum X-Anstieg und 126 weitere bis zum X-Abfall. Die verknüpften Befehle bestimmen die Kosten der Zählerlesung und des abschließenden TOP-Schreibens. Der Prüfer gleicht diese Rechnung mit GPIO-, OCR- und IRQ-Zeiten ab. Die Spur liefert die Kosten abweichender Pfade. Das Verfahren prüft weder Eindeutigkeit aller internen Verzweigungen noch eine Laufzeitobergrenze.

Nach den lokalen Läufen mit dem jeweiligen Bild und der passenden abgeschlossenen Spur prüfen.

```sh
for name in level ahead
do
    python3 -B "$R/solo_due_cost.py" "$OBJDUMP" "$g/$name" "$g/$name-run/ramp.json"
done
python3 -B "$R/solo_due_cost.py" "$OBJDUMP" "$g/level" "$g/level-run/wet.json"
python3 -B "$R/solo_due_cost.py" "$OBJDUMP" "$g/ahead" "$g/ahead-long/wet.json"
```
