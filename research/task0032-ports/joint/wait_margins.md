# X44 · Welche Pakete nach der Sendepause hinter der Bewegung zurückbleiben

**Ohne Pause und mit 200 ms Pause vor N238 liegen alle 5.534
Byteenden und UDR-Lesungen vor dem letzten X der jeweils zugehörigen
Bewegung. Bei 275 ms kommen N238 und N239 vollständig danach, bei
500 ms N238 bis N242.** Nur die Fahrt mit 500 ms Pause erreicht
während des Empfangs eine leere Bewegungsqueue. Dies betrifft 89
Byteenden und dieselben 89 Lesungen.

Der [Prüfer](wait_margins.py) übernimmt die [geprüften Antworten
und vollständigen Fahrten](wait_actual.md) des RF2000-X44 #2995.
Alle Zeitwerte sind Simulationstakte bei 16 MHz. Die drei absichtlichen
Pausen liegen außerhalb der [Voraussetzungen des durchgehenden
Hosts](wait_latebytes.md). Die vier Fahrten liefern keine allgemeine
Pausengrenze für den Drucker.

## Zuordnung der Zeiten

Für Paket j = N21 bis N273 wird die letzte steigende X-Flanke der
Bewegung i = j − 5 verwendet. Das LF von ACK i gibt das Paket frei.
Die im [Heizfenster](wait_backlog.md) betrachtete nächste Antwort
ist ACK n mit n = i + 1. Für N242 sind das also die Bewegung N237
und die nächste Antwort ACK238.

Die V2-Geometrie teilt alle 9.174 steigenden X-Flanken in 256 Wege
auf. Der [Pausenprüfer](../solo_endpoint_pause_check.py) gleicht
die Entnahmen von Bewegungsplätzen unabhängig damit ab. N57, N223
und N265 teilen je einen Platz mit ihrem Vorgänger. Die Zeitmarken
der beiden letzten X-Flanken bleiben getrennt. Der Prüfer ordnet
jedem Byte ab N21 seinen Inhalt, sein Übertragungsende und seine
Lesung aus UDR zu. Er prüft für beide Zeitpunkte die Belegung, die
zuletzt veröffentlichte und die zuletzt vollständig gesendete ACK
sowie die Lage zwischen erster und letzter X-Flanke einer Bewegung.
Ein Gleichstand mit einer dieser Grenzen würde die Prüfung anhalten.

| Pause | Byteenden nach letztem X | Paket mit kleinster positiver Reserve | Reserve am Byteende | Reserve bei Lesung | Belegung bei N238 bis N242 |
|---|---:|---|---:|---:|---:|
| 0 ms | 0 | N84 | 2.790.874 | 2.790.759 | 39–40 |
| 200 ms | 0 | N238 | 1.060.174 | 1.060.068 | 14–15 |
| 275 ms | 44 | N240 | 35.809 | 35.776 | 3 |
| 500 ms | 110 | N243 | 667.430 | 667.397 | 0–5 |

Die kleinsten positiven Reserven liegen jeweils beim 22. Byte.
Bei der Fahrt ohne Pause gibt ACK79 genau dieses Paket N84 frei.
Unmittelbar vor ACK79 steht die einzige zusätzliche Statuszeile
im untersuchten Abschnitt. Der zeitliche Zusammenhang allein sagt
nicht, wie die Fahrt ohne diese Zeile verlaufen wäre.

## Direkter Aufschub und Nachlauf

Nur N238 erhält eine zusätzliche Wartezeit nach dem späteren von
vorigem Paketende und eigener Freigabe einschließlich 640 Takten
Hostreaktion. Danach erfüllt der Sender wieder unmittelbar die
übliche Regel. Die vorangehenden Pakete belegen die Leitung jedoch
länger. Bei 200 und 275 ms bestimmt noch für N243 das vorherige
Paketende den Beginn, um 44.014 beziehungsweise 32.643 Takte später
als die eigene Freigabe zuließe. Bei 500 ms reicht dieser Nachlauf
bis N244 mit 1.779 Takten. Die positive X-Reserve kehrt schon früher
zurück.

| Pause | Paket | Bezug | Erstes Byteende danach | Letztes Byteende danach | Letzte Lesung danach |
|---|---|---|---:|---:|---:|
| 275 ms | N238 | letztes X233 | 139.942 | 153.382 | 153.416 |
| 275 ms | N239 | letztes X234 | 48.168 | 61.608 | 61.769 |
| 500 ms | N238 | letztes X233 | 3.739.942 | 3.753.382 | 3.753.456 |
| 500 ms | N239 | letztes X234 | 3.648.168 | 3.661.608 | 3.661.641 |
| 500 ms | N240 | letztes X235 | 3.555.380 | 3.568.820 | 3.568.853 |
| 500 ms | N241 | letztes X236 | 3.435.301 | 3.448.741 | 3.448.774 |
| 500 ms | N242 | letztes X237 | 3.168.507 | 3.181.947 | 3.181.981 |

Bei 275 ms liegen N238 und N239 samt Lesungen zwischen dem ersten
und letzten X von N235. Bei 500 ms liegen alle fünf Pakete zwischen
dem letzten X von N237 und dem ersten von N238. Diese Lücke ist
länger als die Zeit mit leerer Queue.

## Die ersten vier Bytes von N242 bei 500 ms

Die Queue wird bei 148.510.403 leer. Der erste Aufwärmplatz bei
151.678.784 beendet den Leerstand nach **3.168.381 Takten**.
N238 bis N241 und Byte 1 von N242 liegen mit ihren Lesungen darin.
Dieses Byte endet bei 151.678.299, die Lesung bei 151.678.336.
Bis zur ersten Veröffentlichung bleiben noch 485 bzw. 448 Takte.

| Byte von N242 ab eins | Plätze am Byteende und bei der Lesung | Stand |
|---|---:|---|
| 1 | 0 | N237 entfernt |
| 2 | 3 | Drei Aufwärmplätze eingereiht |
| 3 | 4 | Alle vier Aufwärmplätze eingereiht |
| 4 | 5 | Bewegungsplatz N238 seit 151.679.768 ebenfalls vorhanden |
| 5 bis 22 | 4 | Erster Aufwärmplatz bei 151.680.349 entfernt |

Die Belegungen am Byteende und bei der Lesung stimmen hier überein.
Das gilt nicht überall. Bei N222 Byte 22 sinkt die Belegung in allen
Fahrten dazwischen von 40 auf 39, ohne Pause zusätzlich bei N273
Byte 6 von 39 auf 38.

## Welche ACK ist bei diesen Bytes noch die jüngste?

Ohne Pause ist jedes betrachtete Byte schon vor Veröffentlichung
der zugehörigen ACK n gelesen. Am knappsten ist N21 Byte 22 mit
19.628 Takten Abstand. Bei 200 und 275 ms liegen die 110 Byteenden
von N238 bis N242 nach ACK n. Nur für N242 ist ACK n noch die
jüngste Antwort. Für N238 bis N241 gibt es bereits spätere Antworten.

Bei 500 ms gilt das ebenfalls für diesen Block. Hinzu kommt N243.
Die zehnte Lesung endet 55 Takte vor der Veröffentlichung von ACK239.
Bei den Bytes 11 bis 22 ist ACK239 die jüngste veröffentlichte
Antwort, erst bei 19 bis 22 auch die jüngste mit vollständig
gesendetem LF. Von den 89 Byteenden bei leerer Queue fällt somit
**nur N242 Byte 1** in den Abschnitt mit genau ACK n als jüngster
Antwort. Die [getrennte Prüfung der Heizfreigaben](wait_grants.md)
findet in keiner der vier Fahrten eine gleichzeitige Hotend-Freigabe
während eines Binärpakets.

## Nachprüfung

Der Prüfer erwartet das Spurenverzeichnis von
[wait_actual](wait_actual.md), wiederholt dessen Prüfung und bindet
den Bericht per SHA-256. Die [Tests](wait_margins_test.py) prüfen
unter anderem gleichzeitige Ereignisse, getrennte X-Enden bei
gemeinsamem Platz, einen Belegungswechsel vor UDR, die Unterscheidung
von Veröffentlichung und LF sowie eine unerlaubte zweite Sendepause.
Die sortierte JSON-Zeile mit LF hat SHA-256
`a491d04ff0b7bbb0c8cc20657b38f324350591199279911ac728bbd1d6a47db5`.

`simulated=True`, `physicalAcceptance=False`,
`unconditionalPairReduction=0`, `releaseProof=False`.
