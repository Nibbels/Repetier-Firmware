# X44 Solo · Bleibt an jeder Schicht ein E-Schritt zurück?

**Der gehaltene Gegenschritt kann sich bei unveränderter Zuständigkeit
nicht schichtweise addieren.** Er steckt im weitergeführten Saldo.
Ohne Nachschub oder Entleerung kann er dort beliebig lange stehen.
In den [vier Modellfahrten](../joint/solo_focus_pair.md) ist an allen
64 Schichtenden noch ein Rückschritt offen, aber die Richtung passt
bereits. An PORTA steht bei der letzten Ecke unter Maske `0x54`
der Wert `0x04`. Die nächste Änderung auf `0x14` ist die E-Flanke.
Sie folgt an den 60 Übergängen nach 273 bis 277 CPU-Takten, am
Druckende nach 351 bis 355. Bei der [Bilanz nach dem Anheben oder
M400](../joint/solo_focus_sections.py) ist die Grundmenge genau erreicht.

## Wechselnder Fluss

Seien b die gebuchte Grundmenge einschließlich ECMP, M die Nettozahl
der E-Flanken und h der Vorhalt. Der offene Auftrag ist q + h mit
q = b − M. Eine Vorhaltänderung ändert q nicht. Für beliebig viele
aufeinanderfolgende Schichten gilt daher

    Σ(ΔM − Δb) = q am Anfang − q am Ende.

Bei ausgeglichenem Start und einem einzigen gehaltenen Schritt bei
h = 0 beträgt die gesamte Abweichung vom gebuchten Ziel genau einen
Schritt. Ein neuer Gegenauftrag kann ihn verrechnen. In gleicher
Richtung sind zwei Schritte ausführbar. Für den Fall q = +1 gilt
die [Deckung nach der nächsten positiven Buchung](singleton.md).
Bei größerem Rückstand oder laufendem Vorhalt gelten die gesonderten
[Buchungsgrenzen](bookings.md) der drei F5880-Profile, bei stehendem
X unter engeren Bedingungen [−7 bis +1](terminal.md). Ein Wechsel
der Schicht setzt keine dieser Bilanzen zurück. Ein Reset, Abbruch,
Überlauf oder Besitzerwechsel wäre gesondert zu behandeln. Die
Aussage betrifft weder die Umrechnung von G-Code in Grundschritte
noch die mechanisch geförderte Menge.

## Wenn die Richtung tatsächlich noch wechseln muss

Ausgangspunkt ist ein offener Gegenschritt ohne Vorhalt, noch keine
Entleerung, leere Queue und dauerhaft ausgeglichene Z-Korrektur.
Kein neuer Auftrag, keine Pause, Direktfahrt, Störung oder verschachtelte
Wartefunktion. Es gilt der [durchgehende E-Dienst](interval.md)
bei festem I von 36 bis 40. Zeiten bis zur letzten steigenden Flanke
bei 16 MHz, jeweils ab der genannten Stelle.

| Einstieg | Eigene Takte bis CLI | Bis CLI mit Last | Bis zur Flanke einschließlich Entleerung |
|---|---:|---:|---:|
| M400-Zweig bei `0xb346` | 83 | 19.560 | 38.181 (2,387 ms) |
| Rückkehr aus periodischen Aufgaben bei `0xa03c` | 31 | 19.508 | 38.129 (2,384 ms) |

Die **Lastannahmen bis zur CLI** sind Bedingungen. Ab einer
Vordergrundgrenze ohne laufenden Dienst gelten die [Vorlaufbudgets
für wait](../joint/wait_column.md) für Timer1, Überlauf und RX.
Der [warme COMPB](../solo_adc_phase_free.md) darf je 850 Takte kosten.
Vor der CLI gibt es bei dieser Ausgangslage höchstens zwei COMPA
für Restwartezeit und Abschaltung. Bei normalem TX ohne Nachfüllen
können anfangs zwei Senderegister frei sein. Danach kommt höchstens
ein Platz je 640 Takte und eine abschließende Leerauswahl hinzu.

Für f eigene Takte wird ab t = f bis zum ersten Fixpunkt gerechnet.
Alle begonnenen Dienste zählen voll, verschachtelte Arbeit separat.

    t' = f + (2 + ⌊t/3001⌋) × 1046 + 2 × 262 + (2 + ⌊t/4096⌋) × 850
           + (2 + ⌊t/16384⌋) × 85 + (4 + ⌊t/640⌋) × 82 + (3 + ⌊t/640⌋) × 74

Ab CLI folgen [60 bis 91 gesperrte Takte](release.md) bis `drain()`,
dann höchstens 18.530 bis zur Flanke. Erneute Prüfungen verändern
weder eine laufende Frist noch die Richtung. Jede weitere noch
erfolglose Prüfung benötigt allein von `0xa03c` bis `drain()`
mindestens 31 + 60 Takte. Ab dem ersten Aufruf bleiben damit höchstens
1 + ⌊18.530 / 91⌋ = 204 Prüfungen mit offenem Saldo. Die erste
Prüfung nach der Flanke kann die Wartefunktion erfolgreich verlassen.
Für diese Anzahl genügt der E-Dienst ab dem ersten Aufruf. Sie
verlangt keine Zeitgrenze für die periodischen Aufgaben.

**Keine allgemeine Frist ab Stillstand.** Weder die Ankunft von M400
noch die Zeit bis zur betreffenden Rückkehr aus den periodischen
Aufgaben ist eingeschlossen. Die Flanke kann auch während einer
solchen Aufgabe erfolgen. Bis zum Verlassen von M400 können weitere
Arbeiten einschließlich erneuter Z-Prüfung folgen.

## Nachprüfung

Der [Prüfer](solo_settle.py) erwartet ab `research/task0032-ports`
unter Python 3.11 mit aktiven Assertions die beiden Arduino-Archive
#2995 und #3000 sowie das Verzeichnis der [vier Rohspuren](../joint/solo_focus.md).
Er verwendet die verknüpfte Wartefunktion einschließlich ihres
Stacks. Nur die periodische Funktion wird übersprungen. Je Bild
laufen 24 vorbereitete Folgen bei I = 40 mit beiden Vorzeichen,
kalter oder laufender E-Uhr, mit oder ohne Restwartezeit und
wahlweise zunächst belegter Queue oder offener Z-Korrektur.
Die 54 COMPA-Aufrufe bis zu den Flanken werden gezielt zwischen
Prüfungen eingeschoben. Die Folgen testen die Zustandsübergänge,
die Zeitgrenzen stammen aus der Rechnung. SHA-256 der sortierten
JSON-Zeile mit LF ist `9c0b9875c153a7b9ec05d482c26fac12f064415bec1b88b60febbb87722f69b1`.
