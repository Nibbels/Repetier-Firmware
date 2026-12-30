# X44 · Vordergrund bei den ersten X-Schritten von N15

**Auch mit aktivem Eintrag und E-Buchung reichen 219, 221 und 223
Vordergrundtakte bis zu den ersten drei Öffnungen.** Die Grenze
verwendet den [Schleifenkopf nach dem Temperaturdienst](wait_rxwakecut.md)
bei C + 455.030 auf Arduino #2995. Sie gilt vor B27175 bei
**C + 1.176.282** und nur bei weiter belegtem Ring.

| Öffnungen | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Eigene Takte ab RETI | 219 | 221 | 223 | 225 | 227 | 229 | 233 |
| Ab beliebigem Anschnitt | 225 | 227 | 229 | 231 | 233 | 235 | 239 |

Nach j verdrängten Öffnungen zählt Spalte j+1. Zu den Zeiten kommen
die konkurrierenden Interrupts einschließlich Timer1 und COMPA.
Der [Prüfer](wait_rxfirstfg.py) führt keinen gemeinsamen Fristnachweis.

## Welche Bedingungen bleiben

Es gelten die [Bedingungen für den aktiven Vordergrund](wait_rxmotionfg.md),
das ungestörte G1-Profil ohne Pause, Bedienaktion, Scan, neue direkte
Aufträge oder Abschaltung sowie intakte Register, Objekte und
Aufrufrahmen. Kein fremder Schreiber, keine neue COMPA-Freigabe
im Vordergrund. Timer1 darf E buchen. Die Prüfung in M400 darf
keinen leeren Ring sehen. Damit bleibt die E-Entleerung auch
bei nicht ausgeglichenem Saldo unerreichbar.

* Im gebundenen Speicherbild sind Temperatur- und Feature-Bit null.
  Der COMPB-Zähler steht nach B26998 auf 19. Unter dem fortgesetzten
  Timer0-Raster erreicht er in 176 weiteren Aufrufen höchstens 195.
  Erst beim folgenden Aufruf kann [der Feature-Tick](wait_rxstop.md)
  gesetzt werden. Der [Temperaturdienst](wait_rxwakecut.md) kann erst
  später wieder beginnen. Damit entfallen die positive Heizvergabe,
  die Watchdog-Sperre und der Druckschutz über `loopFeatures`.
  Der Messdienst für die DMS bleibt im Graphen.
* Bei C + 455.030 steht das höchste Byte des vorzeichenbehafteten
  Sense-Minimums bei `0x042b` auf 128. Das Feld `unused_` bei
  `0x0431` ist null. Dieses Paar liefert die engere Zeitgrenze.
  [Das fehlende Bit 5 von N15](wait_rxwakez.md) schließt ebenfalls
  die Änderung des Sense-Offsets aus. Für sich allein verkürzt es
  die Abfrage des Minimums jedoch nicht.

## Warum das Minimum negativ bleibt

Die direkte Initialisierung bei `0xd86a` schreibt wieder 128 ins
höchste Byte. Im Planer bleibt der einzige direkte Schreiber von
`unused_` beim Wert null. Damit überspringt `0x22be6` den Weg
zur erstmaligen Einrichtung über `0x22bf6`. Der andere Eingang
zum Schreiben des Minimums über `0x22c00` lädt wieder 128.
Kein anderer Vordergrundpfad kann das Vorzeichen ändern.

Nur Timer1 enthält die beiden weiteren Schreibstellen `0x2c858`
und `0x2c960`. Im Interruptgraphen mit 22.101 Zuständen prüft
`0x2c800` das Vorzeichen unmittelbar nach dem Laden. Bei negativem
Wert führt der Sprung nach `0x2c85c` an beiden Schreibstellen
vorbei. Damit ist eine erste Änderung des Vorzeichens ausgeschlossen.

## DMS-Kosten bei aktivem Zeiger

Der Vergleich mit null bei `0x1ee12` verwirft das negative Minimum.
Auch bei aktivem X und bereits ausgeführten E-Schritten liefern
beide Ausgänge von `senseContextLocked` null. Im Messdienst entfällt
damit die Verkettung über `0x9384` nach `0x9d1e`. Die erste
Prüfung der Bewegung selbst darf weiterhin positiv ausfallen.

Nach der ersten Ablehnung setzt `0x91ea` das Register r13 auf null.
Jeder Weg zur Abfrage bei `0x929c` durchläuft diese Zuweisung.
Die vier möglichen TWI-Aufrufe und alle dazwischenliegenden Befehle
lassen das Register unverändert. Damit lädt `0x92a0` null in r12.
Dies gilt bis `0x92c4` und schließt die erneute Kontextprüfung
bei `0x97c0` aus. Für die Sperre ab `0x92aa` sinkt dadurch der
Preis bei drei Öffnungen von 245 auf 73 Takte. Jetzt bestimmt die
Sperre bei `0x9338` die ersten beiden Spalten. Alle 31 DMS-Preise
ersetzen die früheren Nullzeigerwerte vor der Rückwärtsrechnung.

## Wiederholung

Mit aktiven Assertions ab `research/task0032-ports` und den Eingaben
aus [wait_rxwakecut](wait_rxwakecut.md). Für den gespeicherten
Schnitt genügt `sample` mit denselben Metadaten, Speicher- und
Registerbytes. Die zweite Prüfung erwartet nur die markierte Zeile
einschließlich LF in `FIRSTCUT`.

```sh
python3 -B -m unittest joint.wait_rxfirstfg_test joint.wait_rxmotionfg_test joint.wait_rxwakecut_test joint.wait_rxfeed_test
python3 -B joint/wait_rxfirstfg.py replay "$FW2992" "$ZIP2992" "$BOOT" "$OBJDUMP" "$APP2995" "$ZIP2995" | grep '^WAIT_RXFIRSTCUT ' > "$FIRSTCUT"
python3 -B joint/wait_rxfirstfg.py check "$W/source" "$W/2995.zip" "$W/observe4" "$FIRSTCUT" | sha256sum
```

SHA-256 der Zeilen einschließlich LF

* Schnitt `2b69cbbc05ac57e75a6a842e004e6e4364353b9de7e7a030cd74500d1216e3d8`
* Ergebnis `20cbdb8e0c87e351e2a2c3cbefd1877a746bbdc161ac03babf813eae1d605fb0`

Keine Hardwarefreigabe.
