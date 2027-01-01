# Gleichzeitiges OCF0A beim ersten Löschen in startTimer

**Unter den folgenden Bedingungen führen beide Reihenfolgen spätestens
47 CPU-Takte nach dem ersten OUT zum gleichen laufenden Timerzustand.**
OCIE0A wird drei Takte später gesetzt. Die lokale Mehrdeutigkeit allein
belegt daher keinen verpassten E-Schritt. Für den unveränderten
Pilotlauf fehlen noch die unten genannten Kontrollen.

## Bezug zu A und Zeitnull

[A, verworfene Eingangslage](https://github.com/Nibbels/Repetier-Firmware/blob/bdf566d7ee78750bfc57154b1acae820c28072fb/research/task0032-ports/parallel/a/periodic_crossing.md)
meldet für das Paket ab 114.637.764 den Abbruch bei X/Y/Z = 17/0/320.
Zeitnull hier ist der kollidierende OUT, 117.625.600 CPU-Takte ab
Anwendungsstart oder 117.589.292 ab Timer0-Start. Mit Startzähler null,
Anwendungsphase null und Teiler 64 gemäß [Route](../../solo_route.py)
und [Trial](../../joint_start.py) startet Timer0 bei 36.308 mit Phase 20.
(117.589.292 + 20) / 64 = 1.837.333 entspricht dem Zählerwechsel
20 → 21. Ein **natürlicher** Treffer von A verlangt also OCR0A = 20.

Die [Zuordnung von A](https://github.com/Nibbels/Repetier-Firmware/blob/bdf566d7ee78750bfc57154b1acae820c28072fb/research/task0032-ports/parallel/a/reloc_timer.md)
setzt den STS zur Freigabe auf 0x18308. Bei gleichem Befehlsblock
ergibt sich die folgende Zuordnung in Byteadressen. Der Interpreter hat
den PC beim Schreiben bereits auf die nächste Instruktion gesetzt.

| Operation | #3000 / #1436 | #3002 / #1438 | Pilot erwartet | Pilot beim Schreiben |
|---|---:|---:|---:|---:|
| Erstes OUT TIFR0 | 0x2ee10 | 0x2edaa | 0x182a6 | 0x182a8 |
| OUT OCR0A | 0x2ee6a | 0x2ee04 | 0x18300 | 0x18302 |
| Zweites OUT TIFR0 | 0x2ee6e | 0x2ee08 | 0x18304 | 0x18306 |
| STS TIMSK0 | 0x2ee72 | 0x2ee0c | 0x18308 | 0x1830c |

## Gemeinsamer Beweis

Vorausgesetzt sind der ungestörte X44-Block ab LDI vor dem ersten OUT,
r1 = 0, I = 0, r19 = TIMSK0 = 5, gültige Restwartezeit w als uint32
und das [NormalTimer-Modell](https://github.com/Nibbels/Repetier-Firmware/blob/137bd1678cc3a74fe0a9a078c19d10f6c8c6aee3/tools/task0032/avr_peripherals.py).
OCF0A entsteht an der Flanke nach der Gleichheit. Sei x der alte
Vergleichswert. Der folgende IN bei +1 liest c = (x + 1) mod 256.
Damit ist (x − c) mod 256 immer 255, auch beim Überlauf. Der Sprung,
der beim Abstand 0 oder 1 das zweite Löschen überspringt, entfällt.

| w | Abstand d ab c | OCR schreiben | Zweites Löschen | Freigabe beendet | Nächstes A-Flag |
|---|---:|---:|---:|---:|---:|
| 0 | 2 | +22 | +24 | +27 | +192 |
| 1 bis 254 | w + 1 | +42 | +44 | +47 | +64 × (w + 2) |
| 255 bis 2³² − 1 | 255 | +45 | +47 | +50 | +16.384 |

Bei w > 0 wird eine Teilwartezeit von min(w, 254) abgezogen. Die
32-Bit-Vergleiche mit null und 255 trennen damit alle Zeitpfade.
Bis +64 bleibt c konstant. Der neue Vergleich (c + d) mod 256 ist
ungleich c. Bei d = 255 wird sogar der alte Wert erneut geschrieben.
Das nächste physische A-Ereignis liegt bei +64 × (d + 1).
Diese Zeit ist keine Latenzgrenze für den Dienst.

* Bei Ereignis vor Löschen ist OCF0A zunächst frei. Bei Löschen vor
  Ereignis ist OCF0A gesetzt und seit Zeitnull anhängig. Auch ein
  älteres gesetztes Flag ist in beiden Varianten berücksichtigt.
* Beide Pfade lesen nur TCNT0, OCR0A und RAM. Niemand liest TIFR0,
  I bleibt null und A maskiert. Der vorübergehend unterschiedliche
  nächste A-Termin im [Druckmodell](../../solo_endpoint_print.py)
  kann daher keine Vektorwahl beeinflussen. Beide schreiben denselben
  Vergleich und löschen nochmals ausschließlich Bit 1.
* Nach diesem zweiten OUT stimmen Flags, anhängige Zeitpunkte,
  Zähler, Vergleiche, künftige Ereignisse und der aktualisierte
  A-Termin überein. Das gilt auch bei gleichzeitigem B oder Überlauf.
  Die Löschhistorie bleibt verschieden. War das alte Flag bereits
  gesetzt, unterscheidet sich zusätzlich die Zahl zusammengefallener
  A-Ereignisse. Wer diese Diagnosen auswertet, muss beide aufbewahren.

**Gegenprobe.** Ein vorgezogenes Lesen von TIFR0 könnte die Reihenfolge
direkt unterscheiden. Für einen bloß gespeicherten alten Treffer
kann der zweite OUT ganz fehlen. Im Modell mit `retain-old-match`
sind Zähler und OCR anfangs null. Nach dem Wechsel des Vergleichs auf
2 bei Takt 20 trifft bei 64 das gespeicherte Ereignis ein. Bei 65
ist der Zähler 1, der Abstand ebenfalls 1. Beide Alternativen für
natürliche Treffer lehnen diesen Fall ab. Das ist eine Modellgrenze.
Eine Erreichbarkeit dieses Gegenfalls im Druck ist damit nicht belegt.

## Prüfung und verbleibende Übergabe

[Prüfer](flag_pair.py) und [Grenztests](flag_pair_test.py) ab
`research/task0032-ports` mit aktiven Assertions. SOURCE enthält die
beiden hashgeprüften Werkzeuge von
[137bd167](https://github.com/Nibbels/Repetier-Firmware/tree/137bd1678cc3a74fe0a9a078c19d10f6c8c6aee3/tools).

```sh
python3 -B -m unittest parallel.d.flag_pair_test
python3 -B -m parallel.d.flag_pair "$SOURCE" "$ZIP3000" "$ZIP1436" "$ZIP3002" "$ZIP1438"
```

Drei Tests bestanden. Die vier gebundenen ELF-Dateien haben denselben
106-Byte-Abschnitt einschließlich RET. SHA-256 ist
`0f4c8d36e57b6179f88c37a23b8a5ed55f79564f376f3227f731218deeb29753`.
Auf #3000 stimmen die Endzustände in 3.064 Paaren überein. Geprüft sind
alle alten Zielwerte mit w aus 0, 1, 254, 255 und 2³² − 1, zusätzlich
für x = 20 alle w von 0 bis 255. Jede Probe lief mit und ohne vorher
gesetztes A, jeweils mit gleichzeitigem B. Das unveränderte strikte
Modell verwirft den Gleichstand weiterhin. Diese lokalen Eingaben sind
keine aus dem Druck abgelesenen Restwartezeiten.

1. A kann als letztes Argument die Pilot-ELF-Datei mit SHA-256
   `9c95d83b6f60111159ab09180e8d5e2f6fdc7f74720c48c096e717f2be4af375`
   anfügen. Der Prüfer erlaubt nur die konsistente Verschiebung der
   vier RAM-Bytes bei allen acht LDS/STS. Dieses lokale Pilotbild lag
   D nicht vor.
2. Beim **unverschobenen** Paket die Zeit, den ersten OUT, I, Maske,
   r1, r19, den natürlichen Treffer und die Wartezeit bestätigen.
   Bis zum zweiten OUT genügen zwei Timerzustände wie im
   [bestehenden Prüfadapter](https://github.com/Nibbels/Repetier-Firmware/blob/137bd1678cc3a74fe0a9a078c19d10f6c8c6aee3/tools/task0032/peripheral_fixture.py#L545-L580).
   Keine Flaglesung oder Vektorwahl zulassen. Lebende Zustände und
   A-Termin vor Freigabe vergleichen, Historien getrennt lassen.
3. Danach genügt eine gemeinsame Fortsetzung mit den ursprünglichen
   Eingaben. [As Prüfprogramm](https://github.com/Nibbels/Repetier-Firmware/blob/bdf566d7ee78750bfc57154b1acae820c28072fb/research/task0032-ports/parallel/a/periodic_crossing.py)
   erwartet für `rejected` ausdrücklich den Abbruch. Eine eigene Variante
   muss die anschließenden Bewegungsprüfungen durchlaufen. Alle anderen
   Koinzidenzen bleiben streng geprüft. Die Verschiebung um 640 Takte
   in `early` liefert diese Fortsetzung nicht.

## Beide verknüpften Bilder auf f37aed6b

[Der Lauf am neuen Paar](flag_linked.py) bindet Arduino #3006 und
Native #1442 über [die Archivprüfsummen](x_pair.py). Im ELF und
im geladenen HEX ist der geprüfte 106-Byte-Abschnitt identisch.
Am ersten OUT bei 0x182a6 liegt der zugehörige Wartezähler jetzt
bei 0x0a46. Das ist der Versatz neun ab Printer::extrusionOutput.

Beide Bilder bestehen **je 3.064 Paarvergleiche** mit den oben
beschriebenen Eingängen. Die zweite Löschung nach 24, 44 oder
47 Takten vereinigt die für die Fortsetzung relevanten Zustände.
Die drei Gegenproben bleiben gesperrt. Die getrennten Diagnosen
dürfen nicht als gleich ausgegeben werden. Hier wird der
Anweisungsabschnitt ab dem ersten OUT samt Vorgänger geprüft.
Eine vollständige Fahrt ab Reset ist davon getrennt.

```sh
python3 -B -m parallel.d.flag_linked "$SOURCE" 3006.zip 1442.zip
```

SOURCE ist f37aed6b einschließlich tools/avr-motion-diagnostics
und tools/task0032. SHA-256 der sortierten JSON-Zeile mit LF
`6397889de58b7de36fb439011fd55ed98acab7935464125c029e439f51fc00c2`.
