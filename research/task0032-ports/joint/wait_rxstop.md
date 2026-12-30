# X44 · Druckschutz vor dem letzten ASCII-Lesetermin

**Im zweiten ASCII-Block nach G28 entfallen die beiden Sperren
bei `0x32fe2` und `0xa710`.** Der periodische Dienst erreicht
`loopFeatures()` in diesem Zeitraum nicht. Für die Druckmessung,
den Grenzwertvergleich und eine eventuelle Abschaltung ist deshalb
keine zusätzliche Annahme erforderlich.

Der [Prüfer](wait_rxstop.py) verbindet den [Startzustand](wait_rxshift.md)
des Referenzhosts mit dem [COMPB-Raster](wait_rxpoll.md) und den
[Vordergrundpfaden](wait_rxfront.md) für Arduino #2995. Die Aussage
reicht im festen Zeitprofil bis einschließlich der Frist für eine
mögliche erste verspätete UDR0-Lesung. Sie übernimmt die dort genannten
Voraussetzungen, insbesondere gültige Objekte, ungestörte Register
und Stapel, keine fremden indirekten Schreiber und keinen Neustart.

## Übergang von der Simulation zur Rechnung

Der Modus `replay` hält den Simulator am äußeren Schleifenkopf
`0x36304` bei 114.628.895 an. G28 ist zurückgekehrt, vier Bytes sind
gelesen, der zweite Block ist noch nicht freigegeben. Kein Interrupt
oder älterer Aufruf von `loopFeatures()` läuft. Der Prüfer liest das
Speicherbild des Modells direkt. Es hat 8.704 Bytes mit SHA-256
`cd4fc018f3631f53929eb21a16ca3b7e4a52c6554236e094568f905086b708f4`.
Das Bit `featureTick` bei `0x04d1` ist null, der Zähler ab `0x04f5`
steht auf 45. Die vier Wartezeiten vor N238 verzweigen erst nach
diesem gemeinsamen Schnitt. Einzig der Vorlauf bis hierhin wird für
diese beiden Speicherwerte verwendet.

Der getrennte Rechenlauf verwendet diesen Anfangszustand. In allen
vier gebundenen Fahrten endete COMPB 25.460 vor dem Schnitt. Bis zum
ersten Byteende bei 114.638.895 folgen drei weitere Aufrufe. Ab diesem
Byteende bestimmt der Prüfer für jede der 64 möglichen Positionen
einer ersten Verspätung die Zahl weiterer COMPB-Aufrufe bis zur
jeweiligen Frist. Die Rechnung verwendet nur frühere Lesungen als
Zeugen. Bis spätestens 114.680.494 sind es höchstens zehn weitere,
einschließlich eines eventuell erst begonnenen Dienstes.

## Schreiber und Aufrufer

* Der [Zählerpfad](wait_rxtick.md) erhöht einmal pro COMPB und setzt
  `featureTick` beim Erreichen von 196 und 391. Der Prüfer spielt alle
  391 Anfangswerte ab `0xdfe6` bis `0xe006` im Maschinenprogramm durch.
  Der Stand erreicht hier höchstens 45 + 3 + 10 = 58.
* Nur `0xe002` kann das Bit setzen. Die übrigen Schreiber `0x8fea`
  und `0x9f66` löschen es. Bei `0x9f5e` bleibt der gelesene Wert null.
  Damit springt `0x9f64` nach `0x9f6e` und überspringt den einzigen
  Aufruf bei `0x9f6a`.
* Im bisherigen Vordergrundgraphen sind beide Sperren erreichbar.
  Mit genau dieser geänderten Kante bleiben von 39.736 Adressen
  37.564. Weder der Druckschutz in `servicePrintFeatures()` noch die
  Sperre in `disableAllExtruders()` ist darunter. Die anderen
  DMS-Dienste und das normale M104 bleiben in der Betrachtung.

## Wiederholung

Ab `research/task0032-ports` mit aktiven Assertions und denselben
Eingaben wie für den [vorigen Lauf](wait_rxwindow.md). `SOURCE`
enthält die Werkzeuge aus `1b16d032`, `RUN` die vier
`pause-*.json`. Beide Aufrufe schreiben nur die Prüfmeldungen.

```sh
export PYTHONPATH=$PWD:$SOURCE/tools/task0032:$SOURCE/tools/task0034
python3 -B -m unittest joint.wait_rxstop_test joint.wait_rxtick_test
python3 -B joint/wait_rxstop.py replay "$FW2992" "$ZIP2992" "$BOOT" "$OBJDUMP" "$APP2995" "$ZIP2995" | tail -1 | sha256sum
python3 -B joint/wait_rxstop.py "$SOURCE" "$ZIP2995" "$RUN" | tail -1 | sha256sum
```

SHA-256 der jeweiligen letzten Zeile samt LF

| Prüfung | SHA-256 |
|---|---|
| Vorlauf | `dede332abf088d1d4950df9557ad55ab05d7988be26f7923b98d2d6452a3086e` |
| Pfade und Zeit | `23854b0c983a816ff825fc19809274a6e269b355c1c978cd1969699c6f541583` |

Die [Gegenproben](wait_rxstop_test.py) behandeln andere Speicherwerte
und die beiden Schaltschwellen. Dieser Ausschluss allein liefert keine
allgemeine UART- oder Hardwarefreigabe.
