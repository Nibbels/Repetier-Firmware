# Solo #2995 · COMPB und Überlauf beim TX in Timer1

**Bei normalem PWM-Start sind 31 weitere Rückkehradressen für alle 16.384 Timerphasen abgedeckt.** Von 4.038 möglichen Stellen bestehen damit 3.813 für die ganze RX-Folge. An 219 hängt das Ergebnis von der Timerphase ab. An den [sechs bekannten Stellen](solo_tx_phase.md) ist weiterhin ein späterer erster COMPA-Termin nötig. Die Rechnung schließt jetzt auch den Heizrahmenbeginn ein.

## Warum der teuerste COMPB nicht mit dem Überlauf zusammenfällt

Der Prüfer verfolgt den Startcode des RF2000-X44. Er löscht beim Reset den Bereich von `0x04a8` bis ausschließlich `0x17d5`. Der Heizzähler bei `0x04fb` beginnt daher bei null. Die erste wirksame COMPB-Gleichheit liegt bei Zählerstand 64. Vor der Freigabe übersprungene ganze Umläufe ändern diese Lage nicht. Vorausgesetzt sind die [Zugriffsbedingungen](solo_m400_ownership.md) und das durchgehende [Timer0-Raster](solo_timer_carry.md) ab dem ersten wirksamen Vergleich.

Die Prüfung aller 17.013 Zustände von COMPB belegt auf jedem vollständigen Weg die Fortschaltung von OCR0B um 64 bei `0xdeec` und des Heizzählers um zwei bei `0xdf88`. Der Test bei `0xdf22` verwendet den alten Heizzähler. Der Tastentest bei `0xe146` verwendet Bit 2 des neuen Zählers. Für Dienst Nummer n ab eins ergeben sich folgende Obergrenzen in CPU-Takten.

| n mod 4 | OCR0B bei Gleichheit | Heizrahmenbeginn möglich | Tastenscan | COMPB höchstens |
|---:|---:|---|---|---:|
| 0 | 0 | nein | nein | 724 |
| 1 | 64 | ja | nein | 835 |
| 2 | 128 | nein | ja | 793 |
| 3 | 192 | nein | ja | 793 |

Zeit null ist die Auswahl von TX. Ist das nächste Überlaufflag nach p Takten sichtbar, liegt das nächste COMPB-Flag bei `b = 1 + ((p + 63) mod 4096)`. Der Quotient `(b − p − 64) / 4096` ergibt modulo vier die Tabellenzeile. Bis zur strikten Endgrenze von 2.531 Takten können beide Flags nur für `b − p = 64` auftreten. Ein gemeinsames Fenster kostet deshalb für COMPB und Überlauf höchstens 724 + 87 Takte. Für die Bedienreihenfolge bleibt beides möglich. Der teurere Fall mit Heizrahmenbeginn kann nur ohne Überlauf eintreten. Die Aussage gilt auch bei ausgelassenen ADC-Proben.

Bei `0x29454` kostet der Weg bis zur vierten Auswahl höchstens 82 eigene Takte. Verdrängen COMPA, COMPB und Überlauf die erste RX-Auswahl, liegt die Lesung spätestens bei `84 + 236 + 724 + 87 + 82 + 33 = 1246`. Mit pauschal 793 für COMPB ergaben sich 1.315. Ohne Überlauf und mit dem teuersten Heizrahmen gilt an der dritten Auswahl `84 + 236 + 835 + 80 + 33 = 1268`. Beide neuen Schranken liegen unter 1.280.

## Ergebnisse und Gegenproben

Die Tabelle zählt nur die für **jede** Phase bestandenen Adressen aus den 347 bzw. 197 erneut untersuchten Stellen. Zusätzlich bestehen in jeder Zeile die 3.691 bzw. 2.464 bereits abgesicherten Stellen. Für die beiden [Fälle mit Nachschub](solo_tx_phase.md) gibt es an allen übrigen Stellen mindestens eine zulässige Phase.

| Modell | Allgemein aus 347 | Z bereit aus 197 | X-Schritt aus 197 |
|---|---:|---:|---:|
| Bisherige Rechnung ohne Heizrahmenbeginn | 91 | 85 | 76 |
| Start 0, ohne Heizrahmenbeginn | 122 | 105 | 96 |
| Start 0, einschließlich Heizrahmenbeginn | 122 | 105 | 96 |
| Start 0, ohne Timer3-Synchronisierung | 165 | 120 | 121 |
| Start 0, ohne ADC-Veröffentlichung | 191 | 140 | 136 |
| Start 0, X24 beliebig | 93 | 87 | 78 |
| Künstlicher Start 204 | 91 | 85 | 76 |

Ohne Heizrahmenbeginn kommen 23.639 zulässige Kombinationen aus Adresse und Phase hinzu. Bei Einschluss des Heizrahmens bleiben dieselben 31 zusätzlichen Adressen vollständig abgedeckt. Einzelne Phasen ändern sich dabei in beide Richtungen gegenüber der ursprünglichen Rechnung. Sie darf insbesondere für 1.482 bisher bestandene Kombinationen ohne weitere Prüfung nicht auf den Heizrahmen übertragen werden. Der künstliche Start 204 legt den Tastenscan auf den gemeinsamen Vergleich mit dem Überlauf. Bei dieser Gegenprobe entfällt der gesamte Zugewinn an vollständig abgedeckten Adressen.

## Reproduktion und Grenzen

[solo_tx_grid.py](solo_tx_grid.py) verwendet dieselben drei Eingaben wie die [Zeitprüfung für #2995](solo_m400_timing.md). Benötigt werden Python ab 3.11 mit aktiven Assertions und NetworkX 3.4.2.

```sh
python3 -B "$R/solo_tx_grid.py" "$FW2995" "$OBS" "$ARDUINO"
```

Der Prüfer bestimmt die Lage der vier COMPB-Klassen einmal aus der Differenz der Flagzeiten und einmal durch Vorwärtszählen. Er gleicht für jede Adresse und jeden verwendeten COMPB-Preis die Phasenmengen aus einer Rechnung über bereits bediente Dienste mit allen 210 Anordnungen der vier RX- und drei Timer0-Dienste ab. Die Ausgabe enthält die neuen Adressen und Prüfsummen der Phasenmengen.

Die [Voraussetzungen der TX-Rechnung](solo_tx_phase.md) bleiben bestehen. Das erste Byte endet im laufenden TX ohne älteres Byte. Der Empfang wartet durchgehend bis zur Rückkehr vor dem nächsten möglichen Byteabschluss. TX kostet bis 84, RX 86, COMPA 236 und der Überlauf 87 Takte. Für den zweiten COMPA gilt der volle autonome Abstand ohne Neuaktivierung. Die Filter aus [solo_pair.py](solo_pair.py) für Heizfreigabe, Direktbewegung, freie Tasten und ADC-Kanäle gelten weiterhin. Soweit nicht anders angegeben bleibt X24 aus und höchstens eine Timer3-Synchronisierung beim ersten Test ohne Wiederholung ist erlaubt. Die Tabelle trifft keine Aussage über die Häufigkeit der Phasen oder das Erreichen der Bedingungen an jeder Ankunft. `releaseProof=False`.
