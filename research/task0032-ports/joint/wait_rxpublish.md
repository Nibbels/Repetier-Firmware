# X44 · COMPB bei der ADC-Veröffentlichung des zweiten ASCII-Blocks

**Für B25472 genügen 493 eigene Takte bei ruhenden Tasten und
ausgeschalteter X24-Anforderung.** Der [Prüfer](wait_rxpublish.py)
verwendet die beiden Profile, den festen Phasenbezug und die
Erstfehlerbedingung der [Rasterprüfung](wait_rxpoll.md) für #2995.
Er braucht weder eine gemessene Dienstzeit nach dem ersten Byteende
noch eine bestimmte Heizleistung oder einen bestimmten ADC-Messwert.

| Dienst | Allgemein | Ruhiges Profil |
|---|---:|---:|
| B25464 und B25465 | 306 | 270 |
| B25466 | 492 | 339 |
| B25467 | 498 | 345 |
| B25468 und B25469 | 306 | 270 |
| B25470 und B25471 | 492 | 339 |
| B25472 | 529 | 493 |
| B25473 | 417 | 381 |

## Drei Einschränkungen für B25472

1. **517 auf 501 Takte.** Die beiden Zähler bei `0x04f5` und
   `0x04f4` beginnen bei null und zählen jeden B-Dienst. Der
   [erste](wait_rxtick.md) löst bei 196 und 391 aus, der zweite
   bei 39. Die Maschine durchläuft im Prüfer alle 391 und 39
   Eingangswerte. B25464 bis B25473 erreichen beim ersten Zähler
   die Werte 49 bis 58. Nur B25467 setzt den zweiten zurück.
2. **501 auf 499 Takte.** Vor B25472 steht der PWM-Zähler auf 254.
   Weicht der gespeicherte Vergleichswert ab, überspringt der
   jeweilige Sprung den Abschaltbefehl. Bei Gleichheit erkennt der
   folgende Vergleich gerade den Sonderwert 254. Damit entfallen
   beide `CBI` bei `0xdf6e` und `0xdf80`. Jeder Vergleich lädt seine
   Operanden neu. Der Prüfer testet für beide alle 256 Werte.
3. **499 auf 493 Takte.** In den vier gebundenen Vorläufen endet
   die letzte Serie bei B25440 mit Index 2. Die Veröffentlichung
   setzt den Index dann auf 0. Bis B25472 ändert ihn kein weiterer
   Dienst. Beim Abschluss dieser Serie führt der Weg von 0 auf 1,
   ohne den Rücksprung über `0xe10a`. Der Flash-Eintrag für den
   neuen Index ist 15. Dessen gesetztes Bit 3 überspringt `0xe122`.
   Der Prüfer verfolgt Register r17 von der Ladung bis zum Vergleich
   und prüft alle drei Umschaltungen anhand der Tabelle 13, 15, 12.

Jede Zahl stammt aus vollständigen Wegen bis RETI im Graphen mit
17.013 Zuständen, einschließlich acht Takten Eintritt und fünf für
RETI. Ohne die drei Einschränkungen reproduziert der Prüfer beide
älteren Preisreihen. Bei einem kürzeren Präfix gelten nur die bis
zum Schnitt fälligen Dienste. Die Tabelle gilt für die feste Lage
des Blocks und entscheidet allein keine RX-Frist.

## Nachprüfung

Ab `research/task0032-ports` mit aktiven Assertions und denselben
Eingaben wie bei der Rasterprüfung.

```sh
python3 -B -m unittest joint.wait_rxpublish_test
python3 -B joint/wait_rxpublish.py "$SOURCE" "$W/2995.zip" "$RUN" | tail -1 | sha256sum
```

Die [Tests](wait_rxpublish_test.py) prüfen unter anderem die Grenzen
des Zeitabschnitts, den Zählerüberlauf und eine geänderte Kanalwahl.
SHA-256 der Ergebniszeile samt Kennung und LF
`26b782daf6d2b3ae759fb659b62440a095588707426f2768071d775f4b2ae8a8`.
Keine Hardwarefreigabe.
