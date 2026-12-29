# X44 · Der einzelne TX vor oder nach der Resend-Markierung

**Wenn der betrachtete TX die Markierung nicht löscht, genügen 78 Takte.**
Das gilt auch mit gesetztem Bit 7. Für einen unbekannten Zustand oder den
löschenden TX bleiben 84 Takte erforderlich. Bei frühester COMPA-Auswahl
ab Takt eins liefert der [Prüfer](zmove_wait.py) folgende Obergrenzen für
die verbleibenden Paare und Paar-Phasen aus [progress.py](progress.py).

| Modell | Paare bis 84 | Paare bis 78 | Paar-Phasen bis 84 | Paar-Phasen bis 78 |
|---|---:|---:|---:|---:|
| Breit | 273 | 268 | 2.213.699 | 2.171.645 |
| Fortgesetzte Fahrt | 214 | 210 | 1.800.849 | 1.769.313 |
| Breit mit [Z15](../solo_auto_zlimit.md) | 269 | 268 | 2.182.743 | 2.171.361 |
| Fortgesetzte Fahrt mit Z15 | 210 | 210 | 1.769.981 | 1.769.117 |

Die Zeilen überlappen sich. Die vier gemeinsamen Abschlüsse sind
`0xec24 × 0x1f412`, `0xec24 × 0x24788`, `0xec26 × 0x24786` und
`0xec26 × 0x24788`. Breit kommt `0x3147c × 0x27810` hinzu. Bei Z15
waren die drei Z-Prüfungen im Vordergrund und das Paar mit `0x1f412`
schon abgedeckt.

## Ein einzelner TX aus dem Ringzustand

Der Prüfer zählt ab der Auswahl von Vektor 26 inklusive der acht Takte
für Eintritt und JMP bis einschließlich RETI. Der Lesezeiger ist
`tail = [0x066b]`, der Schreibzeiger `head = [0x066a]`. Beide sind
sechs Bit breit. Bit 7 von `[0x0629]` aktiviert die Markierung bei
`[0x0628]`. Mit dem Zustand an der Auswahl ergeben sich vier Fälle.

| Zustand | Pfad | Takte |
|---|---|---:|
| Ring leer | Keine UDR-Schreibung | 61 |
| Ring belegt, Bit 7 frei | Rücksprung bei `0x29f4e` | 74 |
| Ring belegt, Bit 7 gesetzt, Markierung ungleich `(tail + 1) & 63` | Rücksprung bei `0x29f56` | 78 |
| Ring belegt, Bit 7 gesetzt, Markierung gleich `(tail + 1) & 63` | Löschung bei `0x29f5e` | 84 |

Bei einer älteren Momentaufnahme darf bis zum betrachteten TX weder
eine neue Veröffentlichung noch ein Reset oder eine neue Markierung
hinzukommen. Für genau n inzwischen gesendete Bytes kann der lange
Pfad nur bei gesetzter Markierung im Abstand n + 1 vom damaligen
Lesezeiger auftreten. Ohne Kenntnis von n genügt die bloße Ungleichheit
mit dem nächsten Platz der älteren Aufnahme nicht. Bei sechs
Ringbytes und Abstand zwei kosten die ersten beiden Dienste 78 und
84 Takte. Die [Markierungsprüfung](../solo_tx_marker.md) und die
[Ringprüfung](txring.py) bleiben erhalten. Die Gegenprüfung umfasst
135.200 Kombinationen mit allen Zeigerabständen, auch bei einer noch
nicht veröffentlichten Markierung.

## Die erste Auswahl nach needsCMPwait

Für `0xec26 × 0x24788` liegt die erste Lesung in einer Reihenfolge
selbst mit TX bis 78 rechnerisch noch bei 1.282 Takten. Hier hat ein
anderer Dienst nach der Rückkehr des alten Timer1 Vorrang erhalten.
Erst danach beginnt der neue Timer1 mit positiver Restzeit.

Der verknüpfte Abschnitt ab CLI bis vor OUT benötigt höchstens 108
Takte. OUT mit möglichem Aufschub über POP ergibt höchstens 111,
der folgende RET höchstens 116 kumulierte Takte. Die beiden
Möglichkeiten der SREG-Freigabe bleiben zugelassen. Nach der ersten
Auswahl wird entweder POP oder RET wiederaufgenommen.

* Bei mehr als 618 alten Takten muss der neue Timer1 unter den
  [Vergleichsbedingungen](zpath.md) spätestens bei RETI + 19
  anstehen. Eine frühere Auswahl eines nachrangigen Dienstes lässt bis
  zur zweiten Auswahl höchstens 19 + 5 = 24 eigene Vordergrundtakte zu.
* Sonst genügen 618 alte und die vollen 116 Vordergrundtakte.

Damit reichen bis zur zweiten Auswahl ohne den fremden Dienst
`max(625 + 24, 618 + 116) = 734` Takte. Der neue Eintritt erhält
wieder den vollständigen Ansatz 204 abzüglich der [zwei
Eintrittstakte](timer.md). Die erste Lesung liegt für diese Reihenfolge
bei höchstens **78 + 231 + 734 + 202 + 33 = 1.278**. Auswahlzeiten vor
dem Eintritt bleiben unverändert. Ohne diese Kopplung bleibt dieses
Paar für alle 10.196 gemeinsamen Phasen offen.

Die Rechnung wiederholt die Präfixsuche und die unabhängigen 210
Reihenfolgen. Für die verlängerte [Nachprüfung](rx_tail.md) bleibt
die obere TX-Dauer 84 erhalten. Das Ergebnis gilt am unveränderten
Arduino-Bild #2995 unter den bisherigen Voraussetzungen bis zur ersten
Empfangslücke. Die konkrete Lage der Markierung ist für einen Lauf
gesondert festzustellen. `releaseProof=False`.

Mit aktivierten Assertions in der [Prüfumgebung](verification.md)
wiederholen. Die Archivprüfung verwendet `linked(ins,irq)` im
Timerlauf und `qualify(case,split,caps,final)` getrennt für die
84er-Restmasken. Die Gegenproben ohne Archiv laufen mit

```sh
python3 -B -m unittest joint.zmove_wait_test
```
