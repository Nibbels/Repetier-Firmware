# Solo X44 · Abschalten des Extrudervergleichs vor der ersten Auswahl

**Im breiten Modell mit TX bis 84 bleiben [von 509 Paaren](solo_tx_cmp_repeat.md) noch 494 offen.** 13 der 15 entfallenen Paare betreffen die erste gesperrte Verarbeitung unmittelbar nach der Rückkehr des alten Timer1. Bei zwei weiteren Paaren legt eine Konstante den kurzen Zweig fest.

## Wo COMPA noch vor RX liegen kann

Der [Prüfer](solo_tx_fg_disarm.py) verwendet die [Prüfung der Rückkehr ohne weitere Öffnung](solo_tx_fg_terminal.md) für den alten Timer1. Er betrachtet für die Abschaltung nur den Wiedereinstieg auf CLI, wenn sämtliche frühen RETI an dieser TX-Stelle ohne eine dazwischenliegende Auswahl zurückkehren. Die erste Auswahl im Vordergrund liegt dann hinter der Sperre. Innerhalb der Sperre unterscheidet der Prüfer die Wege mit und ohne Aufruf der Abschaltung.

- Der Rückweg aus 0x1ec84 löscht OCIE0A bei 0x1ec6e. Das gilt auch für die beiden Aufrufe über 0x2b444 in der thermischen Bestätigung und beim Ablehnen des alten Simulationsmodus. Bei 0xf08c und 0x2b4f8 führt jeder Rückweg durch diese Abschaltung.
- Bei 0xa710 und 0x32fe2 bleiben ohne Abschaltung höchstens 28 bzw. 13 eigene Takte bis zur ersten Auswahl. Für diese Fälle bleibt COMPA ab dem bisherigen frühesten Zeitpunkt zulässig.
- Bei tatsächlich durchlaufener Abschaltung behält der Prüfer die ganze bisherige Vordergrundzeit. Auf den regulären Wegen eines neuen Timer1 liegen vor den 13 Zuständen an der Freigabe bei 0x2ee72 mindestens 34 Auswahlen. Bis zur siebten kann daher keiner dieser Aufrufe den E-Vergleich erneut freigeben. Die bisherige Bedingung ohne erneute Freigabe im Vordergrund gilt weiter. Für die Rechnung genügt die erprobte Grenze von 2.531 Takten, die nach der letzten zulässigen RX-Auswahl liegt.

Beim Wiedereinstieg an 0x32fde lädt der Vordergrund die Konstante 1 nach r24. Bis zum Vergleich mit 2 bei 0x32fe4 bleibt sie im Register erhalten. Damit führt der Zweig über 0x32fe8 direkt zum kurzen Weg. Die sieben Grenzen betragen 1, 2, 15, 17, 18, 20 und 22 Takte. Für einen Einstieg bei 0x32fe0 darf diese Konstante wegen des anderen Zugangs über 0x33266 nicht vorausgesetzt werden.

## Rest der ersten Empfangsfolge

| Vordergrund | TX bis | Ohne weitere COMPA-Grenze | COMPA ab 1.450 | COMPA ab 2.531 |
|---|---:|---:|---:|---:|
| Breit | 84 | 494 | 44 | 32 |
| Breit | 74 | 455 | 42 | 28 |
| Fortgesetzte Fahrt mit regulärem ADC-Vorlauf und zweitem Widerruf | 84 | 367 | 16 | 9 |
| Fortgesetzte Fahrt mit regulärem ADC-Vorlauf und zweitem Widerruf | 74 | 336 | 14 | 9 |

Die breiteste Zeile enthält noch 3.547.154 offene Kombinationen aus Paar und Phase mit 14 Timer1-Stellen und 114 Vordergrundadressen. 74 Paare betreffen die Kraftmessung. In der Teilmenge mit 6.200 späten Timerphasen bleiben 340 Paare, davon 58 in der Kraftmessung. Bei den 21 einzeln nachgerechneten Paaren bleibt nur die Schnittmenge der bisher offenen Phasen mit der Vereinigung der noch möglichen Wege. Die Eingaben und Betriebsbedingungen entsprechen dem Vorgänger. Die Aussage endet an der ersten Empfangslücke. `releaseProof=False`.
