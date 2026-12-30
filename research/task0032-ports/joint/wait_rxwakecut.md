# X44 · Rückkehr nach dem Temperaturtick B26979

**Bei C + 455.030 ist im Modell die Temperaturverwaltung zurückgekehrt.
Die nächste Temperaturanforderung kann erst ab C + 1.975.002 anstehen.**
Damit lässt sich die Verarbeitungszeit während der Weckphase eingrenzen.
Das Hotend darf weiterhin heizen.

Der [Prüfer](wait_rxwakecut.py) verwendet den Lauf ohne zusätzliche
Pause auf Arduino #2995, C bei 120.474.342. Er prüft die
[Veröffentlichung von N15](wait_rxwakeup.md) und einen zweiten
Speicherstand noch vor dem ersten regulären Vergleich. Eine
Aufnahme mitten in der Temperaturverwaltung bei schon gelöschtem
Tick würde nicht ausreichen.

* Der äußere Schleifenkopf bei `0x36304` hat den ursprünglichen
  Stapelstand, die Interrupttiefe ist null. Der aktive Zeiger ist
  null, N15 liegt vorne, XYZ sind bereit und E0 schläft. Die Z- und
  E-Salden sind null. N15 hat jetzt auch das feste Ende im Join-Byte.
* Das [Raster bis B27002](wait_rxwaiting.md) setzt B26998 vor und
  B26999 hinter den Schnitt. Der Zähler bei `0x04f5` steht auf 19,
  der Tick bei `0x04d0` ist null. Nach der [Schreiberprüfung](wait_rxtick.md)
  löst erst B27370 den nächsten Temperaturdienst aus. Die separate
  periodische Feature-Arbeit bleibt zulässig.
* Damit greift bei unveränderter Aufrufermenge der
  [Ausschluss der positiven Heizvergabe](wait_rxgrant.md). Ein schon
  laufender PWM-Ausgang und seine späteren Schaltflanken bleiben
  in der Timer0-Rechnung.

Für die Übertragung genügt eine Rückkehr an den äußeren Schleifenkopf
nach B26979 mit gelöschtem Tick vor dem betrachteten Intervall und
fortgesetztem Timer0-Raster. Der genaue Rückkehrzeitpunkt wird hier
gemessen. Er folgt nicht allein aus der Anzahl der bisherigen Pakete.

Mit aktiven Assertions und den [Eingaben der Referenzfahrt](wait_rxphase.md).

```sh
python3 -B -m unittest joint.wait_rxwakecut_test
python3 -B joint/wait_rxwakecut.py "$FW2992" "$ZIP2992" "$BOOT" "$OBJDUMP" "$APP2995" "$ZIP2995" | grep '^WAIT_RXWAKEHEAD ' | sha256sum
```

SHA-256 der Ergebniszeile samt LF
`1de4703119e968d57212538b767f0b1701f6a6bc6a7ac84a97179d674a5ff34a`.
