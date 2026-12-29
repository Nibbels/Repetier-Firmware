# X44 · Welche ebene Fahrt ist bis zur ersten Empfangslücke abgedeckt?

**Bei fortgesetzter ebener Fahrt mit E-Reserve und freier Timer3-Probe
bleibt im geprüften Modell kein Adresspaar offen.** Die Rechnung gilt
auch für spätere TX desselben alten Timer1 und für einen gesetzten
TX-Marker. Sie verlangt keine zusätzliche Frist für den nächsten Timer1
oder COMPA. Sie endet an der ersten Empfangslücke.

[Der Prüfer](plane.py) rechnet mit dem Arduino-Bild #2995, TX bis 84
und den [bisherigen Bedingungen](../solo_tx_print.md). Das erste Byte
endet während eines verschachtelten TX ohne älteren RX-Rückstand.
Es gelten 640 Takte je Byte, die geprüfte E-Uhr mit I = 36, keine
erneute Freigabe und 10.196 von 16.384 gemeinsamen Phasen. Der erste
COMPB und der erste Überlauf von Timer0 setzen ihre Flags frühestens
bei 1.532. Die weiteren [Betriebsbedingungen](../solo_tx_axes.md) und
[Timerabstände](../solo_tx_spacing.md) bleiben erhalten.

| Zusätzliche Bedingung | Breit offen | Fortgesetzte Fahrt offen | Paare × Phasen offen bei fortgesetzter Fahrt |
|---|---:|---:|---:|
| Keine | 315 | 251 | 1.991.751 |
| Ebene Fahrt | 50 | 22 | 204.337 |
| Ebene Fahrt und E-Reserve | 26 | 9 | 91.764 |
| Ebene Fahrt und freie Timer3-Probe | 39 | 11 | 91.784 |
| Alle drei Bedingungen | 17 | 0 | 0 |

Die Tabelle umfasst den [Nachlauf zur Queue-Rückgabe](timer_retire.md).
Er entfernt in jeder breiten Zeile zwei Paare. Die [gemeinsamen
Zeitgrenzen](ages.md) bleiben dabei gleich.

## Was die drei Bedingungen bedeuten

1. **Ebene Fahrt.** Geprüft werden nur erreichte Tests im alten Timer1.
   Der Aufwärmzweig bei `0x31456` entfällt. Bei der Übernahme ist die
   Queue weiter belegt und QueueTask null. Das [Sperrbit](faultflags.md)
   bleibt unter den dort genannten Besitz- und Speicherbedingungen in
   allen 40 Einträgen gelöscht. Z-Ziel und ausgeführte Korrektur sind
   bei den Vergleichen ab `0xec4c` und `0x30f86` gleich. Die Differenz
   null führt über `0xec86` am Warten vorbei. Am Test `0x2d246` ist
   Bit 6 gelöscht, sodass [beide nominalen Z-Wiederholungen](../solo_tx_dms_zstage.md)
   entfallen. Ein leeres Ende nach der Rückgabe bleibt zulässig.
2. **E-Reserve.** Kein Aufschub über `0x2dcd4`. Bei aktivem Advance
   reicht vor jeder relevanten Buchung −32.765 ≤ p − l ≤ 16.382 ohne
   Überlauf, mit offenem Auftrag p und Vorhalt l. Die
   [zwei endlichen Druckfolgen](../solo_e_reserve.md) erfüllen diese
   einzelne Teilbedingung unter den dort genannten Profilen.
3. **Freie Timer3-Probe.** Nur an den beiden Heizstellen `0xe436`
   und `0xe438` bleiben im erreichten Vordergrundaufruf die
   [beiden Überlauftests](../solo_tx_heater.md) frei. Der erste
   Auswahlpunkt ab CLI liegt spätestens bei 392 eigenen Takten.
   Die Synchronisierung in COMPB bleibt erlaubt.

Der Prüfer bestimmt die [Rückwege](../solo_tx_slots.md) aus dem
Aufrufgraphen und entfernt frühere gemeinsame Zeitabschläge, bevor er
die neuen Rückwege einsetzt. Bei E-Reserve dürfen genau die Paare
der beiden Buchungsstellen wegfallen. Die freie Probe darf nur die
zwei Heizstellen verändern. Die zwölf [Fehlerpaare](faults.md) sind
bereits in der ersten Stufe der ebenen Fahrt abgedeckt.

## Timer3 bei Auswahl von TX

Für die neun Paare der fortgesetzten ebenen Fahrt mit E-Reserve
genügen **TOV3 gelöscht und TCNT3 höchstens 65.531 bei TX-Auswahl**,
Timer3 im normalen Betrieb mit Teiler 256 und ohne fremde Zugriffe.
[Die Rechnung](window.py) verfolgt alle erreichten Wege ab CLI bis
einschließlich der zweiten Probe bei `0xde66`. Wenn die erste frei
ist, kosten sie höchstens 179 Takte. Ist auch die zweite frei, endet
die Probe ohne Wiederholung. Der Fehleraufruf bei `0xe450` führt
direkt zur Wiederherstellung von SREG.

Der alte Timer1 hat vor RETI höchstens eine Auswahl. Liegt im
Vordergrund noch das IN vor CLI, hat er keine. Bei [Restzeit null](../solo_tx_timer_compare.md)
gilt ein Abstand von mindestens 13 Takten ab RETI. Ein schon nach IN
ausgewählter Timer1 hat deshalb positive Restzeit. Er erreicht alle
sieben Öffnungen vor der Rückkehr zur CLI. Der Prüfer vergleicht
diesen Fall getrennt mit beiden Heizpreisen. Beide geben ab IN dieselbe
Reihe von 205 bis 228 Takten. Die 179 Takte betreffen ausschließlich
eine innerhalb des RX-Fensters erreichte Probe.

Nach einem anderen eingeschobenen Dienst folgt CLI.
Einziger Zusatz ist daher höchstens ein Dienst von 233 Takten.
COMPB und Überlauf von Timer0 liegen außerhalb dieses Fensters.
Der längste Weg hat 84 + 286 + 233 + 179 = 782 Takte. Selbst bei
einem ersten Zählschritt nach einem Takt kommt der Überlauf erst ab
4 × 256 + 1 = 1.025. Der Prüfer testet alle 256 Teilerphasen.

Der Zählerstand zur Laufzeit ist damit noch nicht belegt. Alternativ
genügt für diese neun Paare bei beliebiger zugelassener Timer3-Probe
COMPA frühestens bei 1.088 oder Timer1 frühestens bei 1.122 Takten
ab TX. Auch beide ab 886 Takten reichen. Für die anderen Phasen,
erneute Freigaben und spätere Empfangsfolgen gelten eigene Grenzen.
