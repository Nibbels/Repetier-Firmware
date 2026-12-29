# X44 · Alter der Z-Korrektur während eines einzigen E-Primärschritts

**Fünf negative Z-Flanken im aktiven Platz genügen für einen
pulsfreien Aufruf bei 15 und 16 und eine Flanke bei 17.** Die
Z-Uhr erreicht dann Stufe 10 und 36.007 Takte bei Vergleich 17.
Die Probe im Timer1 folgt spät genug für die Schwelle 36.012.
Die frühere Annahme von Stufe 15 und 51.017 Takten lässt sich mit
einer zusätzlichen Rücksetzung ebenfalls herstellen.

Der [Prüfer](wait_age.py) übernimmt die beiden
[geplanten Linien mit je einem X- und E-Schritt](wait_singleline.md).
Er gibt die Änderungen des Z-Ziels und einzelne Eintrittsverzögerungen
vor. Alle Z-Flanken, Zwischenvergleiche und Restzeiten entstehen im
Timer1 der vier Programme. Vom Start der beiden Linien an laufen
die Z-Uhr, der angewendete Stand, PL1 und die Stufe gemeinsam weiter.
Der produktive Abschluss enthält den echten Richtungsdienst D von
COMPA. Für die Z-Kontrolle danach läuft nur Timer1 weiter. Die
zusätzlichen E-Pulse, UART und Heizregler sind hier zeitlich offen.

## Fünf Flanken ohne zusätzlichen Eintrittsverzug

Nominales Z ist 1.000, die Motorposition 1.005. Ziel und angewendeter
Stand sind +5. Der Z-Motor ist bereit, PL1 steht negativ. Die erste
Linie hinterlässt einen gehaltenen E-Schritt mit rückwärtigem DIR.
Die zweite Linie ist schon aktiv, wenn vor ihrem 17. Zwischenaufruf
das Ziel auf −322 wechselt. Zu diesem Zeitpunkt sind **327** Schritte
offen. Bei nur 322 zu Beginn wären nach fünf Flanken noch 317 offen
und die Wartepflicht entfiele.

| Zwischenaufruf | Vergleich seit Aktivierung | Stempel nach der Z-Flanke | Nächste Stufe | Nächste Frist ab Stempel |
|---:|---:|---:|---:|---:|
| 17 | 557.073 | 557.617 | 14 | 48.016 |
| 19 | 605.634 | 606.181 | 13 | 45.015 |
| 21 | 651.197 | 651.744 | 12 | 42.014 |
| 23 | 693.759 | 694.306 | 11 | 39.013 |
| 25 | 733.320 | 733.867 | 10 | 36.012 |

Für den ersten Folgepuls reichen die 32.769 Takte bis zum nächsten
Zwischenvergleich noch nicht. Nach Gutschrift abzüglich der Phase 544
stehen 32.225 auf der Z-Uhr. Der neue TOP ist 48.016 − 32.225 =
15.791. Inklusive Vergleichstakt sind das weitere 15.792 bis zum
Treffer bei 605.634. Die folgenden Stempel liegen jeweils 547 Takte
nach ihrem Vergleich. Zuletzt bleiben nur 28.586 bis zum produktiven
Treffer bei 761.906. Nach Abzug von 547 beträgt die Gutschrift dort
28.039. Die Motorposition ist 1.000, der angewendete Stand null.

Der gleichgerichtete negative Zustand kostet im produktiven Timer1
drei zusätzliche Takte und in jedem der beiden pulsfreien Warteaufrufe
sechs. Mit ECMP-Übertrag, anschließend leerer Queue und langem
COMPA-Start folgen nach dem produktiven Treffer 1.716 eigene Takte,
180 für D und 70 bis zum nächsten CTC-Treffer. Die Z-Uhr zeigt bei
15, 16 und 17 genau **30.005, 33.006 und 36.007**. Bis zur ersten
Z-Probe in 17 vergehen ohne zusätzliche Dienste noch 290 Takte.

## Weitere Verläufe und die Rücksetzung

Die Tabelle gilt für eine anschließend leere Queue und einen alten
OCR0A-Abstand zehn beim Scharfstellen. Die zusätzliche Eintrittsphase
gilt jeweils nur für die genannten Z-Flanken vor dem produktiven
Abschluss. Die letzte Spalte zählt die am Vergleich 17 noch
fehlenden Takte bis zur Z-Frist. Die Zeitangaben für D und das
A-Flag beziehen sich auf den Heizbeginn bei null.

| Z-Flanken | Erstes Z-Ereignis im Zwischenaufruf | Zusatz je Flanke | Stufenbyte | Erster Wartevergleich | Offene E-Schritte | D | A-Flag | Alter bei 17 | Fehlen |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 5 | 17 | 0 | 138 | 15 | 3 | −7.160 | −4.352 | 36.007 | 5 |
| 1 | 22 | 400 | 142 | 15 | 3 | −7.160 | −4.352 | 48.012 | 4 |
| 4 | 18 | 190 | 139 | 16 | 2 | −4.159 | −1.344 | 38.994 | 19 |
| 3 und Rücksetzung | 19 | 524 | 15 | 15 | 3 | −7.157 | −4.352 | 51.017 | 0 |

Im letzten Fall liegt die dritte Stempelung bei 718.854. Die Stufe
12 würde nach 42.014 Takten die nächste Flanke erlauben. Vor dem
vorgezogenen Vergleich 760.869 wird das Ziel jedoch gleich dem
erreichten Stand null gesetzt. `stepCorrection` findet keinen Rest
und setzt die Stufe auf 15. Die physische Uhr zählt unverändert
weiter. Nach dem Aufruf verbleiben 1.037 − 574 = **463** Takte,
in denen das Ziel wieder auf −322 wechseln müsste. Der Versuch
setzt die Veröffentlichung voraus. Das bloße Ändern eines Ziels
ohne den dazwischen ausgeführten Aufruf erzeugt diese Rücksetzung
nicht.

Mit altem OCR0A-Abstand null sinkt das Alter bei 17 jeweils um 18.
Ein Restplatz senkt es um weitere 78. Alle 16 Kombinationen erfüllen
bei der betrachteten Zeitbasis die beiden Grenzen für die Schwelle K.
Das Alter bei 17 muss mindestens K − 290 betragen, damit die Probe
bei +290 ausreicht. Es darf höchstens K + 1 betragen, damit der
vorausgehende Aufruf keinen TOP unter 3.000 benötigt. Bei weiteren
Diensten müssen sowohl die tatsächliche Eintrittsphase als auch die
Restzeit neu geprüft werden.

## Abgleich mit den E-Pulsen

Bei drei offenen Schritten und dem ersten A-Flag bei −4.352
liefert eine Auswahl des ersten Pulses zwischen −4.352 und −3.321
genau die [OCR0A-Werte 184 bis 200](wait_compare.md). Für 184
bleiben die ersten acht Takte. Für 200 wäre die Auswahl zwischen
−3.384 und −3.321 nötig. Das rechte Ende lässt die 231 Takte
bis zur Rückkehr bei −3.090 zu. Bei einem Restplatz und Flag
−4.288 bleiben 185 bis 200. Das sind zulässige Zeitbereiche der
Zählerrechnung. Der jeweilige Aufschub bis zur Auswahl braucht noch
eine Ursache. Bei zwei offenen Schritten direkt vor 16 steht schon
mit dem Flag bei −1.344 der Wert 191 fest.

## Woher die vorgegebenen Werte kommen

Die [Profilrechnung](wait_mesh.md) erlaubt bei Z = 1.000,
Ausblendstart 640, Tiefe 340 am tiefsten Punkt und bereits
überschrittenem Ausblendstart der vorherigen Schicht eine Korrektur
von −322. Das Verhältnis 340 / 6.800 liefert in binary32 gerundet
419.430 Einheiten von 2⁻²³. Für den Übertrag genügt der vorbereitete
Anfangsrest 19 × 419.430. Die erste E-Grundbuchung lässt acht
Einheiten bis zur Schwelle offen. Die zweite erzeugt den Übertrag.

Die Zielpaare sind arithmetisch mit diesem Profil und einer
zusätzlichen Offsetänderung vereinbar. Für das erste Beispiel
liefert eine Referenz von 20/128 µm mit SenseOffset 255 µm einen
Zusatz von 327 Schritten und mit SenseOffset null einen Zusatz
null. Der Werkswert der Sense-Grenze von 180 µm reicht dafür
nicht. Bei gleichbleibendem Profil und unveränderten Offsets
bewegt sich X während der langen Periode erst am Ende. Die
[Freigabe einer Offsetänderung](wait_mesh_gate.md), ihre Quelle
und die Veröffentlichung an der nötigen Stelle im Druck sind
gesondert nachzuweisen. Auch der alte ECMP-Rest und die zusätzlichen
Eintrittsphasen sind vorbereitete Eingaben.

## Wiederholung

Mit aktiven Assertions und den [gebundenen Eingaben](../solo_auto.md#wiederholen)
ab `research/task0032-ports` ausführen.

```sh
python3 -B joint/wait_age.py "$W/source" "$W/2995.zip" "$W/1431.zip" "$W/3000.zip" "$W/1436.zip"
python3 -B -m unittest joint.wait_age_test joint.wait_singleline_test joint.wait_activation_test joint.wait_writers_test
```

Die vier Programme stimmen an allen 4.431 abgerufenen
Befehlsadressen und in den 16 Zeitproben je Programm überein.
Die [Tests](wait_age_test.py) prüfen die Stempelung, beide Grenzen
der Z-Frist, die Auswahlbereiche und die Profilwerte.
SHA-256 der sortierten JSON-Zeile mit LF ist
`517a453b8cd8c55cae82bf74fce27bc78f1ebb6ac7b0915eacf0c478b5c38cdb`.

`conditional=True`, `preparedTargets=True`, `runHistory=False`,
`physicalAcceptance=False`, `releaseProof=False`.
