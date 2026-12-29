# X44 · Timer1 beim Warten auf die Z-Korrektur

Auf Arduino #2995 verlangt der Wartezweig über `0xecda` nach einer
**tatsächlich ausgegebenen Korrekturflanke im selben Timer1** vor der
abschließenden Anhebung immer TOP 3.000. Dasselbe gilt für eine
gespeicherte Z-Zeitbasis bis einschließlich 3.002. Für TX an der CLI
`0xec26` ergeben sich damit folgende hinreichende Zählergrenzen.

| Früheste nächste Timer1-Auswahl ab TX | TCNT1 bei TX | Alternativ bei `0xe83c` | Bei `0xe83c` mit Rückweg über `0x3108e` |
|---:|---:|---:|---:|
| 1.387 | ≤ 1.609 | ≤ 1.869 | ≤ 2.054 |
| 1.408 | ≤ 1.588 | ≤ 1.848 | ≤ 2.033 |

Die drei Zählerspalten sind Alternativen. Vorausgesetzt sind der
[reguläre Warteweg](../solo_tx_cmp_wait.md), gültige Register und
Speicherbesitzer, ein durchlaufender Timer mit einem Schritt pro CPU-Takt,
beide abschließenden Flagtests frei und ein rechtzeitig wirksamer TOP.
Es darf keinen verdeckten Treffer, Zählerüberlauf, Überlauf der Anhebung
oder weiteren Eingriff bis zum nächsten Vergleich geben. Die Fristen
sind Eingaben für die getrennte Prüfung der Interruptreihenfolge.
Ob die nötigen Zählerstände, die Zeitbasis oder die COMPA-Frist im
gesamten Druck eingehalten werden, bleibt hier offen.

## Rückgabe der Fristberechnung

Der [Prüfer](wait_deadline.py) wiederholt die verknüpften Prüfungen
für die [3.000 im Aufrufer](../solo_tx_dms_tail.py), die
[Wahl des Vergleichswerts](../solo_tx_timer_compare.py) und die
[Speicherzugriffe vor und nach der Flanke](../solo_tx_cmp_wait.py).
Er prüft die Operanden der Fristrechnung und verwirft acht einzeln
veränderte Befehle.

* Bei Rückstand null liefert die Stufenwahl ab `0x283e6` den Wert 15.
  Sonst beginnt sie mit dem unteren Halbbyte des Zustands oder mit
  der Neustartstufe 15. Die Addition von 15 modulo 2³² und der
  vorzeichenlose Vergleich mit 31 bei `0x2842e` lassen nur −15 bis
  +15 in die Bremsrechnung. Null ist schon ausgeschlossen.
  Damit liegt auch die Bremsstufe `16 − |Rückstand|` zwischen 1 und 15.
* Für jede der 16 möglichen Stufen L ergibt die Rechnung ab `0x31064`
  mit beiden Byteprodukten und der Subtraktion von `0xe88e` genau
  `K = (L + 2) × 3.001`. Alle Werte von 6.002 bis 51.017 passen in
  16 Bit. Der Nullzweig bei `0x31076` entfällt.
* P bezeichnet die TCNT1-Probe bei `0x31008`, B die vorzeichenbehaftete
  32-Bit-Zeitbasis ab SRAM `0x0208`. Die Stufenwahl erhält das begrenzte
  Alter aus B + P. Die Subtraktion ab `0x3107c` verwendet weiterhin
  **B selbst**. Für B von −65.535 bis 16.777.215 passt K − B stets in
  die vorzeichenbehaftete Rechnung.
* Bei P < K − B gibt `0x3108e` die Frist K − B zurück. Bei Gleichheit
  oder größerem P gibt `0x31090` den Wert P + 1 in 32 Bit zurück.
  Die positiven Ausgänge ergeben somit `max(K − B, P + 1)`.
  Der gesonderte Nullausgang bei `0x30f90` lässt den Sollwert unverändert.
  Ein gesetztes Flag bei `0x31010` würde zwar ebenfalls null liefern,
  widerspräche aber der Voraussetzung freier Abschlussflags.

Das Minimum von 3.000 und der positiven Rückgabe bleibt genau dann
3.000, wenn B ≤ K − 3.000 oder P ≥ 2.999. Unabhängig von L genügt
also B ≤ 3.002. Die Grenze ist scharf für die Rechnung. Bei L = 0,
B = 3.003 und P = 2.998 ergibt sich 2.999.

Nach der Flanke bei `0x311e8` im Aufruf von `0xec16` speichern
`0x31248` bis `0x31254` die negierte ausgewählte Zählerprobe.
Bis zur Abfrage bleibt B damit höchstens null. Allgemeiner darf seit
der [letzten gespeicherten Flanke](step_third_z.md) mit Probe Z die
Summe gutgeschriebener Perioden höchstens Z + 3.002 betragen.
Eine einzelne Gutschrift von 3.001 reicht also weiterhin aus.

## Abstand bei verkürztem TOP

Für eine geforderte Frist T ab TX und TCNT1 = C bei TX braucht der
Vergleichswert mindestens C + T + 4. Die vier Takte decken wie in der
[Timerrechnung](timer.md) die Unsicherheit der Probe und der
Flag-Sichtbarkeit ab. Die Anhebung auf mindestens die letzte Probe
plus 128 kann den Abstand nur vergrößern. Für die Zählerspalten bei
`0xe83c` rechnet der Prüfer mit mindestens 61 Takten TX und den
kürzesten verknüpften Wegen ab CLI. Bis zur letzten Probe sind es
mindestens 199 eigene Takte, über `0x3108e` mindestens 384.
Der Auftragsweg über `0xebf0` bleibt getrennt.

Auch bei kürzerem Sollwert genügen gemeinsam
`C ≤ 2.996 − T` und `B + C ≤ 5.998 − T`. Die zweite Grenze beträgt
4.611 bzw. 4.590. Bei bekannter Stufe darf sie um L × 3.001 steigen.
`bound(T)` und `age_limit(C,T,L)` berechnen diese Grenzen.
Für die beiden Tabellenzeilen gilt ferner
`P ≤ C + 84 + 625 + 4 < C + T + 4 ≤ K − B`.
Damit entfällt `0x31090` und der alte Timer1 kostet ab CLI
höchstens 618 Takte. Für kürzere angeforderte Fristen ist diese
strikte Ungleichung gesondert zu prüfen. Am vorherigen NOP `0xec24`
bleibt die zusätzliche Auswahl vor der CLI zu berücksichtigen.

Die [Gegenproben](wait_deadline_test.py) prüfen alle 65.536
Flankenphasen, die Gleichheit am Fristvergleich und die jeweils um
einen Takt verletzten Grenzen. Die Rechnung ist bedingt.
`releaseProof=False`.

```sh
python3 -B joint/wait_deadline.py "$W/source" "$W/2995.zip"
python3 -B -m unittest joint.wait_deadline_test
```
