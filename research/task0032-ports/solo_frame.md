# Task0032 · Register und Aufrufe im Timer1-Vektor

Auf dem lokalen RF2000-X44-Bild [triple](solo_cruise_host.md) spart `frame` in einem aktiven Warteschlangenpfad **26 Takte** außerhalb von `performMove<1>`. Der [Generator](solo_frame_build.py) hält `performDirectMove` und die Berechnung des ersten TOP für lange Intervalle und Fortsetzungen aus dem Vektor heraus. Die Berechnung endet vor `setTimer`. Nach dem Lesen von TCNT1 entsteht dadurch kein neuer Aufruf. Die Interruptfenster bleiben im Quelltext unverändert.

| Bild | Flash in Byte | PUSH im Vektoreintritt | Eintritt bis Executor | Rückkehr bis RETI | Summe | Ab TCNT1L bis RETI |
|---|---:|---:|---:|---:|---:|---:|
| triple | 248.026 | 28 | 313 | 105 | 418 | 92 |
| frame | 248.046 | 22 | 300 | 92 | 392 | 80 |
| framefast | 248.078 | 25 | 291 | 99 | 390 | 86 |

Der [Prüfer](solo_frame_check.py) bindet HEX und verlinkten Maschinencode und folgt fest vorgegebenen Sprüngen. Die letzten vier Spalten zählen Takte. Enthalten sind acht Takte für Interruptannahme und Vektorsprung, der Queue-Wrapper und RETI. Ausgenommen ist genau der Körper von `performMove<1>` einschließlich seines RET. Die letzte Spalte ist Teil des Rückwegs.

Gewählt ist ein regulärer Eintritt ohne Störung, Restintervall oder verschachtelten Aufruf. Der E-Vergleich ist abgeschaltet, ein aktiver Auftrag läuft ohne Direktanforderung, Bremsung oder Pause. Das Rückgabeintervall liegt unter 3.000, über TCNT1 + 160 und beide Abfragen des Vergleichsflags bleiben leer. Alle drei Pfade enthalten dieselbe Folge aus SEI, CLI und CLI.

`framefast` nutzt zusätzlich die Freigabe zur Weiterfahrt bei noch geschlossenen Interrupts erneut. Nach der Leerlaufkorrektur werden die Zustände nochmals gelesen. Im booleschen Modell stimmen 1.024 Belegungen mit dem alten Entscheidungsbaum überein. Das Weglassen der erneuten Abfrage nach der Korrektur scheitert in 21 Fällen. Das Modell erfasst keine Nebenwirkungen geänderter Lesezeitpunkte. Für lediglich zwei weitere Takte würde ich diese Änderung zurückstellen.

Alle Bilder belegen 5.594 Byte statisches SRAM. In beiden Versuchen verschiebt sich unter anderem `stepperWait` von `0x04ff` auf `0x04ca`. Eine bestehende Speicherbelegung darf nicht übernommen werden. Offen sind vollständige Inventur, Aufrufkosten auf den ausgelagerten Pfaden, Stack bei Verschachtelung und Fahrten mit Interruptkonkurrenz. Aus dem Einzelpfad folgt weder eine maximale Laufzeit noch eine Freigabe. `releaseProof=False`.

## Wiederholung

Umgebung und Verzeichnis `$g/triple` wie im [Phasenversuch](solo_cruise_host.md#wiederholung). `OBJDUMP` bezeichnet das zugehörige avr-objdump. Für beide Varianten neue Ausgabeverzeichnisse verwenden.

```sh
set -eu
for mode in frame framefast
do
    python3 -B "$R/solo_frame_build.py" "$CURRENT" "$CLI" "$g/$mode" "$mode"
done
python3 -B "$R/solo_frame_check.py" "$OBJDUMP" "$g/triple" "$g/frame" "$g/framefast"
```
