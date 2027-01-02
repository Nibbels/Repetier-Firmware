# H2 · Verspätetes N88 während der Extrusion

RF2000-X44 Solo, 02.01.2027, 64cd6eef. **Die Sendepause ändert
den Vordergrund.** Während N88 noch aussteht, nimmt die Firmware
bereits N84 auf. Die Quittung erlaubt auch N89. Der zweite
Heizdienst beginnt später. Es ergeben sich zwei verschiedene
Fenster für ADC und Heizdienst bei aktiver Y- und E-Bewegung.

## Was wird verschoben?

Wie im [Wiederanlauf bis N62](reloc_thermal_resume.md) ab Reset,
N15 mit M106 S128, Start von N58 bei 146.449.280. V1 mit fünf
Plätzen, 640 CPU-Takte je Byte und mindestens 640 Takte nach
dem quittierenden LF. Der [Sender](reloc_active_fan.py) verzögert
nur das bereits erlaubte N88. Die Firmware läuft unverändert.
Die [Fortsetzungen](reloc_active_body.py) beginnen bei 148.040.000.
Zu diesem Zeitpunkt sind N84 bis N87 im Ring, N83 wird bearbeitet,
die Queue enthält 21 Einträge. XYZ = 5.292, 212, 717. E steht
auf 178 bei vier Schritten Vorhalt und Saldo null.

| Ereignis | Ohne zusätzliche Pause | Mit zusätzlicher Pause |
|---|---:|---:|
| Ende der Quittung zu N83 | 148.018.989 | 148.018.989 |
| Start N88 | 148.019.629 | Ab 148.070.016 in den vier Gruppen |
| Aufruf N84 | 148.133.187 | 148.058.211 |
| Ende der Quittung zu N84 | 148.122.827 | 148.061.479 |
| Start N89 | 148.123.467 | Unmittelbar nach N88 |
| Reglerbeginn | 148.072.435 | 148.113.262 bis 148.121.688 |

Auch die entnommene Zeile, die Ringzeiger, die sieben TX-Bytes
und die beiden Queue-Veröffentlichungen werden abgeglichen.
In der Kontrolle mit Start 148.200.000 liegt das erste Byteende
erst nach dem Schnitt. In allen vier Gruppen treffen N88 und N89
vollständig ein. Der Ring hält dann 95 Bytes von N85 bis N89.
Es gibt bis zur Watchdog-Rückkehr keine weitere Befehlsentnahme.

## Drei Bytepositionen bei B33632

Das Flag liegt bei 148.082.176. Das jeweilige Byte von N88 endet
zwischen diesem Takt und 639 Takten danach. Je Position sind alle
640 Verschiebungen vertreten. Als wartend zählt ein Byte vom
Byteende bis unmittelbar vor dem UDR-Zugriff. Die letzten beiden
Spalten betreffen jeweils den ganzen Ausschnitt.

| Byte | Wartend bei ADC | Wartend bei E-Anstieg | Beides im Lauf | Max. bis UDR | Zweiergruppen |
|---:|---:|---:|---:|---:|---:|
| 1 | 418 | 0 | 0 | 561 | 0 |
| 10 | 482 | 139 | 52 | 625 | 35 |
| 19 | 640 | 243 | 243 | 841 | 244 |

Je Bild 72.960 UDR-Zugriffe. In 295 Fällen liegen beide
Überlagerungen vor, jeweils zu unterschiedlichen Zeiten.
Die Veröffentlichung trägt abhängig von der Überlaufreihenfolge
360-mal den Millisekundenwert 9.251 und 1.560-mal 9.252.
In allen drei Gruppen ist der Empfang vor dem Regler beendet.

### Engste Folge bei Start 148.070.422

| Ereignis | CPU-Takt |
|---|---:|
| Ende Byte 18 von N88 während Timer1 | 148.081.942 |
| Rückkehr Timer1 | 148.082.154 |
| Überlaufdienst | 148.082.156 bis 148.082.236 |
| COMPB | 148.082.238 bis 148.082.748 |
| Ende Byte 19 von N88 | 148.082.582 |
| Veröffentlichung B33632 mit zwei ungelesenen Bytes | 148.082.638 |
| UDR für Byte 18 und 19 | 148.082.783 und 148.082.867 |
| Zweite RX-Rückkehr | 148.082.916 |
| Erstes Byteende von N89 | 148.083.222 |

Das erste Lesen erfolgt nach 841 Takten, die zweite Rückkehr
nach 974. Bis zum folgenden Byteende bleiben 306 Takte.
Die bedingte Kostenrechnung lässt für diese Gruppe 220 Takte
Restarbeit, 164 für RX, 85 für Überlauf und 708 für COMPB zu.
Zusammen 1.177 Takte bei festgehaltener Restarbeit.

## Empfang im zweiten Heizdienst

In der vierten Gruppe beginnt N88 zwischen 148.114.560 und
148.115.199. Der Regler hat bereits bei 148.113.262 begonnen.
B33632 wurde bei 148.082.593 veröffentlicht. Alle 38 Byteenden
liegen zwischen Reglerbeginn und Watchdog-Aufruf. In 346
Fällen endet ein Byte ab dem CLI und vor der Hotend-Freigabe.
Bei Start 148.114.910 fällt ein weiteres Byteende genau auf die
Freigabe bei 148.130.910. Die Gleichheit wird getrennt gezählt.
In 152 Fällen wartet bei der E-Flanke ein Byte. 82 der 346 Fälle
enthalten auch diese Überlagerung. Längste Wartezeit bis UDR
605 Takte. Kein weiteres Byteende in der späteren Bettsperre.

Bei Start 148.114.879 beginnt die Hotend-Sperre bei 148.130.602.
Byte sechs von N89 endet bei 148.130.879 und wird bei 148.131.014
gelesen. Dazwischen liegt die Heizfreigabe bei 148.130.910.
Dasselbe Paket erreicht Byte 18 bei 148.138.559. Die E-Flanke
liegt bei 148.138.675, UDR bei 148.138.826. Damit sind die
beiden Überlagerungen im selben Reglerdurchlauf direkt belegt.

## Grenzen und Wiederholung

Der [Prüfer](reloc_active_check.py) gleicht 2.560 Starts auf
beiden Bauwegen, die gemeinsame Kontrolle ohne Empfang und je
drei unverkleinerte Kontrollspuren pro Durchgang ab. 18
Gegenproben verworfen. Je Bild über die 2.560 Starts zusammen
97.280 UDR-Lesezugriffe, 279 Zweiergruppen, kein Verlust.
Das sind wiederholte Ausschnitte mit gleicher Vorgeschichte.

* 97.001 vollständige Gruppen mit mindestens 1.280 Takten
  beobachtbarem Horizont. Die [bedingte Rechnung](reloc_reg_stream.py)
  mit den [Timerkosten](reloc_stream.py) bleibt bei höchstens
  1.177 Takten. Sie behält die gemessene übrige Arbeit und die
  jeweiligen Flaglagen bei. Ein anderer Timer1-Pfad oder eine
  längere Vordergrundsperre erfordert eine neue Rechnung.
* 56.320 Timer1-Auswahlen mit geprüfter Vorperiode. Mindestens
  3.652 Takte Reserve für Auswahlverzug plus 404, mindestens
  1.728 Takte zwischen Rückkehr und nächstem Flag. COMPB
  kehrt spätestens 591 Takte nach seinem Flag zurück.
* Pro Ausschnitt 22 positive Y-Flanken, eine E-Grundbuchung,
  drei positive E-Flanken. E endet auf 181 bei Saldo null und
  Vorhalt sechs. Damit steigt die nominelle Menge von 174 auf
  175. Am Schnitt verbleiben 23 Queueeinträge. Z bleibt auf
  717, der Lüfterausgang bleibt in dieser Phase auf Low.
* Hotend und Bett verwenden B33632 und B33568. Höchstens 717
  und 1.795 Timer3-Schritte beim Verbrauch. Mindestens 1.585.223
  Takte bis zur geschützten Hotend-Grenze, 1.580.958 beim Bett
  und 1.581.743 bei Timer5. Vom Reglereintritt bis zum
  Watchdog-Aufruf bleiben nach Abzug der Vereinigungsmenge
  der ISR-Zeiten 6.698 + 6.822 + 624 Takte Vordergrundarbeit.

Die Messung endet nach der Rückkehr vom Watchdog-Dienst.
Der Fortgang von N85 bis N89, andere Bytepositionen und
geänderte Druckprofile folgen daraus nicht. Eine gemeinsame
Überlagerung von frischer ADC-Veröffentlichung und RX im selben
aktiven Reglerdurchlauf ist hier nicht beobachtet.

Wie beim [Wiederanlauf](reloc_thermal_resume.md#wiederholung).
Die bereits geprüften Verzeichnisse RA und RN behalten. Für
die vier neuen Aufnahmen je ein frisches Verzeichnis angeben.

    pypy3 -B parallel/a/reloc_active_fan.py "$BOOT" 2992.zip 1436.zip "$OBJDUMP" 3006.zip 3006.zip "$PA"
    pypy3 -B parallel/a/reloc_active_fan.py "$BOOT" 2992.zip 1436.zip "$OBJDUMP" 3006.zip 1442.zip "$PN"
    pypy3 -B parallel/a/reloc_active_fan.py "$BOOT" 2992.zip 1436.zip "$OBJDUMP" 3006.zip 3006.zip "$HA" --heater
    pypy3 -B parallel/a/reloc_active_fan.py "$BOOT" 2992.zip 1436.zip "$OBJDUMP" 3006.zip 1442.zip "$HN" --heater
    python3 -B parallel/a/reloc_active_check.py "$OBJDUMP" 3006.zip 1442.zip 3007.zip 1443.zip "$RA" "$RN" "$PA" "$PN" "$HA" "$HN"

SHA-256 über initial.json, 148200000, position-01.jsonl,
position-10.jsonl, position-19.jsonl und heater.jsonl
`598950a0862808e66bae59877ee147acc825b0555d3510019b48c310664bea9c`.
