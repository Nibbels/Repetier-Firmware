# 0032 H1 · E bei unterbrochenem Nachschub bis M400

**RF2000-X44, #2995, `1b16d032`, reine AVR-Simulation.** Bei 275 ms Sendepause baut der Extruder seinen Vorhalt vollständig ab und kehrt beim Wiederanlauf erneut die Richtung um, obwohl noch zwei Einträge in der Bewegungsschlange bleiben. Bei 200 ms hebt die nächste Basisbuchung einen einzelnen Rückwärtsschritt auf. In drei der vier Fahrten liegt die letzte E-Flanke erst **nach** dem ersten Eintritt in `drain()`. Alle enden vor M114 mit 896 E-Schritten netto.

Die Zeitangaben zählen CPU-Takte bei nominal 16 MHz. „E-Schritt“ bezeichnet die steigende STEP-Flanke am simulierten Ausgang mit dem zugehörigen DIR-Pegel. Über die Bewegung des Filaments und die Druckqualität macht die Simulation keine Aussage.

## Was an der Grenze N237 zu N238 passiert

Seien b die Summe der Basisbuchungen, L der aktuelle Advance-Vorhalt, M die Summe der vorzeichenbehafteten E-Flanken. Das Ziel ist G = b + L, offen bleibt p = G − M. In diesen vier [Fahrten mit Sendepause](solo_endpoint_print.md#sendepause-vor-n238) bleibt ECMP bei null. An der letzten X-Flanke von N237 ist b = 780. Die erste Buchung von N238 erhöht b auf 781 kurz vor der nächsten X-Flanke.

| Pause | L, M, p am letzten X von N237 | Rückpulse danach, relativ zu diesem X | L, M, p am ersten X von N238 | Nächster positiver E-Puls ab diesem X |
|---|---|---|---|---:|
| 0 ms | 14, 794, 0 | keine | 14, 794, +1 | 133 |
| 200 ms | 13, 794, −1 | keine | 13, 794, 0 | 27.993 |
| 275 ms | 2, 782, 0 | 1.217 und 3.777 | 0, 780, +1 | 3.779 |
| 500 ms | 2, 782, 0 | 962 und 3.540 | 0, 780, +1 | 3.443 |

Bei 200 ms hält Advance den einzelnen Gegenschritt. Genau 136 Takte vor dem nächsten X bringt die neue Basisbuchung p wieder auf null. Bei 275 und 500 ms fällt L hingegen um zwei, 800 bzw. 467 Takte nach dem letzten X. Die beiden Rückpulse bringen M auf 780. Danach ist p bis 183 Takte vor dem nächsten X null. Bei 500 ms dauert dieser ausgeglichene Abschnitt 3.614.296 Takte. Erst die Buchung und der erneute Vorhalt zusammen erlauben den Wechsel auf Vorwärtsrichtung. Die X-Lücke von 3.618.019 Takten ist somit keine gleich lange offene E-Forderung.

## Wie lange bleibt ein Schritt offen?

Der [Prüfer](solo_e_levels.py) verfolgt jede noch zu erreichende ganze Motorposition getrennt nach Richtung. Für s = Vorzeichen von p sind das die ganzen Werte v mit s·M < v ≤ s·G. Ein Schritt in Richtung s erreicht genau einen dieser Werte. Eine Zieländerung kann Werte zurücknehmen und gegebenenfalls neue in Gegenrichtung eröffnen. Bei erneuter Anforderung beginnt ein neues Zeitintervall. So lässt sich das Alter auch bei schwankendem Vorhalt messen. Die Summe aller absoluten Zieländerungen muss der Pulszahl plus zweimal der Anzahl zurückgenommener Forderungen entsprechen.

In allen vier Fahrten liegt p zwischen −2 und +2 und M − b zwischen −2 und +22. Beim ersten Anlauf kennt die Firmware noch keine E-Richtung. Die erste Buchung bei 121.423.571 wartet bis zur zweiten bei 122.511.531. Nach 1.087.960 Takten Haltezeit kommen 5.384 Takte bis zum ersten E-Puls hinzu. Insgesamt sind das **68,334 ms**. Die 5.384 Takte sind zugleich der längste gemessene Abstand vom Beginn einer ununterbrochen bedienbaren Forderung bis zum nächsten Puls. Die längste später zurückgenommene Forderung bleibt 25.260 Takte offen.

| Pause | Pulse vor / zurück | Zurückgenommene Forderungen | DIR-Wechsel nach erster Ausrichtung | Längster später gehaltener Einzelschritt | Größtes späteres Alter bei Einlösung |
|---|---:|---:|---:|---:|---:|
| 0 ms | 903 / 7 | 18 | 1 | 32.834 | 35.998 |
| 200 ms | 903 / 7 | 19 | 1 | 32.765 | 35.932 |
| 275 ms | 916 / 20 | 23 | 5 | 36.157 | 39.293 |
| 500 ms | 911 / 15 | 22 | 3 | 32.868 | 36.048 |

Vom ersten offenen Sollschritt bis zum ersten E-Puls zählt der Prüfer **353 steigende X-Flanken**. Bei 152,38 Schritten/mm entspricht das rund 2,32 mm Weg auf der langen Anfahrt. Spätere eingelöste Forderungen überspannen höchstens sechs X-Flanken bei 0 und 200 ms, sieben bei 275 und 500 ms. Bei den zurückgenommenen Forderungen sind es in allen vier Fällen höchstens sieben. Gezählt wird der gesamte Weg, auch bei einer Richtungsumkehr.

## Zurück bis zum Timer und zum wartenden M400

Der [Beobachter](solo_e_watch.py) protokolliert ab der Übergabe an den V2-Sender ausgewählte Register- und SRAM-Schreibzugriffe sowie die Eintritte in Vorhaltänderung, Timerstart und Entleerung. Entfernt man dieses Zusatzprotokoll, stimmen alle ursprünglichen Felder der vier JSON-Spuren mit den bisherigen Läufen überein.

Die [Auswertung](solo_e_check.py) berechnet die 896 Basisbuchungen aus den absoluten Zielen und dem Rundungsrest. Bei n X-Schritten und e E-Schritten der Linie liegt Buchung j vor X-Index ⌊jn/e⌋ desselben Timer1-Aufrufs, mit j ab null. Für den Vorhalt sind die protokollierten Argumente Eingaben. Aus Buchungen, Vorhalt, Aufrufzeiten und Timer0-Phase rekonstruiert die Auswertung die signierten Schreibzugriffe, die Startversuche, OCR0A, Flaglöschungen und Interruptmaske sowie DIR und STEP. Ein altes Vergleichsziel im Abstand null oder eins bleibt erhalten. Der Abgleich erfasst auch Aufrufe ohne Puls und die Rückschreibung von p vier Takte nach dem Anstieg. Jeder STEP-Hochpegel dauert 31 Takte.

| Pause | COMPA | Starts / altes Ziel behalten | Max. Flag bis Rückkehr | Min. Pulsabstand | Min. DIR bis Anstieg |
|---|---:|---:|---:|---:|---:|
| 0 ms | 1.816 | 904 / 5 | 663 | 2.553 | 2.809 |
| 200 ms | 1.815 | 903 / 4 | 653 | 2.555 | 2.808 |
| 275 ms | 1.866 | 924 / 8 | 661 | 2.559 | 2.808 |
| 500 ms | 1.846 | 916 / 4 | 653 | 2.557 | 2.807 |

M400 läuft bereits, wenn N270 seinen Platz 611 Takte nach der letzten X-Flanke freigibt. Im ersten Lauf ist die Bilanz bei Eintritt in `drain()` ausgeglichen, die abschließende Wartezeit von COMPA läuft noch. In den übrigen Fahrten ist noch ein Rückpuls in der bereits eingestellten Richtung offen. Erst der zweite Eintritt sieht null. Die Spalte „Letztes E“ bezieht sich auf den **ersten** Eintritt. Ein negativer Wert bedeutet eine frühere Flanke.

| Pause | Freigabe bis erster Eintritt | p bei Eintritt(en) | Letztes E relativ zum Eintritt | Letztes E bis M114 | Letzte COMPA-Rückkehr bis M114 |
|---|---:|---|---:|---:|---:|
| 0 ms | 4.422 | 0 | −1.517 | 17.944 | 15.353 |
| 200 ms | 2.091 | −1, 0 | +815 | 20.597 | 18.006 |
| 275 ms | 2.552 | −1, 0 | +414 | 20.580 | 17.959 |
| 500 ms | 1.698 | −1, 0 | +1.239 | 20.525 | 17.933 |

## Bedingte Rechnung ohne die beobachteten COMPA-Zeitpunkte

Fest bleiben jeweils die **genauen** Zeiten und Werte der Zieländerungen einschließlich Vorhalt und der erste Entleerungszeitpunkt. Für die Bedienung gelten die [Voraussetzungen aus #2995](solo_booking.md) einschließlich ununterbrochenem Besitz des Ausgangs, I = 36, Advance und IRQ-Annahmen. Ab einer bedienbaren Forderung gelten F = 19.585 bis zum ersten Puls, danach B = 6.666 je Folgepuls bei fortgesetztem Bedarf in derselben Richtung. Ein einzelner Schritt entgegen der bekannten oder bei noch unbekannter Richtung darf bis zur Entleerung liegen bleiben. Eine neue Änderung des Dienstplans kann auch die Vorhaltfolge oder die Entleerungszeit ändern. Solche Rückwirkungen sind hier außerhalb der Rechnung.

Für ein Zeitfenster der Länge d zählt `C(d) = max(0, ceil((d−F)/B))` die bei durchgehendem Bedarf garantierten Pulse strikt vor dem Ende. Sei Gᵢ der Zielwert nach Änderung i zum Zeitpunkt tᵢ, vor der ersten Änderung null. Bleibt s·p bis i durchgehend mindestens zwei, so war es vor dem auslösenden Ereignis j höchstens eins. Ein Puls kann diesen Abschnitt nur verkürzen. Damit gilt für beide Richtungen

```text
s·pᵢ ≤ max(1, max über j ≤ i von [1 + s·(Gᵢ − Gⱼ₋₁) − C(tᵢ − tⱼ)])
```

Der Prüfer vergleicht eine laufende Maximumbildung mit der direkten Fensterrechnung. Das ergibt zunächst −3 ≤ p ≤ +4. Als zweite Eingrenzung führt er ab (p, Richtung) = (0, unbekannt) eine Menge möglicher Paare mit. Eine Änderung verschiebt p um die Zieldifferenz. Bis zur nächsten Änderung bleibt null oder ein gehaltener Einzelschritt unverändert. Sonst sind mindestens min(|p|, C(d)) Pulse fällig. Zugelassen werden alle Anzahlen bis |p| unter Beachtung von 36 Timer-Ticks Mindestabstand und 40 Ticks nach DIR bei 64 CPU-Takten je Tick. Bei null Pulsen wird auch eine bereits gewechselte Richtung berücksichtigt, sofern der Wechsel erlaubt war. Nach einem Puls liegt die Richtung fest. Der Schnitt mit den Fenstergrenzen muss in jedem Schritt auch das ausgeführte Paar enthalten.

Für eine offene Schwelle v prüft die Rechnung an jeder Zieländerung, ob sie zurückgenommen wurde oder alle verbleibenden Zustände sie erreicht haben. Bei konstantem Ziel ohne möglichen gehaltenen Einzelschritt reichen F + (r−1)B, wobei r die größte noch fehlende Schrittzahl bis v ist. Auch über mehrere Änderungen hinweg gilt diese Frist ab einem durchgehenden Abschnitt mit s·G > v und der beim Öffnen maximal möglichen Schrittzahl. Solange die Schwelle offen bleibt, können alle Pulse nur auf sie zulaufen und bei s·G > v sind wenigstens zwei Schritte offen. Als letzte Grenze dient die Entleerung. L ist zuvor bereits null, danach kommt keine neue Buchung.

| Pause | p beim ersten Eintritt, bedingt | Bedingte Höchstdauer bis Einlösung oder Rücknahme ab der zweiten Buchung |
|---|---:|---:|
| 0 ms | −2 bis 0 | 69.808 |
| 200 ms | −2 bis −1 | 69.808 |
| 275 ms | −2 bis 0 | 93.236 |
| 500 ms | −2 bis −1 | 91.376 |

Über alle vier festgehaltenen Folgen liegen p zwischen −2 und +4 und M − b zwischen −2 und +22. Für die allererste Forderung reichen 1.107.545 Takte. Hält man zusätzlich die X-Zeitpunkte fest, fallen bis zur jeweiligen Frist höchstens 360 X-Anstiege bei der ersten und 28 bei jeder späteren Forderung an. Ab dem ersten Eintritt in `drain()` reichen bei maximal zwei offenen Schritten 18.530 + 6.666 = **25.196 Takte** bis zum letzten E-Puls, sofern er noch aussteht. Diese Grenzen betreffen ausschließlich die beschriebenen Folgen. Offen bleiben insbesondere eine allgemeine Frist ab Hostsendung, anderer Nachschub, andere Eintrittsphasen und der Nachweis an Hardware.

## Wiederholung

Die [vier Pausenspuren](solo_endpoint_print.md#sendepause-vor-n238), die Binärreferenz und die dort angegebenen Eingaben weiterverwenden. Für [booking.json](solo_booking.md) bezeichnet `CURRENT` den Quellstand zu #2995 und `ARDUINO` das vollständige Archiv dieses Builds. Die zusätzlichen Spuren jeweils auf neuen Pfaden schreiben. Getestet mit PyPy 3.11 und CPython 3.12 mit aktiven Assertions.

```sh
set -eu
LC_ALL=C python3 -B "$R/solo_booking.py" "$CURRENT" "$ARDUINO" > "$out/booking.json"
for ms in 0 200 275 500
do
    pypy3 -B "$R/solo_e_watch.py" "$ms" "$FW" "$NEW" "$BOOT" "$OBJDUMP" "$out/app" "$ARDUINO" "$out/watch-$ms.json"
done
python3 -B "$R/solo_e_check.py" "$out/booking.json" "$out/binary.json" \
    "$out/pause-0.json" "$out/pause-200.json" "$out/pause-275.json" "$out/pause-500.json" \
    "$out/watch-0.json" "$out/watch-200.json" "$out/watch-275.json" "$out/watch-500.json" > "$out/e-levels.json"
```

Zwölf Einzeländerungen an Buchung, Vorhalt, Ausgabe, Timer, DIR, Entleerung, ECMP, Vergleichszeit oder Startargument in der 500-ms-Spur müssen auch ohne den Abgleich mit der alten Spur scheitern.
