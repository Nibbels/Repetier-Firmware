# X44 · Reglereintritte ab N59-Aufruf in Cs vollständigen Aufnahmen

Ergänzung zu [reloc_reg_head](reloc_reg_head.md) auf denselben
ELF-Paaren #3006/#1442 und #3007/#1443. Aus allen 16
byteidentisch neu geprüften C-Rohdatenpaaren werden **alle**
Reglereintritte ab Dispatch N59 ausgewertet (Z kann dabei noch
aktiv sein). Kein weiterer TX-Start im Reglergraph bis zum
Watchdog-Aufruf. Die alte Prüfung vor N59 zählte 45 Eintritte,
die neue zählt 13 weitere. Gemeinsame Vorgeschichten sind
keine statistisch unabhängigen Versuche.

| Zustand am Reglerkopf | Beide Heiz-CLI-Eintritte | Nur einer | Keiner |
|---|---:|---:|---:|
| N56 aktiv, E-Saldo/Lead 0 | 6 | 0 | 0 |
| Aktives X, Saldo 0, Lead 2..6 | 1 | 2 | 4 |

Alle 13 Reglerköpfe haben UCSR0B=0x98, leeren TX-Ring und
letztes TX-Ende vor Eintritt. Bis zum zweiten Heiz-CLI-
Einstieg oder (falls nicht erfasst) bis zum Aufzeichnungsende
kein TX, keine UDR-Lesung, keine neue E-Buchung und kein
E-Puls. Lediglich in der letzten LATE-Fahrt mit S=145966040
führt die noch offene COMPA-Freigabe zu einem tatsächlichen
COMPA-Dienst:

* R=146479138, N59 aktiv, E-pending=0, Lead=2,
  TIMSK0=7 am Eintritt, COMPA bei R+990, RETI bei R+1135,
  beide Heiz-CLI-Eintritte bei R+8790 und R+17639.
* Beim ersten und zweiten Heiz-CLI ist TIMSK0=5.
  Weder E-Puls noch neue Buchung im Intervall. Z ist
  bereits auf 717 stabil, X schreitet regulär fort.
* Der für D entscheidende TX-Schnitt tritt in diesem
  X-Fall nicht ein, unabhängig von der Wahl eines späteren
  IRQ innerhalb des Reglergraphen (solange dessen Bedingungen
  gelten). Kein Ausschluss eines anderen Reglereintrittszustands.

Vier X-Fälle enden bereits vor dem ersten Heiz-CLI-Eintritt,
zwei nach dem ersten. Das jeweilige Aufnahmeende ist kein
Heiz- oder Empfangsfehler; es begrenzt nur die Beobachtung.
Die TX-Invariante ist dort über den Datenbefund hinaus
statisch auf den Reglergraphen anwendbar, aber kein
vollständiger Zeitnachweis des abgeschnittenen Abschnitts.

## Wiederholung

A zuerst im PYTHONPATH, gleiche acht Argumente wie
reloc_reg_head; C-Audit und Paar-Rohdaten unverändert.
Drei absichtlich falsche Eingangszustände (TX aktiv,
TIMSK0 falsch, E-Saldo abweichend) verworfen.

```sh
python3 -B parallel/a/reloc_reg_late.py "$OBJDUMP" \
    3006.zip 1442.zip 3007.zip 1443.zip "$C_A" "$C_N" "$C_PAIR_JSONL"
```

SHA256 der vollständigen Ausgabe:
33868f91703372af3db994c605c9192cc9b589d00bdfaa8f0b6bf0ce935431fe.
H2 offen.
