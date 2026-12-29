# X44 · Zwei Interruptauswahlen nach bestätigtem Z-Warten

**Im Zeitversuch erhalten zwei zusätzliche Auswahlpunkte alle drei
angekommenen Bytes.** Eine einzelne Öffnung verschlechtert den Fall
mit frühem E-Schritt um einen Takt. Der [Prüfer](wait_slots.py)
vergleicht Abläufe im Interpreter. Es gibt keine geänderte Firmware.
Ob der [vorbereitete Zustand](wait_overlap.md) im Druck entsteht, ist
weiter offen.

## Eingriff im Modell

Der Prüfer nimmt eine Kopie des laufenden AVR-Zustands ausschließlich
beim Übergang von `0xecd6` nach `0xecda`. An diesem Zweig hat
`needCmpWait()` das Warten bestätigt. Andere Aufrufer desselben
Zielbefehls bleiben außen vor. Die Z-Flanke ist beendet, der
Timer1-Interrupt bleibt gegen sich selbst gesperrt. Seit der
unterbrochenen CLI `0xec26` sind 137 eigene Takte vergangen.
Bis zur Timer1-Rückkehr folgen in den geprüften Abläufen weitere 474.

Die Kopie führt wahlweise keine zusätzliche Sequenz, die drei
Befehle ab `0xe7b6` oder die vier ab `0xec0e` aus. Die vorhandenen
Folgen bestehen aus SEI, einem oder zwei NOP und CLI. Sie werden an
der neuen Stelle im Modell ohne Sprungkosten angesetzt. Nach SEI
läuft erst ein NOP. Nach jeder Interrupt-Rückkehr läuft ebenfalls
erst ein Befehl. Die Vektoren, der verbleibende Timer1, die
Heizfreigabe und die weiteren Empfangsdienste laufen im jeweiligen
Originalprogramm. Der Prüfer vergleicht auch die Befehlszeiten,
den Stack, beide Schrittfolgen, die Z-Position, den letzten
Timervergleich, die erneuerte Freigabe und den Empfangspuffer.

## Ergebnis bei frühem E-Schritt

Alle Zeiten in der Tabelle zählen ab der letzten TX-Auswahl.
Die Verlustspalten geben die Anzahl der Zeitlagen bei Lesen zuerst
bzw. Eingang zuerst im Gleichstand an. Das sind keine Ausfallquoten.

| Zusätzliche Auswahlen | Erstes Lesen bei TX 74 / 84 | Verlust bei TX 74 | Verlust bei TX 84 | Timer1-RETI bei TX 74 / 84 |
|---:|---:|---:|---:|---:|
| 0 | 1.343 / 1.353 | 30 / 31 | 40 / 41 | 685 / 695 |
| 1 | 1.344 / 1.354 | 31 / 32 | 41 / 42 | 919 / 929 |
| 2 | 478 / 488 | 0 / 0 | 0 / 0 | 1.002 / 1.012 |

Bei zwei Auswahlen gewinnt der E-Schritt nach 213 bzw. 223 Takten.
Nach 231 Takten und einem NOP übernimmt RX. Das Lesen liegt 865
Takte früher. Timer1 endet 317 Takte später, davon vier eigene
Takte, 231 für den vorgezogenen Schritt und 82 für RX. Die
erste Empfangslücke liegt bereits beim RX-Ende nach 527 bzw.
537 Takten. Die beiden nächsten Bytes werden nach der Heizfreigabe
bei 1.427 und 1.511 bzw. 1.437 und 1.521 gelesen. Die Messung
endet mit dem dritten RX bei 1.560 bzw. 1.570. Byte vier ist
unterwegs. Die Timer3-Probe der Freigabe verschiebt sich von
2.006 auf 2.007. Der programmierte Timer1-TOP bleibt 3.000.

Bei der späteren E-Frist nimmt RX die erste neue Öffnung.
Die zweite bleibt leer. Das erste Lesen erfolgt bei 246 bzw.
256, die erste Lücke bei 295 bzw. 305. Timer1 endet 86 Takte
später, der dritte RX zwei Takte später als in der Referenz.
Der Stack belegt ab der vorbereiteten Ausgangslage in allen
Vergleichen bis zu 72 Bytes einschließlich des Aufrufrahmens.
Die Rohdaten zählen die Flanken ab Heizfunktionseintritt und
die letzte Zählerprobe ab Timer1-Auswahl.

## Grenzen und Wiederholung

Pro Archiv laufen 1.896 Vergleiche. Je Variante sind es 632
Fälle aus 74 und 84 Zeitlagen, zwei E-Fristen und zwei Regeln
für Gleichstände. Bei zwei Auswahlen bestehen alle strengen
Lesegrenzen. Geprüft sind die [vorbereiteten Timer](wait_erx.md)
mit festem I = 36. TX hat an der alten CLI bereits gewonnen.
Die [gesonderte Rechnung](wait_slot_bound.md) prüft auch TX an beiden
neuen Stellen bis zur ersten Empfangslücke. PWM, Überlauf, Änderungen
des Programmlayouts, weitere Timerphasen und der vollständige Heiz-
und Bewegungsverlauf erfordern zusätzliche Nachweise. Ein realer Umbau müsste außerdem die
Prüfung der Interruptstellen einschließlich ihrer Anzahl und Lage
sowie die P0-Qualifikation auf den neu verknüpften Bildern bestehen.

Mit den [Referenzeingaben](../solo_auto.md#wiederholen) ab
`research/task0032-ports`. Die [Gegenproben](wait_slots_test.py)
prüfen den genauen Übergang, die Dienstreihenfolge und die um
einen Takt verschobene Verlustgrenze.

```sh
python3 -B joint/wait_slots.py "$W/source" "$W/2995.zip" "$W/1431.zip" \
    "$W/3000.zip" "$W/1436.zip" --jobs 4
python3 -B -m unittest joint.wait_slots_test
```

SHA-256 bei einem und vier Prozessen
`7604790d7ef7c033f3b613e450bf4b992a5fc37adb4f87411204f39b90adb924`.
`compiledChange=False`, `runHistory=False`, `physicalAcceptance=False`,
`releaseProof=False`.
