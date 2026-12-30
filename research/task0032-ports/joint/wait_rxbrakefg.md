# X44 · Vordergrund und E-Sperrmaske ab B27761

**Für N50 darf die Temperaturverwaltung vollständig offen bleiben.**
Ab B27761 bei C + 3.576.538 bis einschließlich C + 4.379.353
gelten auf Arduino #2995 die folgenden eigenen Vordergrundtakte.
C ist 120.474.342. Die E-Sperrmaske bei `0x0a45` bleibt null.

| Öffnungen ab RETI | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Temperaturverwaltung möglich | 392 | 394 | 396 | 398 | 400 | 402 | 404 |
| Dazu Bettanforderung null | 368 | 370 | 372 | 374 | 376 | 378 | 380 |

Bei j verdrängten Öffnungen gilt Spalte j+1. Bei beliebigem
Anschnitt zusätzlich sechs Takte. Interrupts kommen gesondert hinzu.
Der [Prüfer](wait_rxbrakefg.py) bindet die breiten Zeilen der
[Vorgängerrechnung](wait_rxcruisefg.md). Diese lassen den positiven
Heizaufruf und beide Ergebnisse der Temperaturprüfung zu. Das
negative Schichtminimum und `unused_` null bleiben unter denselben
Schreiberbedingungen erhalten. Für die Rechnung ab B27761 wird
kein bestimmter neuer E0-Istwert benötigt.

## Zwei mögliche Druckproben

Am [Schleifenkopf nach X457](wait_rxcruisecut.md) bei C + 2.245.911
sind Feature-Bit, Druckzähler und E-Sperrmaske null. Seit diesem
Schnitt können bis vor B27957 nur B27566 und B27761 das Feature-Bit
setzen. Eine späte Bearbeitung kann zwei Setzungen zusammenfassen.
Die [geprüfte Aufrufkette](wait_rxnextfg.md) erlaubt pro Löschung
des gesetzten Bits höchstens eine Erhöhung bei `0x32f94`. Alle
übrigen Schreiber setzen den Druckzähler auf null.

Damit bleibt der Wert bei `0x32f9a` kleiner als drei. Der Sprung
über `0x32f9c` umgeht die Druckentscheidung unabhängig vom Messwert.
Mit einer alten Probe oder bei B27957 entfällt diese Begründung.

## Warum die E-Sperrmaske null bleibt

Der Kontrollgraph des normalen G1-Profils lässt für die Prüfung
der Maske beide DMS- und Temperaturzweige offen. Bei belegtem Ring
entfällt der Aufruf zur Motorabschaltung bei `0xa736`. Von sieben
Aufrufstellen von `ExtrusionOutput::inhibit` bleibt nur
`0x32ff0` für den Druckstopp. Mit dem belegten Zählerzweig ist
auch diese Stelle unerreichbar. Der Vordergrund hat damit im
Profil keinen Schreiber der Maske mehr.

Die [Prüfung der acht Interrupts](../solo_tx_fg_inhibit.py) erfasst
direkte und indirekte Zugriffe. Nur Timer1 kann die Maske ändern.
Beide Aufrufe zum Setzen von Sperrgründen liegen hinter
`latchMotionFault` bei `0x246cc`. Im vorausgesetzten fehlerfreien
Ablauf bleibt bei `0x313c0` allein das Löschen von Bit 2.

Vorausgesetzt sind weiterhin der [reguläre Betrieb](wait_rxmotionfg.md)
mit intakten Objekten und Registern, belegtem Ring, unveränderter
Konfiguration und ohne Pause, Bedienaktion, Direktfahrt, Heizfehler,
Bewegungsfehler, Abschaltung oder neue COMPA-Freigabe im Vordergrund.
Es gilt das fortgesetzte [Timer0-Raster](wait_rxbrakegrid.py) mit
seinen Antwortzeitbedingungen. Die Rechnung prüft keine RX-Frist
und erteilt keine Hardwarefreigabe.

## Wiederholung

Ab `research/task0032-ports` mit aktiven Assertions. `CRUISEFG`
enthält die Ergebniszeile der Vorgängerrechnung einschließlich LF.

```sh
python3 -B -m unittest joint.wait_rxbrakefg_test joint.wait_rxcruisefg_test joint.wait_rxnextfg_test joint.wait_rxfirstrevoke_test
python3 -B joint/wait_rxbrakefg.py "$W/source" "$W/2995.zip" "$CRUISEFG" | sha256sum
```

SHA-256 der Ergebniszeile samt LF
`7f235e2763b5fd4a378b4f04a2b651d1d657648cfcc30222531cd2eb696747ff`.
