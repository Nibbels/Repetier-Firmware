# Wiederanlauf mit offenem Z und neu belegter Queue

**Bei der direkten Übernahme eines nachgereichten Eintrags sind
alle 16.384 Timer0-Phasen einschließlich der langen Timer3-Synchronisierung
in COMPB abgedeckt**, sofern vom E-Dienst höchstens die leere
Abschaltung übrig ist. Selbst bei unterbrochener Heizfreigabe liegt
die erste UDR0-Lesung spätestens bei 1.272 CPU-Takten. Zeitnull ist
die TX-Auswahl an `0xec26` in Timer1. Die Aussage endet bei der
ersten Lücke im RX-Rückstand.

## Warum die neue Anforderung hier noch fehlt

Es gelten die [normalen Besitzer](../../joint/wait_writers.md) und
der [stehende Austritt](../../joint/wait_relax.md) mit intakter
Heizfreigabe, unveränderter Konfiguration und aktivem Advance.
Nach dem letzten alten Puls sind Saldo, Vorhalt und Restwartezeit
null, Intervall 36. Das ist der [beobachtete Zustand der vier
Halte](../../joint/solo_restart_idle.md). Ein neuer Halteverlauf
braucht diese Zustandsaussage von B. Das verbliebene OCIE0A darf
noch aktiv sein. Die leere Bedienung kostet [145 Takte](../../joint/wait_reverse.md)
und schaltet es ab. Keine Fremdaufträge, Reset- oder Fehlerwege.

Ein Aufwärmeintrag erzeugt keine E-Buchung. Die erste reguläre
Aktivierung eines Bewegungseintrags ruft `initializeQueuedEnergy(move,0)`
auf. Das Produkt für den Vorhalt ist null. Beim Abbau eines Restes
könnte die Rundung einen Schritt halten, bei ganzzahligem Ziel null
greift sie nie. Erst danach wird die erste Periode vorbereitet.
Der aktive Eintrag bleibt erhalten. Der erste produktive Schritt
mit Grundbuchung, ECMP oder neuem Vorhalt findet frühestens in
einem späteren Timer1 statt. Das gilt auch bei positivem `vStart`.
Eine nahtlose Verkettung hat eine andere Vorgeschichte.

## Rechnung

Es gelten die [sieben Öffnungen](../../joint/zqueue_entry.md) vor
Rückkehr zur Heiz-CLI `0xe438` und die [Übernahmebedingungen](../../joint/wait_live.md).
Beim Test muss bereits ein normaler Eintrag mit Task-ID null und
freiem Bit 7 vorliegen. Der alte aktive Zeiger war null. Die
Korrektur ist eingeschaltet, Ziel null oder Betrag des Restes nach
dem Z-Test höchstens die gelesene Schwelle. Wartepfad, leere Queue
und aktiver Eintrag gehören jeweils in eine andere Rechnung.
Keine älteren RX-Bytes oder B-/Überlaufflags bei TX-Auswahl.
Erstes Byteende während TX bei x ≥ 1, weitere frühestens alle 640
Takte, RX durchgehend freigegeben. Für die spätere Nutzung sind
freier Softwarepuffer und fehlende Resend-Sperre gesondert nötig.

Unter den [warmen Betriebsbedingungen](../../joint/pwmprice.md)
mit [normalem PWM-Start](../../solo_tx_grid.md) kostet B höchstens
837 und der Überlauf 85. Bei gemeinsamem Auftreten bis 1.920
kostet B höchstens 728. RX1 wird daher bis
84 + 145 + max(173 + 837, 175 + 728 + 85) + 33 = **1.272**
gelesen. In den sieben Öffnungen finden drei RX sowie je ein A, B
und Überlauf Platz. Bei anhaltendem Rückstand folgt RX3-RETI vor
dem vierten Byteende. Bis dahin kann kein zweiter B oder Überlauf
eintreten. Timer1 bleibt selbst gesperrt. Die Länge der erst
danach fortgesetzten Heizfreigabe geht hier nicht ein.

| Übernahme mit TX bis 84 | A | RX1 gelesen bis | RX3-RETI bis | Streng ab x |
|---|---:|---:|---:|---:|
| Direkt | aus | 1.125 | 1.342 | 1 |
| Direkt | 145 | 1.272 | 1.490 | 1 |
| Nach zusätzlichem Endschaltertest mit tatsächlicher Übernahme | aus | 1.186 | 1.403 | 1 |
| Wie zuvor | 145 | 1.333 | 1.551 | 54 |

Gegenprobe mit einem alten physischen E-Schritt zu 231 Takten und
autonomem Folgeabstand ab 2.470 ergibt direkt 1.358. Die strengere
Grenze folgt dann erst ab x = 79. Das belegt keinen Verlust.
Bei zusätzlich freier Timer3-Probe gilt weiterhin die kürzere
[frühere Rechnung](../../joint/zqueue_rx.md).

## Nachprüfung

[Prüfer](first_e.py) und [Gegenproben](first_e_test.py) ab
`research/task0032-ports`, aktive Assertions. `parallel.d.first_e`
erhält Arduino #3000 und Native #1436 in dieser Reihenfolge.
Beide Originalarchive werden über SHA-256 gebunden, der
Aktivierungspfad zusätzlich im Arduino-Sketch geprüft.
Öffnungen und Einzelkosten sind die oben verlinkten Eingaben
aus `da1be9862c0d32691a700fae8f18ca82482cea24`, keine neue
Bestimmung der Einzelzeiten. Die Tests zählen die Flaglagen
und alle Dienstreihenfolgen unabhängig nach. SHA-256 der
sortierten JSON-Zeile mit LF
`f972b114ff51b146e66a36fc516d1861361026738ce43fcc126cc4b9c9e90b74`.
