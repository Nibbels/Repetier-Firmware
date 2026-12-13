# Task0032 · Rückzug, Nachschub und Stopp bis zum Folgeauftrag

## Entscheidung vom 13. Dezember 2026

**Planer, Nachschubmessung und Firmware bleiben unverändert.** Bei gleicher Bahn und gleichen G1-Bytes dauert die Bewegung mit sieben verzögerten Befehlsgruppen 54,499 bis 73,297 ms länger. Beim Start der ersten verzögerten Gruppe sind vier Plätze belegt, in der Referenz 39. In beiden Fällen läuft der Ring erst am regulären Ende leer. Eine längere Sendepause leert den Ring vollständig. In diesem getrennten Versuch durchläuft die Firmware vier Anlaufeinträge und setzt die Bewegung am richtigen Ziel fort.

Die Ergebnisse erweitern [8X/4E mit geregeltem Vorschub](Task0032-xe-flow.md) und die [drei Vorarbeiten](Task0032-motion-handover.md). Sie enthalten keinen Vergleich mit einer neuen Pacing-Formel. Der Zeitunterschied allein rechtfertigt keine Änderung. Die Freigabe nach [Abschnitt H](Task0032.md) bleibt offen.

## Gleiches Programm, zwei Ankunftsverläufe

Auf jedem Board laufen die gleichen 128 absoluten Binary-G1 in vier Varianten mit 0 oder 20 ms Advance. Vorher fahren drei bereits vorbereitete X-Segmente mit je 144 Schritten. Der modale Vorschub beträgt 10 mm/s. Jede neue Zeile enthält acht positive X-Schritte. Die E-Kalibrierung beträgt 256 Schritte/mm auf RF2000v2 und 280 auf den anderen Boards. Die Tabelle gibt die E-Schritte je Zeile an.

| G1 | 1–16 | 17–32 | 33–44 | 45–56 | 57–72 | 73–80 | 81–88 | 89–96 | 97–112 | 113–128 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| ΔE | 1 | 3 | −2 | 2 | 7 | 0 | −5 | 5 | 6 | 1 |

Die beiden Rückzüge um 24 und 40 E-Schritte erfolgen während X läuft. Jeweils die folgende Gruppe gleicht die Länge wieder aus. Die normale DMS-Regelung verarbeitet drei simulierte Messungen mit 3.000 Digits ab der dritten Wandlung und sonst null. Beim ersten verzögerten Frame beträgt der veröffentlichte Intervallfaktor 1.101 bis 1.113 in Einheiten von 1/1.024. Er kehrt in allen durchgehenden Läufen auf neutral zurück.

Der Host sendet bei 250.000 Baud mit 127 Byte Kredit, 18 Byte pro Zeile, mindestens 14.400 Takten zwischen Frame-Anfängen und 640 Takten Rücklaufzeit pro Bestätigung. Sieben Frames belegen 126 Byte. Die Referenz richtet sich nur nach diesem Kredit und dem Mindestabstand. In der zweiten Variante dürfen die sieben Achtergruppen ab Zeile 73 frühestens bei 890, 943, 969, 1.023, 1.063, 1.119 und 1.151 ms ab Versuchsbeginn starten. Es gibt keine Rückkopplung von der Ringbelegung auf diese Zeitpunkte.

Gemessen wird von der Aktivierung der ersten neuen Bewegung bis zur Freigabe der letzten. Die IRQ-Spalten geben den Anteil aller Interrupts in genau diesem Fenster an. Verschachtelte Interrupts zählen einmal. Die Differenzen sind vor dem Runden berechnet.

| Board | Advance ms | Referenz ms | Gruppen ms | Δ ms | IRQ Referenz % | IRQ Gruppen % |
|---|---:|---:|---:|---:|---:|---:|
| RF1000 | 0 | 825,485 | 898,782 | +73,297 | 26,35 | 24,73 |
| RF1000 | 20 | 837,376 | 906,018 | +68,643 | 27,03 | 25,45 |
| RF2000 | 0 | 830,868 | 900,093 | +69,225 | 26,52 | 24,99 |
| RF2000 | 20 | 845,863 | 900,362 | +54,499 | 27,11 | 25,84 |
| RF2000v2 | 0 | 832,068 | 900,315 | +68,246 | 26,49 | 24,97 |
| RF2000v2 | 20 | 839,278 | 907,679 | +68,401 | 27,23 | 25,62 |
| RF2000-X44 | 0 | 831,338 | 900,084 | +68,746 | 26,59 | 25,08 |
| RF2000-X44 | 20 | 845,534 | 900,363 | +54,829 | 27,19 | 25,92 |

Alle 16 Kombinationen erreichen 40/40 Plätze. Bis zur Veröffentlichung von Zeile 73 fällt die Belegung im Gruppenversuch auf drei oder vier. Die Zahl der internen Übergaben im geteilten Ringplatz sinkt von 59 auf 55. Jede Ausführung umfasst 1.024 neu geprüfte Perioden und 1.456 X-Schritte einschließlich Vorlauf. Wird zwischen E-Berechnung und Geometrie ein Platz frei, müssen alle möglichen Füllstände dieselbe Sollgeschwindigkeit ergeben. Eine mehrdeutige Vorhersage bricht die Prüfung ab.

- Ohne Advance liegen Stillstandsgrenzen vor den Zeilen 33, 45 und 89. Mit Advance kommen 73 und 81 hinzu. Der Prüfer trennt einen echten Stopp vom zweiten Teil eines geteilten Platzes.
- Ohne Advance entstehen 352 positive und 64 negative E-Pulse. Mit Advance sind es 403 und 115 in der Referenz sowie 404 und 116 bei den Gruppen. Die Nettobilanz ist immer +288. Der maximale beobachtete Vorlauf beträgt 24 Schritte, die maximale offene Schuld 18. Am Ende sind beide null.
- Auf RF2000 ohne Advance im Gruppenversuch fällt der Abschluss des TX-Bytes mit Index 721 bei Takt 16.777.856 mit dem nächsten Schreibzugriff zusammen. Beide Ereignisreihenfolgen sind getrennt geprüft. Die einzelnen Zeitstempel unterscheiden sich, die Schrittbilanzen und die hier zusammengefassten Messwerte stimmen überein. Damit ergeben sich 17 Ausführungen. Der Prüfer hat je 24 gezielt veränderte Spuren abgelehnt, insgesamt 408.

## Gemeinsame Zeit- und Speichermessung

Pro Board steht jeweils das Maximum über die durchgehenden Versuche, bei der UART-Reserve das Minimum. Die beiden Stackspalten sind Byte, alle übrigen Messwerte CPU-Takte bei 16 MHz. Die Maxima können aus unterschiedlichen Ausführungen stammen.

| Board | Stack | SP roh | Timer1 inkl. Unterbrechungen | I-Bit aus | Überlauf bis Quittung | PWM bis Neuprogrammierung | RX bis UDR-Leseende | UART-Reserve |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| RF1000 | 420 | 485 | 5562 | 627 | 1115 | 877 | 866 | 414 |
| RF2000 | 441 | 509 | 5757 | 627 | 1135 | 755 | 892 | 388 |
| RF2000v2 | 444 | 509 | 6010 | 627 | 1117 | 747 | 958 | 322 |
| RF2000-X44 | 448 | 509 | 5815 | 627 | 1108 | 783 | 1015 | 265 |

**Stack.** Gezählt wird ab RAMEND einschließlich des 16-Byte-Rahmens der warm gestarteten Hauptschleife. Der Beobachter wertet Push und abgeschlossene Stackpointer-Schreibvorgänge aus. Beim Schreiben des High-Bytes vor dem Low-Byte kann die rohe SP-Beobachtung vorübergehend tiefer liegen. Auf X44 wurden maximal 448 Byte belegt. Daraus folgt keine neue Obergrenze für den Stack. Die bedingte freie SRAM-Reserve aus der [bisherigen Ressourcenprüfung](Task0032.md) bleibt unverändert. Boot, alle Aufrufketten und beliebige Verschachtelung sind durch diese Stichprobe nicht begrenzt.

**Interrupts.** Alle 27.381 Überläufe von Timer0 und 109.553 COMPB-Ereignisse stimmen mit der Zeitbasis und den protokollierten Diensten überein. Die späteste Überlaufquittung liegt bei 1.135 Takten gegenüber der strikten Grenze 16.384. Die längste PWM-Neuprogrammierung dauert 877 Takte gegenüber 4.032 im Modell. Für COMPA werden aktive Dienste, explizit gelöschte Flags und zusammengefallene Vergleiche getrennt gezählt. Der E-Ausgang ist zeitweise inaktiv. Die Grenze für alle zulässigen COMPA-Ankünfte bleibt offen.

Gleitende Fenster über die ganze Aufzeichnung enthalten maximal 640 von 640, 4.096 von 4.096, 9.961 von 16.384 und 62.328 von 160.000 Takten in Interrupts. Ein 256-µs-Fenster kann also ganz ohne Vordergrund vergehen. Darin können höher priorisierte Interrupts laufen. Das längste beobachtete durchgehend gelöschte I-Bit umfasst 627 Takte.

**UART und Temperatur.** Alle 2.304 Bytes je Ausführung wurden in Reihenfolge verarbeitet, alle 128 nummerierten Bestätigungen vollständig gesendet. Die Reserve ist der Abstand vom abgeschlossenen UDR-Lesen des Bytes i zum Empfangsende von Byte i+2. Der kleinste Wert beträgt 265 Takte auf X44 mit Advance und Gruppen. Von erstem Sendestart bis zur letzten Bestätigung ergeben sich 2.915 bis 2.928 Byte/s in der Referenz und 1.961 bis 1.963 Byte/s mit Gruppen. Das Projektziel von 20.000 Byte/s unter repräsentativer Last bleibt offen. Der hier gewählte Befehlsmix begrenzt den Nachschub bereits durch das Quittungsverfahren und die Ausführungszeit. Pro Lauf wurden 16 Temperaturdurchläufe bei Sollwert null abgeschlossen. Heizleistung und reale Lastwechsel fehlen.

## Wiederanlauf nach vollständigem Leerlauf

Ein eigener Durchlauf gibt Zeile 73 und die Folgezeilen ab 1.070 ms frei. Der erste Versuch endete im bisherigen Beobachter mit `unexpected unpublished slot, 8, 4`. Der [Produktionscode](https://github.com/Nibbels/Repetier-Firmware/blob/33548cc5aaf08be3882e8217510e077a3ce61707/Repetier/Motion.cpp#L124-L131) reserviert nach Ablauf der Entspannungszeit vier Anlaufeinträge. Der bisherige Prüfer für einen durchgehend belegten Ring erwartet den Entwurf direkt am Schreibindex.

Im getrennten Versuch läuft der Prozessor nach Zeile 72 mit leerem Ring und unverändertem Peripheriezustand weiter. Nur die Auswertung wechselt bei 1.060 ms auf die tatsächlich geschriebenen Queue-Daten, Zeiger und GPIO-Flanken. Die Vorläufe deckten auch zwei Fehler im neuen Beobachter auf. Er muss die Belegungsänderungen der Anlaufeinträge mitzählen und die Zeitmarke des Advance-Aufrufs bei jedem Timer1-Eintritt neu beginnen. Für die Schlussmessung wurden alle acht Kombinationen mit derselben Fassung wiederholt.

Bei leerem Ring und Schreibindex 4 liegt der Entwurf für Zeile 73 in Platz 8. Zuerst werden die Plätze 4 bis 7 mit den Wartezählern 3, 2, 1, 0 veröffentlicht. Sie lösen keine Schritte aus. Der Abstand von der Auswahl des ersten Anlaufeintrags bis zur Auswahl des ersten Fahrsegments beträgt 25,000 bis 25,020 ms. Ab dem ersten Bit der neuen Zeile vergehen 31,218 bis 31,783 ms bis zur ersten steigenden X-Flanke. Zwischen Freigabe von Zeile 72 und diesem Sendestart war der Ring 133,245 bis 138,065 ms leer.

Für die folgenden 56 G1 stimmen alle 448 X-Schritte samt Richtung und aktivem Slot. Soll- und Motorzähler gehen jeweils von (2008, 1000, 1000) auf (2456, 1000, 1000). Ohne Advance werden 152 positive und 40 negative E-Pulse gezählt, mit Advance 172 und 60. Jeweils bleiben netto 112. Vor und nach diesem Abschnitt sind Vorlauf und Schuld null. Alle 64 Manipulationen der acht Durchläufe wurden erkannt. Dieser Versuch prüft Belegung, Reihenfolge, Wiederanlauf, E-Bilanz und Endpunkt. Eine unabhängige Rekonstruktion jeder Beschleunigungsperiode nach dem Leerlauf bleibt offen.

## Bestätigter Stopp und erste neue Bewegung

Der Hosttest mit C++11 und UBSan beginnt auf der ausgewählten Stopprückfrage mit der simulierten OK-Leitung. Er verwendet die produktive Tastenabfrage und Entprellung, die OK- und Stoppzweige, `stopPrint`, `finishPrintStop`, das Jobmodell, die äußere Kommandoschleife und die Zulassung einer vorbereiteten G1-Bewegung.

320 Fälle kombinieren vier Uhrstarts einschließlich Überlauf, fünf Zustände der Bewegungs- und E-Abrechnung, vier Verläufe der Objektausgabe, null oder zwei alte Befehle und pünktliche oder um 317 ms verspätete Bedienung. Geprüft sind Nein, Ja, wiederholte Bestätigung, Sperre neuer Befehle bei gleichzeitigem Empfang, Verwerfen alter Befehle, Warten auf das Ende einer Direktbewegung, offene E-Schuld, Positionsabgleich, Abbruch während Z oder Y und fehlende Referenzierung.

Die Auslaufzeit beginnt nach dem Abbremsen und E-Ausgleich. Bei exakt 2.000 ms bleibt die Abschlussmeldung aus. Erst danach wird sie einmal freigegeben. Für die nächste Freigabe müssen danach mehr als 1.000 ms vergangen und die alten Befehle abgearbeitet oder verworfen sein. Nur die äußere Schleife gibt die Ausgabe frei. Ein erneuter Stopp während der Ausgabe widerruft die Heizfreigaben erneut, erzeugt aber keinen zweiten Stoppbericht. Nach Wiederherstellung der mechanischen Voraussetzungen eröffnet erst der erfolgreich veröffentlichte Folgezug den neuen Druck.

Zeit, elektrische Eingänge, Heizer, serielle Ausgabe, mechanischer Fortschritt, Referenzierung und das Ergebnis der Bewegungsplanung werden im Hosttest vorgegeben. Er beginnt bei geöffnetem Dialog und übernimmt den dekodierten Folgebefehl. Die [32 AVR-Stopps](Task0032-xe-flow.md) prüfen die dazwischenliegende Brems- und Auslaufphase separat. Eine durchgehende AVR-Aufzeichnung von der Taste bis zum Folgezug und eine Geräteabnahme fehlen.

## Reproduktion und nächste Grenze

Grundlage sind [Firmware 33548cc5](https://github.com/Nibbels/Repetier-Firmware/commit/33548cc5aaf08be3882e8217510e077a3ce61707), [Canonical 2880](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49153438908) und [Artefakt 16694282269](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49153438908/artifacts/16694282269). ZIP-SHA-256 `1b727d499c909e92a7405ba52eb4e2361d20a32eddf8520e45b6a10d044b1153`. Die vier ELF-Prüfsummen werden gegen die ZIP-Zusammenfassung und die IRQ- und Transportberichte geprüft. Die [13 ergänzten oder geänderten Testdateien](https://github.com/Nibbels/Repetier-Firmware/commit/807cd8a63596dba2839d5b83bc7a76937cfe0dfc) bleiben isoliert. Der [vollständige Prüfstand](https://github.com/Nibbels/Repetier-Firmware/tree/c93eec467aa3503e03e0bcf08695cc5747c69345) enthält zusätzlich die drei Prüfer für Zeitfenster und Wiederanlauf.

| Board | SHA-256 der geprüften ELF-Datei |
|---|---|
| RF1000 | `916f8ce8b8a783ab4ba273b9dea6459bc0d1f51abb1762baf9ae196f67d9328d` |
| RF2000 | `dc566ef1c2a15dad1f19802d8250fe1e5aa7813693adb43941114e05c9f4ff82` |
| RF2000v2 | `64cf299a7b1cc53de533a1d00e3ce3277d8d03792903c1fde39ed7e1c1217c4f` |
| RF2000-X44 | `a49c476ad479e4a43ea253bb3737747b95ee78bea7df2acb66ec6b13ec6d2f09` |

Im vollständigen Prüfstand POSIX, Python ab 3.10 und einen C++11-Compiler mit UBSan verwenden. `ZIP` bezeichnet das unveränderte Archiv und `OUT` ein neues Arbeitsverzeichnis außerhalb des Checkouts.

```bash
set -eu
mkdir -p "$OUT/gap"
python3 -m zipfile -e "$ZIP" "$OUT/evidence"
python3 -B tests/task0032-panel-stop-cycle.py
python3 -B tools/task0032/g1_ratio_matrix.py --archive "$ZIP" --work "$OUT/matrix" --jobs 2
python3 -B tools/task0032/g1_ratio_services.py --work "$OUT/matrix"
for board in RF1000 RF2000 RF2000v2 RF2000-X44
do
    for mode in off on
    do
        python3 -B tools/task0032/g1_empty_restart.py --archive "$ZIP" \
            --evidence "$OUT/evidence" --board "$board" --advance "$mode" \
            --out "$OUT/gap/$board-$mode.json"
    done
done
python3 -B tools/task0032/g1_empty_check.py --archive "$ZIP" --work "$OUT/gap"
```

Die 14 vorhandenen G1- und USART-Testprogramme bestanden. Die Wiederholungen von RF2000 mit Advance bei 10 mm/s und RF2000v2 ohne Advance bei 5 mm/s ergeben dieselben geprüften Ausführungsdaten wie zuvor. Zusätzlich bestanden die CU051-Tests zu Jobzustand, Panel und Objektausgabe, der Panel-Dispatch von 0034 und die 756 Fälle zur Stoppzeit.

Die [Anschlussprüfung](Task0032-joint-service.md) deckt reine E-Bewegungen, Übergänge zurück zu XY/E, eine aktive Heizlast und begrenzte Fenster mit 20.000 RX-Byte/s ab. Die beiden Lastgrenzen des RF2000 und eine dauerhafte Versorgung aller Dienste bleiben offen. Für eine Änderung am Planer fehlt weiterhin der Nachweis eines Vorteils gegenüber dem aktuellen Stand. Die [Entscheidungen zu kurzen Diagonalen und Nachschub](Task0032-motion-handover.md) bleiben bestehen.
