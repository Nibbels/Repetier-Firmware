# Solo X44 · Zweimal dieselbe Stoppprüfung

**Das Paar 0xe7f6 und 0x2745c ist in allen bisher geprüften Phasen abgedeckt.** Bei TX bis 84 schließt der [Prüfer](solo_tx_fg_stop.py) die letzten 124 offenen Phasen dieses Paars, bei TX bis 74 die letzten 84. Mit den [bisherigen Bedingungen](solo_tx_fg_drain.md) verbleiben im breiten Fall 480 bzw. 440 Paare.

Bei 0xe7f6 kehrt der alte Timer1 ohne weitere Auswahl auf die CLI bei 0x2745c zurück. Der Vordergrund kommt nur bei wahrem Ergebnis von `stopBraking()` über 0x27464 nach 0x2747e. Bis zum zweiten Aufruf bei 0x27486 bleiben die Interrupts gesperrt. Weder der Vordergrund noch seine Unteraufrufe ändern die Druckphase bei 0x0a9d oder das Terminalbyte bei 0x0aa2. Die [Stoppprüfung](solo_tx_fg_state.md) liefert deshalb erneut wahr.

Damit führt 0x2748a über 0x2748c zwangsläufig zur [Abschaltung von COMPA](solo_tx_fg_disarm.md) bei 0x274e8, noch vor der ersten Öffnung. Für den Fall mit möglichem frühem COMPA darf der Prüfer den Weg über 0x2747e ausschließen. Die sieben Vordergrundgrenzen sinken auf 157, 158, 159, 163, 165, 167 und 169 Takte. Für den Fall ohne vorgezogenen COMPA behält er den bisherigen vollständigen Weg bei. Beide Rechnungen decken den Rest desselben Paars ab.

| Vordergrund | TX bis | Ohne weitere COMPA-Grenze | COMPA ab 1.450 | COMPA ab 2.531 |
|---|---:|---:|---:|---:|
| Breit | 84 | 480 | 41 | 31 |
| Breit | 74 | 440 | 39 | 27 |
| Fortgesetzte Fahrt mit regulärem ADC-Vorlauf und zweitem Widerruf | 84 | 354 | 16 | 9 |
| Fortgesetzte Fahrt mit regulärem ADC-Vorlauf und zweitem Widerruf | 74 | 322 | 14 | 9 |

Bei TX bis 84 sind im breiten Fall ohne weitere COMPA-Grenze 3.443.226 Kombinationen aus Paar und Phase offen. 74 der 480 Paare betreffen die Kraftmessung. In den 6.200 Phasen mit spätem COMPB und spätem Überlauf bleiben 330 Paare, davon 58 in der Kraftmessung. Die übrigen Masken bleiben erhalten. `releaseProof=False`.

Den Prüfer mit aktiven Assertions und denselben drei Eingaben wie den Vorgänger ausführen.

```sh
python3 -B solo_tx_fg_stop.py /pfad/zum/quellstand /pfad/zum/beobachter /pfad/zu/2995.zip
```
