# X44 · Neutrale Geschwindigkeitsskala für N15

**Timer1 liest an beiden Stellen die Skala null.** Das gilt ab
[dem ersten Schleifenkopf nach N15](wait_rxwakeup.md) bei C + 77.695
auf Arduino #2995, solange das unten beschriebene Befehlsprofil
besteht. DMS-Messwert und Bettkompensation dürfen sich ändern.

## Erhalt der drei Felder

Der [Prüfer](wait_rxfirstscale.py) bindet das Speicherbild samt
Registern an den bekannten Schnitt.

1. `speedPercent` bei `0x0346` ist null. Acht Aufrufe von
   `setFlowProfile` stehen in vier Quelldateien. Der neunte Treffer
   ist die Definition. Die fünf Aufrufstellen im verknüpften
   Programm bleiben im betrachteten Profil unerreichbar. Der
   indirekte Kopiervorgang bei `0x1a168` schreibt sechs Bytes ab
   `0x0341`. Eine Suche nach direkten Speicherbefehlen allein würde
   ihn übersehen.
2. Der Geschwindigkeitsfaktor ab `0x0352` ist als binary32 exakt eins.
   Bei abgeschalteter Kompensation überspringt `0x2079a` das Schreiben.
   Bei ungefülltem Filter lädt `0x207e6` die Eins. Bei vollem Filter
   führt das Nullbyte über `0x208c8` nach `0x20a14`. Beide Schreibwege
   speichern dieselbe Eins bei `0x207fe`. Auch während der vier
   Einzelzugriffe ändert sich kein Byte.
3. Die veröffentlichte Intervallskala ab `0x0356` ist null. Der
   Vergleich der beiden Einsen bei `0x20948` wählt über `0x20950`
   erneut null. Beide Begrenzungen lassen null passieren, der
   Vergleich bei `0x20994` überspringt die Veröffentlichung.
   Timer1 liest bei `0x2cce2` und `0x2dd54`. Keiner der acht geprüften
   Interrupts schreibt diese Felder. Der interne Vergleichswert
   `queuedCadenceScale` ab `0x0790` darf bei der Aktivierung auf
   65535 springen. Die Kosten des ersten Abgleichs bleiben bestehen.

## Grenzen und Gegenproben

Ab dem Schleifenkopf sind keine UI-Aktionen und kein Neustart
zugelassen. Die M-Verteilung umfasst 104, 105, 110, 114 und 400.
Anderen Verzweigungen folgt der Vordergrundgraph zunächst in beide
Richtungen. Er erfasst Aufruf und Fortsetzung. Wie beim
[Vordergrund der ersten Schritte](wait_rxfirstfg.md) gelten intakte
Objektgrenzen, Aufrufrahmen und Register sowie keine fremden
indirekten Schreibzugriffe. Der Nachweis setzt die korrekte
Befehlszustellung voraus.

Gibt man UI-Aktionen frei, enthält der Graph zwei Aufrufstellen des
Profilsetzers. Mit unbeschränkten M-Befehlen enthält er vier. Der
Prüfer spielt alle 256 Werte des Profilbytes am Abzweig durch und
prüft die drei neutralen Wege im verknüpften Programm. Für jede
verwendete Entscheidung prüft er die möglichen eingehenden Kanten
vor der Einschränkung. Mit alter Skala 65535 erreicht jeder dieser
Wege den Schreibblock. Für N15 entfallen diese Schreibzugriffe.
Keine Hardwarefreigabe.

## Wiederholung

Mit aktiven Assertions ab `research/task0032-ports` und den
[Eingaben der Referenzfahrt](wait_rxphase.md). Bei gespeichertem
Schnitt genügt `sample` mit identischen Metadaten, Speicher- und
Registerbytes. `SCALECUT` enthält nur die markierte Zeile samt LF.

```sh
python3 -B -m unittest joint.wait_rxfirstscale_test joint.wait_rxwakeup_test joint.wait_rxfirstfg_test
python3 -B joint/wait_rxfirstscale.py replay "$FW2992" "$ZIP2992" "$BOOT" "$OBJDUMP" "$APP2995" "$ZIP2995" | grep '^WAIT_RXSCALECUT ' > "$SCALECUT"
python3 -B joint/wait_rxfirstscale.py check "$W/source" "$W/2995.zip" "$W/Csrc" "$SCALECUT" | sha256sum
```

SHA-256 der Zeilen einschließlich LF

* Schnitt `888fe470eb6f84eb4090ccd7a8d712e559bde685158a02760586b2c730bc5bb4`
* Ergebnis `bdb7dbb382844548713c85c0c95ae83ca5499334eeb78ee33303bcd9cb7b60c2`
