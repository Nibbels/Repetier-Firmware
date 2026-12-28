# Solo · Ein zusätzliches E-Schrittpaar an der Grenze von zehn Schritten Vorhalt

Die [vier Mischprofile mit zusätzlichem Rückpuls](solo_deep_supply.md#gegenproben-mit-gemischtem-nachschub) unterscheiden sich schon vor dem Richtungswechsel. Bei X-Schritt 4.899 in G1 160 gibt die Variante mit halbem Zuschlag einen zusätzlichen Vorwärtsschritt aus. In G1 161 fährt sie diesen Schritt zurück. Beide Programme erreichen 6.392 X-Schritte und netto 734 E-Schritte. Die Motorrichtung wird einmal initialisiert und wechselt danach elfmal.

## Alle 52 Vorschübe

Das Blockprofil wechselt alle 32 Zeilen zwischen langen und kurzen Wegen. Vor G1 162 verlängert sich die Pause um 150 ms. Die G1-Nummern zählen ab der ersten Fahrt mit zehn Millimetern Vorlauf. Die Vorgabe F ist in mm/min angegeben. Die tatsächlich erreichte Schrittrate hängt auch vom Nachschub ab.

| F im getesteten Raster | Fahrten je Programm | Rückpulse Referenz | Rückpulse halber Zuschlag |
|---|---:|---:|---:|
| 5.880, 6.000, 6.060, 6.120 | 4 | 30 | 31 |
| 6.660 bis 7.200 in Schritten von 60 | 10 | 31 | 30 |
| Übrige getestete Werte bis 9.000 | 38 | 30 | 30 |

In allen 104 Verläufen liegen die 734 Grundanforderungen bei denselben X-Zählerständen. Die geordnete Liste der E-Positionen vor Rückpulsen unterscheidet sich nur um die zusätzliche Position 574. Der Nettoweg allein würde den Unterschied verdecken.

## Warum der Vorwärtsschritt entsteht

Der Grundschritt erhöht den offenen Saldo vor der X-Flanke auf +1. Beim anschließenden Aufruf von `trackLead` beträgt der bisherige Vorhalt zehn Schritte. Da der Saldo positiv ist, gilt hier der ganzzahlige Anteil des Produkts aus Schrittrate und Faktor 152 geteilt durch 65.536. In den 90 Fahrten mit 30 Rückpulsen liegt die Schrittrate an dieser Stelle zwischen 4.283 und 4.286. In den übrigen 14 liegt sie zwischen 4.323 und 4.364.

Der [isolierte Versuch](solo_block_lead.py) ersetzt genau einmal den lokalen Geschwindigkeitswert für die Vorhaltberechnung durch einen der beiden Nachbarwerte. Jede der 104 Fahrten wird mit beiden Werten ausgeführt.

| Eingabe in Schritten/s | Produkt | Vorhalt | Erster E-Vergleich danach | Rückpulse im Auftrag |
|---|---:|---:|---|---:|
| 4.311 | 655.272 | 9 | Der abgebaute Vorhalt gleicht den Grundschritt aus. E bleibt auf 573. | 30 |
| 4.312 | 655.424 | 10 | Der Grundschritt bleibt offen. E steigt auf 574. | 31 |

Die Grenze liegt bei 655.360. In allen 208 Gegenproben stimmen die Zeitpunkte und X-Zähler der Timer1-Aufrufe während der Bewegung, alle Aufnahmen in die Warteschlange und die Grundanforderungen mit der jeweiligen Ausgangsfahrt überein. Jeweils nur der lokale Eingang und sein Produkt dürfen sich bei den aufgezeichneten Geschwindigkeiten und Faktoren im Bereich 4.876 bis 4.937 ändern. Die spätere E-Ausgabe darf darauf reagieren.

## Wartezeit vor dem ersten Rückpuls in G1 161

| Unveränderte Eingaben beider Programme | Erste bis zweite negative Anforderung | Zweite Anforderung bis DIR | DIR bis STEP |
|---|---:|---:|---:|
| 90 Fahrten ohne Zusatzpaar | 33.334 bis 33.437 | 66 bis 128 | 2.624 |
| 14 Fahrten mit Zusatzpaar | 27.846 bis 33.922 | 67 bis 127 | 2.624 |

Alle Werte in CPU-Takten des idealen Hostmodells. Beim Saldo −1 hält Advance die bisherige Richtung. Erst bei −2 ist der Richtungswechsel erlaubt. Zwischen diesen beiden Anforderungen läuft kein E-Vergleich. Die 2.624 Takte entsprechen 40 Timerintervallen und einem zusätzlichen Intervall für die Phase des Vorteilers. Die [Aufzeichnung](solo_block_edges.py) rekonstruiert jeden Vergleich aus den verbleibenden Timertakten und der Phase. Das Intervallende allein würde die Flanken zeitlich verschieben.

## Reichweite und Wiederholung

Der Test verwendet den unveränderten Quellstand `1b16d032` und das [Arduino-Artefakt #2995](https://github.com/Nibbels/Repetier-Firmware/actions/runs/52119778279) zur Quellprüfung. Alle Varianten entstehen temporär. Der Prüfer gleicht die 104 Ausgangsfälle mit der bisherigen Hostsimulation ab und verwirft acht gezielt verfälschte Verläufe pro Fahrt. Die lokalen Eingriffe dienen nur der Ursachenprüfung. 4.311 ist keine vorgeschlagene Geschwindigkeitsbegrenzung.

```sh
python3 -B "$R/solo_block_lead.py" "$CURRENT" "$ARDUINO"
```

Der ideale Timer kann den Grundschritt und die Vorhaltänderung innerhalb desselben Timer1-Aufrufs ohne dazwischenliegenden Timer0-Dienst verrechnen. Beim [AVR-Vergleich mit unterbrochenem Nachschub](solo_clock_feed.md) gelten andere Bewegungen und echte Interruptreihenfolgen im Simulator. Für die Blockprofile ist noch zu prüfen, ob der E-Dienst zwischen den beiden Buchungen laufen kann und wie sich das auf die Flanken auswirkt. Keine Änderung der Entwicklungsfirmware oder Freigabe.
