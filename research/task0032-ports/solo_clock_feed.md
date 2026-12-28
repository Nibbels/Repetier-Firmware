# RF2000 Solo · Sieben benachbarte Sendestarts bis zum Druckende

**In den 14 gezielt ausgewählten Fahrten verbindet der halbierte Zuschlag beide Übergänge durchgehend. Die Referenz schafft das fünfmal.** Dafür sinkt die mittlere X-Geschwindigkeit bei gleichem Pausenabstand um 1,01 bis 1,83 %. Die längste spätere Wartezeit bis zur E-Flanke verkürzt sich in elf Fahrten und verlängert sich in drei. Die Variante bleibt ein Vergleichsprogramm.

## Gleiche Pausen ab dem nächsten möglichen Paket

Der [Lauf](solo_clock_feed.py) verwendet die [sieben Startpaare](solo_join_clock.md) sowie die Kontrollen ohne Pause und mit 275 ms, jeweils für das Programm aus Arduino #2995 und für [half](solo_deep_supply.md). Die zweite Variante halbiert den Zuschlag zur geschätzten Schrittrate bei mindestens 32 von 40 belegten Plätzen von 1/8 auf 1/16. Die Pause gilt ab dem frühesten möglichen Sendetermin für N238. Das ist bei der Referenz Takt 143.621.339, bei half Takt 143.946.219. Beide Programme erhalten dieselben relativen Abstände. Frühere Bestätigungen, Belegungen und Bewegungen ergeben sich aus dem jeweiligen Programm.

Der [Prüfer](solo_clock_feed_check.py) gleicht bei der Referenz die bisherigen Teilfahrten bis zum ersten X-Schritt von N239 mit den vollständigen Verläufen ab. In allen 32 Verläufen stimmen 5.734 empfangene Bytes, 9.174 steigende X-Flanken, 896 Netto-E-Schritte, das Ende von M400 und die Positionsmeldung. Die Queue läuft nicht vorzeitig leer. Die folgenden Bereiche beziehen sich ausschließlich auf die 14 Startlagen pro Programm. Sie wurden wegen eines Wechsels auf der Referenz ausgewählt. Sie liefern keine Häufigkeit für andere Druckaufträge.

| Messwert | Referenz | Halbierter Zuschlag |
|---|---:|---:|
| Beide Übergänge verbunden | 5 | 14 |
| Halt nur vor N239 | 6 | 0 |
| Halt vor N238 und N239 | 3 | 0 |
| X über 7.709 Abstände in mm/s | 28,795 bis 29,036 | 28,483 bis 28,503 |
| Streuung des X-Tempos über acht Zeilen | 16,12 bis 16,97 % | 14,94 bis 15,01 % |
| E-Rückpulse pro Auftrag | 11 bis 20 | 8 |
| Abstand vor N238 in Takten | 7.222 bis 48.884 | 4.974 bis 5.407 |
| Abstand vor N239 in Takten | 7.267 bis 49.128 | 4.933 bis 5.165 |
| Reserve vor Schutzgrenze N238 in eigenen Takten | −4.035 bis +8.750 | +162.287 bis +172.658 |
| Reserve vor Schutzgrenze N239 in eigenen Takten | −3.971 bis +1.855 | +154.648 bis +163.564 |

Die Reserve zählt vom Beginn der letzten tatsächlich erreichten Belegungsprüfung bis zum Ausscheiden von N235 bzw. N236, ausschließlich im Hauptprogramm. Ein negativer Wert gibt die Verspätung der erreichten Prüfung an. Bei einmaligem Lesen fehlt noch die Paarrechnung bis zur zweiten Prüfung. Bei half lesen beide Prüfungen an beiden Übergängen immer sechs Plätze.

## Wartezeit des Extruders

Bei elf Fahrten der Referenz gelingt der Anschluss an N238. Die jeweils längste spätere erfüllte E-Forderung wartet auf eine positive Flanke. Sie dauert 59.490 bis 60.087 Takte. Bei den übrigen drei Fahrten liegt das Maximum bei einer negativen Flanke und beträgt 39.280 bis 39.470 Takte. Mit half betrifft das Maximum in allen Fällen eine positive Flanke nach 41.739 bis 42.139 Takten. Die drei Verschlechterungen liegen bei 4.350.901, 4.351.527 und 4.360.441 Takten Pause. Beim letzten Start nimmt das Maximum um 2.669 Takte zu.

Die Tabelle zeigt je Programm den längsten dieser Fälle. Bis zur zweiten Anforderung ist ein einzelner Schritt entgegen der eingestellten Richtung offen. Die Richtung darf erst nach der zweiten Forderung wechseln. Der Prüfer gleicht die offenen Schritte, die Richtung und die tatsächlich ausgeführte Flanke getrennt ab.

| Abschnitt in CPU-Takten | Referenz bei 4.348.425 Takten Pause | half bei 4.360.441 Takten Pause |
|---|---:|---:|
| Erste bis zweite Anforderung | 56.791 | 38.688 |
| Zweite Anforderung bis DIR | 510 | 510 |
| DIR bis STEP | 2.786 | 2.941 |
| Gesamt | 60.087 | 42.139 |

Die erste Forderung des Auftrags ist hier ausgenommen. Zurückgenommene Forderungen warten bis zur Rücknahme höchstens 25.260 bzw. 24.473 Takte. Ab tatsächlicher Bedienbarkeit bis zur Flanke sind es in beiden Programmen höchstens 5.384 Takte. Der beobachtete offene Saldo bleibt zwischen −2 und +2. Die Vergleichsrechnung unter veränderten Dienstzeiten ist an die Annahmen der Referenz gebunden.

## Gemeinsame Zeitfenster

Die [beiden Rechnungen über alle Fensteranfänge](solo_joint_cpu.md) stimmen je Fahrt überein. In Fenstern von 640 und 4.096 Takten kann das Hauptprogramm ganz ausfallen. In 16.384 Takten bleiben mindestens 247 bzw. 358 Takte, in 160.000 Takten in beiden Fällen 6.775. Der längste zusammenhängende Abschnitt in Interrupts erreicht 5.798 bzw. 5.436 Takte. Die größten gemessenen Abstände sind 948 Takte vom Byteabschluss bis zum Lesen, 1.013 bis zur Überlaufbestätigung und 668 vom COMPB-Termin bis zur PWM-Aktualisierung. Alle ADC-Veröffentlichungen stimmen. Diese Maxima gelten für die geprüften Abläufe.

Die vier [Blockprofile mit zusätzlichen E-Rückpulsen](solo_deep_supply.md#gegenproben-mit-gemischtem-nachschub) bleiben Gegenbeispiele. Der Vergleich prüft weder alle Startzeiten für half noch einen allgemeinen Zeitnachweis oder einen echten Drucker.

## Wiederholung

Die [lokale Referenz und half](solo_deep_supply.md#wiederholung), die [Teilfahrten](solo_join_clock.md#reichweite-und-wiederholung) und den Buchungsbericht verwenden. Beide Zielverzeichnisse müssen neu sein. Die langen Rohdaten bleiben lokal.

```sh
set -eu
for mode in reference half
do
    pypy3 -B "$R/solo_clock_feed.py" "$FW" "$NEW" "$BOOT" "$OBJDUMP" "$g/$mode" "$g/$mode-clock"
done
python3 -B "$R/solo_clock_feed_check.py" "$OBJDUMP" "$g/reference" "$g/half" "$g/reference-clock" "$g/half-clock" "$rx/clock" "$out/booking.json"
```
