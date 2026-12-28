# Solo X44 · Aufrufe von startTimer ohne neue E-Freigabe

**28 weitere Adresspaare sind in allen vier bisherigen Klassen abgedeckt.** Bei TX bis 84 bleiben [von 576 Paaren](solo_tx_timer_state.md) noch 548. Für die fortgesetzte Fahrt sinkt die Zahl von 451 auf 423. Die Rechnung verwendet die bestehende Bedingung, dass der Vordergrund den E-Dienst bis zur ersten Empfangslücke nicht erneut freigibt. Wo der Vordergrund dies tatsächlich darf, gilt diese Kürzung nicht.

## Vom Test des Interruptbits bis zum Schreiben

Der [Prüfer](solo_tx_fg_start.py) verfolgt die drei Eintrittswege in den gesperrten Aufruf bei 0x2edac. Die Aufrufe bei 0xa998 und 0x2eede und der Sprung bei 0x2eeaa erfordern jeweils ein freies OCIE0A im zuvor gelesenen TIMSK0. Im aufgerufenen Abschnitt bleiben die Interrupts gesperrt. Die einzige Schreibstelle bei 0x2ee72 setzt Bit 1 und wäre damit eine erneute Freigabe. Die übrigen Wege, einschließlich aller frühen Rückgaben, bleiben zulässig.

| Gesperrter Aufruf ab | Bisher mit Kosten je Verzweigung | Ohne erneute Freigabe |
|---|---:|---:|
| 0x2edac | 109 | 58 |
| 0x2ee78 | 137 | 86 |
| 0x2eeb0 | 294 | 192 |

Die Gegenprobe mit den allgemeinen Befehlsobergrenzen reproduziert 120, 151 und 323 Takte. Für alle 107.545 Vordergrundzustände berücksichtigt die Rechnung die Kontexte der eingebetteten Aufrufe. An 48 Befehlsadressen fällt mindestens eine der sieben Zeitgrenzen kleiner aus. Schon strengere Grenzen aus früheren Prüfungen bleiben erhalten. Bei 0x13ace genügen 212 Takte bis zur ersten Auswahl, bei 0x28262 sind es 209 und bei 0xa95a höchstens 158.

| Vordergrund | TX bis | Ohne Zusatz | COMPA ab 1.450 | COMPA ab 2.531 |
|---|---:|---:|---:|---:|
| Breit | 84 | 548 | 47 | 34 |
| Breit | 74 | 509 | 44 | 29 |
| Fortgesetzte Fahrt mit regulärem ADC-Vorlauf und zweitem Widerruf | 84 | 423 | 19 | 11 |
| Fortgesetzte Fahrt mit regulärem ADC-Vorlauf und zweitem Widerruf | 74 | 390 | 16 | 10 |

Von den 548 Paaren betreffen 74 die Kraftmessung. In den 6.200 Phasen mit spätem COMPB und spätem Überlauf sind 381 offen. Die drei Eingaben und aktiven Assertions entsprechen dem Vorgänger. Die [Übergabe des letzten G1](solo_tx_drain.md) mit möglichem E-Neustart bleibt getrennt. `releaseProof=False`.
