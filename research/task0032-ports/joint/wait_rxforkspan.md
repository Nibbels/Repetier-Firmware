# X44 · Vier Empfangsfolgen ab N238 und die anschließende Wartezeit

**Für jede Pause ist die erste zusammenhängende Empfangsfolge
unter den geprüften Voraussetzungen von Arduino #2995 abgedeckt.**
Der [Prüfer](wait_rxforkspan.py) schließt an die [4.906 gemeinsamen
Bytes](wait_rxlastspan.md) an. Bei 500 ms reichen die Grenzen
über acht weitere Pakete. Die vier Eingaben unterscheiden sich
ab N238. Die Bytezahlen gelten jeweils für eine Fahrt.

| Pause | Erste Folge | Erste Lesung | Zweite | Dritte | Bis einschließlich | V2-Bytes | Offen |
|---:|---|---:|---:|---:|---|---:|---:|
| 0 ms | N238 | 1.025 | 1.283 | 1.422 | N238 | 4.928 | 738 |
| 200 ms | N238–243 | 1.238 | 1.485 | 1.569 | N243 | 5.038 | 628 |
| 275 ms | N238–243 | 1.250 | 1.796 | 1.880 | N243 | 5.038 | 628 |
| 500 ms | N238–244 | 1.181 | 1.511 | 1.594 | N252 | 5.236 | 430 |

Alle Lesefristen zählen ab dem ersten Byteende einer Wartezeit.
Bei unmittelbar aufeinanderfolgenden Paketen läuft diese Uhr
weiter. Die Grenze ist 1.279 für Rang null und 1.919 für beide
folgenden Lesungen. Das höchste beobachtete Einzelalter war
572 Takte bei 275 ms.

## Welche Bedingungen der gemeinsame Lauf prüft

* Die [vier Eingänge](wait_rxforkcut.md) haben einen leeren FIFO.
  Die [Vordergrundprüfung](wait_rxforkfg.md) liefert in allen
  vier ersten Folgen die enge Kurve. B33626 steht bei 275 ms
  bereits während des Empfangs an. Beide Meldungen sind im
  späteren Abbild noch gesetzt. Innerhalb des Fensters kann
  keine der beiden Aufgaben bereits bedient worden sein.
* Bei [0 und 200 ms](wait_rxforklevel.md) genügen für die
  A-Auswahl maximal 894 Takte, bei [275 ms](wait_rxforkedge.md)
  1.050. Damit sind die 1.251 Takte aus der
  [Timerrechnung](wait_rxforkmovetime.md) eingehalten. Der
  Prüfer berechnet die Abstände nochmals mit den jeweiligen
  Obergrenzen. Die engste Abgrenzung zum nächsten noch nicht
  erfassten Timer1 beträgt 393 Takte bei 200 ms.
* Bei 275 ms bestätigen zwei weitere [Speicherbilder](wait_rxforkfgboot.md)
  nach X8093 und X8102 die drei zusätzlichen Zeitbedingungen.
  Sie liegen bei +27.572.908 und +27.605.842 ab C = 120.474.342.
  Der erste E-Saldo ist null, der zweite −1 bei gesperrtem
  COMPA. In beiden Bildern ist der vorherige Dienst beendet.
  Das nächste Timer1-Flag im zweiten Bild begrenzt X8103.
  Keine dieser Prüfungen setzt die Wartezeit für RX zurück.
* Bei [500 ms](wait_rxforkidlerx.md) kann die erste Veröffentlichung
  frühestens nach dem Empfang von N238 wirksam werden. Damit
  bleiben 15.933 Takte bis zum frühesten zweiten Warteeintrag.
  Für [N245 bis N251](wait_rxforkidlewait.md) genügen alle
  vier Wartezeiten zusammen. Für N252 wird zusätzlich die erste
  beobachtete Veröffentlichung als Untergrenze verwendet. Die
  acht Pakete brauchen höchstens 1.158, 1.286 und 1.369 Takte.

Die Ergebnisse gelten für die jeweiligen Eingangszustände,
die gebundenen Profile, die vorgegebenen Übertragungszeiten und
die dokumentierten Timer- und Heizbedingungen. Die Lücken zwischen
den Fenstern, andere Zeitlagen und das reale Sendefenster sind
separat zu prüfen. Keine Hardwarefreigabe.

## Wiederholung

```sh
python3 -B -m unittest joint.wait_rxforkspan_test
python3 -B -m joint.wait_rxforkspan observe4 snapfg30c lastspan27.out cal28-forkgrid.out forkcut28.out mot30-forkmove.out mot30-forkmovetime.out fg30-forkfg.out level30.out edge30.out idle30-rx.out idle30-wait.out
```

SHA-256 von `WAIT_RXFORKSPAN` mit LF
`57a984185787196c5cce8e5f5642ff33462a76e46b97622183b21552beb489ae`.
