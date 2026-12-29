# X44 · Die 640 Takte ab dem letzten UDR0-Schreiben

Für den **ersten TX** des laufenden Timer1 entfallen die offenen Paare
bei `0xe8f4`, `0xe8f6` und `0xe802` auch dann, wenn die erneute
Sichtbarkeit von UDRE0 erst innerhalb von 640 Takten **ab Ende der
früheren UDR0-Schreibung** gesichert ist. Die Z-Uhr darf ihre
Fortschreibung überspringen. Dafür gelten die übrigen Bedingungen der
[462er-Zeile](late.md) und die folgenden Zeitbedingungen.

Vorausgesetzt sind der wache ATmega2560 mit drei Byte Rücksprungadresse,
der [Vektoreintritt](../solo_tx_prices.md) mit fünf Takten plus drei
Takten für JMP sowie mindestens ein ausgeführter Befehl nach RETI vor
einer erneuten Interruptauswahl. Der RX-Abstand von mindestens 640 Takten
gilt auch über die Grenze des betrachteten TX hinweg. Ein neues Byte
muss während dieses TX enden, damit ein Fall der ersten RX-Folge vorliegt.

Ab Schreibende bleiben mindestens 32 Takte im früheren TX-Dienst.
Er liegt außerhalb des betrachteten Timer1. Bis zum NOP bei `0xe7a4`
vergehen außerdem mindestens ein Takt im fortgesetzten Programm, acht
für den neuen Eintritt und 118 im Timer1 selbst. Deshalb genügt die
obere Grenze **640 − 32 − 1 − 8 − 118 = 481** ab dem NOP. Die 34 Takte
vor dem UDR0-Schreiben werden hier nicht abgezogen. Eine Frist von 640
Takten erst ab dem NOP wäre weiterhin zu spät für diese Rechnung.

## Fallaufteilung vor der langen Rückgabe

Die sechste garantierte Öffnung vor `0xe8f4` liegt frühestens bei 481,
die fünfzehnte bei 462. An der sechzehnten unterscheidet der
[Prüfer](late_clock.py) zwei Fälle.

- Läuft dort ein anderer Dienst, benötigt er bereits bis zum sechsten
  PUSH mindestens 20 Takte einschließlich Eintritt. Die fünfzehnte
  Öffnung liegt damit bei mindestens 482. Hier gilt die ursprüngliche
  Schranke von höchstens 14 Verdrängungen.
- Bleibt die sechzehnte Öffnung frei, warten dort weder B noch Überlauf
  noch RX. Ab dort sind es höchstens 27 eigene Takte bis `0xe8f4`.
  Beginnt vor dem TX-Angebot noch ein niedriger priorisierter
  Timer3-Dienst, gilt derselbe freie Zustand bei dessen letzter Auswahl.
  Für den laufenden Dienst sind dann höchstens 111 Takte anzusetzen.

Im zweiten Fall würde ein TX erst bei `0xe8f4` oder später sechs
vorrangige Dienste voraussetzen. Neben je einem A, B und Überlauf
wären dafür mindestens drei frühere RX erforderlich. Ihre Obergrenze
bis zur sechsten Auswahl einschließlich aller sechs Dienste beträgt
111 + 27 + 233 + 850 + 3 × 82 = 1.467 Takte. Das nächste Byte könnte
frühestens bei 1.921 Takten enden. Bei TX direkt an `0xe8f4` wäre der
TX spätestens bei 1.551 beendet. Bei einem späteren TX an `0xe8f6`
oder `0xe802` müsste zunächst noch ein siebter Dienst gewinnen.
Das ist bereits an `0xe8f4` unmöglich. Die kurze Rückgabe ist in
[late.py](late.py) separat geprüft.

Die [Tests](late_clock_test.py) prüfen auch den letzten Timer3-Dienst
vor den acht und zehn Öffnungen der übrigen Zeilen. Nach dem Lauf von
`late.py` mit denselben ersten beiden Argumenten ausführen.

```sh
python3 -B -m unittest joint.late_clock_test
python3 -B joint/late_clock.py "$SOURCE" "$ARDUINO"
```

Der Zusatznachweis ändert nur die hinreichende Zeitbedingung. Die
abgedeckten Paare werden einmal gezählt. `releaseProof=False`.
