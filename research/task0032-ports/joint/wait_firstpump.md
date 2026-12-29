# X44 · Vom ASCII-Vorlauf zur ersten binären Antwort

**Unter den folgenden Bedingungen stehen direkt nach ACK15 höchstens
sieben Bytes im Software-Sendering.** Damit hat die [Rechnung ab
N16](wait_ackgap.md) einen bedingten Einstieg für den [V2-Auftrag](wait_job.md).
Die Hardware darf noch ältere Bytes enthalten. Auch die Freigabe
des Sendeinterrupts kann noch gesetzt sein.

## Wann N15 beginnt

Der [Prüfer](wait_firstpump.py) führt die Host-Grenzprüfung und den
Paketversand aus [Route](../solo_route.py) und [Stream](../solo_endpoint_binary.py)
mit vorgegebenen Schleifenzeitpunkten aus. G28 ist der erste Stapel.
Der zweite enthält M104, M105, zwei G1, M400, M114 und `N14 M110*22`.
Die ersten beiden Stapel umfassen zusammen 68 Bytes.

Das Zeitfenster beginnt an der ersten passenden äußeren Schleifengrenze
nach sieben Aufrufen von `executeGCode`. Der siebte gehört bei regulärer
Reihenfolge zu M114. Die Sendeliste des Hosts und das Empfangs-FIFO
der Hardware sind leer. Der RX-Ring in der Firmware darf noch Daten
enthalten. M110 setzt die Nummer im Eingabepfad und belegt keinen
Befehlsslot. Seine Verarbeitung muss an dieser Grenze noch nicht
abgeschlossen sein. Die Übertragung von N15 wartet auf keine
Bestätigung für M110.

| Ereignis | Frühester Takt ab Schleifengrenze |
|---|---:|
| Erneute passende Grenze mit erfüllter Wartezeit | 240.001 |
| Leitungsbeginn N15 | 250.001 |
| Erstes fertiges Byte | 250.641 |
| Letztes fertiges Byte von N15 | 264.081 |

Der Host plant N15 bis N19 in einem Schritt. Die echten Aufrufe können
später liegen, wenn der Vordergrund die nächste Schleifengrenze
später erreicht. Die Zeitwerte sind Untergrenzen im Hostmodell.

## Was aus M114 und älteren Ausgaben wird

Im gesunden Betrieb sperrt eine ausstehende Bestätigung über
`dispatchDeferred` die Ausführung von M114. Die Positionsausgabe kehrt
vor der nächsten äußeren Schleifengrenze zurück. Dort dürfen bis zu
63 alte Softwarebytes anstehen. Eine später veröffentlichte Antwort
für M110 reiht sich dahinter ein. Bis alle alten Bytes entnommen sind,
bleibt der normale TX-Dienst freigegeben. Keine Störung bei blockierendem
Schreiben, kein Abbruch, keine Wiederholung oder fremde Ausgabe.

Für die ersten 240.000 Takte gelten der [warme Leerlauf](../solo_adc_idle.md)
und die [ausgeglichene Z-Korrektur](wait_clear.md) durchgehend. Die
Bewegungsqueue ist leer, der aktive Zeiger, E-Vorhalt und E-Saldo sind
null, COMPA bleibt aus. Kein RX, kein laufender Interrupt am Anfang.
Die [Zeitbudgets](wait_column.md) für die Anzahlen von Timer1, COMPB
und Überlauf gelten mit regulären Timer1-Eintritten und rechtzeitiger
Fortschaltung von COMPB. Ältere Timerflags sind erlaubt.
Für den Vordergrund wird je Lücke bis zur nächsten Auswahl ein Budget
von 557 eigenen Takten vorausgesetzt, auch bei angeschnittenem gesperrtem
Abschnitt oder fortgesetztem Befehl. Es stammt aus der
[Vordergrundrechnung](../solo_adc_wrap.md) mit regulärem Vorlauf.
Die Übertragung dieses Budgets auf das konkrete Fenster bleibt Bedingung.

Der verknüpfte Timer1-Graph hat unter diesen Bedingungen 562 Zustände
mit einer ersten garantierten Auswahl bei `0xe7a4` nach spätestens
202 Takten. Die Prüfung umfasst die Gleichheitszweige beider
Z-Prüfungen im langsamen Korrekturpfad. Bis einschließlich RETI
genügen 693 eigene Takte, eingeschobene Dienste zählen getrennt.

Angenommen, nach 240.000 Takten wartet noch ein altes Byte. Für
jedes alte Byte reichen bis zu 640 Takte mit belegtem UDR, einschließlich
der anfänglichen beliebigen Hardwarebelegung. Bei freiem UDR endet
jede Vordergrundlücke mit einer Auswahl. Auch wenn Timer1 gewinnt,
muss er [vor seiner Rückkehr](wait_directrx.md) einen TX, COMPB oder
Überlauf zulassen. Jedem solchen abgeschlossenen Abschnitt lässt
sich ein anderer Dienst dieser drei Arten zuordnen. Ein weiterer
Abschnitt darf am rechten Rand offen sein.

| Aufwand | Anzahl | Takte je Einheit | Summe |
|---|---:|---:|---:|
| Timer1 | 81 | 693 | 56.133 |
| COMPB | 60 | 850 | 51.000 |
| Überlauf | 16 | 85 | 1.360 |
| Alte Bytes mit Wartezeit und TX-Dienst | 63 | 640 + 74 | 44.982 |
| Vordergrund bei freiem UDR | 63 + 60 + 16 + 1 | 557 | 77.980 |
| Gesamt | | | 231.455 |

Die Summe bleibt **8.545 Takte** unter der Fensterlänge. Selbst bei
618 Takten pro Lücke bleiben fünf Takte, bei 619 trägt diese Rechnung
nicht mehr. Alle Bytes vom Beginn des Fensters sind also schon vor
dem Start von N15 entnommen.

## Wie die letzten vier Bytes verschwinden

Mit M110 und N15 zusammen im RX-Ring veröffentlicht die erste
Empfangspumpe `ok` mit CR und LF an vier einzelnen Stellen im
Zeitablauf. Die zweite veröffentlicht `ok 15` mit CR und LF in einem
Schritt. Ohne TX-Dienst stehen dann künstlich elf Bytes im Ring.
Die beiden Aufrufe brauchen 5.002 und 5.069 eigene Takte. Das ist
eine Kontrolle des Parsers mit angehaltenem Sender.

Für den laufenden Sender beginnt die Rechnung erst mit N15.
Auch bei spätester Verarbeitung von M110 stehen höchstens vier alte
Bytes vor dem ersten produktiven Aufruf. Es gelten die [Bedingungen
der Pumpenrechnung](wait_ackgap.md) mit freiem Befehlsslot, letztem
ASCII-Befehl, zurückgesetztem Modus und Zeilennummer 14. Es gibt
bis zur Veröffentlichung von ACK15 keine weitere Ausgabe. Dazu
gehört auch die Leerlaufmeldung `wait`, die bei leerer Queue nach
mehr als 1.000 ms ohne Daten möglich wäre. Die Mindestwartezeit
des Hosts allein schließt eine solche Verzögerung nicht aus.

Alle 253 Teilstücke des ersten Pakets laufen auf jedem Bild.
Mit durchgehendem Rückstand kosten die produktiven Aufrufe bis
zur Veröffentlichung mindestens 4.874 eigene Takte. Über die
2.097.152 Aufteilungen ergibt sich bei beiden Zeitbudgets und beiden
Intervalllängen jeweils die Grenze von sieben Entnahmen oder einem
bereits leeren Ring. Vier Entnahmen genügen hier. Damit verbleibt
bei der Veröffentlichung allein die neue Antwort im Software-Ring.

## Nachprüfung

Ab `research/task0032-ports` erhält `joint/wait_firstpump.py` die
[Referenzquelle und vier Archive](../solo_auto.md#wiederholen) in
der Reihenfolge 2995, 1431, 3000, 1436. Die Prüfung vergleicht
8.679 Graphadressen und 2.615 Adressen der verknüpften Ausführungen.
SHA-256 der sortierten JSON-Zeile mit LF ist
`3a9d18b9c48ad84b05ced7d23840a1d8caa01c52ca863d49392c87a620c7bf09`.
Die sieben [Tests](wait_firstpump_test.py) laufen mit
`python3 -B -m unittest joint.wait_firstpump_test`.

Der Host wird an der Übergabe geprüft. Eine vollständige Fahrt ab
Start und ein Hardwaretest bleiben offen. `conditional=True`,
`runHistory=False`, `physicalAcceptance=False`, `releaseProof=False`.
