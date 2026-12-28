# Solo X44 · Nachführung der Grundmenge bei wechselndem Vorhalt

**Bei fortgesetzter Vorwärtsextrusion decken die E-Flanken die bereits gebuchte Grundmenge einschließlich ECMP bis auf einen Schritt nach höchstens 26.251 CPU-Takten ab.** Das sind 1,641 ms bei 16 MHz, ohne ECMP genügen 19.585 Takte. Der Vorhalt ist darin noch nicht enthalten. Die Aussage gilt ab der Buchung im Schrittdienst, auch nach Umkehrungen und bei unterbrochenem Hostnachschub. Vorauseilende Pulse durch den Vorhalt sind erlaubt.

Es gelten auf [Arduino #2995](solo_e_density.md) die dortigen X44-Bedingungen, insbesondere Advance, I = 36, alter Rest höchstens 40 Ticks, ein durchgehender Inhaber, reguläre Bewegungen ab ausgeglichener Bilanz, fortgeführter ECMP-Rest und die [IRQ-Bedingungen](solo_booking.md) mit F = 19.585 und B = 6.666. Die X-Primärachse jeder Linie mit E hat mindestens die angegebene Zahl von X-Schritten je ganzzahliger Grundbuchung vor ECMP. Das Vorzeichen darf wechseln. Es gibt keine Annahme über die Sollperiode. E-freie Linien dürfen beliebig lange dauern.

| X je E mindestens | ECMP maximal in 2⁻²³ | Zwischen Grundbuchungen mindestens | Grundmenge bis auf einen Schritt | Volles Ziel bis auf einen Schritt bei L ≤ 34 |
|---:|---:|---:|---:|---:|
| 7 | 0 | 7.272 | 19.585 | 246.229 |
| 7 | 762.600 | 7.272 | 26.251 | 252.895 |
| 13 | 8.388.608 | 13.512 | 26.251 | 252.895 |

Alle Zeiten in CPU-Takten. Für die [drei F5880-Eingaben](solo_e_inputs.md) einschließlich wechselnder DigitFlow-Reduktion reicht Zeile zwei bei M221 von 33 % bis 114 % kurz, 114 % gemischt und 194 % auf 80 mm. Bei voller ECMP in Zeile drei sind es 57 % kurz und 104 % auf 80 mm. Für die gemischte Folge deckt diese letzte Rechnung keinen M221-Wert ab. Für die Spalte mit L ist die Vorhaltgrenze separat zu belegen. Die Tabelle ändert keine Firmwarewerte und ersetzt keine der weiter reichenden Zulassungen mit Zeitanker.

## Wie viel Zeit tatsächlich zwischen den Buchungen liegt

Der [Prüfer](solo_e_age.py) trennt im Timer1-Graphen den Weg an der letzten Schreibstelle des niederwertigen Saldobytes. Das ist bei einer einfachen Buchung 0x2d450 und mit Zusatzschritt 0x2d4f0. Beide liegen in derselben unteilbaren Transaktion. Vom Beginn der Routine bis vor den jeweiligen Store vergehen mindestens 437 bzw. 506 Takte. Vom Beginn dieses Stores über die X-Flanke bis vor RETI folgen bei positiver Restzahl mindestens 649 bzw. 660 Takte. Setzt man die Buchung stattdessen am Ende des Stores an, heben sich die zwei zusätzlichen und die zwei entfallenden Takte auf.

Bei N X und e E liegen die Buchungen in den Slots ⌊jN/e⌋ ab null. Für N/e ≥ n liegen zwischen zwei Buchungsslots mindestens n − 1 ganze Slots. Das gilt auch zum Linienende, denn die erste Buchung der nächsten produktiven Linie liegt wieder in Slot null. Der erste Buchungsslot ist selbst kein letzter Slot. Höchstens ein Ende der bisherigen produktiven Linie zählt zu den benötigten Zwischenplätzen. Alle E-freien Linien bringen null zusätzliche Gutschrift. Zusammen mit den [vollen Slotkosten](solo_e_crosscheck.md) folgt der Mindestabstand T = 649 + 986 + (n − 2) × 1.040 + 437.

## Frist bei beliebiger Vorgeschichte

Sei b die vorzeichenbehaftete Summe der Grundbuchungen mit ECMP, M die Nettosumme der E-Flanken und G = b + l das Ziel mit Vorhalt 0 ≤ l ≤ L. Für jedes Zeitfenster der Länge t mit k ≥ 1 Buchungen und ECMP-Verhältnis höchstens 1/m ist die orientierte Summe A höchstens k + ⌈k/m⌉. Es zählt nur die Differenz der ECMP-Reste. Für m = 11 oder 1 gilt in der entsprechenden Tabellenzeile T ≥ (1 + 1/m) B. Wegen ⌈k/m⌉ = 1 + ⌊(k − 1)/m⌋ und t ≥ (k − 1)T folgt

    A B ≤ (1 + δ) B + t

mit δ = 1 für diese beiden Zeilen. Ohne ECMP gilt dieselbe Abschätzung mit δ = 0. Der Prüfer zählt 100.000 Fenstergrößen je Zeile getrennt nach. Bei T = 7.272 und m = 11 sind bereits zwölf Buchungen mit zwei Zusatzschritten ein Grenzfall der Ungleichung. Ein Takt weniger pro Abstand reicht für diese Rechnung nicht.

Betrachte eine Richtung s = +1 oder −1 und setze Z = b für vorwärts, Z = −b − L für rückwärts. Dann ist Z ≤ sG. Ein E-Puls kann x = Z − sM nicht von höchstens eins auf mindestens zwei bringen. Nur eine Buchung kann das. Solange x ≥ 2 bleibt, sind mindestens zwei Schritte dieser Richtung offen. Die Dienstrechnung liefert über eine solche Folge der Länge t mindestens max(0, ⌈(t − F)/B⌉) Pulse bis unmittelbar vor dem Endzeitpunkt. Mit der Fenstergrenze gilt x ≤ 2 + δ + ⌊F/B⌋, also höchstens vier bzw. fünf. Damit bleibt die Aufnahmereserve auch vor jeder nächsten Buchung erhalten.

Bleibt Z ab Zeitpunkt a mindestens auf Z(a), dann gilt **sM ≥ Z(a) − 1 spätestens bei a + F + δB**. Denn solange diese Schwelle aussteht, gilt x ≥ 2. Die letzte ununterbrochene Folge mit x ≥ 2 begann also schon bei u ≤ a mit einer Buchung. Unmittelbar davor war x ≤ 1. Bis zur Schwelle reichen daher A Pulse ab u, wobei A die orientierte Summe von u bis einschließlich a ist. Der letzte davon ist spätestens bei u + F + (A − 1)B fällig. Die Fenstergrenze setzt dies auf höchstens a + F + δB. Eine spätere Gegenbewegung kann die erreichte Schwelle erst nach einer Rücknahme des Ziels wieder unterschreiten.

Für beide Richtungen zusammen liegt M am Ende jedes solchen Zeitfensters der Länge F + δB zwischen dem kleinsten b des Fensters minus eins und dem größten b plus L plus eins. Dazu beginnt man die gleiche Rechnung am jeweiligen Minimum des orientierten Z im Fenster. Für das volle Ziel sG gilt ab a derselbe Schluss, wenn sG mindestens auf sG(a) bleibt. Hier beginnt die Folge bei s(G − M) ≥ 2. Zu A kommt höchstens l(a) vorwärts oder L − l(a) rückwärts hinzu, jeweils mit B Takten je Schritt. Bei einem Beginn allein durch Vorhaltänderung ohne Grundbuchung im Fenster gilt A = 0.

Die Zeit bis zur Entleerungsanforderung, ein einzeln gehaltener Gegenschritt und die mechanische Bewertung bleiben getrennt. Das Ergebnis setzt weder permanente Extrusion noch ein Alter für jeden einzelnen verrechneten Auftrag voraus. Keine Hardwareprüfung. `releaseProof=False`.

## Wiederholung

Wie bei der Eingangsprüfung mit dem sauberen Git-Stand `1b16d032`, dem unveränderten Arduino-Archiv #2995, NetworkX 3.4.2, C++11 und aktiven Assertions.

```sh
python3 -B "$R/solo_e_age.py" "$CURRENT" "$ZIP"
```
