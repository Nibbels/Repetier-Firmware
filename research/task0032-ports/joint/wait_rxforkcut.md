# X44 · Zeitliche Grenzen der vier Wiederaufnahmen bei N238

**Vor dem ersten Byteende von N238 ist der FIFO in allen vier
Fahrten leer.** Bei 200 ms kann bereits ein neuer Timer1 laufen.
Der [Prüfer](wait_rxforkcut.py) verbindet die
[vier Abbilder](wait_rxforkboot.md), die [Queue](wait_rxforkx.md),
die [Timertermine](wait_rxforkgrid.md) und die
[letzte gemeinsame Lesefrist](wait_rxlastspan.md) auf Arduino #2995.
Zeitangaben sind CPU-Takte ab C = 120.474.342. Die Spalte Timer1
gibt den nächsten Vergleich relativ zum ersten Byteende an.

| Pause | Eintritt | Timer1 | Queue | Erste Folge | Z | Nächste Z-Prüfung |
|---:|---:|---:|---:|---|---:|---|
| 0 ms | 23.146.907 | +1.141 | 40 | N238 | 248 | B32562 danach |
| 200 ms | 26.345.994 | −584 | 15 | N238 bis N243 | 250 | B33375 danach |
| 275 ms | 27.547.078 | +489 | 3 | N238 bis N243 | 251 | B33625 darin |
| 500 ms | 31.146.026 | +766 | 0 | N238 bis N244 | 251 | B34500 darin |

* Bei 0 ms ist O8763 bei +23.134.955 beendet, vor dem
  Eintritt. Damit entfällt der mögliche Übertrag aus LASTSPAN.
* Bei 200 ms ist der Eintritt ein äußerer Schleifenkopf,
  821 Takte nach der vorigen Timer1-Rückkehr. Bei 275 ms
  liegt er schon 81 Takte nach dem ersten Startbit. Der
  Empfänger hat dort noch kein neues Byte fertiggestellt.
* Bei 500 ms ist das alte A-Flag gesetzt, die Freigabe gelöscht.
  Das frühere Abschalten ist in der Timerhistorie enthalten.
  In keiner der vier Aufnahmen ist ein E-Schritt ungebucht
  oder eine Z-Differenz offen.

## Z und Wartezeit

Für die vier ersten Folgen prüft die Interpolation alle ganzzahligen
X-Koordinaten von 5.420 bis 5.424, 6.361 bis 6.386, 6.714 bis
6.736 und die feste Position 6.796. Je Folge ergeben sie dieselbe
Höhe. Das gilt bei den gebundenen Endpunkten, monotoner X-Bewegung,
Y0, nominalem Z256, unveränderten Versätzen und unveränderter
Kompensation. Die Prüfung umfasst die 62/63-Phase und lässt in
den beiden längeren Pausen jeweils einen neuen Auftrag im Fenster zu.

**Für 500 ms genügt der Eintritt selbst als Untergrenze.**
Das letzte Timer1-Flag lag bei +31.145.402. Nach Rückkehr
bei +31.146.025 und mit TOP 3.000 ist das nächste Flag bei
+31.148.403 das früheste, das den ersten Warteeintrag entfernen
könnte. Dabei wird sogar die Zeit für Übertragung und Verarbeitung
von N238 weggelassen. Unter den [Bedingungen für den normalen
Wiederanlauf](wait_rxforkx.md) verstreichen bis zum nächsten
regulären Termin mindestens 100.001 Takte. Eine Aufteilung durch
Korrekturen behält die Restzeit, ein altes Flag die gesamte Wartezeit.
Der zweite Warteeintrag ist frühestens bei +31.248.404 an der Reihe.
Die 154 Bytes einschließlich Nachlauf reichen bis +31.247.476.
Damit bleiben **928 Takte** ohne Zusatzannahme über das Alter des
Flags bei Veröffentlichung. Die stärkere Grenze von 10.601 Takten
setzt weiterhin das kürzere Alter voraus.

Die Eingänge und Wartezeiten belegen noch keine gemeinsame
RX-Frist. Die [Kosten je Wartefolge](wait_rxforkrank.md)
benötigen die passenden Timer1- und Vordergrundpfade. Abbruch,
Löschen der Wartezeit und direkte Bewegungen bleiben ausgeschlossen.

## Wiederholung

```sh
python3 -B -m unittest joint.wait_rxforkcut_test
python3 -B -m joint.wait_rxforkcut observe4 "$NEW" lastspan27.out cal28-forkgrid.out mot28-forkx.out
```

SHA-256 von `WAIT_RXFORKCUT` samt LF
`4d292e8816c38bd1e65571e871ccd0e3bc6bd2830a42ae02de38c8fd793b6a35`.
