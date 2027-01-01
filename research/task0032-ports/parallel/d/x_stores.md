# Folge-Timer1 bei aktiver E-Linie ohne Vorgabe einer weiteren X-Flanke

**Für den Folgedienst reicht ein regulärer aktiver E-Eintrag, sofern
die nominale Z- und die E-Prüfung den Schritt zulassen.** Eine erneute
X-Flanke muss dann nicht vorweggenommen werden. In der
[Rechnung für höchstens zwei verbleibende Byteenden](x_gap.md) gilt
die reguläre Zeile. Bei G ≤ 537 und altem Timer1-Rückweg ≤ 501 endet
der erste ununterbrochene Rückstand spätestens **2.877 CPU-Takte ab
TX vor 0xe802**. Die Bedingungen an den alten Timer1, die Drahtlage,
den Ring, den Sender, die Heizfreigabe und das Timer0-Raster bleiben
bestehen. Insbesondere bezieht sich die [Mindestarbeit](x_wire.md)
weiterhin auf den alten Aufruf.

## Fünf Öffnungen ab Auswahl des neuen Timer1

[Prüfer](x_stores.py) auf RF2000-X44, Diagnosebilder Arduino #3002 und
Native #1438 auf
[1f6acee1](https://github.com/Nibbels/Repetier-Firmware/tree/1f6acee1620b7bbcfa29eea233b76f39011e60a2).
Alle Zeiten sind eigene CPU-Takte einschließlich acht für Eintritt
und JMP, jeweils bis zur offenen Instruktion. Der Aufruf sperrt
sich selbst. Die optionale Öffnung an 0xe7ba bleibt ungezählt.

| Pfad | Adressen | 1 | 2 | 3 | 4 | 5 |
|---|---:|---:|---:|---:|---:|---:|
| Alle Vorgänger der X-Flanke wie in [x_work](x_work.py) | 486 | 374 | 375 | 376 | 589 | 724 |
| Regulär, nur Wartepfad | 142 | 202 | 203 | 204 | 222 | 223 |
| Regulär, aktiver Schritt mit E-Bit | 309 | 202 | 203 | 204 | 381 | 516 |
| Vereinigung beider regulärer Pfade | 313 | 202 | 203 | 204 | 381 | 516 |
| Vereinigung ohne fälligen nominalen Z-Schritt | 290 | 202 | 203 | 204 | 381 | 486 |

Die zweite bis fünfte Zeile wählen ab Vektoreintritt direkt anhand
der folgenden Zustandsbedingungen. Der Prüfer fordert weder X als
Achse noch einen später erreichten Puls. Er verfolgt alle verbliebenen
Zweige bis zum fünften Tor und verwirft jedes frühere Pfadende.

* Gesunder normaler Betrieb, keine Heizstörung, terminale Sperre,
  Bremsung, Direktfahrt oder Pause. Die ersten drei Öffnungen liegen
  vor 0xe7a4, 0xe7a6 und 0xe7a8. Bei verbleibender Timer1-Wartezeit
  folgen 0xe7cc und 0xe7ce vor jeder Korrektur.
* Sonst ist der Queue-Eintrag aktiv, die Zahl der Einträge positiv.
  Die Linie hat positive Restschrittzahl und gesetztes E-Bit.
  Die Richtungen gehören der Queue, die Uhr hat `epochs != 2`.
  Der Weg über 0x314aa führt zur vierten Öffnung an 0x2d216 mit
  Rückkehradresse 0xe8d0.
* Bei einem fälligen nominalen Z-Schritt muss die Flagprobe an
  0x2d278 frei sein und die Zeitprüfung an 0x2dc24 den Schritt zulassen.
  Ohne Z-Anteil oder mit `errors[Z] >= delta[Z]` entfällt diese
  Prüfung. Eine gleichzeitig offene Z-Korrektur ist davon unabhängig.
* Die E-Aufnahme darf keinen erneuten Versuch an 0x2dc6e verlangen.
  Bei aktivem Advance genügt für beide Richtungen
  −32.765 ≤ Saldo − Vorhalt ≤ 16.382. Auch bei fehlender Kapazität
  reicht ein gerade nicht fälliger E-Schritt. Auf das SEI bei 0x2d2cc
  folgt ein LDS, danach die fünfte Öffnung bei 0x2d2d2.
  Eine tatsächliche E-Buchung wird für diese Aussage nicht verlangt.

Alle Zustände und Kanten des regulären Schrittpräfixes einschließlich
Öffnungszähler sind auch im breiten X-Präfix enthalten. Der Wartepfad
ergänzt nur die vier Adressen 0xe7c8 bis 0xe7ce. Für den regulären
Schritt bleiben ab der vierten bis zur fünften Öffnung höchstens
135 eigene Takte, ohne fälligen nominalen Z-Schritt 105.

## Schreibprüfung und Reichweite

Der Prüfer wiederholt die [Bild- und Vektorbindung](arm_current.py).
Er liest Ort und Größe von `Printer::extrusionOutput` sowie
`requestedDuty` aus der Arduino-Symbolliste und normalisiert die
I/O-Adressen auf den Datenraum. Im breiten Präfix gibt es 27 direkte
Schreibziele, im regulären acht. Keines trifft das E-Objekt
0x0a35 bis 0x0a45, Timer0, dessen Interruptmaske oder Flags,
GTCCR, CLKPR oder PRR0. Die einzigen indirekten Speicherbefehle
sind ST und STD bei 0xdb60 und 0xdb62 im breiten Präfix.
Der einzige Zugang lädt zuvor Z fest auf 0x07ec. Beide Ziele gehören
zu `requestedDuty`. Gültiger Stack und Registererhalt auch in
verschachtelten Diensten bleiben vorausgesetzt.

Die reguläre Zeile ergibt die zweite RX-Auswahl spätestens 2.210
Takte nach dem alten RETI. Der Mindestabstand 2.470 für ein weiteres
autonomes A lässt 260 Takte Reserve. Ohne fälligen nominalen Z-Schritt
sinkt die Frist bis RX2-RETI auf 2.847 ab TX.

**0x2d216 allein reicht nicht.** Der Prüfer hebt nacheinander jede
der drei Bedingungen bei 0x2d278, 0x2dc24 und 0x2dc6a auf. Jedes
Mal existiert im Graphen ein Rückweg zu 0xe6a2 mit nur vier
Öffnungen. Diese Gegenproben betreffen den Kontrollfluss. Ob ein
solcher Rückweg im Druck erreicht wird, bleibt offen. Ebenso muss B
das E-Bit der tatsächlichen Folgelinie und bei Bedarf die Kapazität
bestätigen. Der frühere Vorhaltaufruf allein ist dafür kein Beleg.
Keine Hardwarefreigabe.

## Wiederholung

Ab `research/task0032-ports`, Python 3.11 oder neuer mit aktiven
Assertions, NetworkX 3.4.2, SOURCE auf dem genannten Stand und
[gebundene Archive](current.py).

```sh
python3 -B -m unittest parallel.d.x_stores_test
python3 -B -m parallel.d.x_stores "$SOURCE" 3002.zip 1438.zip
```

Die fünf [Tests](x_stores_test.py) prüfen auch veränderte
Schreibziele, einen anderen Zeiger, einen alternativen Zugang und
das Auslassen der optionalen Öffnung. SHA-256 der sortierten
JSON-Zeile mit LF
`ea7b2d579b356acfa757752321ed421882f673fdb91baab47677cef14341dc10`.
