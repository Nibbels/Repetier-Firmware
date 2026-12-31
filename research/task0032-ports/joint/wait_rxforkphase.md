# X44 · Die 640 Startlagen von N238 bis N243 bei 275 ms

**Die erste Lesung ist in allen 640 Lagen nach spätestens 1.279
Takten abgeschlossen, sofern die vier Zeitbedingungen unten gelten.**
Der [Prüfer](wait_rxforkphase.py) für Arduino #2995 lässt die
Bearbeitung beider Meldungen von B33626 zu. Er braucht weder eine
feste Rückkehrzeit von X8100 noch eine Beobachtung des Haltedienstes.

Die [Wiederholung ab dem Kaltstart](wait_rxforkforward.md) bestätigt
die vier Bedingungen für das simulierte Profil. Sie dient auch zum
Abgleich der tatsächlichen Lesungen. Das größte Einzelalter beträgt
622 Takte bei Δ = −258 in N243, Byte 11. Die rechnerische Obergrenze
für Rang null schöpft dagegen das gesamte erlaubte Zeitfenster aus.

## Zwei Zeitbezüge

Fest ist T = C + 27.547.637. Nur die 132 Byteenden verschieben sich
auf T + Δ + 640 i mit −320 ≤ Δ ≤ 319 und 0 ≤ i ≤ 131. Der Prüfer
verlangt sechs unmittelbar aufeinanderfolgende Pakete zu je 22 Bytes
und prüft die Hostkredite einschließlich des nachgereichten N243.
Die Timer0-Termine bleiben unverändert.

| Ereignis | Voraussetzung ab T | Bereich im Modell ab T |
|---|---:|---:|
| Ende des Abschaltens nach X8093 | vor 26.055 | 25.014 bis 25.540 |
| Flag von X8103 | ab 59.495 | 59.519 bis 59.938 |
| RETI von X8106 | bis 75.260 | 73.681 bis 74.450 |
| Flag von X8108 | max(81.498, 81.261 + Δ) bis 83.463 | 81.498 bis 82.676 |

Beim letzten Flag gilt zusätzlich zur absoluten Untergrenze der
Abstand vom **verschobenen** ersten Byteende. Dieser beträgt im
Modell 81.261 bis 82.772 Takte. Genau 95 Starts unterschreiten die
frühere Schwelle von 81.887. Die gemeinsame Rechnung prüft den
Abstand in jedem Einzelfall. Zwei getrennte Minima der absoluten
Zeiten von Byte und Flag würden dafür nicht genügen.

## Zusammenhängende Wartezeiten

Die [Rangrechnung](wait_rxforkrank.md) umfasst je Phase 132 erste,
131 zweite und 130 dritte Lesungen. Über alle Phasen sind es
**251.520 Fälle**. Die Indizes der Tabelle bezeichnen den Beginn
der Wartezeit. Die höheren Ränge laufen über jede innere Grenze
hinweg. Die Lesefristen betragen 1.279, 1.919 und 1.919 Takte.

| Beginn bei Index | Fälle | Rang 0 | Rang 1 | Rang 2 |
|---|---:|---:|---:|---:|
| 0 bis 114 | 220.800 | 1.224 | 1.706 | 1.790 |
| [115 bis 123](wait_rxforkpair32.md) | 17.280 | 1.279 | 1.779 | 1.863 |
| [124 bis 131](wait_rxforklate8.md) | 13.440 | 1.274 | 1.701 | 1.840 |

* Für den [Halt nach X8100](wait_rxforkwide.md) werden alle
  Fälligkeiten in die verschobenen Bytekoordinaten übersetzt.
  Wäre B33626 vor der Auswahl von X8100 bereits beendet, ergäbe
  sich über alle Phasen als früheste Rückkehr von X8106 der Wert
  75.261, erstmals bei Δ = +49. Das liegt einen Takt über der
  vorausgesetzten Grenze. Spätestens 75.260 − 18.952 − 1.944
  + 4.032 = 58.396 endet der Halt. Die Unterscheidung zwischen
  einem einzelnen Timer1 und dem Paar X8100/X8101 wird bei B33626
  und B33627 jeweils 1.887 Mal gebraucht.
* Bei gleichzeitig möglichem B33632 und O9037 ist der erste
  A-Folgedienst im engsten Fall einen Takt zu spät, um die
  Auswahl zu verzögern. Das betrifft Index 120 bei Δ = +293.
* Zusammen mit B33633 würde das Paar X8107/X8108 ein Flag bis
  81.489 erfordern. Bei B33634 ist X8109 frühestens bei 85.083
  ab dem verschobenen Byteende möglich. Der letzte mögliche
  Eingriff läge dort bei 85.081.

Als Eingang dienen der Dispatcher bei +27.544.678 und der Zustand
bei +27.547.078. Die [Timer1-Pfade](wait_rxforkmovetime.md) und die
Z-Höhe bis einschließlich X8111 decken den verlängerten Nachlauf
bis +27.633.715 ab. Zum frühesten weiteren Timer1-Flag bleiben
691 Takte. Die Bedingungen des [G1-Profils](wait_rxforkwide.md)
zu Auftragsfolge, Ring, Interruptkosten, Heizfreigaben und
unveränderter Vorgeschichte gelten weiter. Ein Wegfall der vier
Zeitbedingungen bei anderen Vorgeschichten und die Hardwareabnahme
sind offen.

## Wiederholung

Ab research/task0032-ports mit den [Boot-Eingaben](wait_rxforkboot.md),
den Quellen von #2995 und dem [Zustandsverzeichnis](wait_rxforkfgboot.md).
Für den zweiten Befehl bezeichnet 3 die Zahl der Prozesse auf einem
System mit fork. Mit 1 läuft die Simulation seriell.

```sh
python3 -B -m unittest joint.wait_rxforkphase_test joint.wait_rxforkpair32_test joint.wait_rxforklate8_test
python3 -B -m joint.wait_rxforkphase replay 3 "$FW2992" "$ZIP2992" "$BOOT" "$OBJDUMP" "$APP2995" "$ZIP2995" > phases.json
python3 -B -m joint.wait_rxforkphase "$SOURCE" "$ZIP2995" "$NEW" phases.json
```

SHA-256 der Zeile WAIT_RXFORKPHASE einschließlich LF
`b749b9c2add4f5fd8d602596114f8e95f1c39a8570339641ed97511be536dd7f`.
