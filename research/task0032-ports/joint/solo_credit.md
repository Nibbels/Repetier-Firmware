# RF2000-X44 · Wie der Host bei voller Bewegungsqueue gebremst wird

**Eine bereits erteilte Quittung kann noch ein Paket freigeben, wenn
alle 40 Bewegungsplätze belegt sind.** In den beiden AVR-Läufen von
Arduino #2995 begrenzt das Sendefenster den weiteren Nachschub.
Für den [Prüfer](solo_credit.py) zählen die tatsächlichen Enden der
Quittungen auf der simulierten Leitung.

## Beobachtung je Fahrt

Beide Verläufe teilen sich die Vorgeschichte bis zur Pause vor N238.
Die Werte der Tabelle stimmen bei 275 und 500 ms überein.

| Ereignis | Je Fahrt |
|---|---:|
| V2-Pakete N15 bis N273, einschließlich der drei Abschlussbefehle | 259 |
| Nutzdaten einschließlich V2-Rahmen | 5.666 Byte |
| Vollständige nummerierte Quittungen und Aufrufe des Befehlsverteilers | je 259 |
| Höchstens gleichzeitig offene Pakete und Bytes | 5 und 110 |
| Zeitfenster mit 40 belegten Bewegungsplätzen | 83 |
| Längstes dieser Fenster | 108.592 Takte (6,787 ms) |
| Darin für TX veröffentlichte bzw. vollständig versendete Quittungen | 73 bzw. 67 |
| Fenster mit genau einem neuen Paketstart | 61 |
| Fenster ohne neuen Paketstart | 22 |
| Begonnene G1-Aufrufe während Vollbelegung | 68 |

Der [V2-Referenzhost](../solo_endpoint_binary.py) erlaubt fünf offene
Pakete. Fünf der hier verwendeten G1 zu je 22 Byte belegen 110 von
127 Byte Hostkredit. Der Prüfer belastet jedes Paket ab dem ersten
Startbit mit seiner ganzen Länge und gibt den Platz erst nach dem
letzten Bit des passenden `ok N` mit Zeilenende frei. Er verknüpft
[komplette empfangene Rahmen und Fletcher-Prüfsummen](../solo_endpoint_print_check.py)
mit der [Ausgabe vom TX-Ring bis zur Leitung](wait_actual.md).
Im V2-Abschnitt liegt zwischen ACK78 und ACK79 einmal
`busy: processing`. Ein `wait` kommt nur im Vorlauf vor. Beide
Meldungen geben in diesem Modell keinen Kredit frei.

## Welche Quittung noch nachwirkt

Bei jedem der 68 G1-Aufrufe N mit voller Bewegungsqueue wurde das
eigene ACK bereits vor Aufrufbeginn für TX veröffentlicht. Sein
Leitungsende kann später liegen. Es erlaubt N+5. Für N+6 braucht
der Host das ACK zu N+1. Dessen Veröffentlichung lag in allen 68
Fällen **erst nach der ersten Platzfreigabe**, mindestens 66.896
Takte danach. Bis zum Start von N+6 vergingen ab dieser Freigabe
mindestens 72.069 Takte. Das sind beobachtete Abstände in diesen
Abläufen. Sie bilden keine allgemeine Antwortfrist.

Bei N61 dauerte es vom Aufruf bis zum freien Platz 80.283 Takte.
N62 bis N66 waren bis dahin bereits vollständig auf der Leitung
angekommen. ACK62 wurde 74.173 Takte nach dem Freiwerden für TX
veröffentlicht. N67 begann weitere 5.173 Takte später. Auch bei
46 anderen Aufrufen waren beim Freiwerden bereits fünf Folgepakete
angekommen. Die Zahl der noch ungelesenen Bytes im Software-Ring
lässt sich daraus allein nicht ablesen.

## Reichweite und Wiederholung

Für jede Nummer liegt zwischen der Veröffentlichung ihres ACK und
der des nächsten ACK genau ein Eintritt in den Befehlsverteiler,
für N273 genau einer bis zum Ende. Die Zuordnung setzt die reguläre
FIFO-Reihenfolge voraus. Der Prüfpunkt am Verteiler enthält die
Uhrzeit, keine Kopie des Befehls. Die [Bewegungsbilanz](../solo_endpoint_pause_check.py)
behandelt geteilte Einträge und Warteeinträge getrennt. Das ACK
belegt weder eine bereits eingereihte Bewegung noch deren Abschluss.

Die Belegung der beiden G-Code-Plätze wird hier nicht direkt
aufgezeichnet. [Ein eigener Test](https://github.com/Nibbels/Repetier-Firmware/blob/cda20817cd702d927698065ec72a412431242053/coordination/tasks/Task0032-print-flow.md#volle-queue-empfang-und-wiederholung)
erzwingt beide belegten Plätze und prüft auch die Wiederholung
beschädigter Befehle. Die vollständigen Fahrten hier enthalten
keine Wiederholung. Für den realen Repetier-Server, Daten außerhalb des
Sendefensters, andere Paketlängen und Hardware gelten eigene Prüfungen.

Ab `research/task0032-ports` funktionieren die sechs Grenztests mit
`python3 -B -m unittest joint.solo_credit_test`. Für
`python3 -B -m joint.solo_credit observe4` werden die vier Dateien
`pause-275.json`, `pause-275.obs`, `pause-500.json` und `pause-500.obs`
aus dem [Kaltstart mit Nebenaufzeichnung](wait_observe.md) benötigt.
Der Prüfer kontrolliert vor jeder Auswertung die beiden zugehörigen
Prüfsummen.

SHA-256 der Zeile SOLO_CREDIT einschließlich LF
`c2f1527eafca6c09f09c301a2b2859c4f509be90b272a99e3dfe81435ebaf54c`.
