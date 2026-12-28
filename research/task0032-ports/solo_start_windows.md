# RF2000 Solo · Startdauer und zwei Messfenster

**Keine Übernahme.** Im bisherigen Raster treten mit der neuen Regel in keiner der 936 Fahrten zusätzliche Leerläufe auf. Die Zahl der vorzeitigen Leerläufe sinkt von 2.303 auf 546. Es gibt dennoch 36 Fahrten mit mehr inneren Nullraten und 63 mit mehr E-Rückpulsen. Außerdem zeigen zwei der 2.240 zusätzlichen Fahrten neue Leerläufe.

## Was die Regel ändert

Der [Zielkonflikt bei der ersten Fahrt](solo_start_conflict.md) schließt eine reine Korrektur der Zeitformel innerhalb der untersuchten Klasse aus. Dieser Versuch kombiniert zwei Änderungen in temporären Kopien der Solo-Quelle von #2995.

1. Für kurze gewöhnliche XY-Hostbewegungen ohne Z mit 2 bis 64 Primärschritten N und q = 0 oder 1 belegten Plätzen gilt wie bei [budget](solo_recovery.md) die Dauer max(t, (3T − 2.048 N)/(q+1)). Dabei ist t die Anforderung und T = 250.000 Takte. Für feste Geometrie, Belegung und Nachschubgrenze kann größeres F die vorbereitete Rate nicht senken. Der zweite Term ist unabhängig von F. Die Quantisierung bildet diese Ordnung auf ganzzahlige Stufen ab.
2. Solange die erste Schätzung fehlt, reichen bei bis zu drei Plätzen im Mittel mindestens T pro Intervall zur sofortigen Auswertung. Der abgeleitete Wert gilt dann auch, wenn er die aktuelle Linie noch nicht bremst. Bei bestehender Schätzung gilt die vorzeitige Auswertung für null Plätze ab T, für einen Platz oder einen Neustart mit Anlaufplätzen ab 2T. Für die Entscheidung zählt der Mittelwert des laufenden Fensters. Eine so erkannte langsamere Lieferung wird mit dem letzten gültigen Fenster zusammen ausgewertet. Das Ergebnis darf die bisherige Rate höchstens halten. Ohne gültigen Vorgänger wird die langsamere Messung direkt verwendet. Die übrigen Messungen verwenden die bisherige Aktualisierung.

Die zwei zusätzlichen 16-Bit-Felder speichern Schrittsumme und Dauer des vorigen Fensters. Die gemeinsame Division zählt höchstens 512 Schritte und 2.000 ms. Nur die beiden letzten Fenster fließen ein. Der Neustart stammt aus der vorhandenen Entscheidung vor dem Veröffentlichen der Warteplätze. Diese Größen sind Quellwerte. Flashbedarf, Stack und Laufzeit auf dem AVR wurden nicht gemessen.

## Vollständiger Vergleich im Hostmodell

Die Tabelle zählt je Messgröße Fahrten mit höherem und niedrigerem Wert gegenüber der Referenz. Die letzte Spalte ist die größte relative Verlängerung einer Einzelfahrt.

| Gruppe | Leerläufe mehr / weniger | Innere Nullraten | E rückwärts | Größter X-Abstand | Zeit | Größtes Zeitplus |
|---|---:|---:|---:|---:|---:|---:|
| 936 Rasterfälle | 0 / 409 | 36 / 578 | 63 / 561 | 123 / 435 | 715 / 183 | 26,90 % |
| 204 Startphasen | 0 / 96 | 9 / 130 | 8 / 147 | 25 / 153 | 135 / 69 | 24,64 % |
| 2.240 zusätzliche Folgen | 2 / 698 | 84 / 1.176 | 169 / 1.081 | 313 / 770 | 1.544 / 503 | 27,04 % |

Im Raster fallen die Summen der inneren Nullraten von 12.606 auf 5.632 und der E-Rückpulse von 23.028 auf 11.457. Die Gesamtzeit steigt von 51.633.238.566 auf 54.380.702.134 Takte (+5,32 %). Bei den sechs bisherigen Ankern steigen weder Leerläufe noch innere Nullraten oder E-Rückpulse. Die drei Zweitool-Mischkontrollen halten ihre bisherigen Grenzwerte. Beim Solo-Profil mit Blockwechsel fallen die Rückpulse von 30 auf 25 und die inneren Nullraten von fünf auf vier. Der größte X-Abstand wächst dabei von 391.527 auf 394.527 Takte.

## Getrennte Wirkung der beiden Änderungen

Alle Spalten geben E-Rückpulse / vorzeitige Leerläufe / innere Nullraten an. Die ersten drei Folgen sind [A, A+ und B](solo_start_conflict.md). Die vier weiteren Zeilen geben Schritte, F, Grundabstand in Millisekunden, Blocklänge und zusätzliche Pause in Millisekunden an.

| Folge | Referenz | Nur Startdauer | Nur Messung | Beides |
|---|---:|---:|---:|---:|
| A | 23 / 1 / 9 | 78 / 5 / 32 | 25 / 1 / 10 | 21 / 1 / 9 |
| A+ | 11 / 1 / 7 | 66 / 5 / 31 | 13 / 1 / 8 | 12 / 1 / 8 |
| B | 11 / 0 / 2 | 12 / 0 / 2 | 11 / 0 / 2 | 12 / 0 / 2 |
| 38, F9000, 12, 8, 64 | 64 / 0 / 16 | 65 / 1 / 15 | 24 / 0 / 6 | 23 / 1 / 5 |
| 64, F2400, 1,1, 8, 150 | 150 / 3 / 26 | 135 / 2 / 25 | 91 / 3 / 15 | 89 / 5 / 18 |
| 64, F600, 20, 2, 64 | 11 / 1 / 5 | 11 / 1 / 5 | 35 / 1 / 14 | 35 / 1 / 14 |
| 8, F3600, 20, 8, 64 | 0 / 1 / 13 | 0 / 1 / 13 | 0 / 0 / 26 | 0 / 0 / 25 |

A+ und B beginnen jetzt beide bei 904 Schritten/s. Die Anzahl der Leerläufe stimmt in beiden Fällen mit der Referenz überein. Je ein zusätzlicher Rückpuls bleibt. Beim F9000-Beispiel genügt die Startdauer allein für den zusätzlichen Leerlauf. Bei F2400 führen erst beide Änderungen gemeinsam zu mehr Leerläufen. Beim F600-Beispiel mit 64 Schritten genügt die neue Messung für die 24 zusätzlichen Rückpulse. Für den nächsten Entwurf diese drei Ursachen getrennt erhalten.

## Wiederholung

[solo_start_windows.py](solo_start_windows.py) erhält denselben Quellbaum und dasselbe Arduino-Archiv wie [solo_start_conflict.py](solo_start_conflict.py). Erforderlich sind Python ab 3.11 mit aktiven Assertions und GNU C++. Die [bestehenden Startphasen](solo_reserve.md) enthalten absichtlich auch die sechs unveränderten Anker. Die Zusatzgruppe verwendet 8, 16, 24, 32, 38 oder 64 Schritte und F240, F600, F1200, F2400, F6000 oder F9000. Zu den bisherigen Pausen kommt 32 ms hinzu. Doppelte Folgen ohne Pause sowie bereits im Raster enthaltene Fälle sind entfernt. Es gelten jeweils 96 G1 mit E-Weg = X-Weg / 16, 280 E-Schritten/mm und Advance 20.

Pro Vergleichsstand ergeben sich 3.385 Solo- und neun Kontrollfahrten. Dazu kommen je zehn Fahrten für die beiden isolierten Änderungen. Die 6.808 Fahrten stimmen bei den jeweiligen X- und Netto-E-Endwerten überein. Die Zeitwerte stammen aus der idealen Timerbedienung ohne UART- und Hauptprogrammkosten. Ein inneres Nullziel bezeichnet die Rate an einer Flanke. Eine mechanische Bewertung lässt sich daraus allein nicht ableiten.
