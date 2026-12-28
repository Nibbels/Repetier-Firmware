# Solo X44 · Dauer der Heizfreigabe und zweiter Timer3-Überlauf

**Von den [480 offenen Paaren](solo_tx_fg_stop.md) verbleiben 474.** Die sechs entfallenen Paare betreffen die Übernahme eines Temperaturmesswerts. Bei beiden aktiven Heizungen bleiben die alten und die neuen Fristprüfungen im Modell.

## Welches Flag zweimal gesetzt werden kann

Der [Prüfer](solo_tx_heat_clock.py) arbeitet auf #2995 unter den bisherigen Voraussetzungen. Dazu gehören die normalen Timer ab Initialisierung, die [geprüften Schreibstellen](solo_m400_ownership.md), gültige Objekte, erhaltene Register und die unbeeinflusste Funktion der Vergleichsflags. Timer3 läuft mit Teiler 256. Die breite Rechnung benötigt keinen zusätzlichen ADC-Vorlauf.

Beide Wege zur kontinuierlichen Fortschaltung bei 0xd1ac verlangen ein gesetztes Freigabebit in TIMSK3 und ein freies zugehöriges Vergleichsflag. Seit dem Start kann nur 0xe572 das Bit setzen. 0xdc66 löscht Bits. Ein Compare-Interrupt, der das Flag von selbst quittiert, führt über 0xdb90 zu 0xdb64 und setzt die gesamte Maske vor der Rückkehr auf null.

Die letzte wirksame Freigabe erfordert einen erfolgreichen Aufruf bei 0xe478. Dabei war TOV3 bei 0xde66 oder 0xde84 frei. Derselbe gesperrte Abschnitt schreibt den Vergleich auf den Zählerstand plus 12.500. Das Löschen eines alten Vergleichsflags bei 0xe52c betrifft nur den gerade programmierten Kanal. Scheitert dessen Kontrolle nach dem Schreiben, sperrt 0xe450 über 0xdb64 beide Kanäle. Für den anderen Kanal bleibt die zuletzt auf ihn bezogene Freigabe maßgebend.

Ein aktiver Vergleich mit freiem Flag begrenzt daher die Zeit seit der zugehörigen freien TOV3-Probe. Selbst mit 691 Takten für die gesamte [alte Obergrenze der Freigabe](solo_tx_fg_lease.md), 12.501 Timer3-Schritten bis einschließlich Flag und 557 Takten für die ganze aktuelle Momentaufnahme gilt

`691 + 12.501 × 256 + 557 < 65.536 × 256`.

Für zwei Synchronisierungen müsste TOV3 bereits vor der ersten Quittierung und danach erneut gesetzt sein. Sieht auch nur eine der beiden einen aktiven Vergleich mit freiem Flag, fehlt dafür eine ganze Timerperiode. Bei zwei Synchronisierungen müssen somit beide die Probenzustände über 0xd22e verwerfen. Ein altes TOV3 ohne aktive Freigabe bleibt zulässig.

## Getrennte Rückwege

In der positiven Heizanforderung bleibt die Leistung des Hotends zwischen 0xdbd2 und 0xd158 unverändert. Ist sie positiv, müssen für den Weg zur Momentaufnahme bei 0xdbca noch mindestens fünf Timer3-Schritte bis zum Vergleich verbleiben und bei 0xdbf0 muss dessen Flag frei sein. Die 691 Takte liegen unter vier vollen Timer3-Schritten. Bis 0xd17c kann das Flag daher nicht neu gesetzt sein. Ein inzwischen zu kurzer Rest bei 0xd17a bleibt möglich. Bei einer verworfenen Probe führt der Weg über 0xe510 mit r13 gleich null zwingend über 0xe4c4 zur Rückgabe. Der Fall mit Fehler bei 0xdc16 bleibt separat erhalten.

| Erste mögliche Auswahl spätestens ab | Bisher breit | Zwei Synchronisierungen | Neue Grenze breit | Fortgesetzte Fahrt |
|---|---:|---:|---:|---:|
| Heizanforderung 0xe438 | 549 | 428 | 546 | 520 |
| Messwertübernahme 0x1f414 | 395 | 297 | 322 | 317 |

Für die fortgesetzte Fahrt gilt weiter der [reguläre ADC-Vorlauf](solo_tx_heater.md). Die Prüfung nimmt je Stelle und Öffnung die kleinere der gleichzeitig geltenden Obergrenzen. Die strengere alte Heizgrenze bei 0xe438 bleibt erhalten. Bei 0xe432 und 0xe434 genügen die neuen Grenzen auch ohne die besondere Annahme über Kanal 0 bei der Synchronisierung.

| Vordergrund | TX bis | Ohne weitere COMPA-Grenze | COMPA ab 1.450 | COMPA ab 2.531 |
|---|---:|---:|---:|---:|
| Breit | 84 | 474 | 39 | 30 |
| Breit | 74 | 434 | 37 | 26 |
| Fortgesetzte Fahrt | 84 | 354 | 16 | 9 |
| Fortgesetzte Fahrt | 74 | 322 | 14 | 9 |

Bei TX bis 84 bleiben breit 3.420.106 Kombinationen aus Paar und Phase offen. Bei 0x1f40e entfallen die beiden alten Timer1-Stellen 0xe7f6 und 0xe802, bei 0x1f412 die drei Stellen 0xe7f4, 0xe8f6 und 0x2d216 sowie bei 0x1f414 die Stelle 0xe8f4. Die Prüfung umfasst die 10.196 gemeinsamen Phasen bis zur ersten Empfangslücke. Die drei Eingaben und aktiven Assertions entsprechen denen der Stoppprüfung. `releaseProof=False`.
