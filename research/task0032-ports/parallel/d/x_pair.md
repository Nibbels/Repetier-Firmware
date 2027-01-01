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
