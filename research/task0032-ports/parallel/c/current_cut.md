# Bis wann kann die Fortsetzung den Planer überhaupt noch erreichen?

Für den späten Abschnitt auf f37aed6b gibt es eine einseitige
Aussage für **alle** Starts im angegebenen Modell. S ist das
erste Startbit von N58. I ist die Auswahl des Dienstes, der N55
entnimmt. F ist die bereits gesetzte Fälligkeit dieses Dienstes.
Alle Zeiten ab Reset bei 16 MHz. Die [letzte Paarentscheidung](current_guard.md)
verlangt eine zweite erfolgreiche Prüfung vor I. Hier wird eine
notwendige, frühere Bedingung betrachtet.

| Vor ACK59 veröffentlichte Zwischenbytes nach ACK58 | Mindestzahl UDR-Schreibzugriffe ab ACK58 | Dafür mindestens gesendete Bytes | Kein Anschluss ab S einschließlich |
|---|---:|---:|---:|
| Unbekannt, nur RX betrachtet | 0 | 0 | 144.097.357 |
| 66, Temperaturbericht | 17 | 15 | 144.097.357 |
| 84, zusätzlich busy | 35 | 33 | **144.086.209** |

Die Tabelle behauptet keinen Anschluss beim Takt davor. Sie erlaubt
auch keine Übertragung auf andere Anfangszustände. Insbesondere gibt
es zwischen diesen Schranken und den früheren konkreten Ausfällen
ein Fenster, das CPU- und Planerarbeit weiter einschränken kann.

## Unveränderter Anfang und Reihenfolge

Die [späte Spur](current.md#späte-sendung-während-der-letzten-bewegung)
enthält den vorletzten Y-Schritt bei 144.066.632 und die Rückkehr aus
Timer1 bei 144.067.920. Für S + 640 > 144.067.920 bleibt dieser
Anfang im Modell unverändert. Erst ein Byteende kann den Empfänger
beeinflussen. Zu diesem Zeitpunkt ist bereits der nächste Vergleich
**F = 144.113.997** programmiert. Der letzte Y-Schritt und die
Entnahme von N55 erfolgen in diesem nächsten Dienst.

Es gelten folgende Bedingungen.

* Normaler Queue-Betrieb. Timer1 bleibt scharf. Kein Rücksetzen des
  Flags, keine Änderung an TOP, Zähler oder Takt vor der Auswahl.
  Im [Quellstand](https://github.com/Nibbels/Repetier-Firmware/blob/f37aed6bc53913fe7100cc0869e352e302e53b6a/Repetier/HAL.cpp)
  schreibt der reguläre Dienst am Ende den nächsten Vergleich und
  aktiviert Timer1 wieder. Kein Stopp, Endschalter- oder Sonderweg,
  der den Dienst oder die Entnahme ersetzt.
* Die [Auswahl](../../joint_start.py) lässt ab F vor diesem Timer1
  keinen neuen RX oder TX zu. Auch bei verzögerter Auswahl I bleibt
  das Flag vorrangig. Ein früher ausgewählter RX liest nur das
  vorher schon wartende Byte. Während des Timer1 können RX und TX
  laufen. Vordergrund für die Paarentscheidung gibt es erst nach
  der Entnahme wieder.

Die letzte RX-Auswahl für N59 müsste folglich **strikt vor F**
liegen. Das Ende von 7 + 19 Eingabezeichen kann frühestens bei
S + 16.640 liegen. Schon Gleichstand mit F schließt den Anschluss
aus. Diese Schranke benötigt keine Annahme zur Länge der Antwort.

## Zusätzliche Bedingung aus der Antwort

Gesunder V1-Weg mit Platz beim ersten Versuch für ACK58, sieben Bytes
je nummeriertem ok, ACK59 vor Aufruf des G1. Der Host sendet mindestens
die ersten drei Folgebytes nach N58 ohne Pause. RX bleibt aktiv und
geht TX vor. Die [Mindestzeit](credit_bound.md) bis LF58 beträgt dann
11.148 ab S. Eine Pause vor diesen drei Folgebytes erlaubt mit
[10.902](current_floor.md) noch den Ausschluss ab 144.086.455
bei 84 Zwischenbytes. Statuslänge und Reihenfolge sind gesonderte
Voraussetzungen. Ein M105 allein garantiert kein busy.

Bei 84 Zwischenbytes müssen bis zur Veröffentlichung von ACK59
7 + 84 + 7 = 98 Bytes in den TX-Ring gelangt sein. Die 63 nutzbaren
Plätze erzwingen mindestens 35 Entnahmen. Kein Verwerfen oder
Überholen, je UDRE-Dienst nur ein Schreiben nach UDR. Schon bei
der **Auswahl** für Byte 35 muss UDR wieder frei sein. Byte 34 muss
also mindestens im Schieber und Byte 33 vollständig gesendet sein.
Früheste Auswahl bei S + 11.148 + 26 × 640 = S + 27.788. Bei 66
Zwischenbytes beträgt die entsprechende Grenze nur S + 16.268.
Hier greift das letzte Eingabezeichen früher als Ausschlussgrund.

[Prüfer](current_cut.py) als Modul `parallel.c.current_cut` wie in
[current.md](current.md), Quellbaum f37aed6b und Aufnahme 145966040
als Parameter. Er prüft die Zeitbasis, ausgewählte Quellstellen und
jeweils den Gleichstand sowie einen Takt davor. Die [Paarprüfung](current_check.py)
vergleicht in jeder Spur die tatsächlich benötigte TX-Auswahl,
die letzte RX-Auswahl und das Ergebnis der Paarentscheidung.
Keine Garantie für USB-Timing oder die Ausführung auf Hardware.

## Schärfere Aussage bei regulärem Planereintritt

Mit aktiviertem I-Bit, regulärem Kontrollfluss und den zusätzlichen
RX-Voraussetzungen der [ersten Auswahl vor CLI2](current_cli.md)
lässt sich der Ausschluss bei 84 Zwischenbytes auf S ≥ 144.083.724
vorziehen. Die 66er-Grenze erfordert Platz beim ersten Versuch
der ACK59. Für die beobachtete Vorabquittung von N59 ohne
Zwischenbytes gilt diese Tabelle mit 66 bzw. 84 nicht.
