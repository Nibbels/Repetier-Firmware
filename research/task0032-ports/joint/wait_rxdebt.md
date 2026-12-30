# X44 · Der negative E-Saldo in N81

**X2271 senkt den Vorhalt um eins. X2277 gleicht den Saldo aus.
Dazwischen bleibt die E-Richtung positiv und es gibt keinen E-Puls.**
Der [Prüfer](wait_rxdebt.py) bindet die drei Fenster ab den
[beobachteten Zuständen](wait_rxnextcut.md) an das
[stabile Raster](wait_rxrasterz.md) auf Arduino #2995. Vorausgesetzt
sind der normale G1-Ablauf mit gleichbleibendem Profil, freiem
Endschalter, ausgeglichener Z-Korrektur und die geprüften E-
und Timer0-Zustände. Die Lesefristen sind gesondert nachzuweisen.

## Wann die Ausgabe gesperrt bleibt

Beim Eintritt in X2271 ist die Rate 7.306. Der Vorhalt steht auf
18 und der E-Saldo auf null. Die Rechnung mit dem Faktor 152
liefert 16 mit Rest. Bei leerem Saldo wird auf 17 aufgerundet.
Die Differenz −1 gelangt bei `0x2ee88` in die Buchungsrechnung.

* Die angeforderte Richtung im Register r18 wird bei `0x2edee`
  negativ. Die gespeicherte Richtung bei `0x0a42` ist weiterhin
  positiv. Der Vergleich führt zu `0x2edf8`. Das Byte bei
  `0x0a44` ist eins. Für −1 ergibt die Addition von eins in
  16 Bit null, also weniger als drei. Das Byte bei `0x0a43`
  ist null. Der Sprung bei `0x2ee0c` führt direkt zum Rücksprung
  bei `0x2ee76`. Der Pfad erreicht weder die TCNT0-Probe noch
  die Freigabe über `0x2ee72`.
* Nach X2274 bestätigt der zweite Schnitt bei C + 7.384.573
  den gespeicherten Wert 65.535, als vorzeichenbehafteter
  16-Bit-Wert −1. Der Vorhalt ist 17, die Zahl der ausgegebenen
  Nettoschritte weiterhin 122 und OCIE0A gelöscht.
* Bei X2277 unterschreitet die E-Phase erstmals im Fenster null.
  Der Grundschritt erhöht den Saldo von −1 auf null. Damit
  kehrt die Routine schon über `0x2edb2` zurück. Bis X2281 bleibt
  der gerundete Vorhalt bei 17. Eine andere Richtung, ein anderes
  Freigabebyte oder ein Saldo von −2 würde die Prüfung für X2271
  nicht bestehen.

## Reichweite und eigene Takte

Alle Zeiten zählen CPU-Takte. Die Untergrenzen für das nächste
Flag gelten unter den Timer1-Annahmen der
[Vorgängerfenster](wait_rxnextjoint.md) mit dem
[neuen Kalender](wait_rxlategrid.md). C ist 120.474.342.

| Paket | Erfasste Schritte | Abstand ab Anker | Bis RETI höchstens | Nächstes Flag frühestens ab C |
|---|---|---:|---:|---:|
| N81 | X2271–2281 | 2.195–2.296 | 2.290 | +7.404.678 |
| N82 | X2312–2316 | 2.346 | 1.390 | +7.514.445 |
| N83 | X2341–2345 | 2.346 | 1.390 | +7.606.562 |

N44 reserviert 6.821² bei einem Bremshorizont von `0xffffffff`.
Die Energie folgt der Restweggrenze und sinkt je Schritt um
457.140. Der Bremsmerker bleibt dabei gelöscht. X2271 kostet
höchstens 2.287, X2277 höchstens 2.290 und jeder andere Schritt
in diesem Fenster höchstens 2.215 eigene Takte.

N82 und N83 verwenden das Intervall bei 6.821 wieder. Die Prüfung
von N83 beginnt am späteren Schnitt nach X2340. Der positive Puls
ist dort bereits ausgegeben, sein Sperrdienst noch offen. Die
Maschinenproben setzen diesen Dienst vor den ersten, zweiten oder
dritten betrachteten Schritt. Seine 145 Takte werden getrennt
gerechnet. Keine dieser Proben beansprucht die tatsächliche
Phasenlage. In allen 252 verknüpften Proben enthält die Spur nur
die beiden X-Flanken je Schritt. Die Buchungen lösen keine
zusätzliche Freigabe aus.

## Wiederholung

Mit aktiven Assertions, Ergebniszeilen samt LF und dem
[JOINCUT](wait_rxjoincut.md)-Speicher- und Registerpaar oder
dessen sechs Simulationseingaben. Die [Tests](wait_rxdebt_test.py)
verändern auch die drei Richtungsbedingungen und prüfen die
zeitliche Grenze bei N83.

```sh
python3 -B -m unittest joint.wait_rxdebt_test
python3 -B joint/wait_rxdebt.py "$W/source" "$W/2995.zip" "$W/Csrc" \
  "$NEXTCUT" "$NEXTX" "$LATEFG" "$LATEGRID" "$NEXTJOINT" "$MEM" "$REG" | sha256sum
```

SHA-256 von `WAIT_RXDEBT` mit LF
`1364d85a0b14a34bfae2360f5891740ec6bd75525ce57f834503f1d95c75953b`.
Keine Hardwarefreigabe.
