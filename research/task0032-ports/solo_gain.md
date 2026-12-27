# RF2000 Solo · Vorhalt und zwei Stopps trotz gefüllter Warteschlange

**In der unveränderten Firmware #2995 fallen bei 275 ms Sendepause zwei Übergänge auf Rate null.** Nach N237 bleiben sechs Einträge in der Warteschlange, nach N238 zwölf. Beide Male dauert es 49.214 CPU-Takte oder 3,076 ms von der letzten X-Flanke bis zur nächsten. Der frühere Pufferstand bei der Vorbereitung erklärt, wie trotz dieser Belegung zwei Halte entstehen.

## Was Timer1 ausführt

Der [neue Beobachter](solo_gain_run.py) verwendet dieselben vier V2-Ströme mit je 256 G1 wie der [Ratenvergleich](solo_rate.md). Er zeichnet Aufruf, Produkt, Übergabe und Eintritt in `setLeadSteps` auf. Auf dem AVR mit 16 MHz, einem Vulcano am RF2000-X44, X44 Auto und synthetischer Temperatur stammen alle Angaben aus dem Modell. Vorgabe ist F5880.

| Zeile bei 275 ms | Belegung bei Vorbereitung | Vor Veröffentlichung | Höchstrate | Eintritt | Austritt |
|---|---:|---:|---:|---:|---:|
| N237 | 39 | 39 | 6.080 | 3.703 | 0 |
| N238 | 3 | 2 | 2.533 | 0 | 0 |
| N239 | 3 | 2 | 2.455 | 0 | 2.455 |

Die letzten drei Spalten sind Primärschritte/s. Bei N238 wird der nächste Platz 6.757 Takte nach Eintritt in die Vorbereitung frei. Bei N239 passiert dasselbe nach 3.537 Takten. Die Veröffentlichungen liegen 32.620 und 20.219 Takte nach dem jeweiligen Eintritt. Der Planer muss die vorderen zwei Plätze [bei beiden Prüfungen schützen](solo_queue_reserve.md). Sobald nur noch zwei Einträge vorhanden sind, kann die vorherige Endrate nicht mehr gemeinsam mit der neuen Anfangsrate geändert werden. Weitere G1 füllen später die Warteschlange. Die bereits festgelegten Grenzen bleiben wirksam.

| Übergang bei 275 ms | Belegung bei Freigabe | E-Rückpulse ab letztem X | Erster positiver E-Puls ab nächstem X |
|---|---:|---:|---:|
| N237 → N238 | 7 → 6 | 1.217 und 3.777 | 3.779 |
| N238 → N239 | 13 → 12 | 1.218 und 3.822 | 3.845 |

Zeiten in CPU-Takten. Bei 0 und 200 ms gibt es zwischen den 256 Bewegungen keinen Rate-null-Übergang. Bei 500 ms folgen nach N237 ein wirklicher Leerlauf, vier Anlaufeinträge und ein Abstand von 3.618.019 Takten. Die Zahl der Leerläufe allein misst den durchgehenden Druck also unvollständig.

## Vom G1 zum Motor

Der [Prüfer](solo_gain_check.py) gleicht alle bisherigen Felder mit dem Ratenlauf und mit den [unabhängigen E-Aufzeichnungen](solo_e_levels.md) ab. Die gesonderten Aufzeichnungen enthalten auch die Timerstarts und Entleerungsaufrufe. Das vorhandene Eigentümermodell rechnet damit die gesamte Ausgabefolge bis M400 nach.

- Aus absoluten E-Zielen, 280 Schritten/mm, dem auf ganze Schritte gerundeten X-Weg und 20 ms Advance ergeben sich die Verstärkungen 3 für die erste Rückfahrt sowie 147 oder 152 für 31 oder 30 X-Schritte. Für die Verstärkung zählt die angeforderte E-Menge vor dem Rundungsübertrag. Wiederholungen verwenden den Platz der vorherigen Bewegung. Die erste Bewegung beginnt bei X9,4.
- Der Prüfwert der Rate ist die abgerundete Quadratwurzel der beobachteten Bewegungsenergie. Die aufgezeichnete Rate muss mit diesem Ergebnis und dem Wert im Schrittzähler übereinstimmen. Beide Hälften des Q16-Produkts müssen exakt passen.
- Bei positivem Saldo gilt der untere ganzzahlige Nachbar. Sonst bleibt der bisherige Vorhalt zwischen unterem und oberem Nachbarn, auf dieses Intervall begrenzt. Ein ganzzahliges Ziel ist eindeutig. Die Prüfung umfasst jeden Aufruf, auch wenn keine Änderung geschrieben wird. Die Position des tatsächlichen Speichervorgangs und der Abgleich der Grundschritte bleiben separat erhalten.

| Pause | Timer1-Aufrufe zur Vorhaltberechnung | Davon Bruchteil gehalten | Vorhalt geändert | E-Pulse gesamt | E netto |
|---|---:|---:|---:|---:|---:|
| 0 ms | 9.175 | 3.618 | 47 | 910 | 896 |
| 200 ms | 9.175 | 3.559 | 49 | 910 | 896 |
| 275 ms | 9.177 | 3.375 | 80 | 936 | 896 |
| 500 ms | 9.176 | 3.241 | 69 | 926 | 896 |

In allen 36.703 Aufrufen stimmen Rate, Produkt und Übergabe überein. Je Fahrt scheitern neun gezielte Verfälschungen des Aufrufs, des Produktes oder des Vorhalts sowie die zehn bisherigen Gegenproben am E-Ausgang. Die Aufzeichnung der Bewegungsenergie bleibt eine Eingabe. Die Rechnung ersetzt keine vollständige unabhängige Neuberechnung der Bahnplanung.

## Wenn der E-Dienst zu anderen Zeiten läuft

Die [Zustandsrechnung](solo_gain_feedback.py) lässt die Bedienzeitpunkte frei und berechnet bei **jedem** Aufruf den Vorhalt für jeden möglichen Saldo neu. Fest bleiben die 896 Zeitpunkte der Grundbuchungen, die Zeitpunkte und Produkte aller Vorhaltaufrufe und der erste Entleerungsaufruf. Ein möglicher Saldenwechsel wird 22 Takte nach Eintritt in `setLeadSteps` angesetzt. Das ist bei ausgeführter Änderung der Schreibzeitpunkt des niederwertigen Bytes. Für eine ausgelassene Änderung dient derselbe Zeitpunkt als Modellgrenze.

Es gelten die [Bedingungen für den Timer0-Dienst](solo_booking.md) einschließlich ununterbrochener Zuständigkeit, I = 36, derselben Interruptannahmen und ungestörter Ausgabe. Das Modell setzt höchstens 19.585 Takte bis zum ersten bedienbaren Puls, danach 6.666 Takte je Folgepuls an. Eine einzelne Anforderung entgegen der aktuellen oder bei unbekannter Richtung kann bis zu weiterer Arbeit oder Entleerung offenbleiben. Bei einer Änderung bleibt die Frist erhalten, wenn vorher und nachher mindestens zwei Schritte desselben Vorzeichens ausstehen. Andernfalls bekommt ein geänderter bedienbarer Auftrag die volle Anfangsfrist. Ein wirkungsloser Aufruf verlängert keine Frist.

Für jeden Zustand aus Vorhalt, Saldo und Richtung wird die späteste verbleibende Frist mitgeführt. Zwischen den Grenzen dürfen null bis alle ausstehenden Schritte bedient werden, soweit die Frist eingehalten wird. Innerhalb des Intervalls gelten mindestens 2.304 Takte Pulsabstand und 2.560 Takte nach einem Richtungswechsel. Übernommene Abkühlzeiten werden für diese Obermenge weggelassen. Ein erfolgter Richtungswechsel ohne Puls bleibt möglich. Die zweite Rechnung hält die verschiedenen absoluten Fristen getrennt und berechnet die Mindestanzahl der Pulse direkt. Ihre jeweils spätesten Fristen stimmen an jeder Intervallgrenze mit der ersten Rechnung überein. Die beobachteten Verläufe sind einschließlich ihrer eigenen Frist enthalten.

| Pause | Aufrufe mit zwei möglichen Vorhaltwerten | Saldo bei Entleerungsanforderung | Spätere Forderung höchstens in Takten | Höchstens X-Flanken dabei |
|---|---:|---|---:|---:|
| 0 ms | 3.528 | −2 bis 0 | 90.912 | 28 |
| 200 ms | 3.474 | −2 bis −1 | 90.763 | 28 |
| 275 ms | 3.278 | −2 bis 0 | 158.403 | 37 |
| 500 ms | 3.158 | −2 bis −1 | 155.584 | 37 |

Für jede angeforderte Motorposition zählt die Zeit bis zur Flanke oder Rücknahme. Bei der Vereinigung aller möglichen Zustände bleibt der früheste Beginn erhalten. Die Maxima für Zeit und X-Flanken können zu verschiedenen Zuständen gehören. Der erste gehaltene Schritt bleibt gesondert bei höchstens 1.107.545 Takten und 360 X-Flanken. Für den Weg ab Entleerungsanforderung bis zum letzten Puls gilt die bedingte Grenze von 25.196 Takten.

Der Saldo liegt in der Rechnung über alle vier Eingaben zwischen **−2 und +4**, der Motorstand relativ zur Grundextrusion zwischen −2 und +22. In den tatsächlich simulierten Verläufen beträgt der Saldo −2 bis +2. Eine Kontrollrechnung mit einer neuen vollen Anfangsfrist bei jeder tatsächlichen Zieländerung erweitert die obere Saldogrenze auf +24. Das ist der Effekt einer schwächeren Annahme. Der Wert wurde in keiner der Fahrten beobachtet.

Diese Aussagen sind bedingt. Andere Zeitpunkte der E-Bedienung können auf Timer1, weitere Buchungszeiten und den Nachschub zurückwirken. Eine gemeinsame Grenze für diese Rückwirkungen, andere Bewegungen, geänderte Druckkorrektur oder einen Wechsel der Zuständigkeit bleibt offen. `releaseProof=False`.

## Wiederholung

Die [Referenz der Ratenprüfung](solo_rate.md#wiederholung) und die [vier E-Spuren](solo_e_levels.md#wiederholung) mit denselben Variablen vorbereiten. Der neue Zielordner muss frei sein. Die Skripte erwarten aktive Assertions.

```sh
set -eu
pypy3 -B "$R/solo_gain_run.py" "$FW" "$NEW" "$BOOT" "$OBJDUMP" "$g/reference" "$g/gain"
python3 -B "$R/solo_gain_check.py" "$OBJDUMP" "$g/reference" "$g/reference-full" \
    "$out/booking.json" "$g/gain" "$out/watch-0.json" "$out/watch-200.json" \
    "$out/watch-275.json" "$out/watch-500.json"
```
