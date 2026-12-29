# X44 · Heizflanken und reservierte Proben in COMPB

Der [Prüfer](pwmprice.py) berechnet die Zeit bis zur Rückkehr aus
Timer0-COMPB auf Arduino #2995. Im längsten Fall sinkt die Obergrenze
um elf Takte. Für die verknüpfte Zeitrechnung gelten dieselben
[Voraussetzungen für den warmen Betrieb](../solo_tx_rearm.md) und die
[Eigentümerschaft der ADC-Proben](../solo_auto_ticket.md).
Die vier Spaltenpaare entsprechen dem Rest der Dienstnummer bei
Division durch vier. Alle Werte enthalten die bisherigen zehn Takte
für den Eintritt.

| Fall | 0 bisher | 0 jetzt | 1 bisher | 1 jetzt | 2 und 3 bisher | 2 und 3 jetzt |
|---|---:|---:|---:|---:|---:|---:|
| Warm, erneutes Lesen zulässig | 739 | 730 | 850 | 839 | 808 | 799 |
| Ohne Timer3-Synchronisierung | 584 | 584 | 695 | 693 | 653 | 653 |
| Beide Heizkanäle abgeschaltet | 656 | 656 | 742 | 740 | 725 | 725 |

Bei [acht Takten bis zum ersten Vektorbefehl](timer.md) gehen danach
einmalig zwei Takte ab. Die Prüfung erhält für jede Zeitreihe deren
ursprüngliche Auswahl zwischen den drei Zeilen.

## Heizrahmen

Das [PWM-Raster](../solo_tx_grid.md) bindet den Rahmenbeginn an den
alten Zählerwert null. Er bleibt bis zur Fortschaltung bei `0xdf88`
erhalten. `0xdf48` und `0xdf56` speichern die beiden maskierten
Tastgrade. Ein gesetzter Ausgang über `0xdf4e` oder `0xdf5c` erfordert
beim jeweiligen Vergleich mit r1 einen Wert ungleich null.
Derselbe gespeicherte Wert kann bei `0xdf66` oder `0xdf78` dann
nicht gleich dem noch unveränderten Zähler sein. Die Gleichheitswege
bei `0xdf6a` und `0xdf7c` bleiben jeweils ohne gesetzte Flanke offen.
Das spart im Maximum pro Kanal einen Takt.

## Synchronisierung

Die Prüfung wiederholt die [Zuordnung der Proben](../solo_auto_sample.md)
und ihrer [Lebensdauern](../solo_auto_ticket.md). Am Beginn des Dienstes
ist höchstens eine der beiden Heizproben reserviert. Für den dritten
Kanal ist eine Reservierung ausgeschlossen. Nur mit gesetztem Bit 3
können die Befehle `0xd20a`, `0xd21a` und `0xd22a` erreicht werden.
Die übrigen Wege zur Aktualisierung jedes Bytes bleiben erhalten.

Wie in der [Überlaufprüfung](../solo_adc_wrap.md) kann es höchstens
einen Aufruf zur Synchronisierung geben. Wenn das Vorlaufbyte bei
`0xd1ec` gesetzt ist, setzt ein gültiger Messwert bereits Bit 5 voraus.
Weder `0xd202` noch `0xd212` oder `0xd222` können in diesem Fall
Bit 5 neu setzen. Der längere Zweig über `0xd24c` bleibt für alle
anderen Zustände zugelassen. Bei fehlender Synchronisierung bleibt
die [bisherige Behandlung der Wiederholung](../solo_tx_heat_shared.md)
erhalten.

## Gegenproben

Auf allen 17.013 Zuständen reproduziert der Lauf zunächst die alten
Werte. Anschließend führt er je Weg die neun relevanten Ereignisbits
mit. Unabhängig davon teilt er den Graphen in 16 Teilgraphen auf.
Je Ausschluss wird eine von zwei unverträglichen Alternativen entfernt.
Für den dritten Kanal entfällt immer die Reservierung. Nur vollständige
Wege bis zu einem ursprünglichen RETI zählen. Beide Rechnungen müssen
für alle drei Tabellenzeilen übereinstimmen. Die [Tests](pwmprice_test.py)
prüfen zusätzlich alle 512 Bitmuster und Pfadabbrüche.

```sh
python3 -B joint/pwmprice.py "$W/source" "$W/observer" "$W/2995.zip"
python3 -B -m unittest joint.pwmprice_test
```

Die Zeiten gelten für einzelne Dienste im bisherigen Modell. Weitere
Empfangsfolgen und reale Druckverläufe bleiben gesondert zu prüfen.
`releaseProof=False`.
