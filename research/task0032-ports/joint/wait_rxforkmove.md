# X44 · Timer1 an den drei bewegten Eingängen von N238

**Nach 275 ms fällt die Belegung bei X8107 von drei auf zwei
Einträge.** Der [Prüfer](wait_rxforkmove.py) verwendet daher für
die Übergabe genau einen aktiven und einen folgenden Eintrag.
Er bindet die [Eingangsbilder](wait_rxforkcut.md) und die
[Belegung](wait_rxforkx.md) an Arduino #2995. Die geprüften
Schritte enthalten auch frühe Timer1-Aufrufe bis in den Nachlauf,
die in den Aufzeichnungen noch nicht vollständig vorkommen.

| Pause | X-Schritte | Übergabe | Grundschritte mit positivem Puls | AVR-Aufrufe |
|---:|---|---:|---|---:|
| 0 ms | 6793–6797 | 6797 | keine | 60 |
| 200 ms | 7734–7760 | 7741 | 7742, 7749, 7757 | 324 |
| 275 ms | 8087–8111 | 8107 | 8093, 8100 | 1.200 |

Bei 0 ms ist die Queue anfangs voll. Bei 200 ms läuft der
wiederholte Eintrag 221 zum zweiten Mal. Beide Fahrten halten
6.080 Schritte/s bei 14 Schritten Vorhalt. Die Perioden betragen
jeweils 2.632 Takte ab Anker.

## Bremsung und Übergabe nach 275 ms

* Die Grenze für Eintrag 233 beträgt 61 × 457.140. X8087 erreicht
  noch 6.080 Schritte/s. Ab X8088 gilt die Bremsgrenze. Nach X8107
  verbleiben für Eintrag 234 genau 31 Schritte bis zur nächsten
  Grenze von 30 × 457.140. Der Rest für eine zusätzliche
  Beschleunigung ist null. Der Prüfer fordert für diese fallende
  Übergabe den Sonderwert UINT32_MAX der Bremsreichweite.
* Der Eintrag 235 hat eine positive Eintrittsgeschwindigkeit und
  darf bei null enden. Sein Speicher für die Vorschau hat eine
  andere Bedeutung als die Energiegrenze der beiden Vorgänger.
  Das Ende von 234 wird in dieser Rechnung nicht erreicht.
* Vor der Rundung in X8093 und X8100 liegen nach der TCNT0-Probe
  mindestens 212 eigene Takte bis zu den garantierten Öffnungen
  vor CLI. Bei höchstens 192 Takten bis zum Flag und sechs Takten
  Übergabe reicht das für die Auswahl des vorrangigen Pulses,
  wie bei der [positiven Buchung](wait_rxpostpulse.md). X8093 hält
  den Vorhalt. X8100 senkt ihn auf 13. Ein einzelner negativer
  Schritt bleibt bei positiver Richtung stehen. Das gilt auch
  bei bereits beendetem Nachlauf. Der zweite Aufruf von
  `startTimer` wird dort über seinen eigenen Aufrufkontext geprüft.
* Bei X8107 sinkt der Vorhalt auf 12. Erst der Saldo −2 erlaubt
  den Richtungswechsel. Die Rechnung verlangt den Richtungsdienst
  noch innerhalb dieses Timer1. Bis vor die nächste Grundbuchung
  dürfen null, ein oder zwei negative Pulse stattgefunden haben.
  X8108 verrechnet einen positiven Grundschritt. Bei zwei bereits
  ausgegebenen Rückschritten bleibt der einzelne positive Schritt
  in negativer Richtung zunächst gesperrt. Die Vorhaltsenkung auf
  11 gleicht ihn aus. In den übrigen Fällen bleibt der Vorhalt 12.
  Keiner dieser Fälle erfordert eine neue Freigabe. Die
  Bewegungsqualität ist damit noch nicht bewertet.

## Eigene Dienstzeiten und Geltung

Für X8107 liegt die TCNT0-Probe 1.683 bis 1.836 eigene Takte
nach Eintritt. Ab Probe bleiben mindestens 1.880 eigene Takte.
Die Freigabe liegt acht Takte vor der ersten garantierten
Öffnung. Der gesamte Aufruf braucht höchstens 4.570 eigene Takte.
Die Interruptkosten sind gesondert anzurechnen. Die Obergrenzen
für die Zeit bis zur nächsten Öffnung bleiben über alle Klassen
bei 240, 242, 244, 349, 406 und 408 eigenen Takten für null bis
fünf Verdrängungen innerhalb eines Aufrufs.

Es gelten der reguläre Betrieb, unveränderte aktive und folgende
Profile einschließlich der Bereitschaft des dritten Eintrags bei
der Übergabe, die angegebenen Belegungen, die bisherige
E-Kalibrierung ohne Drain und das jeweils feste Z-Niveau.
Die Interpolation ist auch für die zusätzlich erfassten frühen
X-Schritte geprüft. Zu den Voraussetzungen gehören der rechtzeitige
Abschluss älterer A-Ketten, die Trennung der Timer1-Aufrufe und
die zeitlichen Grenzen der A-Auswahl. Die Graphen belegen die
eigenen Kosten. Sie ersetzen weder die gemeinsame Zeitrechnung
noch die Prüfung abweichender Eingänge oder des realen Druckers.

## Wiederholung

```sh
python3 -B -m unittest joint.wait_rxforkmove_test
python3 -B -m joint.wait_rxforkmove source 2995.zip Csrc boot28b mot28-forkx.out forkcut28.out
```

SHA-256 von `WAIT_RXFORKMOVE` samt LF
`f6cc1087b2e7b66e6a029605530ad5927f293387886bea7f2089bb4a81a8a51b`.
