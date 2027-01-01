# Wann das nächste ACK den ersten RX-Rückstand verlängern kann

**Ist das für den nächsten Rahmen benötigte LF am Ende des gewählten
TX noch nicht in UDR0 geschrieben, kann dieser Rahmen vor der ersten
RX-Lücke kein Byte liefern.** Das gilt auch bei beliebig vielen schon
veröffentlichten Statusbytes vor diesem LF. Der Nachweis endet mit
dem ersten RX-RETI ohne Rückstand. Die restliche Zeit bis +4.084 kann
bereits wieder zur Übertragung genutzt werden.

## Schnitt und Modell

RF2000-X44 Solo, [Arduino #3006 und Native #1442](x_pair.md#abschluss-auf-f37aed6b)
auf f37aed6b, CPU-Takte bei 16 MHz. Null ist die TX-Auswahl vor
0x2c07a im produktiven X-Weg. Es gelten die [Bedingungen für den
ersten Rückstand](x_heater.md#warum-g-nur-einmal-zählt) einschließlich
freien Empfangs, zwei freier Ringplätze, eingeschaltetem RX und erstem
Byteende während des gewählten TX ab +1. Aus der [Vorgeschichte](x_required.md)
oder der Spur folgen noch ein oder zwei Byteenden bis einschließlich
des letzten alten Pakets N. Diese **Restzahl muss alle schon
freigegebenen Pakete berücksichtigen**.

Im [Fünfermodell von C](https://github.com/Nibbels/Repetier-Firmware/blob/0aaa5d15ac05b2a8bbeaebefc5b02f2e609b5c9a/research/task0032-ports/parallel/c/windows_stream.md)
und [As V2-Modell](https://github.com/Nibbels/Repetier-Firmware/blob/fd2a440b35046fb747cb38e318a848c4638519a1/research/task0032-ports/parallel/a/reloc_v2.md)
zählt nach der anfänglichen Fünfergruppe ein nummeriertes ok pro
Zeile. Für N+1 braucht es das LF zu N−4. Der Sender beginnt frühestens
640 Takte nach dessen vollständiger Übertragung. Weitere 640 Takte
braucht das erste Byte. Frühere Pakete und Pausen können den Beginn
hinausschieben. M105 belegt einen Platz. Temperaturmeldung, busy und
wait geben keinen weiteren Platz. Ein bloßes LF bei TX bezeichnet
noch kein nummeriertes ok. Es gelten intakte Reihenfolge, gültige
Zeiger, reguläre Übertragung ohne Wiederholung und keine andere
Quelle neuer Sendefreigaben. Die Beobachtung von sechs offenen
Zeilen am Server braucht eine andere Zuordnung.

## Warum der erste Rückstand genügt

Der [Prüfer](next_ack.py) gleicht die direkten UDR0-Zugriffe in
beiden Listings, den Arduino-Sketch und die in beiden ELFs
erreichten Vektorbefehle ab. In Vektor 26 liegt der einzige
Schreibzugriff bei 0x33966, 42 Takte nach Auswahl. Der Pfad ohne
Schreiben braucht 61 Takte, die drei schreibenden Wege 74, 78 oder
84. Vektor 25 liest bei 0x339aa nach 33 und endet bei erfolgreicher
Aufnahme nach 82 Takten. Beide bleiben durchgehend gesperrt.

* Nach dem gewählten TX ist das erste alte Ende sichtbar. Bei jeder
  weiteren Auswahl mit wartendem Byte hat RX vor TX Vorrang. Vom
  UDR-Lesen bis zum RX-RETI ist keine Auswahl erlaubt. Ist dann
  wieder ein Byte sichtbar, gilt derselbe Vorrang. Anderenfalls
  endet das betrachtete Intervall.
* Damit kann bis zur ersten Lücke kein zweiter TX UDR0 schreiben.
  Ein LF im Ring oder ein noch nicht veröffentlichtes ACK kann keine
  weitere Ankunft verursachen. Dies ist unabhängig davon, wie lange
  höher priorisierte Dienste das Lesen verzögern. Für die Endlichkeit
  selbst gelten weiterhin die [Zeitgrenzen](x_pair.md#abschluss-auf-f37aed6b).
* Das Argument funktioniert bis zum ersten denkbaren abweichenden
  Ereignis. Ein drittes Ende aus einer späteren Freigabe verlangte
  bereits zuvor den zweiten TX. Die bis dahin höchstens zwei alten
  Enden passen in die Hardware. Die Abwesenheit eines dritten Endes
  wird damit für diesen Zeitraum aus dem Vorrang hergeleitet.

Ein reines Zeitbeispiel trennt die beiden Fristen. Bei Enden +1 und
+641, RX ab +900 und +984 ist bei +1.066 die Lücke erreicht.
Ein TX ab +1.068 könnte LF bei +1.110 schreiben. Das erste neue
Byte könnte bei +3.030 enden, noch vor +4.084. Diese Zahlen sind
ein Gegenbeispiel zum Verlängern des Intervalls, keine Druckspur.

## Wenn gerade dieser TX das Kredit-LF schreibt

Sei H der noch offene Rest des Schieberegisters ab Null, bei
freiem Sender null. Sei D die zusätzliche garantierte Verzögerung
über das Modellminimum hinaus. Bis zum ersten neuen Ende gelten
mindestens

`max(H, 42) + 640 + 640 + 640 + D ≥ 1.962 + D`.

Bei zwei alten Enden muss für die unveränderte Zweiergrenze das
erste neue Ende strikt hinter der Frist liegen. Bei einem alten Ende
darf das erste neue das zweite sein. Das zweite neue endet frühestens
640 Takte später. Daraus ergeben sich folgende hinreichende D in
CPU-Takten bei unbekanntem H.

| Folgeweg | RX2-RETI spätestens | Ein altes Ende | Zwei alte Enden |
|---|---:|---:|---:|
| Weitere X-Flanke | 4.084 | 1.483 | 2.123 |
| Reguläre Linie oder Warteweg | 3.876 | 1.275 | 1.915 |
| Davon ohne fälligen nominalen Z-Schritt | 3.846 | 1.245 | 1.885 |

Ein Takt weniger erlaubt in der Zeitrechnung Gleichheit, keine
nachgewiesene Fehlersituation. D darf nicht einfach einer üblichen
USB-Latenz entnommen werden.

Eine unabhängige Lesegrenze W für jedes der alten Bytes eröffnet
eine weitere Möglichkeit. Das erste endet spätestens bei +84.
Bei r alten Enden und höchstens P zusätzlichen Pausentakten
dazwischen liegt die erste Lücke vor +1.962, falls

`84 + (r−1) × 640 + P + W + 49 < 1.962`.

Die 49 zählen vom UDR-Lesen bis RETI. Ohne Pause reichen für ein
bzw. zwei alte Enden W ≤ 1.828 bzw. 1.188. Dies ist eine Prüfung
bereitgestellter Grenzen. Die benötigte Lesezeit darf nicht aus
der gerade erst zu zeigenden Zweiergrenze gewonnen werden.

Ist das benötigte LF **schon vor Null** in UDR0 geschrieben,
zählt seine wirkliche Endzeit Q. Frühestens Q + 1.280 kann das
erste neue Byte enden. Bei früherem Kredit, weiteren gleichzeitig
erlaubten Rahmen oder einer sechsten offenen Zeile genügt die
Sperre des nächsten TX allein nicht.

## Wiederholung

Wie beim [Paarlauf](x_pair.md#wiederholung) mit SOURCE auf
f37aed6b und dessen Ergebnis 3006.json.

```sh
python3 -B -m parallel.d.next_ack "$SOURCE" "$OUT/3006.json" 3006.zip 1442.zip
python3 -B -m unittest parallel.d.next_ack_test
```

SHA-256 der sortierten JSON-Zeile mit LF
`040cc5640ccf2c6cda213bde1e30f1d44d8c940c2712181c240cf6bfa8dbcb69`.
