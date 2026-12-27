# RF2000 Solo · Wartezeit vor der Bewegungsplanung

**Die Wartezeit auf einen freien Platz ist messbar. Ihr Abzug ergibt jedoch keine verlässliche Schätzung der Ankunftsrate.** Bei N177 treffen die Bewegungen auf der Leitung mit 4.006 X-Schritten/s ein. Nach Abzug der Wartezeit ergibt das Messfenster 6.903 Schritte/s.

## Wo das Warten beginnt

Der [Beobachter](solo_wait_run.py) verwendet das unveränderte RF2000-X44-Programm aus #2995, einen V2-Sender mit fünf offenen Befehlen und die [vier bekannten Verläufe](solo_rate.md#wiederholung). Jeder Lauf enthält nach dem Kaltstart 256 G1 bei F5880 sowie M400, M114 und M104. Der Sender pausiert gegebenenfalls vor N238. Alle Adressen sind Byteadressen dieses Programms.

1. Das letzte Byte schließt das Paket auf der Leitung ab. Erst der Schreibzugriff bei `0x1029c` erhöht den Füllstand der Befehlswarteschlange. Im Ablaufprotokoll steht bei Schreibzugriffen die anschließende Adresse `0x102a0`. Bei allen 259 binären Befehlen jeder Fahrt steigt der Stand von null auf eins.
2. Nach dem Eintritt in `executeGCode` prüft die Firmware unter anderem die Zahlenwerte. Bei `0x344ae` ruft sie `PrintLine::waitForFreeLine` auf. Erst der Lesezugriff bei `0x22212` entscheidet, ob alle 40 Bewegungsplätze belegt sind. Das Ergebnis in r24 kann sich vom aktuellen Speicherwert unterscheiden, falls zwischen Lesen und Vergleich ein Interrupt eintritt.
3. Bei vollem Puffer stößt `0x2221e` den periodischen Dienst an. Die Wartezeit reicht vom ersten Lesen mit 40 Plätzen bis zum ersten erneuten Lesen mit weniger als 40. Der tatsächliche Abbau auf 39 liegt dazwischen. Die verbleibende Zeit bis zum erneuten Lesen enthält unter anderem laufende Interrupts und die Arbeit des periodischen Dienstes. Ohne volles Lesen beträgt die Wartezeit null. Die normalen 32 eigenen Takte bis zum ersten Lesen und elf vom letzten Lesen bis zur Rückkehr zählen separat.
4. Vor `prepareCheckedMove` laufen weitere Prüfungen und die Geometrieberechnung. Erst nach der Übergangsplanung liest `recordSupply` bei `0x2308e` die Belegung noch einmal. Für zulässige Messungen folgt bei `0x232b4` der Aufruf von `millis`. Der Filter verwendet diese Zeit vor der Veröffentlichung oder Zusammenfassung der Bewegung.

## Vier vollständige Fahrten

Die ersten vier Zahlenspalten zählen G1. Die letzten beiden summieren CPU-Takte einschließlich Unterbrechungen über alle Warteschleifen der jeweiligen Fahrt.

| Pause | Voll bei Befehlsaufruf | Tatsächlich gewartet | 39 bei Planereintritt | 39 ohne Warten | Bis zur Freigabe | Danach bis zum Lesen |
|---:|---:|---:|---:|---:|---:|---:|
| 0 ms | 95 | 91 | 117 | 26 | 2.284.461 | 782.060 |
| 200 ms | 68 | 65 | 89 | 24 | 1.816.881 | 552.526 |
| 275 ms | 68 | 65 | 89 | 24 | 1.816.881 | 552.526 |
| 500 ms | 68 | 65 | 89 | 24 | 1.816.881 | 552.526 |

N192, N229 und N231 sehen in allen Läufen beim Befehlsaufruf 40 Plätze, bei der ersten Prüfung schon 39. In der durchgehenden Fahrt gilt das auch für N262. Bei N232 vergehen 11.800 Takte bis zum freien Lesen, obwohl sich die Millisekundenanzeige nicht ändert. N198 wartet nach der ersten Freigabe noch 29.200 Takte bis zum nächsten Lesen, davon 12.467 außerhalb der Interrupts.

Der größte Abstand vom letzten Byte bis zum Eintrag in die Befehlswarteschlange liegt bei N44 mit 1.494.525 Takten. Die Bewegung muss danach auf keinen freien Platz warten. Bei 275 ms Pause warten auch N238 und N239 jeweils null Takte auf Platz. Ihre [verpassten Übergänge](solo_dual_cost.md) lassen sich daher durch Abzug einer dortigen Wartezeit nicht beheben.

## Auswirkung auf ein einzelnes Messfenster

Alle vollständigen Messfenster schließen in diesen Fahrten nach sieben Intervallen bei 213 oder 214 X-Schritten. Die folgende Rechnung hält jede gemessene Vorgeschichte und Belegung fest. Sie ersetzt ausschließlich die Dauer für den jeweils nächsten Filterschritt. Die vorhergesagten Werte werden weder für spätere Fenster noch für die Bewegungsplanung verwendet.

Bei N170 bis N177 vergehen zwischen den beiden letzten Paketbytes 854.711 Takte und zwischen den Rückgaben von `millis` für die Messung 866.244 Takte. Für die sieben neu aufgenommenen G1 entfallen 304.889 Takte auf den vollen Puffer und weitere 44.563 auf die Zeit bis zur erneuten Prüfung. Alle folgenden Raten gelten für dieselben 214 X-Schritte.

| Zeitbasis | Rate in Schritten/s |
|---|---:|
| Letzte Paketbytes auf der Leitung | 4.006 |
| Einträge in die Befehlswarteschlange | 3.922 |
| Rückgaben der Messuhr in CPU-Takten | 3.952 |
| Davon nur die Zeit bis zur Freigabe abgezogen | 6.099 |
| Davon stattdessen die gesamte Wartezeit abgezogen | 6.625 |
| Tatsächliches Messfenster von 54 ms | 3.962 |
| Messfenster abzüglich 23 ms aus den einzelnen Warteschleifen | 6.903 |

Der unveränderte Filter hält die Schätzung bei 5.405 Schritten/s. Nach dem Abzug ergäbe sich 5.592. In 56 von 144 Messfenstern tritt eine Warteschleife auf. Der Abzug der gemessenen Millisekundendifferenzen würde in 39 Fenstern den nächsten Schätzwert erhöhen und in keinem senken. Der beobachtete Sender hängt seinerseits von den Bestätigungen ab. Die niedrigere Rate auf der Leitung beschreibt den konkreten Verlauf und ist keine Obergrenze seiner möglichen Lieferleistung.

## Wiederholung

Die [Eingaben für die lokale Referenz](solo_rate.md#wiederholung) mit aktiviertem Assert und neuem Ausgabeordner verwenden. Der [Prüfer](solo_wait_check.py) verlangt die unveränderten ursprünglichen Spuren einschließlich aller 5.734 Bytes je Lauf. Er gleicht die zusätzlichen Messungen mit den realen Veröffentlichungen und Freigaben, dem Timer0-Überlaufzähler, den Filterschreibzugriffen und den Takten außerhalb der Interrupts ab. Elf gezielte Veränderungen je Lauf müssen scheitern. Die Messung gilt für diese vier Simulationen.

```sh
set -eu
pypy3 -B "$R/solo_wait_run.py" "$FW" "$NEW" "$BOOT" "$OBJDUMP" "$g/reference" "$g/wait"
python3 -B "$R/solo_wait_check.py" "$g/wait"
```
