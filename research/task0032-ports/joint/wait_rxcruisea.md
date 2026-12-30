# X44 · Abschaltung von COMPA nach der dritten E-Buchung

**Der Pulsdienst ist vor dem Flag von X704 beendet. Der Sperrdienst
ist vor dem Flag von X706 einschließlich RETI zurückgekehrt.**
Für X704 und X705 bleiben damit höchstens die 145 Takte des
Sperrdiensts. Die kleinste rechnerische Reserve zu X706 beträgt
29 CPU-Takte.

## Voraussetzungen

Arduino #2995, normaler Lauf von N15 unter den [Timer1-Bedingungen
ab X488](wait_rxcruisetimer.md). Der [Prüfer](wait_rxcruisea.py)
verlangt vom späteren der Ereignisse Flag und Freigabe bis zur Auswahl
jeweils höchstens 1.599 Takte. Diese [Antwortzeit](wait_rxsecondservice.md)
muss für beide COMPA gelten. Der relative Nachweis verlängert keinen
absoluten Horizont. Eine Anwendung über C + 2.920.033 hinaus erfordert
die entsprechende Fortsetzung des Zeitnachweises.

Die [erste Pulsfolge](wait_rxsecondservice.md) ist bereits vor X362
abgearbeitet. Bei X702 ist die Richtung positiv und der Saldo vor dem
Buchen null. Mit dem neuen Saldo eins und Wartezeit null folgen genau
ein Puls und die Abschaltung. Die [nächste Buchung](wait_rxfirste.md)
steht erst bei X1052 an.

## Zeit ab der Zählerprobe

Alle Zahlen beziehen sich auf das Ende des IN bei `0x2ee12`. Ist
die alte Differenz aus OCR0A und TCNT0 genau 0 oder 1, bleibt das
Ziel erhalten und TIMSK0 ist nach acht Takten geschrieben. Für die
übrigen 254 Differenzen gilt d = 2 bei 26 Takten. Die komplette
[Startfolge](wait_rxcruisex.md) liegt unter Interruptsperre. Bei
neuem Ziel liegt der nächste mögliche alte Gleichstand frühestens nach
65 Takten, der neue Flagtermin frühestens nach 129 Takten.

Der erste Tick streng nach der Probe plus d weitere Ticks liefert
das Flag. Für das zweite Flag zählt der Tick streng nach der
weiteren IN-Lesung bei Auswahl + 184, danach 37 weitere Ticks.
Beide Abbildungen sind monoton. Der Prüfer darf daher beide
Auswahlen um die vollen 1.599 Takte verzögern. Er maximiert über
alle 64 Ticklagen und berücksichtigt den Gleichstand mit dem IN.

| d | E-Flanke spätestens | Erstes RETI bis | Zweites Flag bis | Letztes RETI bis |
|---:|---:|---:|---:|---:|
| 0 | 1.778 | 1.894 | 4.224 | 5.968 |
| 1 | 1.842 | 1.958 | 4.288 | 6.032 |
| 2 | 1.906 | 2.022 | 4.352 | 6.096 |

Vom Ende der Probe bis zum Anker verbleiben mindestens 687 − 577
beziehungsweise 705 − 577 eigene Takte. Das folgt auch bei
verschiedenen Wegen zu den beiden Extremwerten, weil jede Ausführung
beide Messpunkte durchläuft. Eingeschobene Dienste können die
Differenz nur vergrößern. Für X703 kommen die Periode 1.072 und
der Abschlag von vier Takten hinzu. Ab dort liefert der Anker
mindestens 575 Takte und der nächste Vergleich folgt frühestens
nach jeweils 575 + 1.072 − 4 = 1.643 Takten.

| d | Bis Anker mindestens | X703 frühestens | X704 frühestens | X705 frühestens | X706 frühestens | Reserve zu X706 |
|---:|---:|---:|---:|---:|---:|---:|
| 0 | 110 | 1.178 | 2.821 | 4.464 | 6.107 | 139 |
| 1 | 110 | 1.178 | 2.821 | 4.464 | 6.107 | 75 |
| 2 | 128 | 1.196 | 2.839 | 4.482 | 6.125 | 29 |

In allen drei Fällen ist sogar das zweite Flag bereits vor X705
sichtbar. In den vier Referenzfahrten endet der Sperrdienst bei
C + 2.685.227, dort schon 195 Takte vor X704. Diese Beobachtung
ist keine Voraussetzung. Die [Gegenproben](wait_rxcruisea_test.py)
laufen die Ticks einzeln ab und verwerfen Gleichstand mit X706.
Bei einem angenommenen Verzug von 1.608 Takten springt der späteste
zweite Flagtermin um einen Tick. Die Grenze zu X706 wäre damit
rechnerisch verfehlt.

Mit aktiven Assertions und den beiden Ergebniszeilen samt LF ab
`research/task0032-ports` ausführen.

```sh
python3 -B -m unittest joint.wait_rxcruisea_test joint.wait_rxsecondservice_test joint.wait_rxfirste_test
python3 -B joint/wait_rxcruisea.py "$FIRSTE" "$CRUISEX" "$W/observe4" | sha256sum
```

SHA-256 der Ergebniszeile samt LF
`d68ff7808135a6fee7c87067730b9ab58fcacfa4f7c86662cf30a3c1b1d349e8`.
Keine Freigabe am Gerät.
