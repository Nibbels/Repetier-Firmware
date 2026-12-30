# X44 · Z-Korrektur und Intervallskala von N16

**Für X30 bis X61 bleiben die Z-Korrektur und die veröffentlichte
Intervallskala null.** Die Aussage beginnt am
[Schleifenkopf vor dem ersten Schritt](wait_rxjoincut.md) bei
C + 4.398.221. Sie endet mit N16 vor der nächsten Aktivierung.
C ist 120.474.342 auf Arduino #2995.

Der [Prüfer](wait_rxjoinz.py) bindet beide X/Y-Stände (30, 0), Z
und Motorstand 256, die ausgeglichene Korrektur und die neutrale
Skala an dasselbe Speicherbild. N16 ist der aktive Eintrag in
Platz 21. Er enthält 31 positive X-Schritte, keine Y- oder
Z-Schritte und drei E-Grundschritte.

## Keine erste Änderung des Z-Ziels

* Die [Schreiberprüfung](wait_rxwakez.md) erfasst die Masken des
  verknüpften Profils. Im ersten Byte von N16 (`0xcf`) fehlt Bit 5.
  Nur die Veröffentlichung des noch freien Platzes kann es setzen.
  Die Verknüpfung mit dem Raster über Bit 6 lässt Bit 5 unverändert.
  Der Platz darf während des betrachteten Abschnitts weder erneut
  veröffentlicht noch anderweitig überschrieben werden.
* Der Prüfer ruft die Kontextabfrage mit einem günstigen Minimum
  von 256 an allen 32 Positionen auf. Alle drei Varianten je
  Position scheitern am Kandidatentest. Mit gesetztem Bit 5
  gelingen 94 von 96 Gegenproben. Bei der Variante mit gefordertem
  Schritt ohne vorherige Bestätigung muss der Rest echt zwischen
  null und 31 liegen. Die beiden Randzustände sind deshalb
  ausgeschlossen. Die Proben lassen auch theoretische Randfälle
  zu, die im laufenden Interrupt unbeobachtbar sein können.
* Damit fehlt die notwendige Bedingung für eine Sense-Erhöhung.
  Beim [Referenzprofil](wait_job.py) mit Y gleich null und
  nominalem Z gleich 256 liefert die Interpolation an jeder
  X-Position null. Die Intervallrechnung über das ganze Segment
  ergibt auch bei variablem Ausblendbeginn nur null. Manueller,
  Referenz- und lebender Versatz bleiben null. Bei anfangs
  ausgeglichenem Ziel und Ist kann so kein Korrekturschritt
  entstehen.

## Neutrale Skala beim Richtungswechsel

Am Schnitt sind Geschwindigkeitsprozent `0x0346` null, der Faktor
ab `0x0352` exakt eins und die Intervallskala ab `0x0356` null.
Auch der interne Vergleichswert ab `0x0790` ist wieder null.
Die [Schreiber- und Pfadprüfung](wait_rxfirstscale.md) hängt von
der Befehlsmenge und den unveränderten Profileinstellungen ab.
Die X-Richtung und ein geänderter Advance-Vorhalt kommen darin
nicht vor. Dieselben fünf Aufrufstellen des Profilsetzers bleiben
unerreichbar. Die mögliche Initialisierung des Vergleichswerts
auf 65.535 bei einer **neuen** Aktivierung bleibt gesondert zu
berücksichtigen.

Es gelten der normale G1-Betrieb mit korrekter Befehlszustellung,
unveränderte Kompensation und Werkzeugwahl, gültige Objekte und
exklusive Schreiber, keine Bedienaktion, Pause, Referenzfahrt,
Direktfahrt, Neuinitialisierung oder Störung. Diese Rechnung
prüft keine gemeinsame RX-Frist und erteilt keine Hardwarefreigabe.

## Wiederholung

`JOINCUT` und `FIRSTSCALE` enthalten die jeweiligen markierten
Ergebniszeilen samt LF. Die letzten sechs Argumente sind die
Eingaben der [Referenzfahrt](wait_rxphase.md). Liegt der private
Schnitt bereits vor, können dafür die beiden Dateien mit Speicher
und Registern aus genau dieser Beobachtung eingesetzt werden.

```sh
python3 -B -m unittest joint.wait_rxjoinz_test joint.wait_rxwakez_test joint.wait_rxfirstscale_test
python3 -B joint/wait_rxjoinz.py "$ZIP2995" "$W/Csrc" "$JOINCUT" "$FIRSTSCALE" "$FW2992" "$ZIP2992" "$BOOT" "$OBJDUMP" "$APP2995" "$ZIP2995" | grep '^WAIT_RXJOINZ ' | sha256sum
```

SHA-256 der Zeile `WAIT_RXJOINZ` samt LF
`4dc3b23b0418ff011bada54fa5f1bfa29802cab4b0d2f433aae3366a6f71be58`.
