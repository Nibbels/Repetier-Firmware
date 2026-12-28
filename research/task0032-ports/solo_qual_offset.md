# Solo X44 · Aufruferrahmen, Queue und statische Y-Ziele

**Nach Initialisierung des Extruderzeigers bleiben 52 Schreibstellen und 79 Lesestellen mit konstantem Abstand zu Y offen.** Von den [zuletzt 113 und 202 Stellen](solo_qual_pointer.md) entfallen weitere 61 und 123 auf die folgenden Gruppen. Für die Startphase vor der Zuweisung bei 0x35e8a bleiben zusätzlich 17 Leseadressen zu prüfen.

Der [Prüfer](solo_qual_offset.py) verwendet die vollständigen Archive Arduino #2997 und Native #1433 von `22defc3618ba3445c4eafe324529fe8e9aa73f17`. Die [Eingangsprüfung](solo_irq_preserve.md) bindet beide Programme, die [Rahmenprüfung](solo_qual_frame.md) liefert die geprüften Eigenschaften von Y und r1. Für jede Befehlsadresse müssen die neuen Ergebnisse auf beiden Bauwegen übereinstimmen. Mit Python ab 3.11 und aktiven Assertions aus diesem Verzeichnis ausführen.

```sh
python3 -IB solo_qual_offset.py 2997.zip 1433.zip
```

| Herkunft von Y | Schreiben | Lesen |
|---|---:|---:|
| Segmentgeometrie | 14 | 22 |
| Ereignisspeicher | 13 | 33 |
| Aktiver Extruder | 0 | 33 |
| Temperatursollwert | 9 | 15 |
| Bettscan | 2 | 4 |
| Timer3-Momentaufnahme | 4 | 0 |
| EEPROM-Decoder und -Encoder | 14 | 0 |
| Zeiger beim Lesen einer ganzen Zahl | 4 | 6 |
| Wartezustand und Druckabschluss | 0 | 7 |
| Empfangsrahmen | 1 | 3 |

## Von der Segmentnummer zur Adresse

Der direkte Aufruf bei 0x36776 übergibt 0x0816. Der zweite Aufruf bei 0x22df6 verwendet eine der 40 Positionen ab 0x0c63 mit je 65 Byte. Der Schreibindex in 0x168e startet bei null. Die einzige direkte Aktualisierung ab 0x17062 zählt bis 39 und springt auf null zurück. Die Vorbereitung darf den Index viermal weiterschalten. Jeder der Schritte ab 0x22686 hat dieselbe Bereichsgrenze.

Vom Lesen des Index bis zur Multiplikation mit 65 prüft die Rechnung 366 Befehlsadressen und 576 weitere in Hilfsaufrufen. Nur die Potenzreihenroutine leiht sich r16 aus. Sie stellt es vor der Rückgabe wieder her. Der Multiplikationswert liegt anschließend bei Y+104 und Y+105. Bis zum zweiten Lesen durchläuft der Prüfer beide Zweige aller erreichbaren Verzweigungen auf diesen Wegen. Bei temporären Verschiebungen von Y trifft keine weitere Ablage mit festem Abstand diese Bytes. Beim Lesen stimmt der Bezugspunkt wieder. Die Segmentzugriffe liegen innerhalb von 65 Byte.

## Vom Zielobjekt zum einzelnen Zugriff

Die Konstruktorfolge ab 0x3b390 führt X beim Eintragen des Zeigers in 0x16ed und 0x16ee auf 0x170a. Die untersuchten Zugriffe über diesen Zeiger liegen im Ereignisspeicher bis 0x1726. Beim Setzen der Temperatur übergeben die fünf Aufrufstellen einschließlich eines abschließenden Sprungs ausschließlich 0x02be oder 0x0358. Die drei untersuchten Bettscanaufrufe verwenden 0x0907.

Für den aktiven Extruder schreibt die Initialisierung 0x02a1 nach 0x089a und 0x089b. Vor dem Ende dieser Zuweisung kann der verzweigungsunabhängige Kontrollfluss ab main noch die 17 Lesestellen von `senseThermalReady` erreichen. Ob die Bedingungen des tatsächlichen Starts das zulassen, bleibt offen. Die übrigen 16 Stellen dieser Gruppe erreicht der Graph erst nach der Zuweisung.

## Zeiger in den Rahmen des Aufrufers

Die Timer3-Momentaufnahme verwendet bei beiden Aufrufen nur die ersten zwei reservierten Bytes. Ein Aufrufer reserviert genau zwei, der andere 14. Der zweite reicht die Adresse in r6 und r7 weiter. Alle Zwischenwege einschließlich des Hilfsaufrufs erhalten diese beiden Register.

Für die vier letzten Tabellenzeilen prüft der Rückwärtslauf an 29 Aufrufstellen die eindeutige Übernahme des Stackpointers und die lokale Reservierung. Der Vorwärtslauf addiert vorübergehende Verschiebungen von Y. Beim Aufruf muss die gesamte benötigte Breite ab der übergebenen Position noch in den lokalen Bytes liegen. Ein weiterer Aufruf für den Empfangsrahmen verwendet das statische Objekt bei 0x0724.

Zehn Gegenproben verändern nach der Eingangsprüfung unter anderem die Indexgrenze, die Segmentgröße, die Ablage des Produkts, eine Aufruferadresse und die Zieladresse des Heizbetts. Alle werden abgewiesen.

Es gelten weiterhin intakte Objekte, die [IRQ-Bedingungen](solo_irq_objects.md) und keine fremden indirekten Änderungen an den untersuchten Zeigern, am Schreibindex, am gesicherten Produkt oder an den Registerablagen. Die Rechnung grenzt die Bytes ein. Der Inhalt der Felder, übrige indirekte Zugriffe, Zugriffe mit Zeigerfortschaltung und gemeinsame Zeitgrenzen sind getrennt zu prüfen. Die bedingte SRAM-Reserve bleibt bei 720 Byte. `releaseProof=False`.
