# X44 · Timer1 bei Rückgabe eines Aufwärmeintrags

Bei TX an `0x28454` nach einer **echten Z-Korrekturflanke im selben
Timer1** kann der nächste Timer1 unter den unten genannten Bedingungen
frühestens 1.706 Takte nach Auswahl von TX gewinnen. Für einen
autonomen Extruderdienst im Vorlauf steigt die Grenze auf 2.540 Takte.
Damit reichen bei TX bis 84 für die Heizfreigabe `0xe438` folgende
Mindestabstände bis zur nächsten COMPA-Auswahl (A).

| Vordergrund | Mit Timer1 ab 1.706 | Mit Timer1 ab 2.540 | Benötigter Timer1-Abstand bei A ab 2.433 |
|---|---:|---:|---:|
| Fortgesetzte Fahrt | 1.151 | 1.151 | 1.151 |
| Breit | 1.340 | 1.172 | 1.172 |

Für die Widerrufe `0xf08c` und `0x2b4f8` genügen schon 1.086 Takte
bis zum nächsten Timer1 ohne zusätzliche A-Frist. Ab A = 2.433
sind damit im Flankenfall alle drei dort noch offenen Paare der
fortgesetzten Fahrt an `0x28454` abgedeckt. Breit bleiben die beiden
[Fehlerübergänge](faults.md) `0x1168a` und `0x27812` mit leeren
Zeitkurven. Die Aussage gilt für die 10.196 gemeinsamen Phasen der
[geprüften Zeitkurven](progress.md) auf Arduino #2995 bis zur ersten
Empfangslücke. Die beiden Zeilen überschneiden sich.

## Welcher Aufruf kann TX unterbrechen?

`0x28454` ist der Eintritt in `retireFront` unmittelbar hinter der
Stufenwahl. Der [Prüfer](wait_level.py) trennt im Bewegungsgraphen
acht Zustände an dieser CLI nach Rücksprungadresse und Interruptsperre.

* Bei den Aufrufen von `0x31438`, `0x31444` und `0x3144c` sind
  Interrupts schon gesperrt.
* Von `0x2ca4e` kommen vier Zustände. Für die Fortsetzung über
  `0x2d0ae` bleiben höchstens 277 Takte bis RETI. Der
  [Aufruf mit 282 Takten](timer_retire.md) enthält bereits fünf für
  CALL. Über `0x2d194` folgen mindestens sieben weitere Öffnungen.
  `0x2d23a` widerspricht der wiederholten Bewegungsprüfung.
* Der Aufruf von `0x31464` kehrt nach `0x31468` zurück und liefert
  100.000. Vor der Korrekturfrist teilt die Firmware diesen Auftrag
  bei 32.768. Bis RETI gibt es keine weitere Öffnung. Mit freien
  Abschlussflags bleiben höchstens 550 Takte, ohne `0x31090` 543,
  bei Rückgabe null 409 und bei ausgeglichener Korrektur 283.

## Zähler und Frist

Es gelten die [Vorgängerbedingungen](zpath_retry.md), der reguläre
[Queue-Eintritt](step_grant_entry.md), ein durchgehender CTC-Takt und
die bisherigen Bedingungen zu sichtbaren Flags, Registern, Objektgrenzen
und Speicherbesitz. Vor den drei betrachteten CLI lag bereits eine
Auswahl vor dem unmittelbar vorherigen IN. Der Prüfer vergleicht den
gesamten Graphen bis zu den beiden Bewegungsentscheidungen mit dem
geprüften Eintritt bei Restzeit null. Der auslösende Vergleich kann
höchstens um einen Dienst und das IN zurückliegen. Im Vorlauf des
Aufwärmzweigs gibt es 984 Zustände mit höchstens 1.302 eigenen Takten
und 17 möglichen früheren Diensten. Für TCNT1 = C bei TX ergibt sich

`C ≤ 4 + 1.567 + 1 + 10 + 1.302 + 17 × 1.567 = 29.523`.

Die Flanke bei `0x311e8` erfordert ein freies Flag bei `0x31130`.
Ohne Flanke genügt als eigene Voraussetzung ein freies Flag bei
`0xe796`. Unter dem vorläufigen TOP von 61.000 reicht selbst die
volle Zeit einschließlich TX und altem Rückweg für keinen neuen Treffer.
Die Anhebung auf mindestens die letzte Probe plus 128 übersteigt
die 113 Takte bis RETI einschließlich vier weiterer Takte Reserve.
Beide Abschlusstests bleiben daher frei.

Mit der [gespeicherten Z-Zeitbasis](wait_deadline.md) B und dem
Stufenintervall K genügt für eine Timer1-Frist T allgemein
`C + T + 4 ≤ 32.768` und `B + C ≤ K − T − 4`. Der erste Test folgt
für die Tabelle bereits aus der Zählergrenze. Beim kleinsten K von
6.002 reicht für T = 1.151 die Summe B + C bis 4.847, für T = 1.172
bis 4.826. Ohne Korrekturtermin entfällt der zweite Test.
Diese Alternativen bleiben auch ohne Flanke im laufenden Aufruf nutzbar.

## Zeit seit der Flanke

Nach der Flanke speichert die Firmware die negierte Zählerprobe.
Bis TX können ab dem ersten Lesen bei `0x3121c` höchstens 338 eigene
Takte und elf Dienste liegen. Dafür gelten das durchgehende
[warme PWM-Raster](../solo_tx_rearm.md) bereits in diesem Vorlauf und
die [verknüpfte COMPA-Grenze](../solo_tx_phase.py). Ein COMPB kostet
höchstens 850 Takte. Für alle anderen Dienste reichen je 250.

Ein COMPB darf bereits anstehen. Zwei weitere brauchen zwei neue
Treffer in mindestens 4.096 Takten Abstand. Vor dem dritten Dienst
dieser Art könnten höchstens `338 + 2 × 850 + 8 × 250 + 4 = 4.042`
Takte liegen. Also gilt B + C ≤ 4.292 und die erste Timer1-Frist
beträgt mindestens `6.002 − 4.292 − 4 = 1.706`.

Bei [autonomem A mit I = 36](timer_phase.md) gibt es ab der Probe
keine erneute Freigabe. Auch mit kurzem Anfangsrest erfordert ein
viertes A mindestens zwei Abstände von 2.300. Alle übrigen Dienste
außer COMPB kosten höchstens 111 Takte. Damit sinkt die Summe B + C
auf höchstens `338 + 2 × 850 + 3 × 250 + 6 × 111 + 4 = 3.458`.
Es bleiben mindestens 2.540 Takte. Die A-Fristen der Tabelle gelten
jeweils als zusätzliche Eingabe für den Nachlauf.

## Wiederholung

Der dritte Parameter schaltet die Auswertung der bestätigten
Paarkurven für beide TX-Grenzen mit und ohne Z15 hinzu.

```sh
python3 -B joint/wait_level.py "$W/source" "$W/2995.zip" "$W/fortschritt.json"
python3 -B -m unittest joint.wait_level_test joint.wait_deadline_test
```

Die [Tests](wait_level_test.py) prüfen Dienstfolgen, Stufen und
benachbarte Grenzwerte. Es fehlt ein allgemeiner Nachweis der
Vorgeschichte für den gesamten Druck. `conditional=True`,
`releaseProof=False`.
