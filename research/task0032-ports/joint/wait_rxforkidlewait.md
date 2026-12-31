# X44 · Vier Warteeinträge und Empfang N245 bis N252 bei 500 ms Pause

**Die nächsten 176 V2-Bytes lassen sich noch vor der ersten
regulären Bewegung begrenzen.** Die ersten sieben Pakete benötigen
die Eingangsbedingungen des [ersten Abschnitts](wait_rxforkidlerx.md).
N252 benötigt außerdem eine Untergrenze für die erste Veröffentlichung
in der Bewegungsqueue. Der [Prüfer](wait_rxforkidlewait.py) nutzt
dafür eine Beobachtung in der 500-ms-Spur von Arduino #2995.
Zeitangaben ab C = 120.474.342.

## Wann die Bewegung frühestens möglich ist

Die erste Entnahme setzt vier sichtbare Warteeinträge voraus.
Nach k Entnahmen sind mindestens 4 − k Plätze belegt. Beim
nächsten der vier Einträge reicht das stets für seinen Schwellenwert
3 − k. Alle 6.160 verknüpften [Entnahmeprüfungen](wait_rxperiods.md)
für die vier Schwellen, 40 Ringlagen und die zulässigen Belegungen
werden wiederholt. Jeder Warteschritt beansprucht ab seinem Flag
100.001 Takte. Bei bis zu 496 Takten für B verlängert sich die
konservative Timer1-Anlaufgrenze auf 751. Die [Aufteilung und die
Schranken für den Wiedereintritt](wait_rxforkidle.md) bleiben
gültig. Bei jedem Wiedereintritt des Vordergrunds ist der aktive
Zeiger bis zur ersten regulären Bewegung null. Der Vorhalt und
die E-Schuld bleiben null, die COMPA-Freigabe bleibt gelöscht.

* Aus dem frühesten Flag der ersten Entnahme bei +31.163.408
  folgt mit vier Wartezeiten +31.563.412. N251 reicht samt
  Nachlauf bis +31.555.935 und hat somit 7.477 Takte Abstand.
  Das gilt auch bei deutlich früherer Veröffentlichung als in
  der Spur oder bei einem längeren Warten auf weitere Einträge.
* Für N252 genügt die erste [beobachtete Veröffentlichung](wait_rxforkx.md)
  bei +31.204.442 als Untergrenze. Eine Auswahl von Timer1 vor
  diesem Zeitpunkt könnte den Eintrag nicht entnehmen. Auch wenn
  sein Flag 751 Takte alt wäre und alle vier Einträge schon
  sichtbar wären, bliebe +31.204.442 − 751 + 400.004 =
  +31.603.695 die früheste reguläre Fälligkeit. N252 endet mit
  Nachlauf bei +31.599.255. **Es bleiben 4.440 Takte.**

## Gemeinsame Fristen für die acht Pakete

Von +31.146.026 bis einschließlich +31.599.255 liegen 111 B-Termine,
darunter B34560 mit 496 Takten in einer Lücke. Die nächsten
Korrekturaufträge B34500 und B34562 treffen dieselbe nominale
Position bei Z-Korrektur −5. Die bisherigen Heizfristen reichen
ohne neue Verlängerung bis +34.013.722 und +34.021.146.
Es gibt keinen neuen Temperatur- oder Feature-Tick. Die
[Eingangsbedingungen für den ruhigen Vordergrund](wait_rxforkfgquiet.md)
bleiben notwendig. Mit sechs zusätzlichen Takten je Anschnitt
sind B und O nach höchstens 1.268 und 1.349 Takten beendet.

Jede der acht Folgen beginnt erst nach dem Nachlauf der vorherigen.
Während einer Lesefrist dürfen ein alter und ein neuer Timer1
auftreten. Die Paare in diesen Fenstern kosten höchstens 350 Takte.
Alle 504 Rechnungen über die drei Ränge halten die Fristen ein.

| Vordergrund | Erste ≤ 1.279 | Zweite ≤ 1.919 | Dritte ≤ 1.919 |
|---|---:|---:|---:|
| G1 ohne Temperatur- und Feature-Arbeit | 1.158 | 1.286 | 1.369 |
| Zusätzlich mit Kosten der M400-Sperre | 1.197 | 1.324 | 1.408 |

Die größte in diesen acht Paketen beobachtete Lesezeit beträgt
322 Takte in N245. Zusammen mit den 154 Bytes ab N238 sind somit
für die 500-ms-Fahrt 330 weitere Bytes bedingt erfasst.
Der Anlauf der ersten regulären Bewegung und der Termin B34604
liegen außerhalb dieser Rechnung.

## Wiederholung

```sh
python3 -B -m unittest joint.wait_rxforkidlewait_test
python3 -B -m joint.wait_rxforkidlewait 2995.zip Csrc observe4 idle30-rx.out mot28-forkx.out forkcut28.out cal28-forkgrid.out idle30-path.out
```

SHA-256 von `WAIT_RXFORKIDLEWAIT` samt LF
`34e183018fa90164db15e1ef3be6534eb0cf8483552b0d845a063ab4583390f3`.
