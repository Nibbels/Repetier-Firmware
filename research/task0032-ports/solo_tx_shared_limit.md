# Solo X44 · Früherer COMPA bei späterem Timer1

**Bei fortgesetzter Fahrt reicht auch eine erste COMPA-Auswahl ab Takt 1.314, wenn 36 Paare die zusätzlichen Timer1-Fristen bis höchstens 2.414 Takte einhalten.** Die [bisherige Kombination](solo_tx_combined.md) mit 1.398 Takten bis zum ersten COMPA kommt mit 22 Fristen bis 1.398 aus. Beide Angaben sind hinreichende Bedingungen. Ihre Einhaltung auf beliebigen Druckverläufen bleibt offen.

## Mit und ohne weitere Timer1-Bedingung

Der [Prüfer](solo_tx_shared_limit.py) beginnt bei 313 Paaren oder 282 mit freiem TX-Marker auf #2995. Zeit null ist die Auswahl von TX. Er prüft für den jeweiligen ersten COMPA zunächst alle regulären Timer1-Fortsetzungen. Erst für die noch offenen Phasen eines Paars berechnet er eine zusätzliche Frist. Die erste Empfangslücke muss vor Takt 2.560 liegen. Es gibt keine zusätzliche Pause vor dem zweiten Byte.

Der [einfache Nachweis](solo_tx_selection.md) endet vor dem ersten möglichen COMPB oder Überlauf. Bei früherem COMPA können weitere Auswahlen ab Takt 1.532 nötig werden. Für diese Fälle durchläuft der Prüfer die vier Lagen des COMPB-Rasters erneut. Für jede Lage prüft er über die Zustände und die unabhängige Aufzählung aller Reihenfolgen die UDR0-Frist und das Ende des Rückstands. Dann ermittelt er die letzte noch benötigte Auswahl für die im Paar verbliebenen Phasen. Der nächste Timer1 darf einen Takt später beginnen.

Bei diesen zusätzlichen Rechnungen kehrt der alte Timer1 ab 0xec26 oder 0x28454 ohne weitere Auswahl nach höchstens 625 oder 550 eigenen Takten zurück.

- Während der Heizprobe gelten wieder die [beiden Möglichkeiten für den Timer3-Überlauf](solo_tx_heat_shared.md). Die lange Vordergrundprobe kann mit einem COMPB ohne Synchronisierung zusammenfallen. Mit synchronisierendem COMPB gilt die begrenzte Kontinuität im Vordergrund.
- Bei den [beiden Heizwiderrufen](solo_tx_heat_off.md) liegen hier vor CLI höchstens drei Vordergrundtakte und eine Auswahl. In dieser Zeit kann bei ausgesetztem neuen Timer1 noch kein COMPB ausgewählt werden. Bis zu dem ersten möglichen COMPB sind dann beide Anforderungen null.

## Gegenrechnung und Alternativen

| TX bis | Erste COMPA-Auswahl ab | Paare mit zusätzlicher Prüfung | Danach offen | Größte verwendete Timer1-Frist |
|---:|---:|---:|---:|---:|
| 84 | 1.313 | 36 | 1 | 2.413 |
| 84 | 1.314 | 36 | 0 | 2.414 |
| 84 | 1.323 | 34 | 0 | 2.414 |
| 84 | 1.398 | 22 | 0 | 1.398 |
| 74 | 1.303 | 36 | 1 | 2.403 |
| 74 | 1.304 | 36 | 0 | 2.404 |
| 74 | 1.313 | 34 | 0 | 2.404 |
| 74 | 1.388 | 22 | 0 | 1.388 |

Bei jeweils einem Takt unter der kürzesten hier bestandenen COMPA-Grenze bleibt 0xec26 mit 0xe438 offen. Für die Kombination 1.314 und TX bis 84 benötigen nur sechs der 36 Paare eine Frist über 1.314. Die Zeilen `SHARED_TIMER` geben jedes Paar mit seiner eigenen Frist aus. Die größten Werte treten bei der Heizprobe nach dem Z-Warteweg auf.

Es gelten die unveränderten Bedingungen der fortgesetzten Fahrt einschließlich der 10.196 gemeinsamen Phasen, des regulären ADC-Vorlaufs und der vollständigen regulären Timer1-Aufrufe. Die Prüfung deckt den ersten Empfangsabschnitt ab. `releaseProof=False`.

```sh
python3 -B solo_tx_shared_limit.py /pfad/zu/1b16d032 /pfad/zu/0e71ea8a /pfad/zu/2995.zip
```
