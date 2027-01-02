# H1 · Höchstens ein Widerruf vor DIR bei erneutem Z-Ziel

RF2000-X44 Solo, 02.01.2027, 64cd6eef. Auch auf dem kurzen
Z-Pfad ohne Mesh-Abfrage kann derselbe letzte Vorwärtspuls
**keinen zweiten Widerruf vor der Richtungswahl** tragen.
Ein einmaliger Widerruf bleibt für kurze Wege möglich, soweit
ihn die bisherigen Untergrenzen betreffen.

Es gelten die [Bedingungen für den laufenden Nachlauf](reloc_lower_warm.md).
Der letzte positive Schritt hinterlässt p = 0, h = 1 und ein
scharfes Vergleichsziel ohne weiteren Warteabschnitt. Die leere
Queue bleibt leer, keine neue E-Buchung und kein anderer Besitzer.
Z ist vor jeder Freigabe ausgeglichen. Der Grund eines Widerrufs
ist jeweils ein neues Z-Ziel aus der regulären periodischen
Berechnung. Keine Pause, Störung oder verschachtelte Bedienung.
Die Aussage setzt die erneute Freigabe voraus.

## Zwei Wege zur Wiederfreigabe

Nach dem ersten drain stehen p = −1 und h = 0. Der Widerruf
löscht draining, der Saldo bleibt gleich. Bleibt die Richtung
noch vorwärts, gibt es bis zur erneuten Freigabe zwei Fälle.

1. COMPA hat den einzelnen Gegenschritt bereits abgelehnt.
   Der Weg ab 0x2b36a löscht OCIE0A. Kein neuer Warteabschnitt,
   keine Flanke und kein Schreiben von OCR oder Saldo. Bei
   der Wiederfreigabe gilt die [Rechnung zum Neustart](reloc_lower_dir.md).
   Das Flag wird spätestens nach 192 Takten fällig.
2. COMPA war noch nicht dran. Das alte Ziel bleibt scharf.
   Bei h = 0 springt setLeadSteps direkt zur Rückkehr bei
   0x18344. In drain wird die Freigabe bei 0x18362 gesetzt,
   OCIE0A bei 0x1836a gelesen und startTimer übersprungen.
   Die Frist läuft ab der alten TCNT0-Probe weiter.

## Untergrenze im zweiten Fall

| Ausgeführter Abschnitt | Mindestens CPU-Takte |
|---|---:|
| Nach dem ersten TCNT0-Lesen bis zum offenen Aufruf vor dem ersten Widerruf | 1.401 |
| Neues Warte-CLI bis nach drain mit h = 0 | 108 |
| Bis einschließlich Aufruf der periodischen Bedienung | 55 |
| Dienstanfang bis einschließlich Aufruf der Z-Berechnung | 332 |
| Z-Berechnung bis zur Rückkehr bei aktiver Veröffentlichung | 251 |
| Rest der Bedienung und Beginn der nächsten Prüfung | 584 + 6 |
| **Summe** | **2.737** |

Der [Prüfer](reloc_lower_rearm.py) berechnet die beiden getrennten
Intervalle auf beiden Bildern. Für den eigentlichen ersten
Widerruf, weitere Schleifen und die eingestreute Z-Bewegung
wird keine Zeit angesetzt. Selbst so ergeben sich 1.336 Takte
ab dem CLI des zweiten Versuchs. Die Veröffentlichung kann
auch in einem späteren regulären Durchlauf erfolgen. Dann
sind die zusätzlichen Durchläufe ebenfalls unberechnet.

Das alte Flag ist spätestens nach 2.688 Takten fällig. Bis zum
offenen Aufruf bei 0x1149c vor einem zweiten Widerruf verbleiben
damit mindestens 49 Takte. Wie beim ersten Versuch öffnet auch
der reguläre Timer1 für COMPA. Ist die Richtung bereits gesetzt,
kann der Widerruf allein die fällige Flanke nicht verhindern.
Damit ist die Wiederholung vor DIR ausgeschlossen. Die Rechnung
begrenzt weder die Wartezeit auf Z-Ausgleich noch die gesamte
Dauer von M400 und belegt keinen tatsächlich erreichten ersten
Widerruf bei geändertem Offset.

## Wiederholung

Wie bei [laufender COMPA](reloc_lower_warm.md#wiederholung).
16 Gegenproben auf beiden Bildern zusammen.

    python3 -B parallel/a/reloc_lower_rearm.py "$FW" "$OBJDUMP" 3006.zip 1442.zip 3007.zip 1443.zip
