# Task0044 – Nachschub bei wechselnden Segmentlängen

**Auswahl vom 12.12.2026.** [Der Planer 1c82cd33](https://github.com/Nibbels/Repetier-Firmware/commit/1c82cd330a14cc721a2c1ed2e9fe4b280a35be4f) hält die Nachschubschätzung über einzelne längere XY-Segmente aufrecht. Im gemischten RF1000-Versuch sinken dadurch die E-Rückpulse von 118 auf 25. Die Nettoextrusion bleibt bei 668 Schritten. Die Rohabstände der X-Flanken und einzelne Geschwindigkeitsspitzen erfordern bei der gemeinsamen Abnahme weiterhin Aufmerksamkeit.

## Warum G1 23 schon G1 21 beeinflusst

[Worker B2](task0044-workers.md#worker-b2) untersuchte zwölfmal 0,05 mm und einmal 0,25 mm, fortlaufend über 1.000 G1. Der längere Weg hat 38 oder 39 Primärschritte und beendete früher stets das Messfenster. Bei erneuter Geschwindigkeitsbegrenzung des G1 23 auf 2.772 statt 9.142 Schritte/s bremste bereits die Bewegung bei G1 21 und 22. Bei gleichem Advance-Gain von 88 fiel der Vorhalt in G1 21 und 22 um je einen Schritt. Der offene E-Saldo erreichte −2 und beide realen Rückflanken der Simulation erschienen während G1 22.

Im [übernommenen Test a75ca611](https://github.com/Nibbels/Repetier-Firmware/commit/a75ca611ab4981eed70adf43f3e3bab571f7f667) prüft die zusätzliche 35er-Gegenprobe die tatsächlich veröffentlichten Obergrenzen von G1 21 bis 25 sowie Herkunft und laufenden G1 jeder Rückflanke. Wird im Versuch nur die Begrenzung für G1 23 ausgelassen, bleiben 24 und 25 begrenzt. Positive Basisschritte gleichen die verschobenen Anforderungen aus. Die Zahl der Rückpulse sinkt von fünf auf drei. Laut B2 bleiben bei demselben Eingriff über 1.000 G1 insgesamt 118. Das Überspringen eines einzelnen Befehls ist daher keine Lösung.

Die beiden langen Ausgangsläufe wurden auf dem [ursprünglichen Bild](task0044-timed-admission.md#zusammensetzung-und-speicher) reproduziert. Mit Zuschalten der Schätzung stiegen die Rücknahmen des Vorhalts von 304 auf 365, die Rückpulse von 100 auf 118. An den Zykluspositionen 8–10 entstanden 10 bzw. 63, auf Position 13 dagegen 56 bzw. 8. Die Firmware führt einen Saldo. Zur Zuordnung einzelner ausstehender Anforderungen verbraucht der Test die ältesten zuerst und verrechnet Gegenanforderungen mit den jüngsten. Die Flanken selbst beobachtet er am simulierten GPIO. Die gezielte Gegenprobe erklärt das erste Paar. Sie beweist keine identische Einzelursache für alle späteren Rückpulse.

## Regel und Gegenproben

- Bei gleicher XY-Hauptachse zählen 2 bis 64 Primärschritte je G1. Die acht Aufnahmeintervalle dürfen zusammen höchstens 256 Primärschritte enthalten. Beim Überschreiten verfällt die Schätzung für den nächsten Befehl. Dadurch werden ausgedehnte Folgen längerer Wege wieder freigegeben. Der größte Zwischenwert ist 320. In die Division gelangen höchstens 256.000 geteilt durch mindestens 4 ms. Die errechneten höchstens 64.000 Schritte/s passen vor der Begrenzung auf 31.250 in 16 Bit.
- Bei höchstens fünf belegten Plätzen bleiben nach den beiden geschützten Einträgen höchstens drei veränderbar. Hier gilt zusätzlich die vorhandene Zeitvorgabe für geringen Füllstand. Die kleinere Geschwindigkeitsgrenze gewinnt. Ab sechs Plätzen kann die frische Schätzung die pauschale Zeitvorgabe wieder ersetzen. Die bisherigen Freigaben bei veralteter Messung, Achswechsel, leerer oder fast voller Queue bleiben erhalten.
- Allein die Erweiterung auf 64 Schritte mit breiter Zwischendivision lieferte 24 Rückpulse im gekoppelten Lauf, erzeugte aber im Hostvergleich 31 Nullraten im Messabschnitt. Die gewählte Fassung vermeidet diese. Die Alternative mit pauschal 25 % Abzug unter zehn Plätzen hatte ebenfalls keine Nullrate im Hostvergleich, im gekoppelten Mischlauf jedoch 35 Rückpulse und auf der Geraden 15. Advance, Jerk, Beschleunigung, Geometrie, 40 Bewegungsplätze und Timer-Interrupts blieben unverändert.

## Gekoppelte RF1000-Messung

Für den Vergleich bleibt die Nachschubregelung eingeschaltet. Je 1.000 Binary-V2-G1 mit X, E und F, Soll 60 mm/s, L20, 20 vorgelegt und E-Rest 0. Die [Aufnahme](../tools/task0044/task0044-timed-admission.py) läuft zusammen mit Timer1, E-Timer und Millisekundentakt. Für die Täler zählen die mittleren 80 % des Weges, für die Schritte der gesamte Lauf. Maßgeblich sind die [gleichen Versuchsgrenzen wie bei B](task0044-timed-admission.md).

| Folge | Stand | mittlere mm/s | Täler der Abschlussrate | Täler aus STEP-Abständen | E vor / zurück | X / E netto |
|---|---|---:|---:|---:|---:|---:|
| Gerade | vorher | 12,967 | 35 | 1.396 | 525 / 13 | 7.619 / 512 |
| Gerade | neu | 12,891 | 31 | 1.383 | 524 / 12 | 7.619 / 512 |
| Mischung | vorher | 15,542 | 89 | 993 | 786 / 118 | 9.935 / 668 |
| Mischung | neu | 15,706 | 54 | 1.670 | 693 / 25 | 9.935 / 668 |

Im geregelten Mischlauf sinkt die Zahl der Rückpulse mit Ursprung an den Zykluspositionen 8–10 **von 63 auf 1**. Auf Position 13 bleiben es acht. Die erste Rückflanke gehört nun zu G1 69 und wird während G1 70 ausgegeben. Die Summe der absoluten Änderungen der Abschlussgeschwindigkeit fällt von 2.862,1 auf 758,1 mm/s (−73,5 %). Gleichzeitig weitet sich der Bereich von 8,03–35,20 auf 4,40–54,88 mm/s aus. Das 5. und 95. Perzentil liegen bei 12,71 und 38,34 statt 9,70 und 33,25 mm/s. Die Geschwindigkeit wechselt insgesamt weniger stark, einzelne Übergänge können aber ausgeprägter ausfallen. Die rohen STEP-Abstände enthalten auch Interrupt-Jitter. Das Druckbild ist offen.

Das neue Bild benötigt im geregelten Mischlauf 43.037.516 statt 42.335.746 Vordergrundtakte (+1,66 %). Die mittlere Belegung steigt von 14,18 auf 24,43. Von 1.000 G1 werden 713 statt 221 begrenzt. Es gab keinen Zwischenstopp und keine Restanforderung. Die folgenden Kontrollen stammen aus der [Flankenzuordnung](../tools/task0044/task0044-advance-attribution.py) auf dem neuen Bild. Sie endeten alle bei 9.935 X und netto 668 E.

| Kontrolle | Rückpulse | Besonderheit |
|---|---:|---|
| L20, Begrenzung im Test ausgeschaltet | 88 | Letzter Rückpuls beim Abschluss der E-Ausgabe |
| L20, Begrenzung an | 25 | Kein abschließender Restpuls |
| L20, Begrenzung an, Rest +0,375 E-Schritt | 23 | Im B2-Ausgangsbericht 119 |
| L0, Begrenzung an | 0 | Alle 668 E-Pulse vorwärts |

Die Zahlen 100 → 118 bezeichnen den Aus/An-Vergleich auf dem alten Bild. Auf dem neuen Bild ergibt derselbe Vergleich 88 → 25. Für die Wirkung des Planerumbaus ist der geregelte Vergleich 118 → 25 maßgeblich.

## Hostvergleich und Reproduktion

Der [Mischtest](../research/task0044-lookahead/mixed_refill.py) prüft bei L20 achtzehn Längenfolgen und sieben feste Aufnahmeintervalle von 1,10 bis 6,25 ms. Darunter sind regelmäßige und zufällig verteilte längere Wege mit festem Startwert sowie der Übergang zu 250 längeren G1 am Stück. Alle Läufe starten mit 20 vorbereiteten G1. Das gemeinsame Messintervall ist X-Weg 5–45 mm. Dieser Test verwendet ideale Timerzeit. Er ist unabhängig von der gekoppelten AVR-Messung.

| Über 126 Läufe | Vorher | Neu |
|---|---:|---:|
| Täler der Abschlussrate | 7.709 | 5.661 |
| E-Rückpulse | 11.482 | 4.965 |
| Nullraten im Messintervall | 3 | 0 |
| vorzeitige Queue-Leerläufe | 0 | 0 |
| Summe bis Bewegungsende in s | 470,156 | 472,875 |

In 71 Fällen sanken die Rückpulse, in drei stiegen sie um je zwei. Die längste relative Mehrzeit betrug 2,99 % beim Übergang auf 0,40 mm mit 4,75 ms Nachschubintervall. Die Wege und die E-Nettobilanz stimmten in allen 126 Paaren. Die ursprüngliche Fassung verfehlte den neuen Test bei 2,60 ms und dem B2-Muster mit 71 Rückpulsen. Auch der neue [Fenstertest](../tests/task0044-grid.cpp) schlug am früheren 32er-Abbruch an. Er deckt die 256/257-Grenze, das Zurücksetzen nach längeren Folgen, den Achswechsel und den Überlauf des Millisekundenzählers ab.

## Übergabe an 0032

Der [bisherige Aufbau](task0044-timed-admission.md#zusammensetzung-und-speicher) verwendet Main 9503685f mit #263, den separaten M3904-Ausbau #264 bei 8af539a1 und die 0044-Änderungen. Nur die beiden optionalen UI-Patches unterscheiden die beiden neuen Messreihen. Der Repetier-Baum ist ohne UI-Änderungen `707bc1957b18e090e0448b1386553ee295f4a954`, mit ihnen `4fee0c08d82483c8d9d373e31b011f7e129559ac`. Für die gekoppelten Messungen gilt der zweite Baum. RF1000 ELF SHA-256 `7c453849c89fb8ecd94bd424168a7c16c7f5c18752362d1695d5b5d9c3c2c6ca`, Anwendungs-HEX `559f0289002f7ab85099269f8aafb1c0bacb196b140233fad1e089ac846ea500`.

| Board | finales Flash mit UI-Patches | Änderung | Reserve mit UI-Patches | Reserve ohne | statisches SRAM |
|---|---:|---:|---:|---:|---:|
| RF1000 | 245.700 | +18 | 7.996 | 7.394 | 5.457 |
| RF2000 | 252.864 | +20 | 832 | 58 | 5.600 |
| RF2000v2 | 252.824 | +20 | 872 | 98 | 5.620 |
| RF2000-X44 | 248.192 | +18 | 5.504 | 4.896 | 5.466 |

Angaben in Byte nach beiden Reserven. Alle acht nativen Builds bestanden lokal. Auf allen vier Bildern mit UI-Patches bestand die [Vorschauprüfung](../tools/task0044/task0044-linked.py) mit Wiederholung. Die 48 künstlich nachgeschobenen G1 auf RF1000 kosteten bei L20 2.250.411 statt 2.250.123 Takte, im Mittel sechs mehr je G1. Das beobachtete Maximum lag bei 49.560 Takten. Die 30er-Lückenkontrolle gab G1 19 nach 10 ms wieder bis 9.142 Schritte/s frei und begrenzte später erneut. Bei eingefrorener Uhr griff die Schätzung nie.

Auf dem 0044-Planerstand bestanden die 29 gezielten Hostprogramme, der Geradentest bei 24, 32 und 40 Plätzen sowie der neue Mischtest. Das sind Entwicklungsnachweise. Die tatsächliche gemeinsame Integration, UART und konkurrierende Dienste, E-Fristen und DMS-Kontext, Stackreserve, Referenzvergleich und Geräteerprobung bleiben offen.
