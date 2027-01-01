# Produktive X-Wege aus zwei verknüpften Bildern

Die Frage an [D aus A auf 3fe8a44c](https://github.com/Nibbels/Repetier-Firmware/blob/3fe8a44cfb75a1355407110eebe61667f2c02a96/research/task0032-ports/parallel/a/STATUS.md)
betrifft den inneren X-Schritt mit erstmaliger E-Freigabe im Timer1
und Rückkehr auf die Heiz-CLI. Alle Zeitangaben sind CPU-Takte bei
16 MHz, wacher AVR mit acht Takten Eintritt einschließlich Sprung,
sofern kein größerer Preis als Reserve genannt wird. Einen
konkreten Eintritt in dieser Lage muss A weiterhin ab Start zeigen.

## Auswahl der Pfade und Kosten

1. [Bindung und Auswertung](x_pair.py) prüfen vollständige
   Archivprüfsummen, Commit, ELF, Verifikationsstatus und
   Berichtseingaben. Das ältere Arduino-Archiv #3002 dient
   ausschließlich zur Zuordnung und als Gegenprobe.
2. [Kontrollfluss](x_topology.py) berechnet die Interruptgraphen
   aus dem neuen Listing. Für alle sieben Vektoren stimmen die
   benutzten Instruktionsbytes einschließlich der Sprünge mit
   beiden Ladebildern überein. Für Timer1, A, Überlauf, RX und TX
   werden ab Eintritt alle Nachfolger, Rücksprungstapel,
   Maskenzustände und Kantenkosten paarweise geprüft. Auch bei
   verschiedenen Wegen zur selben Stelle muss die Zuordnung in
   beiden Richtungen eindeutig bleiben.
3. [Speicherbezüge](x_memory.py) prüfen die Zuordnung zusätzlich
   mit Symbolen und Funktionsoffsets. Der Abgleich erfasst auch
   E-Maske, beide Löschungen, CLI, den indirekten Heizschreibzugriff,
   die RX-Aufnahme, Adresspaare und Tabellen. Nur die geprüften
   numerischen Compilerzusätze werden aus Namen entfernt.
   Indirekte Zugriffe brauchen weiterhin gültige Objektadressen.
4. Die [Timer1-Wegabfragen](arm_current.py) verwenden alte
   Adressnamen für die Auswahl der identifizierten Befehle.
   Zustände, Nachfolger, Öffnungen und tatsächlich aufsummierte
   Zeiten stammen aus dem neuen Graphen. [Mindestarbeit](x_work.py)
   und [fünf Öffnungen mit Schreibprüfung](x_stores.py)
   werden erneut bestimmt. Das Weglassen einer der drei
   Aufnahmebedingungen öffnet jeweils den Vierer-Rückweg.
5. [Vektoren](x_services.py) bestimmen die COMPA-Abstände, das
   Endstück ab TCNT0, RX-Erfolg und Fehlerzweige, TX, Überlauf
   und die B-Untergrenze an ihren tatsächlichen PCs. Für beide
   Archive werden der [gesamte Heizweg und COMPB](x_heater.md)
   getrennt neu berechnet. Der Grenzvergleich für die nächste
   autonome A-Auswahl beginnt bei RETI des ersten A nach TX.

Es gelten die [Bedingungen am Schnitt](x_heater.md#warum-g-nur-einmal-zählt)
und [Bedingungen der produktiven Aktivierung](arm_current.md).
Der breite Folgeweg setzt eine weitere X-Flanke voraus. Die engere
Alternative erfordert die [reguläre aktive Linie](x_stores.md).
Der alte Timer1 hat die Heiz-CLI unmittelbar vor Ausführung
unterbrochen. Zeitnull ist die TX-Auswahl vor der letzten CLI
in diesem alten Timer1. Die Frist endet spätestens beim ersten
RX-RETI ohne weiteren Rückstand. Bei erst danach eintreffendem
zweitem Byte ist eine gesonderte Schlussfrist nötig. Die
Drahtrechnung mit 6.698 Vordergrundtakten ist ein Bedingungstest.

## Kontrolle auf 25b4c05f

Die [grüne Paarung](revisions.md#25b4c05f) liefert 38.223 Timer1-
Zustände und 7.849 verschiedene PCs über die fünf verglichenen
Vektoren. Mit der Heizfunktion sind es 8.032 PCs. Beim Vergleich
mit #3000 statt #3005 wird die geänderte Instruktion bei 0x2d47e
im E-Weg abgewiesen. Die Speicherprüfung verweigert bereits den
Größenwechsel von performMove. Eine Verschiebung aller COMPA-PCs
um 0x10000 bei unveränderten Beziehungen besteht die Kontrollrechnung.

| Eigene Mindestarbeit bis TX | Grundbuchung | Zusatzbuchung | Vorhalt |
|---|---:|---:|---:|
| Mit TCNT0-Probe | 794 | 870 | 763 |
| Mit Probe und produktiver X-Flanke | 932 | 1.008 | 901 |

| Folgeweg | RX1-RETI | RX2-RETI | Reserve bis zur zweiten A-Auswahl ab letzter benötigter Auswahl |
|---|---:|---:|---:|
| X-Flanke, alle Vorgänger | 3.867 | 4.084 | 26 |
| Reguläre aktive E-Linie oder Warteweg | 3.659 | 3.876 | 234 |
| Davon ohne fälligen nominalen Z-Schritt | 3.659 | 3.846 | 264 |

## Wiederholung

Python 3.12 mit aktiven Assertions und NetworkX 3.4.2 ab
research/task0032-ports. SOURCE enthält tools/task0034 auf dem
zu prüfenden Stand. Die sechs benötigten Python-Module sind
auf 25b4c05f und f37aed6b identisch. OUT ist ein Ausgabeordner
außerhalb von Git.

```sh
python3 -B -m parallel.d.x_pair 3005 "$SOURCE" 3002.zip 3005.zip 1441.zip > "$OUT/3005.json"
python3 -B -m unittest parallel.d.x_pair_test parallel.d.x_memory_test parallel.d.x_topology_test parallel.d.x_services_test parallel.d.x_heater_test
```

SHA-256 der sortierten JSON-Zeile mit LF
`b997fb39c2ecc98948ef816a22e2e83462f3dae2507c06e8c99c83c068ffd41b`.

## Abschluss auf f37aed6b

[Auftrag von A auf fb7d15d8](https://github.com/Nibbels/Repetier-Firmware/blob/fb7d15d81f09d7dcf3bfaae0f1b4ca9e015e5db9/research/task0032-ports/parallel/a/STATUS.md).
Für RF2000-X44 Solo wurden die Grenzen auf
`f37aed6bc53913fe7100cc0869e352e302e53b6a` neu bestimmt.
Alle drei Läufe waren erfolgreich. Die vier ZIP-Prüfsummen wurden
mit den Laufdaten abgeglichen. Der Prüfer benutzt die beiden
Bauarchive und den Vergleichsstand #3002.

| Lauf | Artefakt | SHA-256 des ZIP |
|---|---:|---|
| [Arduino #3006](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53174335433) | 18417850806 | `5c63b1ab2d6d10b99a39122e63323c592317d1f545710575fd069aeb44bb58bb` |
| [Native #1442](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53174335457) | 18417686577 | `ac7baf6c9d77d18abad124a93729c54c1a6356860be0fe0f2673af9587809c73` |
| [Simulation #1962](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53174335484) | 18414598240 | `e52d22dc40b6e79e38b7ebb13485d0c1e8d6bb7bdb24c812f78af572f31d5774` |
| Simulation #1962 | 18414524627 | `7a5608e1f0ee5d54768f15c3ccdd98ff3f114b0ddcd883db6dac019ca9192578` |

SHA-256 der X44-ELFs in derselben Reihenfolge der Bauarchive

* `b324bad2661b31782bf024d73192efb81e17c0f8624a6db87d28c78119c7ffcb`
* `5c704fa8b53112f81477370478699d13b00dca715f2a490010f562a0a8ae2297`

47 von 52 geprüften SRAM-Basisadressen verschieben sich gegenüber
#3002. Der Abgleich erfasst 8.032 Befehlsadressen, davon 7.849
in den fünf verglichenen Vektoren. Timer1 umfasst 38.223 Zustände.
Für die Nachprüfung gelten diese Byteadressen im neuen Bild.

| Ereignis | #3002 | #3006 und #1442 |
|---|---|---|
| Erste Löschung OCF0A | 0x2edaa | 0x182a6 |
| Probe TCNT0 | 0x2edac | 0x182a8 |
| Freigabe über TIMSK0 | 0x2ee0c | 0x18308 |
| X-Flanke | 0x2d5f8 | 0x37022 |
| TX vor CLI im produktiven Timer1 | 0xe802 | 0x2c07a |
| Rückkehr zur CLI der Heizfreigabe | 0xe438 | 0x2bcb0 |
| RX liest UDR0 | 0x29f80 | 0x339aa |

Die neue Mindestarbeit bis TX mit Probe und X beträgt 932 Takte
für Grundbuchung, 1.008 für ECMP-Zusatzbuchung und 901 für Vorhalt.
Das Löschen bei gleichzeitigem Treffer wurde zusätzlich [in beiden
Bildern paarweise geprüft](flag_pair.md). Die Auswahl vor 0x2c07a
und As Leerlaufstelle 0x2c49e sind verschiedene Eintrittsbedingungen.

Der Heizweg erreicht über 393 Adressen und 651 Zustände höchstens
862 Takte. COMPB kostet über 17.013 Zustände 232 bis 1.402 Takte.
TX kostet 84, der alte Timer1 danach höchstens 501, der Überlauf
85 und erfolgreicher RX 82 mit Lesung nach 33. Mit der Reserve
für COMPA von 262 gilt für Intervall 36 und Rest 0, 36 oder 40
der Abstand von mindestens 2.321 ab A-RETI gemäß [Herleitung
und Voraussetzungen](x_heater.md#warum-g-nur-einmal-zählt).

| Folgeweg | RX1-RETI ab TX | RX2-RETI ab TX | Reserve vor zweitem A bei RX2-Auswahl |
|---|---:|---:|---:|
| Weitere X-Flanke | 3.867 | 4.084 | 26 |
| Reguläre aktive E-Linie oder zugehöriger Warteweg | 3.659 | 3.876 | 234 |
| Davon ohne fälligen nominalen Z-Schritt | 3.659 | 3.846 | 264 |

Die Rechnung lässt alle 16.384 Timer0-Phasen zu. Jede Zeile braucht
den angegebenen Folgeweg. Eine ausstehende Z-Korrektur ist für sich
kein Nachweis für diesen Weg. Der breite Fall erlaubt alle geprüften
Heizzweige und PWM-Phasen. Seine Frist entspricht 255,25 µs bei
16 MHz. Sie gilt ab TX bis zur ersten RX-Rückkehr ohne Rückstand,
bei leerer Hardware zu Beginn, zwei freien Ringplätzen, keinem
älteren B- oder Überlaufflag und erstem Ende während TX ab +1.
Bis einschließlich der jeweiligen Grenze sind höchstens zwei Enden
im Abstand von mindestens 640 erlaubt, auch über Freigaben hinweg.
Ein späteres Ende nach der Lücke benötigt eine eigene Frist.

Die Zeitgrenzen sind damit für dieses Paar bedingt bestätigt.
[Restzahl](x_required.md) und [frühere Aufrufe](x_prior.md) liefern
Prüfkriterien für die Vorgeschichte. Der Eintritt ab Druckbeginn
und die Übereinstimmung mit einem späteren Prüfstand bleiben bei A.

```sh
python3 -B -m parallel.d.x_pair 3006 "$SOURCE" 3002.zip 3006.zip 1442.zip > "$OUT/3006.json"
```

SOURCE ist hier der Stand f37aed6b. SHA-256 der sortierten JSON-Zeile mit LF
`2a20de40bd3f1e77e1eed90b8de0013fa89c2c0fce76467c9c4e38f15ffc116f`.
