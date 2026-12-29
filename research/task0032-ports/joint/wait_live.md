# X44 · Belegte Queue im Referenzjob bei `0xec26 × 0xe438`

**Für jeden der 256 G1 von N15 bis N270 ist der Empfang bis zur
ersten Lücke unter den folgenden Bedingungen abgedeckt.** Bei der
normalen Übernahme eines belegten Queue-Eintrags wartet Timer1
hier nicht auf die Z-Korrektur. Das erste RX endet auf den 10.196
gemeinsamen Timer0-Phasen bei TX bis 84 spätestens nach **568
Takten**. Die gewählte Stelle liegt im alten Timer1 direkt vor
dessen CLI bei `0xec26`. Der Vordergrund wartet vor der CLI der
Heizfreigabe bei `0xe438`. Die Lücke entsteht bereits im alten
Timer1, unabhängig von der Länge der späteren Heizfreigabe.

## Was bei der Übernahme gelten muss

* Es gelten die [Geometrie und der normale Ablauf](wait_job.md)
  der einen V2-Referenzschicht ab dem ersten M400. Das externe
  Testgitter, Referenz und manueller Offset null, 1.280 Schritte/mm
  in Z, nominales Z = 256 und eingeschaltete Kompensation mit
  Queue-Schwelle 320 bleiben erhalten. Keine zusätzliche Z- oder
  Direktbewegung, kein Fehler, kein Scan, keine fremde Änderung
  von Zielen, Kalibrierung, Queue oder Freigaben.
* Der [reguläre Timer1-Pfad](../solo_tx_slots.md) hat anfangs keinen
  aktiven Eintrag. Beim geschützten Belegungstest ist mindestens
  ein Eintrag in der Queue. Das sind zwei verschiedene Prüfungen.
  Für den tatsächlich gelesenen Slot gelten QueueTaskId null bei
  `0x31412` und [Bit 7 frei](faultflags.md) im Byte bei `0x31420`.
  Beide Werte des Aufwärmbits sind zulässig. Objektbesitz, Register,
  Stack und die Zugriffe auf den Slot müssen gültig bleiben.
* Bei TX-Auswahl ist der Empfänger ohne Rückstand. Das erste Byte
  wird während TX fertig, weitere folgen frühestens alle 640 Takte.
  RX bleibt freigegeben. Für die spätere Verarbeitung muss der
  Softwarering Platz haben. Es gelten die [Betriebsbedingungen](progress.md)
  mit wacher CPU, regulärem Timerbetrieb, warmem PWM-Raster und
  autonomer E-Uhr bei Intervall 36 ohne erneute Freigabe. Die
  Zeitrechnung endet beim ersten RX-RETI vor dem nächsten möglichen
  Byteende.

## Von den Fahrzielen zum Z-Test

Der [Prüfer](wait_live.py) ruft die [Auftragsprüfung](wait_job.py)
auf und bindet deren vollständige Ergebniszeile. Das ergibt 9.174
nominelle X-Schritte. Die Form beginnt bei null, bleibt nichtpositiv
und fällt gegenüber jedem früheren Wert um höchstens acht Schritte.
Bei einem SenseOffset von 0 bis 300 µm umfasst der gerundete
Versatz 0 bis 384 Schritte. Jeder angewandte Korrekturschritt geht
um eins zum aktuellen Ziel. Aussetzen ist zulässig.

Die folgenden drei Rechnungen sind Alternativen. Die Zahl der
Wertepaare zählt auch eingeschlossene Zwischenwerte. Sie gibt keine
Häufigkeiten im Druck an.

| Bedingung für den SenseOffset | Ziel und angewandter Wert | Ziel minus angewandter Wert | Geprüfte Paare |
|---|---:|---:|---:|
| Bis 300 µm mit Freigaberegel | −8 bis 384 | −8 bis 38 | 17.694 |
| Stets 0 bis 180 µm | −8 bis 230 | −238 bis 238 | 57.121 |
| Stets 0 bis 244 µm | −8 bis 312 | −320 bis 320 | 103.041 |

Die erste Zeile setzt den ausgeglichenen M400-Start und die
[Freigabe der Erhöhungen](wait_mesh_gate.md) voraus. Der Offset
sinkt nicht. Bis zum nächsten beobachteten Gleichstand darf er
nur um höchstens 25 µm steigen. Der größte Anstieg der Form von
sechs Schritten und der Offsetzuwachs von höchstens 32 ergeben
zusammen 38. Der ausgeglichene Start schließt auch einen älteren
blockierten Abwärtsauftrag aus.

Die beiden anderen Zeilen brauchen unabhängig von der Reihenfolge
nur den angegebenen **tatsächlichen** Wertebereich über den ganzen
Abschnitt. Bereits am Anfang müssen Ziel und angewandter Wert in
demselben Intervall liegen. Die Konfiguration einer Obergrenze
allein genügt dafür nicht. Bei 245 µm erlaubt die gröbere Rechnung
Ziel 314 und angewandten Wert −8. Die Differenz 322 reicht für den
direkten Nachweis nicht mehr. Die erste Zeile bleibt davon unberührt.

Für jedes Wertepaar prüft der Lauf die [verknüpfte Entscheidung](zqueue_entry.md)
und die Quellbedingung auch ohne blockierenden Anschlag. Eine Flanke
vor dem Test verringert den Betrag. Bleibt die Flanke aus, gilt die
gleiche Obergrenze. Die zulässigen Fälle sind Gleichstand, Ziel null
sowie die positive und die negative Differenz bis einschließlich 320.
Ab der Rückkehr aus TX liegen damit sieben Pflichtöffnungen spätestens
bei **169, 171, 173, 175, 178, 180 und 182** eigenen Timer1-Takten.

## Empfangsfristen ab TX-Auswahl

Auf den gemeinsamen Phasen werden COMPB (B) und Überlauf (O) erst
ab Takt 1.532 fällig. Nur COMPA (A) kann vor RX gewinnen. Die zweite
Öffnung genügt. Einschließlich des E-Dienstes und RX sind das
84 + 171 + 231 + 82 = 568 Takte. Für alle 16.384 Phasen verwendet
der Prüfer die [beiden Suchen über die Dienstreihenfolgen](zqueue_rx.md).
Die 74er-Zeile verlangt die [engere TX-Bedingung](txready.md).

| TX bis | RX1-Ende auf 10.196 Phasen | RX1-Lesung ohne Synchronisierung in B | RX3-Ende bei fortdauerndem Rückstand | Phasen bei voller B-Dauer | Alle Phasen ab erster A-Auswahl |
|---:|---:|---:|---:|---:|---:|
| 74 | 558 | 1.202 | 1.570 | 14.480 | 1.083 |
| 84 | 568 | 1.212 | 1.580 | 14.440 | 1.093 |

**Alle 16.384 Phasen** sind auch bei beliebig frühem A abgedeckt,
wenn B vor RX1 keine Timer3-Synchronisierung benötigt. Bei normalem
Timer3 mit Teiler 256 ohne Fremdzugriff reichen beispielsweise TOV3
frei und TCNT3 höchstens 65.529 bei TX. Der nächste Überlauf liegt
dann frühestens bei 1.537. Selbst mit voller B-Zeit ist ein B vor
RX1 bis 1.325 beendet. Die erste Lesung bleibt mit den kürzeren
B-Zeiten strikt vor 1.280, die Lücke spätestens nach RX3 vor 1.920.
Bei voller B-Dauer ist die letzte Tabellenspalte eine alternative
hinreichende Bedingung. Die übrigen Phasen ohne solche Bedingungen
sind durch diese Rechnung allein offen.

## Vier Programme und Geltungsbereich

Die Quellprüfung verwendet den Stand von Arduino #2995. Für #2995,
Native #1431, Arduino #3000 und Native #1436 erzeugt der Prüfer
die Graphen der sieben Vektoren getrennt aus dem jeweiligen Archiv.
Er kontrolliert die Timer1-Selbstsperre, die Auswahlen im Graphen
mit 38.254 Timer1-Zuständen und die Dienstzeiten von O, RX und TX.
An allen 8.679 unterschiedlichen Adressen einschließlich Vektorsprüngen
und IN/CLI der Heizfreigabe stimmen Befehle, Operanden und Flashbytes
überein. Für A und B gelten die [vorher ermittelten Zeitgrenzen](timer.md)
einschließlich der [PWM-Bedingungen](pwmprice.md).

Mit den [Referenzeingaben](../solo_auto.md#wiederholen) und aktiven
Assertions erhält `joint/wait_live.py` den Quellordner und die vier
Archive in obiger Reihenfolge. Die [Tests](wait_live_test.py)
prüfen unter anderem die Schwelle 320, beide Richtungen, das
Aufgaben- und Flagbyte sowie die Zeitgrenzen. SHA-256 der sortierten
JSON-Zeile einschließlich Zeilenumbruch ist
`0858e32d3c98708926ac6a6bb5130c851320b2f1f92ee7d284fcf831831d377e`.

Die Prüfung setzt Belegung und die gelesenen Slotwerte im Einzelfall
voraus. Sie zeigt weder, wann dieses Adresspaar tatsächlich auftritt,
noch die vollständige Empfangsfolge nach der Lücke. Leere Queue und
Sonderaufträge liegen außerhalb dieser Aussage.

`conditional=True`, `occupied=True`, `firstGapOnly=True`,
`runHistory=False`, `physicalAcceptance=False`, `releaseProof=False`.
