# X44 · Welche Fahrten liegen vor N59 beim Reglereintritt wirklich an?

**In allen 45 Reglereintritten der 16 vollständigen Anfangsgeschichten
von C zwischen dem Abzweig bei 143.800.000 und dem Aufruf N59 ist
entweder N56 (reines Z) aktiv oder die Bewegungsqueue leer.** Acht
Eintritte haben einen laufenden Sender; davon drei bei N56 und fünf
im Leerlauf. Keiner liefert den produktiven X-Weg von D mit neuer
E-Freigabe. Die 45 zählen gleiche Vorgeschichten in verschiedenen
Fortsetzungen mehrfach. H1/H2 bleiben für andere Eingangslagen offen.

## Unabhängige Bindung

[Cs Prüfer auf 8602cc7f](https://github.com/Nibbels/Repetier-Firmware/blob/8602cc7fa1dae243e10ff3ad468abf8cb02908a9/research/task0032-ports/parallel/c/current_check.py)
wurde mit beiden Aufnahmen auf #3006/#1442 wiederholt. Alle 16
Rohdateien stimmen paarweise byteweise. Gemeinsame SHA-256 in der
Reihenfolge der Sendestarts `89ad7c16aa8e7fd70c2cb1b4982635038517a2744e975ecaa299aa0fafa9ba85`.
SHA-256 der 16 JSON-Zeilen dieses unabhängigen Prüflaufs
`ca0f9302c06db7994d8099985093c2aa5410b7bc757536724cba1b742bd73c36`.
[Der neue Prüfer](reloc_reg_head.py) verlangt die Rohdaten beider
Bauwege, den geprüften Bericht und alle vier vollständigen ZIPs.
Die X44-ELFs sind je Bauweg im gewählten Paar #3007/#1443 identisch
mit #3006/#1442. Er wiederholt die Graphprüfung aus
[reloc_reg_queue](reloc_reg_queue.md) auf beiden ausgewählten ELFs.

## Bereits veröffentlichte Bewegung

Im [V1-Eingang](../../joint/solo_host_frames.py) ist N56 ein G1
nur in Z mit F300, ohne E; N57 ist der erste nachfolgende X/E-Zug.
Die Queue-Rechnung von C bindet jeweils die Entnahme von N55, N56
und N57 an die nominalen Koordinaten und die physische Fahrt.
N56 hat 154 nominale Schritte von 561 bis 715. Die
[Ergänzung der verknüpften Planerprüfung](reloc_reg_head_limit.py)
verwendet 154 Z-Schritte, 1.280 Schritte/mm und 5 mm/s nach M220.
Bei jeder Belegung 0…40 ergibt sich vMax = 6.400, minimale
Energieperiode 2.500 CPU-Takte. Kein DigitFlow-Faktor für Z:
`armQueuedEnergy` setzt ihn nur bei einer XY-Primärachse.
Die [Quelle](https://github.com/Nibbels/Repetier-Firmware/blob/64cd6eefc3847c3d96bcda732c37d0db136f45ec/Repetier/StepExecutor.cpp) begrenzt beide normalen
Energiewurzeln auf vMax und gibt nach einem vollendeten inneren
Queue-Slot die Periode einschließlich des nichtnegativen Ankers
an den Timer weiter. Reguläre Vergleichsfolge ohne voreilige
Nominalschritte und intakte Queue vorausgesetzt. Wegen reiner Z-Fahrt
gilt AdvanceL = 0. Bei Saldo und Vorhalt null kann dieser Zug
keine neue E-Anforderung erzeugen. Das ist keine Aussage über
beliebig lange ausstehende Steuerungs- oder IRQ-Fristen.

Ab R sei z die nominale Z-Position, noch vor dem letzten Slot.
Auch wenn der erste verbleibende Schritt sofort erfolgt, liegen
vor dem Abschluss von N56 mindestens `(715 − z − 1) × 2500`
Takte. Dies ist eine untere Grenze, nicht die tatsächliche
gemessene Restdauer. Eine Queue-Entleerung durch einen Fehler
kann keine reguläre neue X-Bewegung erzeugen.

| R | Z nominal | Bis H₂ beobachtet | Frühestens N56-Ende ab R | Reserve |
|---:|---:|---:|---:|---:|
| 144.873.649 | 668 | 25.679 | 115.000 | 89.321 |
| 144.879.607 | 669 | 25.903 | 112.500 | 86.597 |
| 144.886.004 | 670 | 25.830 | 110.000 | 84.170 |
| 144.860.601 | 666 | 28.799 (RX), 24.847 (ohne) | 120.000 | 91.201 bzw. 95.153 |

Alle vier Z-Lagen haben bei R einen offenen Korrekturschritt,
Saldo und Vorhalt null sowie gesperrtes COMPA. In den zehn
Vorkommen dieser vier Lagen bleiben Saldo und Vorhalt bis H₂
null, keine E-Buchung und kein E-Puls. Bei den 35 Leerlauf-Eintritten
kommt nach R kein Queue-Eintrag hinzu. Diese Aussagen verwenden
keine bereits gezählten RX-Kosten zur Begründung der Mindestzeit.
Der Unterschied bis H₂ bleibt bei veränderter Auswahl zulässig,
solange H₂ vor der angegebenen Untergrenze bleibt. Die Tabelle
liefert **keine allgemeine Übertragungsgrenze für den Regler**.

## Stärkerer Ausschluss bei fehlendem TX am Eintritt

In den beiden ausgewählten ELFs werden UCSR0B (0xc1), UDR0
(0xc6) und der TX-Kopf (0x672) vor WDR geprüft. Im Reglergraphen
kein entsprechender direkter Schreibzugriff. In den sieben IRQs
liegt nur 0x33942 für UCSR0B (löscht UDRIE mit `ANDI 0xdf`) und
0x33966 für UDR0. Beide ausschließlich im TX-Vektor. Die
Freigabestores 0x33a6a und 0x33af2 sind unerreichbar. Indirekte
Speicherzugriffe müssen wie bisher gültig und die Register dem
einzigen USART-Treiber zugeordnet sein. Unter dieser Voraussetzung
kann sich ein abgeschalteter TX während R bis zum Wächteraufruf
nicht neu aktivieren. Das gilt unabhängig von RX-Ankunftszeiten
innerhalb des Reglers und unabhängig von N56/N57.

Konkreter Anker: R0 = 144.860.601 ab Reset mit leerem RX/TX,
UCSR0B = 0x98, letzter TX-Endzeit vor R0, N58 nicht aufgerufen.
Die Vorgeschichte ist für alle spätere Starts von N58 bis R0
unverändert; ein erstes Startbit bei R0 liefert ebenfalls noch
kein Byteende. Für **jede spätere erste N58-Ankunft auf dieser
unveränderten Vorgeschichte** ist also der kombinierte TX-Schnitt
von D im **ersten** Reglerdurchgang ausgeschlossen. Ein späterer
Regler kann andere Eingänge haben. Bei S vor R0 kann schon ein
frühes Byte die Auswahlfolge und damit R ändern. Für diese Fälle
ist die veröffentlichte Bewegung neu abzuleiten, insbesondere
nach bereits veröffentlichtem N59. Der Ausschluss ist kein
allgemeiner RX-Fristnachweis: auch ohne TX muss RX rechtzeitig
bedient werden. Keine Hardwarefreigabe.

## Wiederholung

CPython 3.12.16 mit aktiven Assertions, NetworkX 3.4.2, avr-objdump
7.3.0 aus der gebundenen Toolchain. C-Aufnahmen nach dessen
[Anleitung](https://github.com/Nibbels/Repetier-Firmware/blob/8602cc7f/research/task0032-ports/parallel/c/current.md)
mit A fd2a440b reproduzieren. A ist hier dieses Verzeichnis, PORTS
sein Forschungsstamm, CPORTS der C-Stamm. Die vier Archive sind
Originale; FW ist der saubere Checkout 64cd6eef. Keine Rohdaten im Git.

```sh
export PYTHONPATH="$CPORTS:$CPORTS/parallel/c:$A:$PORTS${PYTHONPATH:+:$PYTHONPATH}"
python3 -B -m parallel.c.current_check "$DUMP" "$Z/3006.zip" "$Z/1442.zip" "$CN" "$CA" > "$OUT/c-pair.jsonl"
python3 -B "$A/reloc_reg_head.py" "$DUMP" "$Z/3006.zip" "$Z/1442.zip" "$Z/3007.zip" "$Z/1443.zip" "$CA" "$CN" "$OUT/c-pair.jsonl" > "$OUT/head"
ASHA=78a96fe7ba4edc5f2908aedf3a4604f1ad2c786110e41f0b335129613b82c16c
NSHA=256ec42e4d358db4c5e7ee6a87befb66596ba690b268efa5d7d87ff9ac78aabb
BUILD=64cd6eefc3847c3d96bcda732c37d0db136f45ec
python3 -B "$A/reloc_reg_head_limit.py" "$FW" "$PORTS" "$Z/3007.zip" --pins "$BUILD" "$ASHA" > "$OUT/za"
python3 -B "$A/reloc_reg_head_limit.py" "$FW" "$PORTS" "$Z/1443.zip" --pins "$BUILD" "$NSHA" --canonical "$Z/3007.zip" "$ASHA" > "$OUT/zn"
cmp "$OUT/za" "$OUT/zn"
```

Sechs Gegenproben verändern den Ablaufzustand einzeln (TX, E,
Queue, nominale Restposition, neue E-Buchung, neue X-Flanke).
Alle werden abgewiesen. Die zusätzliche Graphprobe nimmt die
beiden Freigaben als Sprungziel in den Regler auf. Beide werden
dann als erreichbar erkannt. SHA-256 der Ausgabe `head` mit LF:
`ed6b33b4736835cce282c995daa2d83c5648482bf305cc8b03da2259294e76ad`.

SHA-256 der identischen Ausgaben `za` und `zn` mit LF:
`a9c883e8b4b615d688522f0e72d22f2fea49ea4619d35b8e1b6eb3c69f05384f`.
