# X44 · Timer3 und Timer5 über den Zählerüberlauf

**Die Heizfrist und die Fortschrittsfrist reichen am bestätigten
Schleifenkopf bis über B28933 hinaus.** Beide Vergleiche liegen
hinter dem nächsten Umlauf ihres 16-Bit-Zählers. Der
[Prüfer](wait_rxlatelease.py) verwendet dieselben
[Schreiber und Fristprüfungen](wait_rxcruiselease.md) wie beim
früheren Nachweis. Die Zeiten sind CPU-Takte relativ zu
C = 120.474.342 auf Arduino #2995.

## Anschluss an die vorige Frist

Der [bisherige Schnitt](wait_rxpostlease.md) bei +4.398.221 trägt
auch über B28543 bei +6.779.610. Bis zur neuen Rückkehr bei
+6.862.605 bleiben selbst mit den alten Zielen mindestens 428
Schritte auf Timer3 und 491 auf Timer5. Am [neuen Schleifenkopf](wait_rxnextcut.md)
ist die Temperaturverwaltung abgeschlossen. Der Speicher mit
Registern, die Startzeiten, die letzten Zielschreibzugriffe und
die zugehörigen Freigaben stimmen in der geprüften Vorgeschichte
überein. Für Timer5 wird jeder frühere Abschnitt nochmals gegen
die fortlaufende Teilertaktfolge geprüft.

| Ab dem neuen Schnitt | Timer3 A | Timer5 A |
|---|---:|---:|
| Letzter Schreibabschluss | +6.841.719 | +6.852.420 |
| Gespeicherter Vergleich | 10.719 | 10.731 |
| Vergleich auf fortlaufender Achse | 76.255 | 76.267 |
| Nächster Umlauf | +7.297.562 | +7.305.242 |
| Abstand am Schnitt in Zählerschritten | 12.419 | 12.461 |
| Rest bei +8.383.673 in Zählerschritten | 6.477 | 6.519 |
| Erste Verletzung bei unverändertem Ziel | +10.040.602 | +10.051.354 |
| Vergleichsflag bei unverändertem Ziel | +10.041.882 | +10.052.634 |

Der Prüfer zählt ab dem letzten gemeinsamen Bezugsabschnitt vor C.
Ein Zählerschritt kostet 256 CPU-Takte. Zu jedem Zielwort wird
der vorwärts gerechnete Abstand modulo 65.536 gebildet. Nur Werte
von 5 bis 12.500 sind zulässig. Da dieses Intervall kürzer als
ein Umlauf ist, ergibt sich genau ein zulässiger Vergleich auf
der fortlaufenden Achse. Bei jedem gemessenen Timer3-Schreibabschluss
bleiben 12.499 oder 12.500 Schritte.

Für den Stand a beim Schnitt, den späteren Stand b und das erste
Ziel n gilt b + 5 ≤ n ≤ a + 12.500. Jede neue erfolgreiche
Reservierung ab einem Stand s zwischen a und b setzt daher ein
Ziel s + 12.500 ≥ n. Die Prüfung umfasst 2.528 Takte über den
letzten Kalendertakt +8.381.145 hinaus. Für diese Zeit braucht
sie keine weitere Reservierung.

Timer3 B bleibt im Profil mit [Bettanforderung null](wait_rxpostfg.md)
gesperrt. Sein Vergleichswert null kann beim Umlauf ein Flag
setzen. Das Flag ist durch TIMSK3 maskiert. Die Heizanforderung
für E0 am Schleifenkopf beträgt 250, TIMSK3 ist 2. Es gelten
weiterhin die geprüften Schreiber, laufende Timer ohne Reset und
ein störungsfreier Ablauf. Der Timer3-Überlauf TOV3 erfordert eine
eigene [Zeitrechnung](wait_rxlategrid.md). Keine Hardwarefreigabe.

## Wiederholung

Mit aktiven Assertions die Verzeichnisse der vier Referenzfahrten
und vier Timer5-Protokolle, die Ergebniszeile POSTLEASE samt LF und
die geprüfte Datei aus 8.704 Speicherbytes mit 32 angehängten
Registern übergeben. Alternativ sind anstelle der Datei die
[sechs Simulationseingaben](wait_rxphase.md) möglich. Die
[Tests](wait_rxlatelease_test.py) prüfen auch ein Zielwort null,
vier statt fünf Restschritte und den letzten zulässigen Takt.
SHA-256 von WAIT_RXLATELEASE mit LF
`d11fbaf73961d69ae4c78d0e3c8601b6c894491696b0d107d2feeae089fdd5e2`.
