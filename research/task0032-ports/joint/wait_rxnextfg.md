# X44 · Vordergrund ab B27175 bis vor B27370

**Auch nach B27175 bei C + 1.176.282 reichen 219, 221 und 223
Vordergrundtakte bis zu den ersten drei Öffnungen.** Der einzige
neue Feature-Tick kann das Druckfenster noch nicht abschließen.
Die Rechnung benötigt dafür keine Annahme über den nächsten
DMS-Messwert.

| Öffnungen | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Eigene Takte ab RETI | 219 | 221 | 223 | 225 | 227 | 229 | 233 |
| Ab beliebigem Anschnitt | 225 | 227 | 229 | 231 | 233 | 235 | 239 |

Nach j verdrängten Öffnungen zählt Spalte j+1. Wie bei den
[ersten X-Schritten](wait_rxfirstfg.md) bleibt der Ring belegt,
der aktive Eintrag darf wechseln und Timer1 darf E buchen. Die
übrigen Voraussetzungen des ungestörten G1-Profils bleiben bestehen.
Es gelten der [Timer0-Kalender](wait_rxnextgrid.md) für Arduino
#2995 und seine Antwortzeitgrenzen. Der letzte betrachtete Takt
ist C + 1.975.001. Interruptkosten kommen gesondert hinzu.

## Warum der Druckschutz noch keine E-Sperre auslösen kann

Der [Prüfer](wait_rxnextfg.py) bindet ein weiteres Byte des
Schleifenkopfs bei C + 455.030. Dort steht der Zähler des
Druckstoppfensters bei `0x0277` auf **eins**. Das Feature-Bit ist
null, COMPB hat seit B26979 bereits 19 Aufrufe abgeschlossen.
Bis einschließlich B27369 erreicht der Zähler nur einmal eine
Feature-Schwelle, bei B27175. Das Temperaturbit kann erst bei
B27370 wieder gesetzt werden.

* Vor dem Aufruf bei `0x9f6a` löscht `0x9f66` das Feature-Bit.
  Der Aufruf kann `0x3339c` höchstens einmal erreichen.
  Der so gestartete Feature-Dienst erhöht den Druckzähler bei
  `0x32f94` ebenfalls höchstens einmal. Für beide Routinen prüft
  der Graph die einzigen Eingänge und schließt Rückwege zur
  jeweiligen Stelle innerhalb desselben Aufrufs aus.
* Die zwei übrigen Schreibstellen setzen den Zähler auf null.
  Keiner der acht Interrupts schreibt ihn. Nach einer Erhöhung
  ist er damit höchstens zwei. Bei `0x32f9a` würde erst der Wert
  drei den Weg zum Vergleich mit den Druckgrenzen öffnen.
  Der Weg über `0x32f9c` endet bei `0x32cd4` ohne E-Sperre.
  Selbst die Entscheidung bei `0x32fe6` entfällt.

Die Rechnung übernimmt beide Ausgänge des Feature-Tests aus dem
[Profil mit belegtem Ring](wait_rxwakefg.md). Sie verwirft den
Einstieg `0x32fe2` und ersetzt sämtliche 31 Preise des
DMS-Dienstes durch die geprüften Werte für einen aktiven Eintrag.
Der Aufruf `run` erlaubt anderen Prüfern zusätzliche, dort zu
belegende Verzweigungen und Preise über `extra` und `overrides`.
Die daraus berechnete Kurve `refined` bleibt von der obigen
Grundkurve getrennt. Keine Hardwarefreigabe.

## Wiederholung

Mit aktiven Assertions ab `research/task0032-ports` und den Eingaben
aus [wait_rxwakecut](wait_rxwakecut.md). Für den gespeicherten
Schnitt genügt `sample` mit identischen Metadaten, Speicher- und
Registerbytes. `NEXTCUT` enthält nur die markierte Zeile samt LF.

```sh
python3 -B -m unittest joint.wait_rxnextfg_test joint.wait_rxfirstfg_test joint.wait_rxwakefg_test
python3 -B joint/wait_rxnextfg.py replay "$FW2992" "$ZIP2992" "$BOOT" "$OBJDUMP" "$APP2995" "$ZIP2995" | grep '^WAIT_RXNEXTCUT ' > "$NEXTCUT"
python3 -B joint/wait_rxnextfg.py check "$W/source" "$W/2995.zip" "$W/observe4" "$NEXTCUT" | sha256sum
```

SHA-256 der Zeilen einschließlich LF

* Schnitt `ef9206e9f7fd5f1ba2041afe056f6a9bdac1799641d12fee417192735e154b0e`
* Ergebnis `30cb0852db9c64a7c9c9ce2fc20d84dc61329eba65d89d82d6df73d1069931b8`
