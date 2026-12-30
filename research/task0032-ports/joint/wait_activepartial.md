# X44 · Die 201-ms-Frist bei beliebiger Aufteilung eines V2-Pakets

**Eine Bedingung pro Paket reicht.** Im ersten Aufruf von
`readFrame`, der ein Byte dieses Pakets entnimmt, darf das erste
Byteende höchstens **3.163.694 CPU-Takte nach der Zeitprobe** liegen.
Ein bereits früher beendetes Byte erfüllt die Bedingung ebenfalls.
Dann löst ein leer gelesener RX-Ring mit gepuffertem Teilpaket bei
`0xf5a4` keine Wiederholung aus. Für den Abstand bis zum nächsten
Parseraufruf ist keine eigene Obergrenze nötig.

## Geltung

Arduino #2995, die 259 V2-Pakete N15 bis N273 aus dem
[Referenzlauf](wait_activereplay.md). Bis zum ersten betrachteten
Fehler sind Terminalbyte und Wiederholungsphase null. Jeder Aufruf
verarbeitet höchstens ein Paket. Der Parser beginnt an einer gültigen
Grenze, behält die richtige Reihenfolge und Länge und schließt das
Paket mit seinem letzten Byte ab. Kein weiterer Leser, kein Reset,
keine fremden Zugriffe. Es gelten die bisherigen Objekt-, Register-
und Stackbedingungen. Insbesondere gibt es keine ältere, unvollständige
ASCII-Zeile und keine laufende Anforderung einer Wiederholung.

Zwischen den Byteenden **innerhalb** des Pakets liegen genau 640
Takte. Jede UDR-Lesung erfolgt bis 1.279 Takte nach dem zugehörigen
Byteende. Jedes Byte wird [erfolgreich veröffentlicht](wait_activeloss.md)
und bleibt bis zur Entnahme im Ring. Eine rechtzeitige UDR-Lesung
allein gewährleistet das bei vollem Ring oder gesetztem Verlustbit
nicht. Zwischen den Paketen ist keine feste Pause erforderlich.

## Wo das Alter entsteht

Der [Prüfer](wait_activepartial.py) bindet die zusammenhängende
Millisekundenprobe ab `0x8b58` im Aufruf bei `0xf556` und die
Übernahme in r12 bis r15. Vor einer Entnahme bei `0xf65e` stehen
die zweite Verfügbarkeitsprobe bei `0xf5e4` und das Speichern
dieser Zeit ab SRAM `0x0217`. Spätere gültige Entnahmen können
den Zeitstempel nur erneuern.

Für die Frist wird die Zeit **vor** der ersten Kopfprobe bei
`0xf55e` gelesen. Nur Kopf gleich Ende erlaubt den Weg zu `0xf5a4`.
Ein späterer IRQ kann nach der Kopfprobe noch ein Byte eintragen.
Damit die Probe leer ausfällt, muss sie dennoch vor der Veröffentlichung
des nächsten fehlenden Bytes liegen. Sobald das letzte Paketbyte
veröffentlicht ist, bleibt bei jedem echten Teilpaket mindestens
ein Byte übrig. Ohne Überlauf kann der Ring auch über den
Indexwechsel 255 auf null kein falsches Gleichheitsergebnis liefern.

Bei Länge L muss der zur Leertestzeit gehörende Uhrwert daher
spätestens innerhalb von `(L − 1) × 640 + 1.279 + 82` Takten nach
dem ersten Byteende erfasst sein. Die 82 enthalten vorsorglich
einen ganzen RX-Dienst für den Weg von `0x29f80` bis einschließlich
`0x29fcc`. Selbst beliebig viele leere Zwischenaufrufe ändern diese
Schranke nicht.

| Länge | Anzahl | Bis zur letzten Veröffentlichung | Erstes Byteende ab Uhrprobe bis |
|---|---:|---:|---:|
| 10 | 2 | 7.121 | 3.171.374 |
| 14 | 1 | 9.681 | 3.168.814 |
| 22 | 256 | 14.801 | 3.163.694 |

Zwischen je zwei Bytes kann ein Aufruf enden. Bei Länge L sind das
2ᴸ⁻¹ Aufteilungen, über die Einzelpakete summiert 536.880.128.
Die Rechnung behandelt alle Präfixlängen und setzt die korrekte
Paketverarbeitung voraus.

## Uhr und Gegenprobe

Timer0 läuft mit 16 MHz CPU-Takt und Teiler 64. Ausschließlich
der Überlaufdienst aktualisiert die Uhr. Ab `0xa6c4` erhöht er
den Rest um drei modulo 125 und die Zeit um eins, beim Restübertrag
um zwei. In D Takten erlauben wir ein altes Flag und eine neue
Fälligkeit schon am Anfang, also höchstens
`k = 2 + ⌊D / 16.384⌋` Dienste. Mit Rest bis 124 ergeben sich bis
`k + ⌊(124 + 3k) / 125⌋` ms. Für 3.178.495 Takte sind es 200,
für einen Takt mehr bereits 201 als Obergrenze. Die Subtraktion
ab `0xf586` funktioniert auch beim Überlauf der 32-Bit-Uhr.

Alternativ reichen bis zur **ersten positiven Kopfprobe** im
Verarbeitungsaufruf höchstens 197 ms Zuwachs derselben Uhr. Dann
war das erste Byte bereits eingetroffen. Bis zur Veröffentlichung
des letzten Bytes bleiben höchstens 14.801 Takte, entsprechend bis
zu drei weiteren Millisekunden. Für diese Rechnung wird die Uhr am
Zeitpunkt der positiven Kopfprobe im Vordergrund betrachtet.
Dann ist kein Überlaufdienst gerade in Ausführung.

| Erste positive Probe | Eigene Takte ab Uhrprobe | Mögliche Interrupts |
|---|---:|---:|
| `0xf55e` | 18 | 4 |
| `0xf5e4` ohne Ausgabe | 109 | 61 |
| `0xf5e4` mit möglicher Ausgabe | 131 | 72 |

Zur letzten Zeile kommt die gesamte Laufzeit des aufgerufenen
`wait`-Ausgabecodes bei `0xf6ee` einschließlich seiner Interrupts.
Die CALL-Instruktion ist schon enthalten. Eigene Takte und sämtliche
Unterbrechungen zusammen dürfen für die allgemeine Taktbedingung
3.163.694 erreichen. Eine lange Pause vor dem Aufruf ist unschädlich.

Vier vorbereitete Läufe setzen das erste Byte von N15 zwischen
die Kopf- und die Endprobe und ändern die Uhr künstlich.
Der Aufruf speichert die alte Zeit. Beim nächsten leeren Aufruf
bleibt die Phase bei 200 ms null und erreicht bei 201 ms den Wert 4,
auch über den Uhrüberlauf. Das ist eine Gegenprobe zur Zeitbedingung.

## Nachprüfung

Mit aktiven Assertions und denselben [Eingaben](wait_activereplay.md#nachprüfung)
ab `research/task0032-ports`.

```sh
python3 -B -m unittest joint.wait_activepartial_test joint.wait_activereplay_test
python3 -B joint/wait_activepartial.py "$W/source" "$W/2995.zip" | sha256sum
```

SHA-256 der Ausgabezeile mit `WAIT_ACTIVEPARTIAL` und LF
`a18a7665398cd316ba05d005efad6f2ab98e390ada522f9dba2e480a84c312b5`.
Die [Tests](wait_activepartial_test.py) prüfen alle Restwerte und
Ringindizes sowie die Grenztakte. Der Bildlauf verwirft sechs
geänderte Operanden. Kein Nachweis der Vorgeschichte, der beiden
TX-Fristen oder des freien Ringplatzes. Keine Hardwarefreigabe.
