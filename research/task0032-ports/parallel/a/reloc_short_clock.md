# X44, V2 · Temperatur, Watchdog und Empfang ab G28

[Die vier V2-Aufträge](reloc_short.md) liefen auf dem nativen
Programm #1443 mit zusätzlichen Beobachtern ab Reset. Die bisherigen
Aufzeichnungen bleiben je Fahrt vollständig bytegleich. Die folgenden
Zusatzwerte stammen aus diesem Modell mit Hotend und inaktivem Bett.
Einheit CPU-Takte bei 16 MHz, sofern nicht anders angegeben.

| Pause vor N238 | Temperaturticks | Davon positiv | Kleinste Reserve Timer3 | Fallende PA7-Flanken | Größter Abstand der RX-Öffnungen | Erste UDR-Lesung spätestens nach |
|---:|---:|---:|---:|---:|---:|---:|
| 0 ms | 88 | 23 | 1.517.642 | 277 | 1.038 | 1.070 |
| 200 ms | 89 | 23 | 1.517.642 | 279 | 1.038 | 1.070 |
| 275 ms | 89 | 24 | 1.495.367 | 280 | 1.041 | 1.073 |
| 500 ms | 91 | 26 | 1.517.642 | 287 | 1.098 | 1.130 |

## Gemeinsame Zeitachse

* Der [Prüfer](reloc_short_clock_check.py) ordnet jedem 391. COMPB
  die beiden regulären Schreibzugriffe auf TIMSK3 und die folgende
  Erneuerung von OCR5A zu. Pro Fahrt gibt es 65 kalte Durchgänge
  und eine eigene Abschaltung nach N273. Bei 200 ms kommt danach
  ein periodischer Nulldurchgang. Insgesamt 357 Durchgänge mit
  96 positiven Hotend-Freigaben. Der zweite Schreibzugriff endet
  spätestens 161.667 nach Tickflag, der positive erste bis 124.089.
* Für die [Altersrechnung](reloc_age.md) zählt die letzte vollständige
  Veröffentlichung am Ende des meldenden COMPB. Sie ist neuer als
  die zuvor verbrauchte und kann durch eine spätere nur jünger werden.
  Das Alter beim Maskenschreiben beträgt höchstens 2.436 von 6.250
  Timer3-Schritten ab der älteren Chargengrenze und 31 von 100 ms
  ab Veröffentlichung. Seit dem frühestmöglichen vorigen Lesen
  vergehen höchstens 109 von 150 ms. Die Reserve in der Tabelle
  reicht bis zur nächsten Freigabe bzw. zum letzten LOW auf X4
  und enthält den Abzug von vier Timer3-Schritten.
* Timer5 startet bei 10.339.265 vor dem ersten COMPB bei 10.345.984.
  Vom ersten Tickflag bis OCR5A vergehen 16.033, über alle Durchgänge
  höchstens 165.773. Jede wirksame Erneuerung entspricht der Probe
  22 Takte zuvor plus 12.500 Zählschritten modulo 65.536. Kleinster
  Abstand zur Vier-Schritt-Grenze 1.457.779, einschließlich Spurende.
  Mit [1.024 Nachlauf bis WDR](reloc_progress.md#vergleich-nachprüfung-und-wdr)
  bleiben die Abstände bis zum nächsten WDR ab der vorigen Probe
  oder dem Start unter 1.742.022. Kein Timer5-Vergleich.
* Der [Beobachter](reloc_short_clock.py) erfasst Änderungen von
  PORTA.7 im Modell. Auf das anfängliche HIGH folgen LOW in B₆₂
  und HIGH in B₁₂₅, dann jeweils wieder nach 125 COMPB. Höchstens
  512.196 zwischen fallenden Flanken einschließlich beider Randstücke.
  Die Rücklesung des Ausgangs ist eine Modellannahme. Der Prüfer
  verwirft pro Fahrt je eine vertauschte Flanke, ein falsches
  Timer5-Ziel, einen geänderten Heiztermin und eine falsche
  Häufigkeit im RX-Abstandsprotokoll.

## Verkürzung der Pause

Ab 11.257.959 bis zur letzten offenen Stelle vor Spurende liegen
höchstens 661 Takte zwischen global offenen Befehlsgrenzen.
OCR0B wird spätestens 667 nach dem Flag geschrieben. Vom Timer0-
Überlauf bis einschließlich RETI vergehen höchstens 973 von 16.384.
[Für RX](../../joint/solo_focus_admit_check.py) entfallen Stellen mit
Auswahl der Vektoren 17, 21, 22 und 23. Ein Byteende direkt nach
einer verbleibenden Öffnung wartet höchstens deren Abstand minus
eins. Bis UDR folgen 33 weitere Takte.

Die letzte RX-Rückkehr von N237 ist bei 143.577.245. Die Antwort
zu N233 lässt den Beginn des Rahmens N238 ab 143.644.506 zu. Der
Empfänger ist frei. Wie bei [N45](reloc_cruise.md) gelten gleiche
Timerphasen und fehlerfreie Zeichen. Die Annahme exklusiver
USART-Zugriffe durch den Treiber bleibt erforderlich. Die Aufzeichnung
prüft RXEN und RXCIE an den offenen Stellen. Auf der unveränderten
Vorgeschichte der
500-ms-Fahrt gilt die letzte Tabellenzeile für **alle 8.000.001
ersten Byteenden** von 143.645.146 bis 151.645.146 einschließlich.
Damit wird das erste Byte vor dem frühesten dritten gelesen.
Die kürzeren Aufzeichnungen erlauben engere Grenzen auf Teilintervallen.
Die Positionen sind eine Intervallrechnung, keine getrennten Fahrten.

Ab der veränderten Auswahl können sich weitere Interrupts verschieben.
Die [Grenzen für ganze Rahmen](reloc_slack.md) und die
[gemeinsame RX-Frist](reloc_stream.md) betreffen andere Fragen.
Die übrige Arbeit und die neuen Timerlagen sind für eine geänderte
Folge gesondert zu begrenzen. Keine Messung am Gerät.

## Wiederholung

Eingaben wie bei [den kurzen V2-Läufen](reloc_short.md#wiederholung).
`V2` ist der Pilotordner der drei V2-Fahrten. Die beiden nativen
Vergleichsordner enthalten 0/200 bzw. 275/500 ms, `CLOCK` ist
ein neuer Pfad. Linux, PyPy 3.11 und CPython 3.12 mit aktiven
Assertions. Die beiden Archive entsprechen dem [gewählten Paar](reloc_pair.md).

```bash
export PYTHONPATH="$A:$C:$PORTS"
pypy3 -B "$A/reloc_short_clock.py" "$BASE" "$Z/2992.zip" "$Z/1436.zip" "$DUMP" "$Z/3000.zip" \
  "$PILOT" "$V2" "$CLOCK" 64cd6eefc3847c3d96bcda732c37d0db136f45ec \
  78a96fe7ba4edc5f2908aedf3a4604f1ad2c786110e41f0b335129613b82c16c \
  256ec42e4d358db4c5e7ee6a87befb66596ba690b268efa5d7d87ff9ac78aabb \
  "$Z/3007.zip" "$Z/1443.zip"
python3 -B "$A/reloc_short_clock_check.py" "$SHORT_NATIVE" "$V2_NATIVE" "$CLOCK"
```

SHA-256 über die vier binären SHA-256 der zusätzlichen Aufzeichnungen
in Tabellenreihenfolge
`4f605300c3836869aba903436864ab9548e6444b76d34620403f72f6c5076d9e`.
