# Richtungswechsel im Siebenerblock mit laufenden Timern

**Nach dem Rückzug genügt derselbe G1 im einen Fall sofort zur
Richtungswahl und bleibt im anderen zunächst gehalten.** Den
Unterschied macht der ECMP-Rest vor der ersten positiven Buchung.
Beide Fälle enden ohne offene Schritte.

Der [Prüfer](density_mix.py) plant den [Siebenerblock](density.md)
auf den beiden X44-Programmen und führt die verknüpften Vektoren 17
und 21 einschließlich verschachtelter COMPA aus. Das Modell startet
bei der ersten Timer1-Auswahl mit fertiger Queue, bereiten Motoren,
DIR rückwärts und p = h = 0. Timer1 läuft in CTC ohne Überfahren des
alten TOP. Timer0 startet bei null, vorgerückt um die angegebene Zahl
CPU-Takte im Teiler 64. I = 36 bei 16 MHz. Fünf Takte für den Eintritt
vor dem Vektorsprung, Befehlsgrenzen nach SEI, SREG-Schreiben und RETI,
sonst NOPs im Vordergrund. UART, PWM, Überlaufdienste, ADC und weitere
Last fehlen. Die Zeiten sind Einzelbefunde dieses Modells. Die gemeinsame
IRQ-Frist bleibt bei D.

## Grenzstellen mit 20 ms Advance

Zustand nach dem ersten bzw. letzten produktiven Timer1 jeder Linie
einschließlich darin bedienter COMPA. Die vier Werte bezeichnen
offenen Saldo p, Vorhalt h, DIR und Freigabe OCIE0A. Phase 39,
konstanter ECMP-Anteil 419.431 / 2²³, Anfangsrest null.

| Linie | Erster Schritt | Letzter Schritt |
|---|---|---|
| 1 X | +4 / 3 / + / an | −4 / 0 / − / an |
| 2 Y | +4 / 3 / + / an | −4 / 0 / − / an |
| 3 Rückzug | 0 / 0 / − / an | 0 / 0 / − / an |
| 4 X leer | 0 / 0 / − / aus | 0 / 0 / − / aus |
| 5 Wiedervorschub | +1 / 0 / − / aus | 0 / 0 / + / an |
| 6 X | +3 / 3 / + / an | 0 / 5 / − / an |
| 7 Y | +1 / 5 / − / aus | −4 / 0 / − / an |

Ein gesetzter Anfangsrest von (35 × 419.431 − 1) modulo 2²³ =
6.291.476 hinterlässt nach netto −35 Grundschritten genau 2²³ − 1.
Dabei weichen zwei Tabellenfelder ab. Linie 3 endet mit p = −1.
Vor dem ersten produktiven Timer1 der Linie 5 sind in beiden Fällen
p = h = 0, DIR rückwärts, OCIE0A aus und das Restzeitwort null.
Die neue Buchung mit Übertrag erreicht +2 / 0 / + / an. In beiden
Fällen steht der erste Vorwärtspuls noch aus. Auch an der fliegenden
Übergabe X → Y mit h = 5 kann ein einzelner Gegenschritt wieder ruhen.
Nach der letzten Y-Flanke fehlen vier Rückpulse zum Ausgleich.

## Gegenproben und Bilanz

Δt zählt Takte vom letzten negativen bis zum ersten positiven
Grundbuchungs-Store. Alle Profile verwenden denselben ECMP-Anteil
außer der Belastungsprobe mit fest gesetztem Anteil eins. Für die
Varianten ohne Advance sind Werkzeug und Betriebsart vor Planung
entsprechend vorbereitet. Ein Wechsel während der Fahrt entfällt.

| Advance | Phase | Anfangsrest | Δt | COMPA, davon verschachtelt | Pulse, davon netto | Retry |
|---|---:|---:|---:|---:|---:|---:|
| an | 39 | 0 | 450.115 | 536, 272 | 295, +73 | 0 |
| an | 0 | 0 | 450.115 | 536, 272 | 295, +73 | 0 |
| an | 39 | 6.291.476 | 450.164 | 543, 276 | 298, +74 | 0 |
| aus | 0 | 0 | 449.960 | 415, 227 | 219, +73 | 0 |
| aus, Anteil eins | 0 | 0 | 453.364 | 503, 187 | 420, +140 | 259 |

Ohne Advance wechselt DIR auch für +1. Die 259 Rückgaben auf dem
Retry-Pfad verändern die Schrittfehler nicht und erzeugen keine
Achsenpulse. Vier weitere Timer1-Aufrufe bei bereits verbrauchten
Primärschritten und offenem Saldo sind getrennt gezählt. In allen
Fällen bleiben es 482 Primärschritte und 210 Grundbuchungen.
Nach jeder äußeren ISR gilt p − h = gebuchte Menge mit ECMP minus
gerichtete Pulse. Jede steigende E-Flanke passt zur gespeicherten
Richtung, mit mehr als 2.560 Takten seit DIR-Wechsel und mehr als
2.304 seit der vorigen Flanke, HIGH dauert 31 Takte. Erst nach
Entleerung ruft die Probe die Wartefunktion von M400 auf.

Bei Advance und Phase null fällt der erste Löschzugriff des
maskierten Starts bei Takt 716.416 mit einem alten Vergleich zusammen.
Der folgende Zählerstand liegt eins über dem alten Ziel. Daher
ersetzt `startTimer` das Ziel und löscht das Flag erneut vor Freigabe.
Die beiden Reihenfolgen `clear-wins` und `event-wins` liefern in
getrennten Durchläufen gleiche protokollierte Ergebnisse.

Ab `research/task0032-ports` mit aktiven Assertions unter Python 3.12
das Modul `parallel.b.density_mix` mit Quellwurzel `c48c392c` und
[Archiv #3000 gefolgt von #1436](STATUS.md) ausführen. Die Ausgabe
enthält alle 14 Zustände vor und nach dem Aufruf je Profil samt
Buchungs- und Motorsumme. Der Prüfer vergleicht beide Ergebnisreihen.
