# X44 · Welche Bewegungen beim Anfang von N21 noch ausstehen

**Die ersten fünf Bytes von N21 sind über die Leitung, bevor N16
seine letzte X-Flanke ausgibt.** Zwischen den Antworten auf N15 und
N16 dürfen bis zu 18 zusätzliche Bytes liegen. Dazu genügt die
normale Senderegel des Hosts. Eine eigene Obergrenze für die Pause
zwischen N20 und N21 wie beim [ersten Kredit](wait_job_e.md) entfällt.

Damit ist während dieser fünf Byteenden die Aktivierung von N17
ausgeschlossen. Ein schon eingereihter N16 kann noch nicht vollständig
abgearbeitet sein. Ein bereits ausgeführtes N17 im Vordergrund setzt
dann mindestens N16 und N17 in der Bewegungsqueue voraus. Deren
X-Differenzen verhindern eine [Zusammenlegung](wait_occupancy.md).
Mit N15 als noch aktiver Bewegung sind es vor N18 genau drei Plätze.
Diese Aussage gilt ab der Veröffentlichung der Bewegungsplätze.
Eine Bestätigung allein belegt keine Einreihung.

## Vom ersten X einer Zeile zum Ende des nächsten Pakets

Der [Prüfer](wait_wireprefix.py) wiederholt die [einzelne
Paketrechnung](wait_creditflow.md). Der Host sendet N15 bis N19
zusammenhängend. Ab N20 beginnt das Paket mit Nummer i + 5, sobald
das vorige Paket vollständig und seit dem Ende des LF von ACK i
mindestens eine Zeichenzeit vergangen ist. Keine zusätzlichen
Hostpausen. Ein Zeichen dauert 640 Takte. Für jede reguläre Bewegung
wird angenommen, dass vor ihrer ersten X-Flanke die Bestätigung
vollständig veröffentlicht und der Sender bei ausstehenden Bytes
freigegeben ist. Es gelten FIFO-Reihenfolge, normale Vektoren und
die [Bedingungen für ein vollständiges X-Fenster](wait_xdrain.md).

1. N15 beginnt mit höchstens 63 Softwarebytes bis einschließlich LF15.
   Bis Ende N19 bleiben ab der ersten X-Flanke höchstens 88 Zeichen.
   Fenster 64 reicht für LF15 in UDR. Schon mit 666 Takten je
   Innenabstand ist N20 vor der 107. von 1.402 X-Flanken vollständig
   übertragen. An der letzten Flanke bleiben 862.666 Takte. Hier
   bestimmt das Ende von N19 die obere Zeitschranke.
2. Stand das vorige LF vor der letzten X-Flanke der vorigen Bewegung
   in UDR, ist der Ring am ersten X der nächsten Bewegung bis dahin
   abgebaut. Vor dem neuen LF können nur die nach dem vorigen LF veröffentlichten
   Zeichen aus dem Abschnitt zwischen den Antworten liegen. Für die
   Tiefe d bis einschließlich des neuen LF genügen daher die Länge der
   eigenen Antwort und die zugelassenen Zusatzbytes. Spätere Ausgaben
   hinter dem LF zählen nicht. Bereits übertragene Zeichen sind erlaubt.
3. Fenster w = d + 1 genügt für das neue LF. Das erste Fenster darf
   durch ein altes UDR ausfallen. Ein Leer-TX wird nicht benötigt.
   Für jede Zeile liegt w strikt vor der letzten X-Flanke. Damit
   trägt die Voraussetzung für den nächsten Schritt der Induktion.
   Für den letzten möglichen TX bis vor der CLI werden 22 eigene
   Takte abgezogen. Das Schreiben in UDR liegt vor der Zeitprobe
   für die nächste Periode. Die zusätzlichen TX-Takte laufen vor
   dieser Probe ab.

Sei m die untere Grenze für den Abstand zwischen dem Ende des
vorherigen Pakets und der letzten X-Flanke der vorigen Bewegung.
Ein negativer Wert lässt ein noch laufendes Paket zu. Vom Start des
neuen Pakets bis zur k-ten X-Flanke der eigenen Bewegung bleiben für
k > w mindestens

```text
min(m + (k − 1) × G, (k − w) × G − 22 − 3 × 640)
```

Takte. Der zweite Term erlaubt nach dem UDR-Schreiben zwei
Zeichenzeiten für die UART und eine für den Host. Für den nächsten
Durchgang nimmt der Prüfer k gleich der X-Schrittzahl und zieht
die ganze Paketdauer ab. Ein Gleichstand genügt nicht.

Für N16 bis N268 gilt der [Zeitanker des X/E-Wegs](../solo_booking_scope.md)
mit G = 1.570. Es zählen nur Innenabstände. Die Übergänge dürfen
null Zeit kosten, auch bei einer Wiederholung innerhalb eines
Bewegungsplatzes. Beide Ausführungen müssen ihre eigenen X-Schritte
in der richtigen Reihenfolge ausgeben. Die letzte alte Flanke liegt
vor der Aktivierung des Nachfolgers, auch bei direktem Übergang im
selben Timer1. Kein Stopp, keine Wiederholung durch den Host, keine
verworfene Zeile, Direktfahrt oder fremde Änderung der Zeitbasis.

## N16 mit 31 X-Schritten

| Zusatzbytes zwischen LF15 und ACK16 | Fenster für LF16 | Start N21 mindestens so viele Takte vor X31 | Vollständige Bytes vor X31 | Fünf Bytes vor X | Ganzes N21 vor X |
|---:|---:|---:|---:|---:|---:|
| 0 | 8 | 34.168 | 22 | 12 | 19 |
| 10 | 18 | 18.468 | 22 | 22 | 29 |
| 11 | 19 | 16.898 | 22 | 23 | 30 |
| 18 | 26 | 5.908 | 9 | 30 | offen |

Bei 18 Zusatzbytes bleiben nach dem fünften Byte mindestens
**2.708 Takte** bis X31. Bei nur 1.072 statt 1.570 Takten je
Innenabstand reichen noch 218. Die scharfe Grenze dieser Rechnung
liegt bei 1.029 Takten. Eine Statuszeile erst **nach** ACK17
belastet den Abschnitt bis LF16 überhaupt nicht.

## Weitere 252 Freigaben nach N20 und N21

Die 254 Bewegungslinien N15 bis N268 geben die Pakete N20 bis N273
frei. Die eigene Antwort wächst ab N100 von sieben auf acht Bytes.
Die drei letzten Pakete brauchen nur 10, 10 und 14 Zeichen.

| Zusatzbytes je Antwort ab N16 höchstens | Vollständige Pakete vor dem letzten X der freigebenden Zeile | Kleinste Endreserve in Takten |
|---:|---:|---:|
| 0 | 254 | 16.948 |
| 10 | 254 | 1.248 |
| 11 | 167 | −322 |
| 18 | 1 | −11.312 |

Bei 18 bleiben für jedes Paket mindestens vier vollständige Bytes.
Negative Reserven kennzeichnen Grenzen dieser Abschätzung. Die Zahl
der Extraausgaben ist eine Bedingung. Die Rechnung zählt weder
die tatsächlichen Meldungen noch die schon durch die CPU gelesenen
Bytes. Der [Regler mit einem frisch aktivierten N17](wait_readyline.md)
bleibt ein eigener Kontrollfall für andere Empfangsfenster.

## Wiederholung

Ab `research/task0032-ports` erhält `joint/wait_wireprefix.py`
die [gebundenen Eingaben](../solo_auto.md#wiederholen) in der
Reihenfolge Quellstand, Beobachter und vier Archive 2995, 1431,
3000, 1436. Die [sechs Tests](wait_wireprefix_test.py) prüfen
zusätzlich die einzelnen Byteenden mit einer zweiten, absoluten
Uhr und den Host mit einer um zehn Millionen Takte verzögerten
Antwort und eingeschobenen Meldungen. SHA-256 der sortierten
JSON-Zeile mit LF ist
`1c4fa0f0e40425b7d7413803375f04347da3215336a1ec3b1b2945447d486258`.

`conditional=True`, `wireOnly=True`, `runHistory=False`,
`physicalAcceptance=False`, `releaseProof=False`.
