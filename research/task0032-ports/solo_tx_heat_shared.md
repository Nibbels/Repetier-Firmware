# Solo X44 · Timer3 im Vordergrund und im selben COMPB

**Von den [474 offenen Paaren](solo_tx_heat_clock.md) bleiben 472.** Bei fortgesetzter Fahrt sinkt die Zahl von 354 auf 352. Die zusätzliche Einschränkung folgt aus den gemeinsamen Überlaufflags beider Aufrufe.

## Welche Arbeit gemeinsam möglich ist

Der [Prüfer](solo_tx_heat_shared.py) teilt jede bisher offene Kombination aus Adresspaar und Phase in zwei Fälle. Er prüft beide mit den [zulässigen Timer1-Fortsetzungen](solo_tx_chain.md). Eine Kombination entfällt nur, wenn beide Prüfungen bestehen.

1. Ohne Synchronisierung in COMPB darf der Vordergrund die ganze bisherige Zeit kosten. Das [PWM-Raster](solo_tx_grid.md) liefert aus den 17.013 verknüpften Zuständen für COMPB je nach Lage 584, 695, 653 oder 653 Takte. Ein gesetztes TOV3 bei 0xde66 bliebe bis 0xde72 gesetzt und führte zwangsläufig zu einer Synchronisierung bei 0xde74. Ohne Synchronisierung entfällt deshalb auch die Wiederholung.
2. Mit einer Synchronisierung in COMPB bleibt dessen bisherige volle Obergrenze von 739, 850, 808 oder 808 Takten erhalten. Für den Vordergrund bleibt höchstens ein zweites TOV3. Sind beide Aufrufe nötig, kann die Synchronisierung im Vordergrund keinen aktiven Vergleich mit freiem Flag finden. Damit gilt dort der Rückweg über 0xd22e.

Die zweite Aussage gilt in beiden Reihenfolgen. Ein beim Synchronisieren im Vordergrund gültiger Vergleich stammt aus einer [früheren Freigabe mit freier TOV3-Probe](solo_tx_heat_clock.md). Bis zur aktuellen Momentaufnahme schreibt der auf diesen sieben Rückkehradressen fortgesetzte Vordergrund keine neue Freigabe. Der einzige Schreiber bei 0xe572 folgt erst auf die Momentaufnahme und liegt außerhalb aller Interrupts. Eine zwischenzeitliche Abschaltung liefert keine neue aktive Freigabe.

Die erste RX-Folge muss vor Takt 2.560 enden. Auch wenn der letzte vorher ausgewählte COMPB noch seine vollen 1.567 Takte benötigen würde und der Vordergrund seinen ganzen gesperrten Aufruf, sind dafür weniger als 2 × 4.096 Takte ab TX ausreichend. Damit bleibt `691 + 12.501 × 256 + 2 × 4.096` kleiner als der Abstand zweier Timer3-Überläufe von `65.536 × 256` Takten. Vom letzten freien Test bei der früheren Freigabe bis zur aktuellen Auswertung passt höchstens ein Überlauf. Hatte COMPB bereits einen verbraucht, kann die Vordergrundprobe keinen weiteren mit gültiger Kontinuität verarbeiten. Bestätigt der Vordergrund die Kontinuität zuerst, fehlt anschließend das Flag für eine weitere Synchronisierung in COMPB.

| Erster Auswahlpunkt ab | Kein Aufruf im Vordergrund | Eine Synchronisierung ohne Kontinuität | Obergrenze bei Synchronisierung in COMPB |
|---|---:|---:|---:|
| Heizanforderung 0xe438 | 392 | 337 | 392 |
| Messwertübernahme 0x1f414 | 167 | 206 | 206 |

Für die zweite Spalte mit Aufruf bleibt die frühere Fehlerbehandlung vollständig zugelassen. Ab 0xe438 gelten für die sieben Auswahlpunkte bei Synchronisierung in COMPB 392, 394, 396, 398, 400, 402 und 404 Takte. Ab 0x1f414 sind es 206, 207, 208, 209, 214, 216 und 218.

## Verbleibende Paare

| Vordergrund | TX bis | Paare | Kombinationen aus Paar und Phase |
|---|---:|---:|---:|
| Breit | 84 | 472 | 3.418.898 |
| Breit | 74 | 431 | 3.148.583 |
| Fortgesetzte Fahrt | 84 | 352 | 2.724.112 |
| Fortgesetzte Fahrt | 74 | 319 | 2.496.484 |

In allen vier Reihen entfallen 0x28454 mit 0x1f40e und 0x31464 mit 0x1f412. Bei [freiem TX-Marker](solo_tx_marker.md) entfällt zusätzlich 0xe7a8 mit 0x1f412. Die Masken der übrigen Paare bleiben auf die jeweils offenen Phasen beschränkt. Es gelten weiterhin die drei Eingaben und Betriebsbedingungen des Vorgängers, aktive Assertions, 10.196 gemeinsame Phasen und die Grenze der ersten Empfangslücke. Eine allgemeine Abdeckung weiterer Betriebszustände steht aus. `releaseProof=False`.
