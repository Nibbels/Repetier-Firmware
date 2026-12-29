# Solo X44 · E-Uhr beim Bewegungsfehler

[Der Prüfer](solo_auto_faultclock.py) schließt im breiten Modell des
Arduino-Bildes #2995 **13 weitere Paare** bei TX bis 84 oder 74. Die
Tabelle vergleicht die verbleibenden Kombinationen aus Paar und Phase
mit der Rechnung nach den [gemeinsamen Abschaltungen](solo_auto_fault.md)
bei sofort möglichem COMPA. Sie gilt ohne zusätzliche Z-Bedingung.

| Vordergrund | Paare zusätzlich abgedeckt | Kombinationen bei TX bis 84 | Kombinationen bei TX bis 74 |
|---|---:|---:|---:|
| PUSH bei `0x246cc` | 2 | 848 | 768 |
| IN bei `0x246ce` | 7 | 41.596 | 41.476 |
| CLI bei `0x246d0` | 4 | 40.784 | 40.784 |

Bei einer [Z-Schwelle ab 15](solo_auto_zlimit.md) sind es dieselben
13 Paare. Die Differenz beim IN fällt für beide TX-Grenzen um 28
Kombinationen kleiner aus. Bei COMPA ab 1.450 oder 2.531 und im Modell
der fortgesetzten Fahrt ändern sich die Endergebnisse nicht.

## Zwei Aufrufer verlangen eine Pause

Der Vordergrundgraph enthält genau drei Aufrufe von
`Printer::latchMotionFault()` bei `0x246cc`. Bis einschließlich des
anschließenden IN gibt es keinen anderen Einsprung.

* Beim Parken führt der Vergleich bei `0x1c832` nur mit Pausenphase 5 zur
  Berechnung der Achsschritte. Ein Fehlschlag führt über `0x1c866` zum
  Bewegungsfehler. Auch nach mehreren Achsenberechnungen gilt derselbe
  Phasenausschluss. Die Ergebnisse liegen im lokalen Stackrahmen.
* Beim Rückzug verlangt `0x1c9da` eine erfolgreiche Rückkehr aus
  `finishExtrusion(3)`. Bei einer abweichenden Phase geht `0x13ac0`
  über `0x13ac2` nach `0x13ae4`. Beide dortigen Rückwege liefern null.
  Nach jedem weiteren Bedienaufruf prüft die Schleife die Phase erneut.
  In der letzten erfolgreichen Runde ab `0x13abc` und bis `0x1ca02`
  löscht kein beteiligter Vordergrundaufruf die Phase.

Damit war die Pausenphase bei einer Unterbrechung auf PUSH, IN oder
CLI in beiden Fällen ungleich null. Ein anderer Interrupt kann eine
Pause anfordern, aber die Phase nicht auf null setzen. Die [bereits
geprüften Rückkehrwege](solo_tx_fg_state.md) verlangen dagegen Phase
null bei `0xe8ba` oder `0xecf0`. Der Prüfer verwendet nur die dort
bestätigte Menge `CHECKED`. Bei sieben Auswahlen vor RETI greift
weiterhin die frühere Rechnung. Die Timerstellen `0xe7f4` und
`0xe7f6` bleiben ausdrücklich ausgenommen.

## Dritter Aufrufer bei Intervall null

In `Extruder::applyCurrentSettings()` vergleicht die gesperrte Folge ab
`0xa95a` das 32-Bit-Intervall mit r12 bis r15. Bei Gleichheit bleibt das
Intervall unverändert. Bei Ungleichheit schreibt die Firmware alle vier
Bytes und ruft vor der Wiederherstellung von SREG zwingend
`resetClock()` auf. Die Unterprogramme lassen r12 bis r15 unverändert.
Zum Fehleraufruf bei `0xa9c8` führt der zweite Vergleich nur für den
Wert null. Dann steht in `0x0a3a…0x0a3d` ebenfalls null.

An jeder abgeschlossenen Übergabe gilt für Intervall null, dass Bit 1
von TIMSK0 aus ist. Das folgt durch Induktion über die Schreibstellen.

1. Bei der Initialisierung löscht `0x359e0` TIMSK0. `0x35aa8` schreibt
   eins. Die weiteren Zugriffe löschen Bit 1 oder setzen unter CLI
   lediglich Bit 2.
2. Die einzige Änderung des Intervalls beginnt bei `0xa976`. Der
   Rückweg aus `resetClock()` führt über `0x1ec6e` und löscht Bit 1.
   Bei unverändertem Intervall bleibt die frühere Eigenschaft erhalten.
3. Nur `0x2ee72` kann Bit 1 einschalten. Dazu muss die ODER-Verknüpfung
   aller vier Intervallbytes bei `0x2edd2` ungleich null sein. Andernfalls
   geht `0x2edd4` zur Rückkehr. Das gilt auch für Aufrufe aus Timer1.
   Der Prüfer erfasst alle direkten TIMSK0-Schreibstellen und die
   indirekten Schreiber der acht Interruptvektoren.

Ein bereits gesetztes Vergleichsflag genügt bei gesperrtem OCIE0A nicht
zur Auswahl von COMPA. Ein tatsächlicher COMPA mit
[festem Intervall 36](solo_tx_prices.md) und der hier geprüfte Zustand
mit Intervall null schließen sich aus. Die Rechnung benötigt auf diesem
Weg weder die 233 Takte des Pulswegs noch den autonomen Folgeabstand
für Intervall 36. Sie schließt bereits die erste E-Auswahl aus. Für
die übrigen Paare bleiben die bisherigen Voraussetzungen bestehen.

## Prüfung und Grenze

`check_graph` kontrolliert die Eintrittskanten und verwirft elf
veränderte Operanden. `refine(case)` lässt die Zeitkosten der alten
und neuen regulären Timer1 unverändert und setzt COMPA für diese Fälle
frühestens bei 2.531 an. Die [gemeinsame Rechnung](solo_auto_frontier.py)
prüft sowohl die möglichen Anfänge der Dienstfolgen als auch alle 210
Reihenfolgen. Der Schnitt mit den bisherigen Phasenmasken verhindert
eine doppelte Anrechnung.

`0xec26 × 0x246d0` bleibt offen. Schon die Summe aus 84 Takten für TX,
625 bis zur alten Rückkehr, 589 im Vordergrund und 33 bis zur UDR-Lesung
ergibt 1.331 Takte bei einer Grenze von 1.280. Das ist eine obere
Schranke. Ob diese Zeiten gemeinsam eintreten können, bleibt offen.
Es gelten die bisherigen Bedingungen für die erste Empfangsfolge,
gültige Objekte und Stackrahmen, Registererhalt, Timerbesitz und keine
erneute E-Freigabe durch den Vordergrund. `releaseProof=False`.
