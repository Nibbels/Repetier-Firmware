# N58 bei offenem Z und neuem E · Lesen und Rückkehr

**Bei 127 Startlagen steht das zweite Byte schon beim ersten
UDR-Lesen bereit. Weitere 49 Lagen erreichen dieselbe zweite
RX-Auswahl ohne leere Rückkehr.** Ausschlaggebend ist die Frage,
wann die Empfangslücke beginnen soll. Die beiden Grenzen gehören
zu verschiedenen Beobachtungspunkten.

Basis sind [As N58-Versatzrechnung](https://github.com/Nibbels/Repetier-Firmware/blob/ab23e7fe76b222171d66e0271a93d3067024d883/research/task0032-ports/parallel/a/reloc_arms.md)
auf dem nativen RF2000-X44 Solo #1442 und [der gesonderte Pilot](https://github.com/Nibbels/Repetier-Firmware/blob/ab23e7fe76b222171d66e0271a93d3067024d883/research/task0032-ports/parallel/a/reloc_burst.md).
D prüft die veröffentlichten Zeitpunkte und die [offiziellen
Bilder](x_pair.md#abschluss-auf-f37aed6b). D hat die Rohspuren
nicht selbst abgespielt. Die folgende Folgerung über den
Empfang ist unabhängig von As vollständiger Fortsetzung bis N61.

## Ein gemeinsames Auswahlfenster

Absolute CPU-Takte ab Modellstart, 16 MHz, V1-Pause vor N58 M105.
s ist das erste vollständige Byteende am AVR. Der Paketbeginn ist
s − 640. Wie in [As Intervallprüfung](https://github.com/Nibbels/Repetier-Firmware/blob/ab23e7fe76b222171d66e0271a93d3067024d883/research/task0032-ports/parallel/a/restart.py)
liegen alle Enden nach der alten offenen Stelle bei 134.770.141
bis einschließlich der nächsten bei q = 134.770.875 im selben
Auswahlfenster. As erste Gruppe endet schon bei q + 33 − 640,
weil sie nur den Zustand beim UDR-Lesen klassifiziert. Die
vorherige Lage bei 134.770.141 erreicht im Pilot bereits die
Lesung bei 134.770.174.

Erforderlich sind derselbe ungestörte Vorlauf bis zur ersten
Auswahl, fehlerfreie Bytes mit Abstand 640, freier Empfang und
zwei Ringplätze. Die Quelle sendet dieselben Daten. Es gibt keine
andere Eingabeänderung, keinen fremden Zugriff auf die UART,
keine weitere Freigabe und durchgehend denselben wachen
Interruptablauf bis zur zweiten Auswahl, soweit deren Voraussetzungen
unten hergeleitet werden. Gleichstand zählt wie im Modell als sichtbar.

| Erstes Byteende s einschließlich beider Grenzen | Anzahl | Zweites Ende s + 640 |
|---|---:|---|
| 134.770.142 bis 134.770.268 | 127 | Bis zur UDR-Lesung bei 134.770.908 |
| 134.770.269 bis 134.770.317 | 49 | Nach der Lesung, bis zur RX-Rückkehr bei 134.770.957 |
| 134.770.318 bis 134.770.319 | 2 | Nach leerer Rückkehr, bis zur nächsten Auswahl bei 134.770.959 |
| 134.770.320 bis 134.770.875 | 556 | Nach der zweiten Auswahlstelle. Der weitere Verlauf ist neu zu prüfen. |

Der [Prüfer](burst_edges.py) findet auf beiden Bildern nur bei
0x339a6 und 0x339aa die direkten Lesungen von UCSR0A und UDR0.
Der RX-Pfad prüft die Fehlerbits des vordersten Bytes. Ein zweites
gültiges Byte beeinflusst dessen Wert nicht. Bis zum RETI wird
kein RX-Zustand erneut abgefragt. Für spätere s im selben offenen
Intervall ist der erste RX-Dienst daher gleich. Ein zuvor leeres
UDR ändert auch die zwei Takte des fortgesetzten Befehls nicht.
Die Stelle für RX2 folgt aus 134.770.992 − 33. Bei Gleichstand
oder schon wartendem zweitem Byte entscheidet die gleiche Priorität.
Somit stimmen für die ersten **178** Lagen beide Auswahlen und
beide Lesezeitpunkte überein. Nach der Definition in
[next_ack](next_ack.md) gehören nur die ersten **176** Lagen zum
ersten durchgehenden Rückstand.

Das dritte Ende liegt frühestens bei 134.771.422. Ab RX2-RETI
bei 134.771.041 verbleiben mindestens **381 Takte**. Diese Lücke
genügt nicht zur Vorhersage des folgenden Timer1- oder RX-Ablaufs.
Bei der E-Freigabe um 134.770.299 lag das erste Byte in einem Teil
der neuen Gruppe noch auf der Leitung. Insbesondere wäre die
Forderung nach genau einem wartenden Byte bei dieser Freigabe
für alle 178 Lagen falsch. Die 49 zusätzlichen Fälle sind eine
Ableitung unter den genannten Bedingungen, keine weiteren
gemessenen vollständigen Druckfahrten.

## Vergleich der anderen E-Freigaben

Aus [As Prüfbedingungen für steady, fault und ack](https://github.com/Nibbels/Repetier-Firmware/blob/ab23e7fe76b222171d66e0271a93d3067024d883/research/task0032-ports/parallel/a/reloc_arms_check.py)
folgen zwei andere Zeitlagen. T bezeichnet jeweils den Schreibzugriff
zur E-Freigabe. Die Werte sind innerhalb einer Zeile verknüpft.

* **N91, steady oder fault.** Bei offenem Z und zwei E-Schritten
  im laufenden Regler endet das letzte Byte bei T − 25. Die Lesung
  bei T + 41 ist 66 Takte alt. Erst 7.534 Takte danach erfolgt
  die erste Heizfreigabe. Die Freigabe am Bett liegt noch
  545.892 Takte vor dem nächsten vollständigen Byte. Im erfassten
  Reglerabschnitt fehlt eine TX-Auswahl. Eine geänderte Prüfsumme
  führt im Fehlerprofil erst später zur Wiederholung.
* **N107, ack.** Die TX-Auswahl bei T + 14 vor 0x1a74c findet den
  Ring leer. Sie kehrt nach 61 Takten zurück. Der erste Empfang
  liegt nochmals 1.859 Takte später. Zehn Enden liegen vor der
  Abschaltung des E-Timers. Dieser Regler läuft hier nicht.

Damit sind neue E-Anforderungen mit ausstehender Z-Korrektur
beobachtet. Keine dieser drei Stellen weist zugleich die konkrete
TX-Unterbrechung vor 0x2c07a mit Rückkehr auf die Heiz-CLI und
dem dort untersuchten Restempfang nach. Ein vorbereiteter
Byteverlust bleibt damit getrennt von diesen Beobachtungen.

## Wiederholung

A_DIR ist research/task0032-ports/parallel/a auf
`ab23e7fe76b222171d66e0271a93d3067024d883`. Der Prüfer bindet die neun
genutzten Dateien, beide Archive und die Ergebniszeile der
[Paarrechnung](x_pair.md#abschluss-auf-f37aed6b). Die Tests variieren
Zusatzpausen und prüfen alle 734 Phasen je Pause. Veränderte
Rückkehrabstände und ein zu frühes drittes Ende müssen scheitern.

```sh
python3 -B -m parallel.d.burst_edges "$A_DIR" "$OUT/3006.json" 3006.zip 1442.zip
python3 -B -m unittest parallel.d.burst_edges_test
```

SHA-256 der sortierten JSON-Zeile mit LF
`9d68406af26bd6dee9f6b2f35eeb6030ce70790d07c6bfaf02795acde4deaaf9`.
