# X44 · Timer1 und COMPA im Bremsabschnitt von N15

**Die vierte E-Buchung liegt frühestens bei C + 3.309.563,
der letzte Schritt X1402 bei +4.328.702.** Das sind Untergrenzen
für die jeweiligen Flags auf Arduino #2995 bei wirksamer
Austrittsrate 987. C ist 120.474.342. Der Schritt X1402 selbst
liegt außerhalb der Rechnung.

## Fortsetzung der Timergrenzen

Der [Prüfer](wait_rxbraketimer.py) verbindet den
[Übergang zur Konstantfahrt](wait_rxcruisetimer.md) mit
[der Bremsgrenze](wait_rxbrakex.md) und den
[letzten inneren Schritten](wait_rxbrakelate.md). Vorausgesetzt
sind unverändert die normale N15-Bahn, die fixierte Reservierung
mit wirksamer Austrittsrate 987, keine externe Bremsanforderung,
kein E-Verbot, die gültigen Uhren und Heizvergleiche und der
[belegte Ring](wait_rxbrakefg.md). Die spätere Temperaturverwaltung
darf laufen.

Auch mit den zusätzlichen Timer1-Pfaden bleiben die Preise für
null bis vier verdrängte Stellen 777, 779, 887, 956 und 1.013.
Das ergibt wieder höchstens 1.599 Takte bis zur Auswahl von A,
1.917 bis zum Abschluss von B und 2.109 bis zum Ende des
Überlaufs. Alle Pfade haben mehr als vier garantierte Öffnungen.
Bei 2.393 eigenen Takten und den
[Dienstzahlen für 9.800 Takte](wait_rxsecondservice.md)
reichen 9.702 Takte ab Timer1-Auswahl bis RETI.

Die längste verwendete Periode beträgt 14.659 bei X1401.
Einschließlich 1.220 Takten zur Auswahl, der obigen 9.702 und
fünf Takten Zuschlag sind das 25.586 und damit weniger als
32.768. Der Prüfer kontrolliert für jeden Schritt und jeden
zulässigen Pfad den rechtzeitigen Wechsel auf TOP 61.000 sowie
weniger als 128 Takte von der Endprobe bis RETI. Der Fall einer
Austrittsrate null mit Periode 47.338 ist hier ausgenommen.

## Fortschritt ab den Rückkehrpunkten

Bei den [beiden Rückkehrpunkten](wait_rxlatercuts.md) kann das
nächste Flag bereits anstehen. Der Prüfer setzt es vorsorglich
1.220 Takte vor dem jeweiligen Schnitt an. Ab diesem Flag rechnet
er je Schritt mit 575 Takten bis zum Anker, der jeweiligen Periode
und vier Takten Abschlag. Die längeren Wege mit E-Buchung bleiben
dadurch ebenfalls erfasst.

| Ausgangspunkt | Nächstes geprüftes Flag | Frühestens ab C |
|---|---|---:|
| X705 bei +2.689.012 | X913 | 3.027.893 |
| X986 bei +3.195.133 | X1052 | 3.309.563 |
| X986 bei +3.195.133 | X1402 | 4.328.702 |

Schon ab X705 ist X1052 bis zum zweiten Schnitt ausgeschlossen.
Der E-Saldo ist an beiden Schnitten null. Für X1052 gilt ab der
TCNT0-Probe die gleiche Folge wie bei [X702](wait_rxcruisea.md).
Die Abstände bis zum Anker sind mindestens gleich groß, alle vier
Folgeperioden mindestens 1.072 Takte lang. Der Pulsdienst endet
vor X1054, der letzte Sperrdienst spätestens 6.096 Takte nach
der Probe und damit vor X1056. Das setzt voraus, dass die
jeweiligen Dienste innerhalb des geprüften Horizonts liegen.

Der Prüfer liest die zehn geprüften Zeilen in der Reihenfolge
von `PINS`. SHA-256 der Zeile `WAIT_RXBRAKETIMER` einschließlich LF
`4224832601fcbdb582a95879045b723807a68dbd53c41c690faa4c9f3babbfb7`.
[Grenztests](wait_rxbraketimer_test.py) prüfen auch ein bereits
anstehendes Flag und die letzte Periode. Keine Hardwarefreigabe.
