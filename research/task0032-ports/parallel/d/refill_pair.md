# Nachschub mit Rückstand beim letzten E-Auftrag

**Im späten N58-Versuch ist nach den zwei RX-Diensten eine Empfangslücke
von mindestens 466 CPU-Takten belegt.** Beim tatsächlichen Leerstand
wartet erst ein fertiges Byte in der UART. Das zweite endet noch vor
dem ersten Lesen. Die 30 ungelesenen Bytes im Software-Ring bleiben
davon getrennt. Die Rechnung endet an der ersten RX-Rückkehr ohne
weiteres fertiges Byte in der UART.

## Was aus der Fahrt folgt

[A, N58 spät](https://github.com/Nibbels/Repetier-Firmware/blob/bdf566d7ee78750bfc57154b1acae820c28072fb/research/task0032-ports/parallel/a/reloc_refill.md)
und [RX-Graph](https://github.com/Nibbels/Repetier-Firmware/blob/bdf566d7ee78750bfc57154b1acae820c28072fb/research/task0032-ports/parallel/a/reloc_tail.md)
gelten für das lokale X44-ELF
`9c95d83b6f60111159ab09180e8d5e2f6fdc7f74720c48c096e717f2be4af375`.
Der [Prüfer](refill_pair.py) verwendet deren Zahlen. Die Rohspur wurde
hier nicht wiederholt. Zeitnull T ist die tatsächliche Entnahme bei
145.990.375, also 335 Takte später als in der ungestörten Fahrt.
N59 war bereits 7.639 Takte vor T im Ring. Der [frühere Schnitt](before_current.md)
mit leerem Empfänger und spätem Sendestart greift hier nicht.

Bei T gelten E-Netto, Saldo und Vorhalt 164/−1/0. Timer1 endet bei
+235, COMPA wird bei **S = T + 237** gewählt, die negative Flanke
folgt bei +352. Die Byteenden −15 und +625 ergeben mit den Lesungen
+667 und +750 die Lesealter 682 und 125. Die RX-Auswahl liegt jeweils
33 Takte früher, also bei +634 und +717. Die Ringköpfe erscheinen
bei +689 und +772. RX2 endet spätestens bei +717 + 82 = +799.
Das nächste Byte endet frühestens bei +1.265. Am ersten RETI ist
Byte zwei bereits fertig und noch ungelesen. Dieses Ergebnis braucht
keine Schätzung der COMPB- oder Heizkosten. Die beobachtete Flanke
legt die Vorgeschichte des E-Restworts nicht fest.

## Gemeinsame Frist ab S

Alle folgenden Dauern zählen **ab Auswahl des alten COMPA** im wachen
Modell bei 16 MHz. Das älteste ungelesene Byte endete bei x ≤ S.
Sei a = S − x und q die Zahl ungelesener Ringbytes bei S. Beim Piloten
sind a = 252 und q ≤ 30. Bis zur ersten Lücke sei rⱼ die obere Grenze
bis zur j-ten RX-Auswahl, inklusive aller vorigen Dienste. Ausreichend
für höchstens n RX sind

* q + n ≤ 255, auch ohne zwischenzeitlichen Verbrauch,
* a + rⱼ + 33 < (j + 1) × 640 für jedes j von 1 bis n,
* a + rₙ + 82 < n × 640.

Die j-te Lesung liegt damit vor dem frühesten Abschluss von Byte j+2.
Die n-te Rückkehr liegt vor dem frühesten Abschluss von Byte n+1.
Reißt die Folge früher ab, ist das Ziel schon erreicht. Der Nachweis
erlaubt zwei fertige Bytes bei S. Er setzt eine intakte Vorgeschichte,
mindestens 640 Takte Abstand, ungestörten RX mit freiem Ringplatz,
intakte Zeiger, Statusbits und Stack sowie 33 bis UDR und höchstens
82 bis RETI voraus. Auch bei gefülltem TX-Ring gewinnt der ausstehende
RX vor TX. Kein anderer Leser von UDR und kein weiterer Schreiber
des RX-Kopfs. Gleichheit an einer strikten Grenze bleibt offen.

## Übertragung auf ähnliche Wege

**Bedingte Preise**, graphisch nachgerechnet auf den [Diagnosebildern
#3002 und #1438](https://github.com/Nibbels/Repetier-Firmware/blob/9ba1fcd3ffa4f0ec5063ce81da873b265f6b9774/research/task0032-ports/parallel/d/arm_current.md)
auf 1f6acee1. Für ein anderes ELF müssen die Preise erneut gelten.
Wacher Eintritt einschließlich JMP kostet acht. Nur Timer1 öffnet
für Verschachtelung und sperrt sich selbst. Alle Uhren laufen, Timer0
normal /64, Advance aktiv mit I = 36, Vorhalt null, gesunde Freigaben,
keine Entleerung, Neubuchung, Pause, Bremsung, Direktfahrt oder Störung.

| Saldo und DIR bei S | Rest w | COMPA bis RETI | Danach offen | Nächstes autonomes A frühestens |
|---|---:|---:|---|---:|
| −1 rückwärts | 0 | 231 | kein Puls | 2.544 |
| −2 vorwärts | 0 | 183 | nach DIR noch zwei Pulse | 2.744 |
| beide Eingänge | 1 bis 254 | 156 | unverändert | 102 + 64 × (w + 1) |

Der Wartezweig programmiert w + 1, der Richtungszweig 41. Für die
untere Schranke zählt bereits die früheste Zählerprobe ab Rumpfbeginn.
Der Prüfer bricht die Folge der Schranken vor jeder Auswahl ab, bei der
ein weiteres A gewinnen könnte. Ein kurzer Altbestand kann deshalb die
Aussage offen lassen.

G begrenzt ab A-RETI die eigene Vordergrundzeit zur nächsten sicheren
Auswahl. Danach braucht jede weitere Öffnung im Vordergrund höchstens
zwei eigene Takte. Einmal darf ein regulärer Timer1 einschieben. Ohne
aktive Queue-Linie erreicht er die ersten fünf Öffnungen spätestens
bei f = (202, 203, 204, 269, 270) ab Auswahl, noch vor der Z-Korrektur.
Der Graph lässt die optionale Öffnung bei `0xe7ba` ungenutzt. Der
Leerlaufzweig über `0xebea` führt zu `0xec12` und `0xec14`.
Bis zur letzten benötigten Auswahl höchstens ein COMPB und ein
Überlauf, keine weiteren Wettbewerber. Ihre Anzahl sei m, ihre
Gesamtkosten V. Fehlende Dienste dürfen überzählt werden.

Mit k = j − 1 + m sind vor RX j höchstens k Dienste zusätzlich zu
A und Timer1 möglich. Setze D(k) auf das Maximum von 2k und allen
2h + f[k−h] für h von 0 bis k, mit f ab Index null. Das erfasst jede
Eintrittslage eines Timer1 nach h Diensten. Dann genügt

`rⱼ = COMPA + G + V + 82 × (j−1) + D(k)`.

Ist Timer1 strikt über die Grenze ohne ihn hinaus ausgeschlossen,
genügt dafür D(k) = 2k. Bei q ≤ 252 und drei verfügbaren Schranken
reicht **a + r₁ ≤ 1.246**. Denn D(k) − 2k ≤ 263 und D(k) ≥ 2k,
also r₂ − r₁ ≤ 347 und r₃ − r₁ ≤ 431 selbst bei erst später
zugelassenem Timer1. Bis RX3-RETI sind das ab x höchstens
1.246 + 431 + 82 = 1.759 < 1.920.

| Bei a = 252 und Rückpuls | r₁ | n | RETI spätestens ab S | Reserve bei n Diensten |
|---|---:|---:|---:|---:|
| G ≤ 392 | 825 | 2 | 991 | 37 |
| G ≤ 537 | 970 | 3 | 1.220 | 448 |
| G ≤ 6, B ≤ 333 | 774 | 2 | 940 | 88 |
| G ≤ 6, B ≤ 333, Überlauf ≤ 85 | 861 | 3 | 1.172 | 496 |
| G ≤ 392, B ≤ 333, Timer1 frühestens ab S + 959 | 958 | 3 | 1.471 | 197 |

Ungenannte B und Überläufe müssen im jeweiligen Fenster ausgeschlossen
sein. Ohne den Timer1-Ausschluss der letzten Zeile wäre r₁ = 1.160
und das Ergebnis offen. [G](irq_current.md) und der [kurze B](pwm_short.md)
brauchen ihren jeweiligen Zustandsnachweis. Die Tabelle belegt keinen
gemeinsamen Heizvorgang in As Fahrt.

**Für A** fehlen je Zielbild die Zuordnung der Vektoren, der tatsächliche
Vordergrundweg und die Schranken für Timer1, COMPB und Überlauf.
**B** liefert am selben S Saldo, Vorhalt, DIR, w, Intervall und
unveränderten Auftrag. **C** liefert x, Reihenfolge, Empfangsstatus,
Ringbelegung und Drahtabstände einschließlich älterer Rahmen. Keine
Aussage über alle Druckverläufe oder eine Hardwarefreigabe.

## Wiederholung

Ab `research/task0032-ports`, Python 3.11 oder neuer mit aktiven
Assertions. Die letzte Variante benötigt NetworkX 3.4.2, SOURCE auf
`1f6acee1620b7bbcfa29eea233b76f39011e60a2` und die
[gebundenen Archive](current.py).

```sh
python3 -B -m unittest parallel.d.refill_pair_test
python3 -B -m parallel.d.refill_pair
python3 -B -m parallel.d.refill_pair "$SOURCE" 3002.zip 1438.zip
```

SHA-256 der sortierten JSON-Zeile mit LF ohne Archive
`da20a14e52cc425bec2cadba28f65c299441a994f427f6fe1d3912ca2f972c1d`,
mit Archiven
`bb18bb163c631c50bd5b340e020e7ed99990711929858ff056fcc4d10c9839bc`.
