# X44 · Raster ab N17 und Reichweite der Z-Prüfung

**Die Rasterenergien bis einschließlich N47 können nach dem
gebundenen Schnitt in N16 nicht mehr steigen.** Der
[Prüfer](wait_rxrasterz.py) vergleicht 37 veröffentlichte Einträge
der Referenzfahrt auf #2995, einschließlich des Übergangs von
Ringplatz 39 auf 0 zwischen N34 und N35. `plan(n)` liefert für
N16 bis N51 die geordneten Schrittnummern und die gespeicherten
Felder. Die Nachprüfung des ganzen Blocks verlangt denselben
[Schleifenkopf](wait_rxjoincut.md) bei C + 4.398.221.

| Eintrag | X-Schritte | ΔX | ΔE | vStart | vEnd | vMax | Advance | Rasterenergie |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| N16 | 1403–1433 | 31 | 3 | 987 | 3037 | 3037 | 147 | 9.223.369 |
| N17 | 1434–1463 | 30 | 4 | 3036 | 3402 | 3402 | 152 | 11.573.604 |
| N18 | 1464–1494 | 31 | 3 | 3402 | 3503 | 3503 | 147 | 12.271.009 |
| N19 | 1495–1524 | 30 | 3 | 3502 | 3703 | 3825 | 152 | 14.630.625 |
| N20 | 1525–1555 | 31 | 4 | 3704 | 3704 | 3933 | 147 | 15.468.489 |

Die Einträge N16 bis N51 tragen `cf 00 00 9f`, verlangen positive
X- und E-Schritte, sind bereit und haben feste Endpunkte. Für alle
beträgt die zweifache Beschleunigung 457.140. Der gespeicherte
Zuwachs ist das Produkt mit der X-Länge des Nachfolgers. N52 hat
`8d 00 00 9f`, 30 X-Schritte, drei E-Schritte und ein offenes Ende.
Bei einem erfolgreichen **Rasteranschluss** übergibt
`finishQueuedSegment` die erreichte Rate des Vorgängers direkt.
Die Tabellenspalte vStart bezeichnet den gespeicherten Wert.
So führt ein Austritt aus N16 mit 3037 zum Eintritt in N17 mit 3037.

## Wo die Nachplanung endet

1. Eine normale neue Veröffentlichung oder die Ersetzung einer
   Wiederholung betrachtet nur den vorherigen letzten Eintrag.
   Seit dem Schnitt ist das frühestens N52. Der aktive Eintrag
   und sein Nachfolger sind zusätzlich durch die Belegungsprüfung
   geschützt.
2. `extendLookahead` läuft vom Ende rückwärts und kann nur größere
   Rasterenergien speichern. An jeder Stelle begrenzt das Quadrat
   der kleineren Maximalrate des Paares den neuen Wert. Das gilt
   auch nach einem weiteren Rückwärtsschritt, weil die aktuelle
   Maximalrate zu dessen rechter Grenze wird.
3. N47 und N48 haben beide 7673 als Maximalrate. N47 enthält
   bereits 7673². Falls der Rückwärtslauf N47 erreicht, bricht
   der Vergleich mit der gespeicherten Energie vor dem Schreiben
   ab. Nach der Entnahme von N47 ist auch jeder frühere Eintrag
   bereits entnommen. Damit bleiben auch die noch unter ihrer
   lokalen Obergrenze liegenden Werte von N29, N36 und N43
   unverändert.
4. Bei N48 bis N51 sind die Werte am Schnitt unter der jeweiligen
   Obergrenze. `plan` kennzeichnet sie mit `stable=False`. Für
   spätere Aktivierung ist ein eigener Abgleich oder eine Rechnung
   über den zulässigen Bereich erforderlich.

Vorausgesetzt sind der ungestörte G1-Ablauf mit einem Produzenten,
gültige Queue-Objekte, Entnahme in Reihenfolge, keine Löschung,
Pause, Direktfahrt oder fremden Schreibzugriffe. Zur Nutzung der
Rasterenergie bei Aktivierung müssen außerdem der Nachfolger bereit,
die Treiber aktiv und Bremsanforderung und Überfahrt ausgeschlossen
sein. Die im Schrittzähler gespeicherte Restlänge sinkt weiterhin.

## Z-Korrektur und Skala

Der [Zustand vor dem ersten Schritt](wait_rxjoinz.md) liefert
X30, Y0, Z256, die ausgeglichene Korrektur und die neutrale
Skala. Alle 37 Einträge haben Bit 5 für die erste Modellschicht
frei. Die [Schreiberprüfung](wait_rxwakez.md) schließt ein
nachträgliches Setzen im veröffentlichten Platz aus. Bei der
Kandidatenprüfung entfällt damit die Sense-Erhöhung. Das gilt
auch beim Richtungs- und Platzwechsel mit leerem aktivem Zeiger.

Die Rechnung über das [externe Profil](wait_job.py) ergibt bei
unveränderter Kompensation und manuellen, lebenden und
Referenzversätzen null für X30 bis X2665 stets Ziel null, selbst
bei geändertem Ausblendbeginn. Die einzelnen 2.636 Positionen
werden zusätzlich ausgewertet. Für **X2666 in N102** ergibt
die Interpolation erstmals −1. Für den veröffentlichten Teil
bis X1158 in N52 reicht die Nullgrenze damit aus.

Die geometrische Aussage reicht bis einschließlich N101.
Für noch unveröffentlichte Einträge muss auch die Freigabe zur
Sense-Erhöhung ausgeschlossen bleiben. Dafür genügen bei gleicher
Planerveröffentlichung das [negative Minimum und `unused_` null](wait_rxfirstfg.md).
Die [Intervallskala](wait_rxfirstscale.md) bleibt unter den dortigen
Bedingungen null. Dies schließt den erneuten Abgleich des internen
Werts bei jeder Aktivierung ein. Aus dem Raster folgen weder eine
gemeinsame RX-Frist noch eine Hardwarefreigabe.

## Wiederholung

`JOINZ` enthält die markierte Zeile samt LF. Die sechs Eingaben
der [Referenzfahrt](wait_rxphase.md) lassen sich bei vorliegendem
privaten Schnitt durch dessen Speicher- und Registerdatei ersetzen.

```sh
python3 -B -m unittest joint.wait_rxrasterz_test joint.wait_rxjoinz_test joint.wait_rxfirstscale_test joint.wait_rxwakez_test
python3 -B joint/wait_rxrasterz.py "$W/Csrc" "$JOINZ" "$FW2992" "$ZIP2992" "$BOOT" "$OBJDUMP" "$APP2995" "$ZIP2995" | grep '^WAIT_RXRASTERZ ' | sha256sum
```

SHA-256 der Zeile `WAIT_RXRASTERZ` samt LF
`bdf82ab0b2ffbddcc1c6bca8aba4c6e4c715f9e774efd3f46f75427200d0d923`.
