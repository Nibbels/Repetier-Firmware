# RF2000 Solo · Gleicher Weg mit drei verschobenen Zwischenzielen

Die unveränderte Referenz braucht im [Hostmodell mit Platzwartezeit](solo_space_host.md) für 20.000 X-Schritte je nach Aufteilung 375,18 oder 98,03 s. Dazu genügen drei um jeweils einen Schritt vorgezogene Zielpositionen auf derselben Geraden. Die Zahl der Befehle, der Vorschub, das Angebot und die Endlage bleiben gleich.

## Eingaben und Gegenproben

Der [Test](solo_transitions.py) verwendet 5.000 absolute X-Ziele bei F5880. Ab dem zweiten G1 beträgt der angebotene Abstand achtmal 83 ms, anschließend 73 ms und ab G1 950 jeweils 1 ms. Die Referenz fährt vier Schritte je G1. Der Test vermindert nacheinander das Ziel von G1 1200, 1202 und 1204 um einen X-Schritt. Aus zwei Strecken zu je vier Schritten werden drei und fünf Schritte. Der Test prüft die tatsächlichen Längen jeder Zeile.

| Geänderte Ziele | Freigegebene Doppelplätze von G1 1202 bis 1209 | Wartezeit in Takten | Alter bei G1 1209 | Geplante Grenze in Schritten/s | Modellzeit in s |
|---:|---:|---:|---:|---:|---:|
| 0 | 4 | 9.353.504 | 593 ms | 54 | 375,18 |
| 1 | 5 | 11.723.880 | 741 ms | 54 | 360,68 |
| 2 | 6 | 14.094.256 | 889 ms | 54 | 343,56 |
| 3 | 7 | 16.464.632 | 1.037 ms | 14.939 | 98,03 |

Während dieser acht Aufnahmen werden noch ältere Doppelplätze abgearbeitet. Neue ungleiche Strecken lassen sich seltener zusammenfassen. Dadurch muss der Planer häufiger auf die Freigabe warten. Zusätzlich zur Wartezeit vergehen immer 128.000 Takte. Erst bei drei Änderungen überschreitet das Messfenster die Sekundengrenze. Die [Altersprüfung](solo_low.md) verwirft die Begrenzung. Alle vier Fahrten haben neun Leerläufe, 13 innere Halte und dieselbe größte X-Lücke von 1.699.905 Takten. Die geplante Grenze ist kein gemessener Flankenabstand.

Eine fünfte Fahrt behält vier X-Schritte bei und beginnt ab G1 1200 mit E = ΔX/16 je Zeile, Advance 20. Hier verfällt das Fenster schon bei G1 1208 nach sieben Intervallen und 1.037 ms. Die neue Messung ist bei G1 1209 erst 148 ms alt. Der Test prüft den Zeitpunkt des Verfalls getrennt vom Alter am Ende der acht Aufnahmen. Das Ergebnis sind 1.746 Netto-E-Schritte, drei E-Rückpulse, neun Leerläufe und 14 innere Halte in 104,33 s.

## Wiederholung

Wie beim [Platztest](solo_space_host.md) mit den dort beschriebenen Eingaben und Abhängigkeiten ausführen.

```sh
python3 solo_transitions.py /pfad/zu/1b16d032 /pfad/zu/2995.zip
```

Der Zeitgeber im Hostmodell ist ideal. Weder V2-Leitung und Parser noch die Ausführungszeit der periodischen Dienste werden damit nachgewiesen. Die fünf Fälle gehören zum Vergleich jeder geänderten Nachschubregel.
