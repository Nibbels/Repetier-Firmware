# Solo X44 · Nach dem Aufwärmen mit noch offener Z-Korrektur

**Für den Empfang bei laufender Queue darf die Z-Korrektur offen sein, wenn der alte Timer1 nicht auf sie wartet und die angeschnittene Heizfreigabe ohne Timer3-Synchronisierung auskommt.** In den 10.196 gemeinsamen Phasen genügt dann die erste Auswahl von Timer0-COMPA frühestens 1.424 Takte nach TX. Mit freiem Marker genügen 1.414. Z- und E-Wiederholungen bleiben in beiden Fällen zugelassen.

## Was gleichzeitig gelten muss

Der [Prüfer](solo_tx_dispatch.py) beginnt bei den 511 beziehungsweise 460 Paaren der [fortgesetzten Fahrt](solo_tx_dms_tail.md). Es gelten dieselben drei Eingaben und aktiven Assertions, 640 Takte je Byte, kein älterer Rückstand, die Queue-Bedingungen und der reguläre ADC-Vorlauf einschließlich der [zweiten Prüfung beim Widerruf](solo_tx_revoke.md). Die erste Empfangsfolge endet, sobald RX vor dem nächsten möglichen Byteende zurückkehrt. Der Vordergrund schaltet den E-Vergleich bis dahin nicht erneut frei. Die ersten COMPB- und Überlaufflags von Timer0 liegen mindestens 1.532 Takte nach der TX-Auswahl. Die Zeilen mit TX bis 74 benötigen den [freien Marker](solo_tx_marker.md).

Die zwei folgenden Fälle verwenden die [alten Timer1-Aufrufkontexte](solo_tx_slots.md) nach der Aufwärmphase. Der Zweig von 0x31456 nach 0x3145a entfällt, die alte Rückkehr bei 0x28454 dauert höchstens 281 Takte. Das Warten auf die Z-Korrektur über 0xecda entfällt ebenfalls. Erfolgreiches Einschalten der Motoren und ein belegter Nachfolger nach der Rückgabe bei 0x2ca28 sind für diese Rechnung nicht gefordert. Bei einer tatsächlich leeren Queue am späteren geschützten Wartetest gilt die [gesonderte Übergabe](solo_tx_drain.md).

- **Ohne Synchronisierung.** Die beiden ersten TOV3-Prüfungen im [Heizweg](solo_tx_heater.md) sehen ein freies Flag. Ab 0xe438 genügen 392 Takte. QueueTask und die Sperre bei 0x31422 dürfen aktiv sein. Die alte Rückkehr ab 0xec26 dauert höchstens 522 Takte.
- **Mit möglicher Synchronisierung.** Ab 0xe438 bleiben 520 Takte zugelassen. Hier muss QueueTask beim erreichten Test null sein. Die Sperre bei 0x31422 darf aktiv sein. Die alte Rückkehr ab 0xec26 dauert höchstens 364 Takte. Für diese Zeile müssen die Ziel- und Istwerte der Z-Korrektur an den erreichten Vergleichen der sechs Timerenden aus der Gruppe `settled` übereinstimmen.

| Fall | TX bis | Offene Paare ohne COMPA-Vorgabe | Genügende erste COMPA-Auswahl | Verbleibende Paare einen Takt früher | Phasen je Paar |
|---|---:|---:|---:|---:|---:|
| Ohne Synchronisierung | 84 | 301 | 1.424 | 2 | 504 |
| Ohne Synchronisierung | 74 | 273 | 1.414 | 2 | 464 |
| Mit möglicher Synchronisierung | 84 | 99 | 1.369 | 1 | 284 |
| Mit möglicher Synchronisierung | 74 | 89 | 1.359 | 1 | 244 |

Für beide Rechnungen wird jede verbleibende Phasenmenge mit ihrer Vorgängerin verglichen. An der Grenze und einen Takt davor läuft der Prüfer nochmals über alle 511 beziehungsweise 460 Ausgangspaare. Ohne Synchronisierung bleiben einen Takt davor 0xec26 mit 0xf08a und 0x2b4f6. Bei möglicher Synchronisierung bleibt 0x2d216 mit 0xe438.

## Grenzen dieser Aussage

Die Bedingungen sind nicht gegeneinander austauschbar. Bei möglicher Synchronisierung und offener Z-Korrektur bleiben selbst bei erster COMPA-Auswahl ab 2.531 noch 0xe7f6 und 0xe802 mit 0xe438 in jeweils allen 10.196 Phasen offen. Ohne die QueueTask-Bedingung kommt 0xec26 mit 0xe438 hinzu. Bei erster Auswahl ab 1.450 betrifft das jeweils auch die Fortsetzung 0xe436. Die Gegenproben ohne Synchronisierung lassen einzeln den Aufwärmzweig oder das Warten auf Z wieder zu. Bei TX bis 84 und COMPA ab 2.531 bleiben dann vier beziehungsweise neun Paare, bei TX bis 74 drei beziehungsweise fünf.

Die Grenzen sind hinreichende Bedingungen an die erste E-Auswahl. Die Rechnung setzt keinen solchen Abstand im gesamten Druck voraus. Offene Paare sind unentschiedene Zeitabschätzungen. `releaseProof=False`.

```sh
python3 -B "$R/solo_tx_dispatch.py" "$CURRENT" "$OBSERVER" 2995.zip
```

CURRENT ist der unveränderte Quellstand 1b16d032, OBSERVER der Beobachterstand 0e71ea8a. Die Eingaben entsprechen der [ursprünglichen Phasenrechnung](solo_tx_grid.md).
