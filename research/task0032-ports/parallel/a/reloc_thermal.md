# H2 · Empfang, Status und beide Heizfreigaben bei B33248

RF2000-X44 Solo, 02.01.2027, 64cd6eef. **Bei 222 verschiedenen
Sendestarts liegen ein empfangenes Byteende, produktiver TX-Dienst
und die neue Hotend-Veröffentlichung im selben Reglerdurchlauf.**
Die 222 Zeitlagen verteilen sich auf drei Reihenfolgen. In allen
Fällen verbraucht die Firmware genau den reservierten Zeitstempel.

## Versuchsaufbau

Aus der [Folge mit M106 S128 bei N15](reloc_seam.md) unverändert
bis 146.359.003 CPU-Takte. N57 ist beendet, Z ausgeglichen,
E = 163 und der RX-Ring leer. Der Bauteillüfter ist eingeschaltet,
der Ausgang liegt im gesamten kurzen Ausschnitt auf High. Es
gibt hier weder eine neue Lüfterflanke noch einen E-Dienst.
Keine Übertragung des Ergebnisses auf solche Kombinationen.

* Der [Sender](reloc_thermal_fan.py) variiert ausschließlich den
  noch nicht begonnenen Start S von N58. V1, fünf Plätze,
  640 Takte je Byte, Reaktion frühestens 640 Takte nach Ende
  des quittierenden LF. Keine Veränderung der Firmwareuhren.
* [232 Starts](reloc_thermal_body.py) von 146.360.320 bis
  146.508.160 im Abstand von 640. Die dichteste Überlagerung
  nach dem Abstand von Byteende und ADC-Veröffentlichung liegt
  bei 146.449.280. Danach alle 640 einzelnen Takte von
  146.448.960 bis 146.449.599. Die Mitte kommt in beiden
  Auswertungen vor und hat eine bytegleiche Spur.
* Der [Prüfer](reloc_thermal_check.py) gleicht beide Bilder,
  drei unverkleinerte Kontrollläufe, die Ränder der feinen
  Suche und den langen Referenzlauf bei S = 146.400.000 ab.
  Am Referenzpunkt tritt der Regler bei 146.509.120 ein.
  Das neue Hotend-Ergebnis folgt 610 Takte später, vor der
  Reservierung bei 146.510.117.
* Ende frühestens nach Watchdog-Rückkehr und B33248 + 2.816,
  ohne offene ISR oder ungelesenes Hardwarebyte. Alle bis
  dahin vollständig eingetroffenen Bytes sind berücksichtigt.
  Ein späterer geplanter Drahttermin ist kein gelesener Wert.

## Welche Messung wird verwendet?

Die gemeinsame Zeitspanne beginnt vor dem ersten Reglerbefehl
0x3516a und endet vor dem Watchdog-Aufruf 0x3543c. Für TX zählt
die Auswahl einer ISR, die tatsächlich UDR schreibt. Die
Reservierung wird beim Sichern des Messwerts und nochmals im
geschützten Heizdienst beobachtet. Gemessen sind Index, privater
Zeitstempel, Zustand, aktueller Zeitstempel, Millisekunden der
Veröffentlichung und die beim Verbrauch geladenen Register.

| Lage der Hotend-Veröffentlichung | Grob | Taktweise | Verschiedene gemeinsame Fenster |
|---|---:|---:|---:|
| Vor der Reservierung | 0 | 82 | 82 |
| Zwischen Reservierung und Verbrauch | 27 | 99 | 125 |
| Nach dem Verbrauch | 15 | 0 | 15 |
| **Summe** | **42** | **181** | **222** |

Im mittleren Fall bleibt der reservierte Timer3-Wert 5.638
erhalten. Die neue Messung trägt 7.174. Der Zustand wechselt
von 31 über 15 auf 7. Die neuere Messung bleibt frisch. Im
ersten und dritten Fall stimmen die beiden Werte beim Verbrauch
überein und der Zustand geht von 31 auf 5. Beim Bett bleibt
der Wert 6.150. Die 99 Startzeiten mit zwischenzeitlicher
Veröffentlichung in der feinen Suche sind zusammenhängend von
146.449.273 bis einschließlich 146.449.371.

| Ereignis in CPU-Takten | S = 146.449.371 | S = 146.449.372 |
|---|---:|---:|
| Eintritt Regler | 146.508.757 | 146.508.797 |
| CLI der Hotend-Reservierung | 146.509.246 | 146.510.106 |
| Auswahl Timer0-Überlauf | 146.509.919 | 146.509.251 |
| Auswahl COMPB | 146.509.408 | 146.509.333 |
| Veröffentlichung B33248 | 146.509.808 | 146.509.733 |
| Millisekunden der Veröffentlichung | 9.153 | 9.154 |
| Verbrauchter Timer3-Wert | 5.638 | 7.174 |
| Hotend-Freigabe | 146.521.642 | 146.521.686 |

Links beginnt die Sperre zwei Takte vor dem Überlaufflag bei
146.509.248. Beim Öffnen sind auch die Bedingungen für COMPB
erfüllt, dessen Flag bei 146.509.312 steht. COMPB geht vor.
Rechts beginnt der Überlaufdienst früher, anschließend läuft
COMPB vor der Reservierung. Die unterschiedlichen Millisekunden
passen zur tatsächlichen Reihenfolge. Die Sendestarts unterscheiden
sich um einen Takt. Der Weg bis zum Reglereintritt ist bereits
verschieden.

## Reserven und Grenzen

* 871 verschiedene Starts je Bild, 85.852 UDR-Lesezugriffe,
  95 Bytes maximale RX-Ringbelegung. 348 Gruppen mit zwei
  Byteenden bis einschließlich der jeweiligen RX-Rückkehr.
  Bei S = 146.362.240 dauert es 808 Takte bis zum ersten
  Lesen und 940 bis zur zweiten Rückkehr. Das dritte Byte
  endet 340 Takte später. Keine Dreiergruppe und kein Verlust.
  In den 222 gemeinsamen Fenstern beträgt der Spitzenwert bis
  UDR über die zugehörigen ganzen Ausschnitte 696 Takte.
* 49.038 Timer1-Auswahlen mit geprüfter Vorperiode. Mindestens
  1.596 Takte Reserve für Auswahlverzug plus 404, mindestens
  1.022 Takte zwischen vorheriger Rückkehr und nächstem Flag.
  Das letzte noch ausstehende Flag bleibt unberechnet.
* Höchstens 2.094 bzw. 1.640 Timer3-Schritte beim Verbrauch
  gegenüber 6.250. Mindestabstand zu den geschützten Zielen
  in CPU-Takten einschließlich Rest bis zum Schnitt für
  Hotend 1.540.193, Bett 1.542.363, Timer5 1.542.380.
  Bei S = 146.472.320 vergehen zwischen Aufruf und Beginn
  des OCR5A-Stores 888 Takte. Timer1 belegt 623 und RX 82.
  Es bleiben die gleichen 183 Takte eigener Arbeit wie bei
  den übrigen Starts. Der Store wirkt zwei Takte später.
* Beide Bauwege liefern gleiche Rohdaten. Dies sind Messungen
  im Modell für festgelegte Sendestarts. Für die spätere
  Bewegung, weitere UART-Phasen, Sensorfehler oder neue
  Druckprofile folgt daraus keine Freigabe.

## Wiederholung

Umgebung und zwei lange Läufe A und N wie bei der
[Nachschubprüfung](reloc_seam.md#wiederholung). Für TA und TN
jeweils einen neuen Ordner angeben.

    pypy3 -B parallel/a/reloc_thermal_fan.py "$BOOT" 2992.zip 1436.zip "$OBJDUMP" 3006.zip 3006.zip "$TA"
    pypy3 -B parallel/a/reloc_thermal_fan.py "$BOOT" 2992.zip 1436.zip "$OBJDUMP" 3006.zip 1442.zip "$TN"
    python3 -B parallel/a/reloc_thermal_check.py "$OBJDUMP" 3006.zip 1442.zip 3007.zip 1443.zip "$A" "$N" "$TA" "$TN"

18 Gegenproben verworfen. SHA-256 über initial.json, grid.jsonl
und dense.jsonl in dieser Reihenfolge
`c5ef29962838624d67d5258dece629d143dafc47374576b9ce9cc6faae14bcc0`.
