# Solo X44 · Einzelne Pause vor dem zweiten Byte

**Bei fortgesetzter Fahrt genügen 1.841 Takte zusätzlich vor dem zweiten Byte.** Das sind 115,0625 µs bei 16 MHz. Im breiten Modell reichen 2.777 zusätzliche Takte oder 173,5625 µs. Damit sind die [451 bzw. 576 verbliebenen Paare](solo_tx_timer_state.md) in allen 10.196 gemeinsamen Phasen bis zur ersten Empfangslücke abgedeckt. Diese hinreichenden Zeitbedingungen sind eine Rechnung für den Empfang. Die betrachteten Sender garantieren sie nicht für beliebige Abschnitte des Datenstroms.

## Betriebsbedingungen

Zeit null ist die Auswahl von TX im alten Timer1. Das erste Byte endet zwischen dieser Auswahl und TX-RETI und liegt bei der Rückkehr zur Bedienung vor. Ältere Bytes warten nicht. Das zweite Byte endet frühestens bei 640 + s Takten ab Zeit null. Jedes weitere darf wieder nach 640 Takten folgen. Damit genügt auch ein einmaliger Abstand von mindestens 640 + s zwischen dem ersten und zweiten Byteende. Eine Pause vor dem ersten Byte allein garantiert diesen Abstand nicht.

Es gelten die bisherigen Bedingungen für laufende Queue, reguläre Timer1-Eintritte, E bei I = 36, ADC, beide Heizkanäle und den Besitz der Timer. Die Klasse schließt die erneute Freigabe von E durch den Vordergrund während der Folge aus. Die Zusatzbedingungen an den fortgesetzten Druck und den [freien TX-Marker](solo_tx_marker.md) bleiben für ihre jeweiligen Spalten bestehen. Die Grenzwerte gelten ohne zusätzlich verlangten Aufschub des ersten COMPA oder des neuen Timer1.

| s in Takten | Breit | Breit mit freiem Marker | Fortgesetzte Fahrt | Fahrt mit freiem Marker |
|---:|---:|---:|---:|---:|
| 0 | 576 | 537 | 451 | 418 |
| 64 | 420 | 395 | 305 | 277 |
| 320 | 190 | 173 | 110 | 89 |
| 640 | 118 | 110 | 47 | 40 |
| 1.280 | 76 | 70 | 16 | 13 |
| 1.920 | 26 | 22 | 0 | 0 |
| Kleinste vollständig bestandene Zusatzzeit im Prüfer | 2.777 | 2.767 | 1.841 | 1.831 |

Bei einem Takt weniger bleibt im breiten Fall das Paar 0xe7f6 und 0x27812 in 276 bzw. 266 Phasen offen. Bei der fortgesetzten Fahrt sind es 0xe7a8 und 0xe438 in 39 bzw. 29 Phasen. Der Prüfer übernimmt frühere positive Fälle. Für die offenen Phasen verwendet er die vollständigen bisherigen Zeitkurven auch dann, wenn eine frühere Sonderprüfung einzelne Kombinationen schon weiter beschränken könnte. Die Grenzwerte können deshalb über dem tatsächlich benötigten Abstand liegen.

## Längeres Beobachtungsfenster

Die [bisherige Rechnung](solo_tx_prices.md) endet strikt vor 2.560 Takten. Auch eine beliebige Sendepause verkürzt die Laufzeit bis zur ersten RX-Bedienung nicht. Der [neue Prüfer](solo_tx_second_byte.py) verlangt daher den Abschluss vor Takt 4.096 und lässt einen zweiten COMPA zu. Der erste kann frühestens nach dem kürzesten TX bei 61 Takten beginnen. Bei erhaltenem vollem autonomen Abstand von mindestens 2.470 Takten ist der zweite frühestens bei 2.531 und der dritte frühestens bei 5.001 möglich. Die [19 Stellen mit möglicher früher Neuaktivierung](solo_tx_rearm.md) sind von den hier nachgerechneten Paaren getrennt. Ein neuer Timer1 kann E erst nach mindestens 34 Auswahlen aktivieren. COMPB und Überlauf sind jeweils frühestens ab Takt 1.532 möglich. Ein zweites COMPB würde mindestens 5.628 Takte erfordern. Für die [Heizungsprüfung](solo_tx_heater.md) bleibt 64 × 4.096 + 4.096 + 874 kleiner als 65.536 × 256.

Bei n bereits gelesenen Bytes und nächster Auswahl zur Zeit t muss t + 33 strikt kleiner als (n + 2) × 640 + s sein. Sobald t + 82 strikt kleiner als (n + 1) × 640 + s ist, endet die Folge spätestens mit diesem RX-Dienst. Gleichheit genügt in beiden Fällen nicht. Jeder noch benötigte achte Auswahlpunkt bleibt offen. Der Prüfer vergleicht für jede Zeitfolge unabhängig die Mengen der Phasen aus der Zustandsrechnung und der Aufzählung aller zulässigen Ereignisfolgen.

Die alten positiven Fälle bleiben gültig. Dort liegt jede benötigte Auswahl spätestens bei 2.477. Bis dahin kann das zweite autonome COMPA nicht eintreten, und eine spätere Ankunft kann die erste Lücke nur vorziehen. Der Test mit s gleich null reproduziert jede verbliebene Phasenmaske. Die drei Eingaben und aktiven Assertions entsprechen dem Vorgänger. Ringbelegung, spätere Folgen und abweichende Fehlerpfade bleiben offen. `releaseProof=False`.
