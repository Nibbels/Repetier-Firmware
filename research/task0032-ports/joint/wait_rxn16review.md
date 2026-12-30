# X44 · Zusammenhängende Empfangsprüfung für N45 bis N61

**374 weitere Bytes erfüllen im geprüften Profil die Lesefrist.**
Ab N15 sind es damit 1.034 V2-Bytes pro Referenzfahrt. Die kleinste
rechnerische Reserve der ersten Lesung in den 17 zusätzlichen
Paketen beträgt 20 CPU-Takte. Die folgende Tabelle unterscheidet
die Schranke ab dem ersten Ende einer Folge und das tatsächlich
beobachtete Alter eines Bytes bei der UDR0-Lesung.

| Pakete | Erste Lesung | Zweite | Dritte | Größtes gemessenes Alter | Nachweis |
|---|---:|---:|---:|---:|---|
| N45–46 | 1.259 | 1.517 | 1.656 | 403 | [ADC und Konstantfahrt](wait_rxcruisespan.md) |
| N47–48 | 1.253 | 1.511 | 1.650 | 532 | [Dritte E-Buchung](wait_rxbrakespan.md) |
| N49 | 1.079 | 1.337 | 1.476 | 351 | [Bremsbeginn](wait_rxbrakespan.md) |
| N50–55 | 1.248 | 1.505 | 1.644 | 499 | [Offene Temperaturverwaltung](wait_rxbrakehot.md) |
| N56 | 1.253 | 1.511 | 1.650 | 650 | [ADC bei B27936](wait_rxbrakeend.md) |
| N57 | 1.025 | 1.283 | 1.422 | 163 | [Vor dem Richtungswechsel](wait_rxbrakeend.md) |
| N58–61 | 1.217 | 1.356 | 1.440 | 516 | [N16 mit Advance](wait_rxn16span.md) |
| Grenze | 1.279 | 1.919 | 1.919 | 1.279 | Abzüglich 33 Takte bis UDR0 für die Auswahl |

## Was der gemeinsame Lauf prüft

Der [Prüfer](wait_rxn16review.py) verbindet sechs markierte
Ergebniszeilen auf Arduino #2995 mit den vier gespeicherten
V2-Fahrten. Die Zeilen müssen die richtigen SHA-256-Werte samt LF
haben. Die erste bindet den [Eingang bis N44](wait_rxnextspan.md).
An jedem Abschnittsende müssen Bytezahl, letztes und folgendes Ende
mit der jeweiligen Fahrt übereinstimmen. Jedes neue Paket enthält
genau 22 Bytes im Abstand von 640 Takten. Die Übergänge zwischen
den Paketen haben mehr als 1.919 Takte Abstand.

Für jedes Byte werden Inhalt, Ankunft, zugehöriger Vektor 25,
UDR0-Lesung bei Auswahl + 33 und Ende bei Auswahl + 82 geprüft.
Bei Gleichstand mit dem nächsten Byteende läuft die Folge weiter.
Der Prüfer kontrolliert das Einzelalter und zusätzlich die Schranke
für die jeweilige Position in der Folge.

Nur einmal pro Fahrt beginnt bei N45 bis N61 eine zweite Lesung
mit schon wartendem Byte. Im Paket N56 endet Byte 7 bei
C + 4.293.427. Die Lesung erfolgt nach 650 Takten, zehn Takte
nach Ende von Byte 8. Dieses wird 94 Takte nach seinem eigenen
Ende gelesen. Damit dauert die Folge bis zur zweiten Lesung
734 Takte. Für alle vier Fahrten stimmen sämtliche Paketmaxima
und die Anzahl dieser Fortsetzungen überein. C ist 120.474.342.

## Aussagegrenze und Wiederholung

Die statischen Grenzen setzen die verlinkten Rückkehrzustände,
E-Freigaben, Queue, Z- und Temperaturbedingungen, Kalender und
das normale V2-Profil voraus. Die Messwerte liefern einen
zusätzlichen Gegencheck. Sie beweisen diese Bedingungen nicht für
andere Abläufe. Der erste unberücksichtigte Byteabschluss gehört
zu N62 bei C + 4.706.306. Der Übergang ab X1433 ist gesondert
zu untersuchen. Keine Übertragung auf andere Bilder oder den
realen Server und keine Hardwarefreigabe.

Die Eingaben sind das Verzeichnis mit den vier Referenzspuren
und je eine vollständige Zeile in der Reihenfolge
`NEXTSPAN`, `CRUISESPAN`, `BRAKESPAN`, `BRAKEHOT`, `BRAKEEND`,
`N16SPAN`. Aktive Assertions sind erforderlich. Der Abgleich
liest die gespeicherten Nachweise ohne einen weiteren Bootlauf.
SHA-256 von `WAIT_RXN16REVIEW` samt LF
`6081f501a363805921e9113a474068f1ca5fe57c9e06195060cc2dfe78f3bdd1`.
Die [Gegenproben](wait_rxn16review_test.py) behandeln auch
Gleichstand, ein viertes wartendes Byte und geänderte Nutzdaten.
