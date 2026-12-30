# X44 · Timer0 vom Temperaturtick B27370 bis vor B27761

**B27456 kostet bis zu 504 eigene Takte, zusammen mit O7493 bis zu
584.** Die ADC-Veröffentlichung von Kanal 2 fällt hier mit dem
39er-Zähler zusammen. Der Überlauf wird bei C + 2.327.194 fällig,
COMPB bei +2.327.258. Das erste Byteende von N45 bei +2.323.713
liegt 3.481 Takte vor diesem Überlauf.

## Anschluss und Geltung

Arduino #2995, C = 120.474.342. Der [Prüfer](wait_rxcruisegrid.py)
beginnt bei O7471, C + 1.966.746. Dieser Überlauf sowie B27368 und
B27369 stimmen mit dem [vorigen Kalender](wait_rxnextgrid.md)
überein. Unter den [Antwortzeitbedingungen](wait_rxthermal20.md)
sind beide älteren Dienste vor dem Anfang abgeschlossen. Für
O7470 reicht die allgemeine Grenze von 16.383 Takten gerade bis
+1.966.745. B27367 ist mit 2.528 Takten schon bis +1.965.242 fertig.

Der Kalender reicht einschließlich +3.576.537. B27761 ist einen
Takt später fällig. Für die neu hinzugekommenen 391 COMPB und 98
Überläufe summieren sich die Eigenzeiten einschließlich Eintritt
und RETI auf höchstens 122.661 und 7.850 Takte. Für engere
Zeitfenster liefert `calendar(begin,end)` beide Listen als Nummer,
Flagzeit ab C und Eigenzeit. Beide Grenzen sind inklusiv. Ein
älterer Rest ist dann separat zu berücksichtigen.

Es gelten weiterhin das [ruhige Profil](wait_rxpoll.md) mit X24
aus, freien Tasten, intakter Heizungsfreigabe und ohne Stopp, das
reguläre Raster und die warme ADC-Probe. Timer3 läuft erst bei
127.771.904 wieder um. Der Prüfer lässt alle rohen PWM-Anforderungen
beider Kanäle einschließlich 1 zu. Beide ADC-Bereichswege bleiben
offen. Die Reaktion des Vordergrunds auf Temperatur- und Feature-Bit
sowie die Antwortzeiten bis RETI sind separat zu begründen.

## Paare mit 64 Takten Abstand

`pairs()` gibt je Paar COMPB-Nummer, COMPB-Flagzeit, Nummer des
Überlaufs und Summe der beiden Eigenzeiten aus. In einem Fenster
mit Flagabständen **unter 4.032 Takten** ist nur die Reihenfolge
Überlauf und 64 Takte später COMPB möglich. Die Rechnung bezieht
sich auf die Flagzeiten. Für angeschnittene Dienste ist der
mögliche Vorlauf der Flags in die Fensterbreite aufzunehmen.

| COMPB | Flag ab C | ADC-Kanal | COMPB bis | Überlauf | Zusammen bis |
|---|---:|---:|---:|---|---:|
| B27392 | 2.065.114 | 0 | 493 | O7477 | 573 |
| B27424 | 2.196.186 | 1 | 495 | O7485 | 575 |
| B27456 | 2.327.258 | 2 | 504 | O7493 | 584 |
| B27488 | 2.458.330 | 0 | 495 | O7501 | 575 |
| B27520 | 2.589.402 | 1 | 493 | O7509 | 573 |
| B27552 | 2.720.474 | 2 | 498 | O7517 | 578 |
| B27584 | 2.851.546 | 0 | 495 | O7525 | 575 |
| B27616 | 2.982.618 | 1 | 495 | O7533 | 575 |
| B27648 | 3.113.690 | 2 | 496 | O7541 | 576 |
| B27680 | 3.244.762 | 0 | 495 | O7549 | 575 |
| B27712 | 3.375.834 | 1 | 495 | O7557 | 575 |
| B27744 | 3.506.906 | 2 | 498 | O7565 | 578 |

Jeder Überlauf in dieser Tabelle benötigt 80 Takte. Nur O7500 und
O7542 brauchen 85. Beide treffen auf einen COMPB mit 270 Takten.
Ohne ADC-Veröffentlichung kostet das teuerste Paar 418 Takte,
B27500 mit Ausgleich und O7504. Ein einzelner COMPB ohne
Veröffentlichung kann bei Ausgleich mit Tasten 407 Takte kosten.

## Sonderfälle im verknüpften Programm

* Bei B27370 ab +1.975.002 erreicht der [Zähler](wait_rxtick.md)
  391. Der Sprung bei `0xe2d6` überspringt `0xe2d8`. Die Firmware
  löscht den Zähler, setzt bei `0xe2e4` das Temperaturbit und bei
  `0xe002` das Feature-Bit. Das kostet zehn Takte zusätzlich,
  mit Tasten insgesamt 349. Bei B27566 ab +2.777.818 wird bei
  Stand 196 nur das Feature-Bit gesetzt. Dafür genügen 336 Takte.
* Bei B27456 durchläuft der 39er-Zähler den Rücksetzweg über
  `0xe010`. Gegenüber B27552 erhöht das bei sonst gleichen
  Pfadausschlüssen die Grenze um sechs Takte. Bei B27392, B27520
  und B27648 verhindert der alte PWM-Wert 254 beide Ausschaltwege.
* Die Rahmen B27393, B27521 und B27649 haben die gleichen
  Ausschlüsse wie B27265. Die [PWM-Prüfung](wait_rxthermal20.md)
  trennt Anstieg und Gleichheit je Kanal. Damit reichen 379 Takte.
  Der ungekoppelte Graph ließe 381 zu.

Der Prüfer vergleicht die Pfadausschlüsse für alle 198 COMPB des
vorigen Kalenders. Für jeden neuen Eintrag kontrolliert er den
Tabellenwert gegen vollständige Wege bis RETI im verknüpften
Graphen mit 17.013 Zuständen. In den vier Referenzfahrten dauerten
B27370, B27456 und B27566 jeweils 343, 494 und 330 Takte. Die
größten beobachteten Abstände vom Flag bis RETI betrugen 674
und 676 Takte für COMPB und Überlauf.

Ab `research/task0032-ports` mit aktiven Assertions und der
unveränderten Ergebniszeile `WAIT_RXNEXTGRID` einschließlich LF.

```sh
python3 -B -m unittest joint.wait_rxcruisegrid_test joint.wait_rxnextgrid_test
python3 -B joint/wait_rxcruisegrid.py "$W/source" "$W/2995.zip" "$W/observe4" "$NEXTGRID" | sha256sum
```

SHA-256 der Ergebniszeile samt LF
`19a3cc116ee7cec528b8afd4ab029b80eb2f6dca4039e0426e3d56e7e8c8b46d`.
Keine Freigabe am Gerät.
