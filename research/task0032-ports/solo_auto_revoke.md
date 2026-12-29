# Solo X44 · Dauer des Widerrufs beider Heizkanäle

[Der Prüfer](solo_auto_revoke.py) zählt die eigenen CPU-Takte von
drei CLI-Stellen bis einschließlich des ersten Befehls nach der
Wiederherstellung von SREG. Er prüft für jede Stelle beide unmittelbar
vorangehenden Auswahlmöglichkeiten und verfolgt die nächsten sechs
Öffnungen. Alle Zahlen betreffen das unveränderte X44-Programm aus
#2995 und die [geprüfte Datumsänderung](solo_auto_transfer.md).

| Beginn | Breit bisher | Breit jetzt | Fortgesetzte Fahrt bisher | Fortgesetzte Fahrt jetzt |
|---|---:|---:|---:|---:|
| Direkter Widerruf bei `0xdc9c` | 296 | 288 | 286 | 261 |
| Ablehnung der Simulation bei `0xf08c` | 457 | 447 | 435 | 420 |
| Thermische Bestätigung bei `0x2b4f8` | 457 | 451 | 435 | 424 |

## Welcher Kanal hat noch eine passende Probe?

Eine passende Probe (Bit 4) braucht eine bestehende Reservierung
(Bit 3). Die Prüfung betrachtet alle 256 Bytewerte und verfolgt das
Erhalten der Bedingung über Veröffentlichung, Überlauf, Verbrauch,
Widerruf und Freigabe. Die [Lebensdauer der Reservierung](solo_auto_ticket.md)
schließt zwei gleichzeitige Reservierungen aus. Damit darf bereits
bei der thermischen Bestätigung höchstens einer der beiden Aufrufe
bei `0xdc4e` die zusätzlichen vier Takte verbrauchen.

Die Analyse verfolgt von jeder Reservierung alle Aufrufe bis zur
Freigabe einschließlich des Anfangs der Freigabefunktion. Keiner
dieser Wege erreicht die Ablehnung der Simulation oder einen der
beiden [Aufrufer bei freigegebenen Interrupts](solo_tx_heat_off.md)
bei `0x277e4` und `0x27de6`. Hier überspringen beide Kanäle den
teureren Weg. Der Aufruf von `0xdc98` innerhalb der thermischen
Bestätigung bleibt möglich. Die kürzere Rechnung ab `0xdc9c`
gilt allein beim direkten Wiedereinstieg mit freigegebenen Interrupts.

## Kombination mit Drucksensor und Fehlerzweig

Bei den beiden äußeren Sperren ruft `0x2b444` zunächst `0x1ebce`
auf. Die [Zustände des Drucksensors](solo_auto_scanentry.md) sparen
dort zwei Takte. Für beide Heizkanäle prüft der Lauf die Übergabe der
Kanalnummer, die erste auf null gesetzte Anforderung und die
[gemeinsame Fehlerbehandlung](solo_tx_fg_lease.md). Im breiten Modell
bleibt ein Fehler beim ersten oder beim zweiten Aufruf zulässig.
Ein Fehler beim ersten verhindert den teuren zweiten Vergleich.
Nur die [fortgesetzte Fahrt](solo_tx_print.md) schließt den Aufruf
bei `0xdc16` schon im Ansatz aus. Alle übrigen Dienste werden
weiter getrennt bezahlt.

Nach dem direkten Widerruf liefern beide Aufrufer nach POP, RET und
derselben Befehlsfolge weitere Öffnungen nach 5, 6, 7, 8, 13 und 15
Takten. Bei den äußeren Sperren folgen nach CALL die Zuschläge
1, 2, 7, 9, 11 und 12. Zwei kurze Seitenwege erreichen innerhalb
von 13 Takten bereits die siebte Öffnung. Die bisherigen strengeren
Spaltengrenzen bleiben erhalten. 18 Änderungen an den Befehlen,
Kanalnummern und Zieladressen dienen als Gegenproben.

## Wirkung vor der Prüfung weiterer Fehlerwege

| Modell | TX bis | Vollständig erledigte Paare | Zusätzlich erledigte Kombinationen aus Paar und Phase |
|---|---:|---:|---:|
| Breit | 84 | 3 | 21.016 |
| Breit | 74 | 1 | 11.164 |
| Fortgesetzte Fahrt | 84 | 0 | 2.136 |
| Fortgesetzte Fahrt | 74 | 0 | 1.880 |

Bei TX bis 84 entfallen `0x2d216 × 0xdc9c`, `0xe7f6 × 0xf08c` und
`0xe7f6 × 0x2b4f8`. Bei TX bis 74 entfällt `0x2ca4e × 0xf08c`.
Der Vergleich beginnt nach dem Scanstart und endet vor den
[aufeinanderfolgenden Abschaltungen](solo_auto_fault.md). Er setzt
die bisherigen gültigen Objekte, Aufrufe, Register und Timerbedingungen
voraus und reicht bis zur ersten Empfangslücke. `releaseProof=False`.
