# X44 · Eigene CPU-Kosten des Watchdog-Aufrufs nach R0

[reloc_watchdog_cost.py](reloc_watchdog_cost.py) bindet beide
ausgewählten ELF-Paare und prüft auf beiden den vollständigen
direkten Kontrollfluss von 0x2c794 bis zur Rückkehr. 203
erreichbare Instruktionsadressen, alle Aufrufe/Rückkehr-
Fortsetzungen und beide Verzweigungsausgänge berücksichtigt.
Kein indirekter Kontrolltransfer, kein rekursiver/cyclischer
Pfad (Rekursion wird im Prüfer abgewiesen). Die Kosten folgen
den AVR-Instruktionszeiten für den 3-Byte-PC; für die
Verzweigung und Skip-Instruktion werden beide Alternativen
einschließlich der tatsächlichen Folgebreite bewertet.
Unvereinbare Zustände werden zugunsten der oberen Schranke
nicht gestrichen.

| Aufruf | Eigene Takte inklusive RET |
|---|---:|
| tryThermalWatchdogFeed | 331 |
| checkHeaterLeases | 79 |
| watchdogProgressLive | 25 |

Das CALL bei 0x3543c kostet weitere fünf. Die Funktion
speichert SREG vor CLI, stellt SREG bei 0x2c878 wieder her.
Hieraus **folgt keine unbedingte Freigabe**, wenn das zuvor
gespeicherte I-Bit null ist. Wenn normale Interruptzulassung
spätestens nach der ersten Folgeinstruktion (LDS, zwei Takte)
wiederhergestellt ist und kein höherpriorisierter Dienst
zwischenzeitlich anfällt, liegt die RX-Rückkehr der sieben
am Schnitt noch ausstehenden Bytes spätestens bei
132+5+331+2+82 = 552 Takten ab Byteende. 88 Takte vor dem
nächsten Byteende. Der Watchdog kann je nach Zustand auch
ohne Feed zurückkehren; sein CPU-Zeitpreis allein beweist
keine tatsächliche Fortschrittsbestätigung.

Dies ergänzt die [640er Phasenprüfung](reloc_reg_phase.md).
Die 7 tatsächlichen Fortsetzungen über den Schnitt müssen
separat geprüft werden. Keine Übertragung auf andere
Reglerstände oder belegte höhere Freigaben.

Aufruf (A zuerst im PYTHONPATH):

```sh
python3 -B parallel/a/reloc_watchdog_cost.py "$OBJDUMP" \
    3006.zip 1442.zip 3007.zip 1443.zip
```

Beide Programme ergeben (331,79,25), je eine mutierte
Verzweigung in den SREG-Sicherungsschritt wird verworfen.
SHA-256 der Ausgabe:
f7c93b29567973e5cb79882793eb76806873e8f1da2a15d4cb12158d22357537.
