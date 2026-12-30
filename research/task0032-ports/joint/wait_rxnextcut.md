# X44 · Timerzustände für N77 bis N83

Der [Prüfer](wait_rxnextcut.py) setzt [LATECUT](wait_rxlatecut.md)
über B28543 und den Timer3-Umlauf fort. Die Zeiten sind Takte ab
C = 120.474.342. „Aktiv“ ist der Eintrag in der Bewegungsqueue.
Alle sieben Schnitte liegen direkt nach Timer1 und einem
Vordergrundbefehl. Die zuletzt geplante COMPA-Abschaltung ist
beendet. Der E-Saldo ist null.

| RX | Aktiv | X | Schnitt | Byteende | Timer1 | B | Overflow |
|---|---|---:|---:|---:|---:|---:|---:|
| N77 | N38 | 2088 | 6877687 | 6879041 | 6878864 | 6877914 | 6881946 |
| N78 | N39 | 2129 | 6987121 | 6988163 | 6988357 | 6988506 | 6996634 |
| N79 | N41 | 2169 | 7095525 | 7096346 | 7096419 | 7099098 | 7111322 |
| N80 | N42 | 2209 | 7203085 | 7204107 | 7204323 | 7205594 | 7209626 |
| N81 | N44 | 2270 | 7372862 | 7387396 | 7373673 | 7373530 | 7373466 |
| N82 | N45 | 2311 | 7498170 | 7498678 | 7499875 | 7500506 | 7504538 |
| N83 | N46 | 2337 | 7580564 | 7590790 | 7582270 | 7582426 | 7586458 |

## Zwei zusätzliche Einstiege

Bei N81 und N83 kann eine Rechnung unmittelbar vor dem Byteende
mit einem anderen E-Zustand beginnen. Die frühere Stelle ist
im Feld `cuts` enthalten, die spätere im Feld `extra`. Die beiden
Vergleiche übernehmen nur die nachweislich unveränderten Felder
des jeweiligen früheren Zustands.

* **N81** bei C + 7.384.573 nach X2274. Seit X2270 sinkt die
  Energie viermal um 457.140. Der Vorlauf sinkt von 18 auf 17.
  Physisch sind weiterhin 122 E-Pulse gezählt. Der Saldo
  `0xffff` entspricht −1. COMPA ist maskiert und ein altes
  A-Flag steht an. Nächste Termine sind Timer1 bei 7.385.268,
  B bei 7.385.818 und Overflow bei 7.389.850.
* **N83** bei C + 7.590.407 nach X2340. Seit X2337 gab es einen
  weiteren E-Puls. COMPA ist aktiv und wieder bei 7.591.962
  fällig. Timer1 folgt bei 7.591.992. B ist bei 7.590.618 fällig,
  Overflow bei 7.602.842. Das Feature-Wort ist nach B28739
  `0x0100`. Der Temperaturtick bleibt aus.

## Schleifenköpfe

Zusätzlich zu den Timer1-Stellen erfasst der Prüfer drei
Rückkehrpunkte bei PC 0x36304 und SP 8687. Der erste bei
6.491.105 liegt nach B28348, der zweite bei 6.862.605 nach
B28543. Der dritte bei 7.355.838 liegt nach dem Umlauf und
der Quittierung von TOV3. Auf einer Kopie des Timer3-Modells
werden letzte Überlaufzeit, Quittierungszeit und Flags zum
Schnitt ermittelt. Die [Vordergrundprüfung](wait_rxlatefg.md)
verwendet die Rückkehrpunkte und die [Heizfristen](wait_rxlatelease.md).

Der Abgleich mit den [veröffentlichten Einträgen](wait_rxrasterz.md)
enthält den Restweg, die E-Phase, die Energie und die daraus
folgende Periode. N44 hat im Feld `0x06a7` die Markierung
`UINT32_MAX` für das kurze fallende Profil. In diesem Eintrag
sinkt die Energie vom geprüften Ausgang von N43 um 457.140 pro
Schritt. Das getrennte Bremsbit ist null. Der Abgleich gilt am
jeweiligen Ort. Die Erreichbarkeit
aus beliebigen Vorgeschichten, die Übergänge zwischen den
Schnitten und die RX-Fristen bleiben gesondert nachzuweisen.
Keine Hardwarefreigabe.

## Wiederholung

Die Argumente sind die Ergebniszeile `WAIT_RXPOSTFG` samt LF
und die sechs [Simulationseingaben](wait_rxphase.md). Der Prüfer
rekonstruiert LATECUT. Der [Gegencheck](wait_rxnextcut_test.py)
erwartet das Verzeichnis der vier Pausenläufe und die Ergebnisdatei.
Alle Teile setzen aktive Assertions voraus.

SHA-256 von `WAIT_RXNEXTCUT` samt LF
`2d9da95787289c4416a18d3007bb1ed8f7a03dade47c3c487e4d040cbaeff7df`.
