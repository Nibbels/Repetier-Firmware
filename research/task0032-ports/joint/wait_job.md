# X44 · Welche Z-Aufträge vor N21 möglich sind

**Der [vorbereitete Verlust](wait_prior.md) kann bei der
[V2-Referenzfahrt](../solo_endpoint_print.md) unter den unten genannten
Bedingungen nicht entstehen.** Im Empfangsring warten N18 bis N20.
Von den binären Bewegungen können bisher nur N15 bis N17 ausgeführt
worden sein. In diesem Abschnitt ist schon der negative Z-Impuls
ausgeschlossen. Beim verwendeten Testgitter ist die Queue während aller
256 Bewegungen frei von diesem Wartegrund, auch bei veränderlichem
SenseOffset.

Der [Prüfer](wait_job.py) verbindet den Quellstand von Arduino #2995
mit den beiden echten Host-Konstruktoren und dem externen Profil. Die
68 ASCII-Bytes enden nach M400, M114 und der Zeilenvorgabe. Die ersten
drei G1 enden am Leseindex 134. Die nächsten drei belegen 66 weitere
Bytes, davon im [früheren Einstieg](wait_prior.md) zunächst 61. Das
setzt eine lückenlose fehlerfreie Vorgeschichte ab demselben Ringanfang
voraus. Alle 256 binären G1 werden auf Felder, absolute Ziele und beide
Prüfbytes kontrolliert. Eine Bestätigung allein belegt keine Bewegung.

## Ab dem ersten M400

Vorausgesetzt sind der erfolgreiche normale Vorlauf mit G28, die
ausgeführten absoluten Millimeterziele, 152,38 Schritte/mm in X und Y,
1.280 in Z, keine Koordinatenverschiebung und dieselbe nominelle Bahn
ohne zusätzliche Z- oder Direktbewegung. Die Achsen bleiben referenziert.
Ein zugelassenes Messprofil, Kalibrierung, manuelle Werte, Referenz,
Anschlaggrenzen und aktive Kompensation bleiben erhalten. Keine Pause,
Störung, Bedienung, Profilumschaltung, ausstehende ältere Rücksetzung
oder fremde Veröffentlichung. Die ersten geeigneten Bewegungen der
Auswahl gehören zu dieser Schicht.

* `finishMotion` veröffentlicht nach leerer Queue noch einmal das Ziel
  am Endpunkt. Bei regulärer Rückkehr ist dort keine Korrektur mehr
  ausführbar. Das schließt eine am Anschlag blockierte Differenz ein.
  Die [vorhandene Auswertung](../solo_endpoint_print_check.py) verlangt
  für den Binärlauf vor N15 X = 1.432, Y = 0, nominales und motorisches
  Z = 256, Ziel und angewandten Betrag null und E netto null.
* Die Schichtverfolgung beginnt nach der Referenzfahrt bei 1.280.
  Der erste bestätigte Extrusionszug setzt den Beginn des Ausblendens
  auf die vorbereiteten 256 Schritte. Bei gleichbleibendem nominalem
  Z = 256 bleibt die Form in beiden Fällen vollständig erhalten.
  Bei Relief null ist auch der Rückgabewert am Ende der Ausblendung null.
  Die Ausführung an derselben Höhe kann kein tieferes erstes Modellniveau
  melden. Damit entfällt der Rücksetzgrund `Lower` in
  `PressureFeatures.cpp`. Der gerundete Gesamtversatz kann nur wachsen.
* N15 führt von 1.432 um 1.402 Schritte zurück auf 30. N16 und N17
  enden bei 61 und 91. Liegt die erste X-Stützstelle bei mindestens
  **1.432** Schritten, bleibt die Form für jedes feste Y konstant,
  unabhängig von den hinteren Spalten und vom Gesamtrelief.
  Eine erste Spalte bei 15 mm genügt sogar bis einschließlich N88.
  Die Gitterkoordinate wird auf 2.285 abgeschnitten, das Fahrziel
  15 mm bei N89 dagegen auf 2.286 gerundet.

## Beide Richtungen getrennt

Der Prüfer nimmt den Ausgangspunkt und alle 9.174 nominellen
X-Schritte der [Bewegungsfolge](../solo_booking.md) in Reihenfolge.
Für die Formwerte h zählt der größte Abfall von einem früheren auf
einen späteren Wert. Für den Anstieg wird die Differenz umgekehrt.
Die Vordergrundaufrufe übernehmen gesperrte XYZ-Proben und
veröffentlichen seriell. Dazwischen können beliebig viele Schritte
fehlen oder Werte mehrfach vorkommen. Beides kann die Grenzen
nur verkleinern oder gleich lassen.

Für das Ziel q und den angewandten Betrag a gilt bei einem Abfall von
höchstens D stets **a − q ≤ D, soweit die Abwärtskorrektur beweglich ist**.
Ein nicht abnehmender Offset vergrößert keinen Abfall. Beginnt a
höchstens beim ersten q, kann es nie über das Maximum der bisherigen
Ziele hinausgehen. Jeder Korrekturschritt geht um eins zum aktuellen
Ziel. Beginnt a höher, muss die negative Richtung bei normaler Rückkehr
des M400 gesperrt gewesen sein. Am referenzierten Z gilt dafür allein
die untere Softwaregrenze. Ohne nominelle Z-Bewegung bleibt der Motor
dort stehen, bis ein Ziel mindestens a erreicht. Auch die Queue wartet
während dieser Sperre nicht auf Z. Ab dann greift die erste Rechnung.

Für die Gegenrichtung wird zusätzlich der ausgeglichene Ausgang wie in
der Referenzfahrt vorausgesetzt. Seit dem letzten beobachteten
Gleichstand kann der Offset nach der [Freigaberegel](wait_mesh_gate.md)
um höchstens 25 µm steigen. Der geringste seither veröffentlichte
Zielwert begrenzt a nach unten. Damit genügt der größte Anstieg der Form
zuzüglich 32 Schritten bei Grundversatz null, sonst höchstens 33.
Ein anfangs elektrisch gesperrter positiver Altauftrag mit späterer
Freigabe wäre davon nicht erfasst.

| Abschnitt des Testgitters | Abfall | Anstieg | Beweglicher Rückstand negativ | Rückstand positiv bei ausgeglichenem Start |
|---|---:|---:|---:|---:|
| Bis N17, Empfang von N21 wie vorbereitet | 0 | 0 | 0 | ≤ 32 |
| N15 bis N270 | 8 | 6 | ≤ 8 | ≤ 38 |

Für den gezielten Wartefall muss der Betrag bei aktivem Ausgleich
über 320 liegen und das Ziel ungleich null sein. Bei einem echten
Korrekturimpuls vor der Prüfung im selben Timer1 müssen es davor sogar
mindestens **322 Schritte** sein. Der Impuls verringert den Rückstand,
während der Vordergrund kein neues Ziel setzen kann. Das schließt die
angesetzte Kombination aus Z-Impuls und Warten aus. Ein Aufruf ohne
Warten kann dieselbe Öffnung durchlaufen. Andere Profile, Druckfolgen,
UART-Verluste und die Dauer dieses anderen Rückwegs bleiben gesondert
zu prüfen.

## Nachprüfung

Ab `research/task0032-ports` mit aktiven Assertions und dem
[Referenzquellstand](../solo_auto.md#wiederholen) als einzigem Argument
von `joint/wait_job.py`. SHA-256 der sortierten JSON-Zeile einschließlich
Zeilenumbruch ist
`8b8ff4f3c9b783cdfc239978a9d1f068be3f9797dbe4f392ae869164826e332c`.
Die neun [Tests](wait_job_test.py) in `joint.wait_job_test` umfassen
auch zu früh wechselnde Gitterspalten, veränderte G1, Richtungswechsel
und kleine vollständige Verläufe mit blockiertem Anfang.

`conditional=True`, `runHistory=False`, `physicalAcceptance=False`,
`releaseProof=False`. Die Rechnung verwendet die Quellen und Eingaben
der Simulation. Sie erzeugt keinen neuen vollständigen Drucklauf.
