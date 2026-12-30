# X44 · Timer1 an der oberen Geschwindigkeitsgrenze in N98 bis N106

**Die vier Pfade von [REPEATX](wait_rxrepeatx.md) decken die
neun weiteren Bewegungsfenster mit 7.673 Schritten pro Sekunde ab.**
Der [Prüfer](wait_rxmorex.py) verwendet die vollständigen Einträge
N63 bis N75 aus dem [Speicherbild nach X2844](wait_rxhighcut.md)
bei C + 9.034.625. C ist 120.474.342. Die ersten beiden Einträge
stimmen mit dem bisherigen Raster überein. Nach X2865 ergibt
sich ein Netto-E-Zähler von 189 bei einem Vorhalt von 17.

| Paket | Erfasste Schritte | Linienwechsel | Grundschritt E |
|---|---|---|---|
| N98 | X2880–2886 | keiner | X2886 |
| N99 | X2916–2921 | keiner | X2917 |
| N100 | X2950–2956 | keiner | X2950 |
| N101 | X2983–2988 | X2987 | X2988 |
| N102 | X3018–3024 | X3018 | X3019 |
| N103 | X3052–3057 | keiner | keiner |
| N104 | X3088–3093 | keiner | X3090 |
| N105 | X3121–3126 | keiner | X3125 |
| N106 | X3155–3160 | keiner | X3156 |

## Gültigkeit und Grenze

Die 57 Schritte werden für drei Belegungen der Warteschlange
mit 3, 29 und 40 Einträgen, drei AVR-Ausgangszuständen und vier
OCR0A-Differenzen durchgerechnet. Diese 2.052 gekoppelten Proben
prüfen auch den Warteschlangenkopf, den E-Phasenrest und die
Buchung vor der Rundung. Das Intervall ab Anker beträgt 2.086 Takte
vor der Sicherungsanhebung. Die Kontrolle der gewichteten Kanten
einschließlich der bedingten Sprünge ergibt dieselben Unter- und
Obergrenzen wie bei REPEATX. Insbesondere kostet der Linienwechsel
X3018 mindestens 3.275 eigene Takte. Für X3019 folgen bis zur
TCNT0-Probe mindestens 527 weitere eigene Takte.

Die Tabelle berücksichtigt den Umlauf des Rings von N74 auf N75.
N74 hat bei einer Höchstrate von 7.673 bereits eine niedrigere
Austrittsenergie von 46.526.041. Der Folgeeintrag N75 ist auf
6.821 begrenzt. Daher endet die Zuordnung zur konstanten Fahrt
vor X3201, dem Übergang von N73 auf N74. Die Zeitnachweise
beschränken sich auf die oben aufgeführten neun Fenster.

Vor Verwendung in der gemeinsamen Rechnung muss `bind` jeden
später beobachteten Schnitt mit dem berechneten Startzustand,
den Bewegungsfeldern des aktiven Eintrags und seinen zwei
Nachfolgern abgleichen. Es gelten die Voraussetzungen der positiven
G1-Fahrt bei ausgeglichener Z-Korrektur und gesundem E-Betrieb.
Der Zeitpunkt des [COMPA-Einschubs](wait_rxlead.md) und die
RX-Fristen bleiben separat nachzuweisen. Keine Hardwarefreigabe.

## Reproduktion

Die [Tests](wait_rxmorex_test.py) prüfen unter anderem eine
falsche Austrittsenergie im zweiten Nachfolger und den Ausschluss
von X3201. Eingaben sind die Ergebniszeilen mit LF und das
Speicherbild mit 8.704 Bytes und 32 Registern nach X2844.
Alternativ ersetzen die sechs Simulationseingaben von HIGHCUT
das Speicherbild.

```sh
python3 -B -m unittest joint.wait_rxmorex_test
python3 -B joint/wait_rxmorex.py "$W/source" "$W/2995.zip" "$W/Csrc" \
  "$HIGHCUT" "$REPEATX" "$SNAPSHOT" | sha256sum
```

SHA-256 von `WAIT_RXMOREX` mit LF
`e6a05dcce4a91d8b0779dc3f0aee20a1bdab5255d79d025df1c9b3c0d1dd30ca`.
