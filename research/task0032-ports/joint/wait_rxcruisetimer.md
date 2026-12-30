# X44 · Mindestabstand bis zur dritten E-Buchung

**X702 wird frühestens bei C + 2.573.249 fällig.** Damit bleibt
die dritte E-Buchung auch über das letzte Byte von N46 bei
+2.540.784 und weitere 1.919 Takte ausgeschlossen. C ist
120.474.342 auf Arduino #2995. Die Lesefrist selbst braucht
zusätzlich die Preise von Vordergrund, Timer0 und UART.

Der [Prüfer](wait_rxcruisetimer.py) verwendet die Bedingungen der
[zweiten Buchung](wait_rxsecondservice.md) und die zehn neuen
[Timer1-Pfade](wait_rxcruisex.md). Die Freigabe an X351 ist vor
X362 abgearbeitet. Damit gilt der bei X702 vorausgesetzte
E-Zustand. Die alte und die neue COMPA-Folge können sich nicht
überlagern. Eingeschlossen sind beide möglichen TOP-Varianten,
beide Wege zur Freigabe und ein noch laufender älterer Timer1.

## Bedingungen und Zeithorizont

Wie zuvor gilt die Rechnung bis zum ersten Verstoß gegen das normale
X/E-Profil, die gültigen Heizvergleiche und die angenommenen
Schreiberbedingungen. Sie setzt eine belegte Queue, einen neutralen
Skalenwert, ausgeglichenes Z und unveränderte N15-Bahn voraus.
Die gemeinsame Rechnung endet spätestens bei +2.920.033, unmittelbar
vor dem frühesten X913. Der nächste Timer3-Umlauf liegt selbst
bei Hinzurechnung von 1.220 und 9.800 Takten noch außerhalb.

Die neuen Pfade erhöhen keine der [bisherigen Grenzen](wait_rxsecondservice.md).
Für null bis vier verdrängte Stellen bleiben 777, 779, 887, 956
und 1.013 eigene Takte. Das ergibt bis zur COMPA-Auswahl 1.599,
bis zum Ende von COMPB 1.917 und bis zum Ende des Überlaufs
2.109 Takte. Damit bleiben auch die Mindestabstände gewahrt,
auf denen die Dienstzählung aufbaut.

## Fortschreibung der Flags

Bis zur Auswahl vergehen höchstens 1.220 Takte. Nach weiteren
163 Takten ist der vorläufige TOP wirksam. Alle vorherigen TOP
liegen über 1.600. Die Schranke von 9.451 Takten bis RETI ab
Auswahl und die konstante Periode 1.072 halten die Rechnung
unter 32.768. Von der letzten Probe bis RETI sind es weniger als
128 Takte, auch bei der Variante mit Zuschlag 160.

Für die Untergrenze addiert der Prüfer den frühesten Anker zur
Periode, zieht vier Takte ab und lässt den zusätzlichen Zählertakt
weg. Das ergibt 1.643 Takte je Intervall. Nur von X702 nach X703
sind es mindestens 1.755. Eine spätere Auswahl oder eine Anhebung
des endgültigen TOP kann den Folgetermin nur verzögern.

| Flag | Frühestens ab C |
|---|---:|
| X488 | 2.221.647 |
| X489 | 2.223.290 |
| X490 | 2.224.933 |
| X702 | 2.573.249 |
| X703 | 2.575.004 |
| X912 | 2.918.391 |
| X913 | 2.920.034 |

Mit aktiven Assertions und den fünf Ergebniszeilen samt LF.

```sh
python3 -B -m unittest joint.wait_rxcruisetimer_test
python3 -B joint/wait_rxcruisetimer.py "$SECONDSERVICE" "$FIRSTX" "$SECONDX" "$CRUISEX" "$MOTIONFG" | sha256sum
```

SHA-256 der Ergebniszeile samt LF
`b63cd33da122955c5aa6dbd1dd31dd1a8d7290a75e6e0e40ef705ef1939db15c`.
