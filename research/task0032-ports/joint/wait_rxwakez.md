# X44 · Z-Korrektur während N15

**Vom gebundenen Schnitt bei C + 77.695 bis zur Ablösung von N15
bleiben Z-Korrekturziel und ausgeführte Korrektur null.** Das gilt
auch beim ersten X-Schritt von 1.432 auf 1.431. Die Aussage endet
mit dem Wechsel des aktiven Eintrags, auch bei nahtlosem Anschluss.

Der [Prüfer](wait_rxwakez.py) übernimmt die [erste Veröffentlichung](wait_rxwakeup.md)
auf Arduino #2995, die geordnete Queue und die dortigen normalen Betriebsbedingungen.
Am äußeren Schleifenkopf läuft kein älterer Messdienst. Gültige
Speicherobjekte, exklusive Schreiber, unveränderte Referenz und
Kalibrierung, kein Scan, Versatzwechsel, Direktauftrag, Abbruch oder
Verwerfen der Queue bleiben Voraussetzungen.

* Platz 20 enthält `joinFlags = 0x8d`. Das Bit 5 für
  `FLAG_JOIN_FIRST_LAYER` fehlt. Von 15 benannten Schreibstellen
  in den gebundenen Quellen kann es nur `FirstModelLayer::publish`
  setzen. Bei `0x22e8c` und `0x22e8e` betrifft das den noch
  unveröffentlichten Platz. Lookahead, Grid und Aktivierung dürfen
  andere Bits ändern. Bis zur Entnahme wird Platz 20 nicht neu belegt.
* Bei einem aktiven Eintrag benötigen beide Varianten von
  `senseContextLocked` die Prüfung `candidate`. Der Bitvergleich
  bei `0x20a44` liefert über `0x20a64` die Ablehnung. Der Prüfer
  lässt sogar passendes Z-Minimum, positive Rate und bereits einen
  ausgeführten X-Schritt zu. Bei allen 128 Bytewerten ohne Bit 5
  und drei Aufrufvarianten ergeben sich 384 Ablehnungen. Mit Bit 5
  passieren alle 384 Gegenproben. Ohne aktiven Eintrag scheitert
  schon die Bewegungsprüfung. Damit fehlt die notwendige Bedingung
  für eine [Sense-Erhöhung](wait_mesh_gate.py).
* Der [Auftrag](wait_job.py) lässt Y bei 0 und nominales Z bei 256.
  Beim manuellen, lebenden und Referenzversatz null liefert das
  Profil für alle 1.403 X-Positionen von 1.432 bis 30 das Ziel null,
  auch bei wechselndem Beginn der Ausblendung. Die
  [Schreiber von Ziel und Ist](zqueue_sense.py) können aus diesem
  ausgeglichenen Zustand keinen ersten Korrekturschritt erzeugen.

Mit der unveränderten Zeile `WAIT_RXWAKECUT` samt LF als `CUT`
ab `research/task0032-ports` ausführen.

```sh
python3 -B -m unittest joint.wait_rxwakez_test joint.wait_rxwakeup_test
python3 -B joint/wait_rxwakez.py "$ZIP2995" "$FIRMWARE" "$CUT" | sha256sum
```

SHA-256 der Ergebniszeile samt LF
`61c306a88eb6c510fdd1ee8cf334c886c774fef0631d641af185907b3e565739`.
