# X44 · Empfang der 16 Konturschichten im AVR-Modell

Der [Empfangsprüfer](solo_contour_wire.py) vergleicht die V2-Daten
der [Konturfahrt](solo_contour.py) mit dem [festen Auftrag](solo_contour_job.md).
In den vier folgenden Läufen auf Arduino #2995 stimmen alle 18.220
V2-Bytes und die 846 nummerierten Quittungen überein.

| Lauf | Pakete | V2-Bytes | Größtes Lesealter in Takten |
|---|---:|---:|---:|
| steady | 211 | 4.546 | 842 |
| pause | 211 | 4.546 | 750 |
| mesh | 212 | 4.564 | 804 |
| mesh-pause | 212 | 4.564 | 729 |

Für jeden Lauf waren höchstens fünf Pakete bzw. 110 Byte offen.
Nach dem ASCII-Vorlauf kamen jeweils drei Meldungen
`busy: processing` und kein `wait`. Die bestätigte Schlussfolge
enthielt M400, die Positionsabfrage und die Rücknahme des Heizziels.
Die gemeldete E-Koordinate von 3,00 mm beschreibt den Auftrag.
Die tatsächlich ausgegebenen E-Pulse müssen separat bilanziert werden.

## Prüfung und Grenzen

`check(data)` erhält die aus JSON gelesene Aufzeichnung von
`Run.record`. Das V2-Fenster beginnt nach 68 ASCII-Bytes am Zustand
bei Takt 120.474.342. Der erste Sendestart folgt 10.000 Takte
später. Jedes Byte belegt 640 Takte. Für jedes weitere Paket ab
N20 zählt der spätere Termin aus vorigem Leitungsende und Ende
der fünf Nummern früheren Quittung zuzüglich 640 Takten.
Die beiden 500-ms-Pausen verschieben N119 um weitere 8.000.000
Takte. Der Prüfer unterstützt auch die zusätzliche Pause von
1.000 ms vor N39 im Fall `mesh-drain`.

Die Prüfung erfasst Ankunft, Nutzwert einschließlich Fletcher-Bytes,
Reihenfolge der UDR-Lesungen und das Lesealter vom Byteende bis zum
Registerzugriff. Für die beobachteten Einzelalter gelten 33 bis
1.279 Takte. Das [Sendefenster](solo_credit.md) zählt vollständige
Rahmen bis zum Ende ihrer Quittung. Statuszeilen verbrauchen
Sendezeit und geben keinen Kredit frei. Für die Quittungszeiten
prüft die Rechnung den verfügbaren Platz auf der Leitung und
die letzte Lesung des zugehörigen Pakets. Sie nutzt die im
Hostmodell aufgezeichneten ACK-Zeiten. Für einen unabhängigen
Vergleich einzelner TX-Registerzugriffe wäre eine zusätzliche
Aufzeichnung nötig.

Die [fünf Tests](solo_contour_wire_test.py) prüfen auch geänderte Bytes,
verfrühte Bestätigungen, fehlende oder doppelte Zeilennummern,
veränderte Pausen und die Lesegrenze. Der Befund gilt für die
vier genannten Modellfahrten mit fehlerfreiem Datenstrom.
Wiederholungen nach Empfangsfehlern und das Verhalten eines
realen USB-Anschlusses bleiben getrennte Prüfungen.
