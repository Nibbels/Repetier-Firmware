# Task0032 · Restweg, Nachschub und einzelne E-Schritte

Stand 21.12.2026 auf [4e487094](https://github.com/Nibbels/Repetier-Firmware/commit/4e4870942e02e6897d69dd43316d119885a1c26c). Sämtliche Varianten leben ausschließlich im [Diagnosezweig](https://github.com/Nibbels/Repetier-Firmware/tree/33d44409cb3270db53b13ca31fb1a0c5b0a6501f/tools). Die Firmware behält ihren 40er-Ring und die bisherige Richtungsfreigabe. Die [Kurzstreckenregelung](Task0032-paired-g1.md) und die [Speicherbilanz](Task0032-shared-scan-text.md) gelten weiter.

## Was ein langer Weg abdeckt

Die Bewegungsqueue speichert physische Einträge. Ein Eintrag kann zwei passende Bewegungen enthalten. Der Planer bewertet bereits die angeforderte Dauer der neuen Fahrt, die Belegung und die über bis zu acht Ankunftsabstände gemessene Schrittrate kurzer Befehle. Die verbleibende Zeit der älteren Einträge bestimmt die heutige Drosselung nur indirekt. Während einer langen Fahrt kann der Vordergrund die Queue füllen. Für die ersten dabei vorbereiteten Kurzbefehle liegt die Obergrenze schon fest, bevor sich zeigt, wie lange der Nachschub anhält.

Der [Restwegversuch](https://github.com/Nibbels/Repetier-Firmware/blob/33d44409cb3270db53b13ca31fb1a0c5b0a6501f/tools/task0032-horizon.py) benutzt die tatsächliche Planungs- und Ausführungslogik im idealisierten Timer-Modell von 0044. Beim aktiven Eintrag bleibt ein laufendes Intervall ungezählt. Die Suche endet vor einer Aufgabe, einem Aufwärmeintrag, einer Sperre oder einer nicht zugelassenen Fahrt. Geprüft werden Einträge mit ursprünglich mehr als 64 Primärschritten, einschließlich der noch ausstehenden Wiederholung im selben Platz. Eine einzelne lange Fahrt mit mindestens `ceil(vMax / 64)` verfügbaren Schritten genügt für 15,625 ms nominale Reserve. Bremsen kann sie verlängern. Außerdem wurde die direkte Grenze von 32.768 verfügbaren Schritten geprüft. Bei 152,38 Schritten/mm entspricht sie rund 215 mm X. Für die langen X-Strecken stellt der Versuch den Softwareweg auf 230 bzw. 245 mm für einen Extruder ein.

Nach dem Vorlauf kommen 96 Befehle zu je 0,05 mm bei F3600. Die Tabelle verwendet L20. Der erste liegt zum Beobachtungszeitpunkt vor. Alle folgenden Abstände laufen ab der letzten Annahme. Der Hosttest modelliert weder Parserkosten noch UART oder Interruptkonkurrenz. Alle 2.904 Vergleiche erhalten X und den E-Endsaldo nach dem vollständigen Abbau. Die Zeit der Kurzstrecke beginnt mit der letzten steigenden X-Flanke des Vorlaufs. Vorzeitige Leerläufe zählen das abschließende Leeren der Queue nicht mit.

| Anfang mit einer Fahrt in der Queue | Heute | Freigabe ab 32.768 verfügbaren Schritten | Freigabe ab 15,625 ms |
|---|---:|---:|---:|
| 32.769 Schritte Rest, alle 1,8 ms ein G1 | 232,13 ms | 215,15 ms | 163,66 ms |
| Größte X-Lücke dabei | 5,83 ms | 3,97 ms | 3,02 ms |
| 32.769 Rest, 3,5 ms je G1 und 150 ms Zusatzpause nach je 16, Leerläufe | 2 | 2 | 3 |
| 35.500 Rest, gleiche Pausen, Leerläufe | 2 | 3 | 3 |

Bei 32.769 Rest greift die feste Grenze genau einmal, bei 35.500 in der letzten Zeile neunmal. Beim Einplanen der ersten Kurzbefehle liegt die nächste Zusatzpause noch in der Zukunft. Eine vollständige Lockerung hebt nur den Belegungsanteil von `paceShortMove` auf. Die Nachschub-, Achsen-, Brems- und Profilgrenzen gelten weiter.

Eine vorsichtigere Variante rechnet zwei Plätze hinzu, wenn mindestens 31,25 ms verbleiben und das aktuelle Messfenster einen Zähler von wenigstens sechs bei höchstens vier Millisekunden je Zählerstand hat. In 48 Ausgangsfällen griff sie achtmal. Weder Kurzstreckenzeit, größte X-Lücke, Rückpulse, vorzeitige Leerläufe, X-Flanken mit Sollrate null noch lokale Geschwindigkeitstäler nahmen dabei zu. In 2.688 weiteren Kombinationen von Gruppenlänge, Pause und Vorlauf, je zur Hälfte bei L0 und L20, griff sie 1.512-mal. Gegenüber dem Iststand gab es 40 Fälle mit mehr und acht mit weniger Leerläufen, 516 mit größerer und 212 mit kleinerer maximaler X-Lücke. Bei 10 mm Vorlauf, 1.520 Schritten Rest und dem obigen 16er-Takt wuchs die Lücke von 21,49 auf 91,02 ms. Die Laufzeit sank um 27 ms. Diese Variante bleibt im Versuch. Ein Folgetest sollte die bereits tatsächlich nachgefüllten, noch veränderbaren Einträge betrachten. Aktive Fahrt und reservierter Nachfolger bleiben geschützt.

## An welcher Stelle wird extrudiert?

Der [Flankenprüfer](https://github.com/Nibbels/Repetier-Firmware/blob/c1b2a5dfdaa5284d00534e50dde0093336fc0bf8/tools/task0032-e-distance.py) verfolgt am nativen RF1000 die Buchung der Basisschritte, den Vorlauf, die offenen Schritte, DIR, Timer0 A und die E-Flanken. Er rekonstruiert den Sollverlauf unabhängig aus den ganzzahligen Bewegungen. Eine Negativkontrolle entfernt aus dem Protokoll ein entgegengesetztes Pulspaar. Der Endsaldo stimmt weiterhin, die Ortsprüfung lehnt die Spur ab.

Die sechs Versuche stimmen auf [#1410](Task0032-shared-scan-text.md) und [#1411](Task0032.md#queue-duration-reference) ab der ersten Ergebniszeile nach dem Herkunftsnachweis vollständig überein. Je Bild wurden 196 Eingaben, ELF und HEX geprüft. Warmer RF1000 mit 152,38 X- und 256 E-Schritten/mm, F3600, anfänglich unbekannter E-Richtung und Vorlauf null, 40 Timer0-Ticks Mindestintervall. Der Test bietet vollständige Binary-V2-Frames unmittelbar nach dem vorherigen Pop an. Keine künstliche Sendepause, keine Heizlast oder Übertragungszeit. Die X-Position wird ab Versuchsbeginn gezählt.

| X-Differenzen in Schritten | E-Differenzen | Beobachtung |
|---|---|---|
| 32, 16, 305, 16 | −2, +1, 0, −1 | L0 liefert die beiden letzten E-Pulse nach 33 und 354 X-Flanken. L20 verrechnet sie nach 321 X-Flanken und 109,111 ms. Beide enden bei −2. |
| 32, 16, 1.524, 16 | −2, +1, 0, −1 | L20 hält +1 von Takt 795.760 bis 5.292.976 über 1.540 X-Flanken, also 10,106 mm und 281,076 ms. |
| 32, 16, 305, 16 | −2, +1, 0, +1 | Beide positiven Schritte kommen nach X-Flanke 354. Ein zusätzlicher Vorlaufpuls und der explizite Abbau am Ende gleichen sich aus. |
| 16, 305, 16 | +1, 0, −1 | Bei unbekannter Richtung hält L20 den ersten Schritt 129,828 ms. Keine E-Flanke. |
| 76, 305, 16 | +3, 0, −1 | Der Abbau des Druckvorlaufs erzeugt −1. Nach 305 X-Flanken und 85,717 ms ermöglicht die nächste −1 beide Rückpulse. |

Im langen +1-Fall sind alle vier Befehle bereits veröffentlicht. Der Timerkanal bleibt für den einzelnen Richtungswechsel ausgeschaltet. Es fehlt eine allgemeine Altersgrenze für solche Einzelschritte. Die Simulation misst die elektrische Ausgabe. Auswirkung auf Schmelzedruck und Materialverteilung am Bauteil bleibt offen.

## Welche Freigabe wäre günstiger?

Das [Hostmodell](https://github.com/Nibbels/Repetier-Firmware/blob/33d44409cb3270db53b13ca31fb1a0c5b0a6501f/tools/task0032-e-policies.py) vergleicht den Iststand und acht Varianten auf 348 Folgen in 3.132 Läufen. Das Modell übermittelt E0 ausdrücklich und trennt gebrochene positive Sollwerte von gerundeten, teilweise E-freien G1. X und die E-Endsumme stimmen je Folge überein. Alle 68 Folgen ohne Advance bleiben gleich. Nach Erweiterung um zwei Varianten und den Fall mit unbekannter Richtung wurden alle 2.422 schon vorhandenen Zeilen in den gemeinsamen Messgrößen reproduziert. Die Zeit bis zum Bewegungsende enthält keine reale ISR-Laufzeit. Ein nach Timer1 bei abgeschaltetem Timer0 A gehaltener X-Abtastwert hat eine andere Bedeutung als die Zeit bis zur tatsächlichen E-Flanke.

| Variante | Ergebnis und offene Bedingung |
|---|---|
| Beide Richtungen immer freigeben | In 25 von 48 Folgen aus Druck und Leerfahrt kommen insgesamt 332 Rückpulse hinzu. In 27 von 54 Folgen mit wechselndem positivem E-Bedarf sind es 384 zusätzliche Rückpulse. |
| Nur +1 bei Vorlauf null erlauben | Im langen positiven Fall sinkt die längste zusammenhängende Sperre von 1.540 auf 16 X-Abtastwerte. Je ein zusätzlicher Vor- und Rückpuls werden ausgegeben. In den 48 Folgen bleiben die Pulszahlen gleich. Bei bewusst wechselnder E-Richtung steigen in acht von 32 Fällen die Rückpulse. Die negative Einzelsperre bleibt bestehen. |
| Erst beim geplanten Halt am Ende eines positiven Hostsegments freigeben | Von 216 Versuchen enden drei mit der Queue. Bei allen übrigen 213 ist der Saldo bei der nächsten Aktivierung noch offen. Das Einschalten des Timers allein garantiert keine rechtzeitige Flanke. |
| Nur bei unbekannter Richtung freigeben | Der erste Einzelauftrag kommt durch. Die bekannte Gegenrichtung bleibt unverändert. |

Der [Vergleich der Richtungsschranken](https://github.com/Nibbels/Repetier-Firmware/blob/9b591267c38338c8b819fcbd0ee6988972faa3cd/tools/task0032-e-directions.py) zeigt, warum eine Änderung die bisherige Rechnung berührt. Bei dreimal −2 und +1 mit vollständiger Bedienung zwischen den Änderungen kann die asymmetrische Variante sechs Ausrichtungen benötigen. Die alte Rechnung ergibt für dieses abstrakte Beispiel vier. Sie setzt auf beiden Seiten mindestens zwei Schritte voraus. Das Beispiel betrifft die geänderte Regel.

Bleibt die negative Schwelle bei zwei, liefert die bisherige Zahl `m` disjunkter negativer Auslenkungen nach einer beliebigen ersten Ausrichtung höchstens `m` negative und wegen der wechselnden Vorzeichen höchstens `m+1` positive Ausrichtungen. Mit zwei Randvektoren genügen `2*m+4`. 19.530 geordnete Folgen der Länge eins bis sechs mit Änderungen von −2 bis +2 und 33 möglichen Anfangszuständen bestehen die Gegenprüfung. Es gelten weiterhin die Voraussetzungen der festen Eigentümerschaft ohne Reset oder Drain und der bisherigen negativen Auslenkungsgrenze. Ein gemeinsamer CPU-Nachweis und die Regressionen für Ausrichtung, Abbruch und Wiederaufnahme bleiben erforderlich.

## Wiederholung

`P` bezeichnet den Produktionsbaum 4e487094, `D` den getrennten Diagnosebaum 33d44409. `P307` ist der Baum 01e2a549. `N307` ist das unverändert archivierte native ZIP aus [#1410](Task0032-shared-scan-text.md). Die Hostversuche verwenden temporäre Kopien und verändern den Produktionsbaum nicht.

```sh
python3 -B "$D/tools/task0032-horizon.py" "$P"
python3 -B "$D/tools/task0032-e-policies.py" "$P"
python3 -B "$D/tools/task0032-e-directions.py" "$P"
python3 -B "$D/tools/task0032-e-distance.py" "$P307" "$N307" e8463074843d4169fdb046f8c5f366079f3d1413b800703e2141c55a8697c818 01e2a5490fc7a046dbe399edbfd8e7cf39e33793
```
