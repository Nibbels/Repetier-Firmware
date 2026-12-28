# Solo X44 · Erste Messung ab Programmstart

**Der erste Temperaturwert ist beim regulären Start von Timer0 COMPB auf #2995 bereits fertig.** Allein die beiden Warteschleifen während der Treiberinitialisierung liefern nach dem Messbeginn 159.998 CPU-Takte. Die warme Wandlung benötigt höchstens 1.792. Vor Freigabe bleiben damit mindestens 158.206 Takte. Das setzt den regulären Eintritt über die Anwendung, die [geprüfte Timer0-Initialisierung](solo_timer_carry.md), den laufenden ADC, gültige Zugriffe und unveränderte Takte voraus. Bei einem Reset beginnt die Betrachtung neu.

## Weg bis zur ersten Freigabe

Der [Prüfer](solo_adc_entry.py) wiederholt die Prüfung von Resetpfad und PWM-Start und verfolgt die Stellen im verlinkten Hauptprogramm. Er vereinigt beim Zusammenfassen der Aufrufkontexte nur Kanten. Jeder Weg zur Freigabe bei 0x3614e muss die folgenden Stationen der Reihe nach durchlaufen.

- Der Probenzähler bei 0x04cd wird bei 0x35ece auf null gesetzt. Außerhalb der Initialisierung liegen beide direkten Schreibzugriffe im B-Dienst. Der Heizrahmenzähler beginnt in der vom Startcode genullten Region.
- Der Start bei 0x35f24 schaltet den ADC mit Vorteiler 128 ein. Die Schleife wartet auf das Ende der ersten Wandlung. Die Zugriffe 0x35f30 und 0x35f34 lesen beide Bytes des verworfenen Werts. Erst die neue Anforderung bei 0x35f66 zählt. Vor COMPB gibt es keinen weiteren regulären Schreibzugriff auf ADCSRA.
- Die beiden Aufrufe bei 0x36018 und 0x36022 übergeben je 5.000. Die Routine vervierfacht den Wert auf 20.000. SBIW und BRNE brauchen je Schleife 4 × 20.000 − 1 Takte. Der übrige Initialisierungsaufwand und mögliche Unterbrechungen verlängern die Zeit. Vor Freigabe von COMPB wird das alte Flag bei 0x36146 gelöscht.

Damit beginnt die [ADC-Rechnung](solo_adc_grid.md) beim ersten B-Dienst mit Probenzähler null und fertigem Wert. Für die spätere Ausrichtung ist zusätzlich erforderlich, dass bis zum betrachteten Zeitpunkt alle Proben bereit waren oder die Zählerstände wieder zueinander passen. Die Bedingungen einer laufenden X-Fahrt gelten erst in ihrem jeweiligen Abschnitt.

## Prüfung ganzer Fahrten

Der Prüfer bestimmt aus dem verlinkten COMPB-Graphen [mindestens 153 Takte bis zur Abfrage und 72 nach der erneuten Anforderung](solo_steady_timer0.md). Für je zwei aufeinanderfolgende Dienste zieht er vom nächsten Flag plus 153 den vorherigen Rückkehrzeitpunkt abzüglich 72 und die vollen 14 × 128 Takte ab. Die Prüfung umfasst bereits die Zeit vor dem ersten G1. Der Eintrittsverzug des nächsten Dienstes ist nicht als Reserve angesetzt.

In den 23 vollständigen F5880-Referenzfahrten treten insgesamt 797.111 B-Dienste und 24.899 Veröffentlichungen auf. Die längste Zeit von Flag bis Rückkehr beträgt 867 Takte. Die kleinste Reserve über alle 797.088 benachbarten Paare beträgt **1.662 Takte**. Auch Anzahl und Lage der Veröffentlichungen, Kanalfolge, Neustarts und Lesezugriffe stimmen. Die Prüffälle verändern die erste Rückkehr auf 2.528 bzw. 2.529 Takte ab Flag. Der erste Fall lässt einen Takt übrig, der zweite wird verworfen. Ein falscher Veröffentlichungsindex und ein fehlender Neustart werden ebenfalls verworfen.

Das sind Aussagen zur zeitlichen Bereitschaft im verwendeten Modell. Sie belegen weder die Genauigkeit eines realen Sensors noch beliebige Vorgeschichten von Empfang und Bewegung.

## Wiederholung

Wie bei der [Rechnung zum Weg bis zum nächsten E-Puls](solo_block_positive.md#gegenprüfung) den sauberen Stand 1b16d032 und das Arduino-Archiv #2995 bereitstellen. Die letzten vier Verzeichnisse sind nur für die 23 Fahrten erforderlich.

```sh
python3 -B "$R/solo_adc_entry.py" "$CURRENT" "$ARDUINO" "$BLOCK_ROOT/reference" "$GAP_ROOT/reference" "$SUPPLY_ROOT/reference" "$p"
```
