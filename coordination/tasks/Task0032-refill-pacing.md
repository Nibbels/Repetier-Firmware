# Task0032 · Nachschubmessung und Short-Queue-Pacing

Stand 13.12.2026 · Isolierte Untersuchung für 0032/0039 · [Geprüfter Prototyp 6cd5d703](https://github.com/Nibbels/Repetier-Firmware/tree/6cd5d703c86086ff4861be5721514cbc77c57664/research/task0032-refill)

**Empfehlung für 0032** — Die heutige Regelung mit acht Abständen, ¼-Korrektur, Millisekunden und der zweiten Grenze bis einschließlich fünf Slots beibehalten. Die 4-µs-Uhr reduziert den mittleren absoluten Messfehler von 80,52 auf 0,12 Schritte/s. Sie verschiebt aber den Zeitpunkt, zu dem die Füllstandsgrenze greift. Ein zusätzlicher Leerlauf kostet im Gegenfall 22,33 % mittlere Bahngeschwindigkeit. Weder ein längeres Fenster noch die beiden untersuchten Änderungen am Pacing überzeugen.

**Als getrennte CPU-Option** kommt nur die Division infrage. Für diese kurzen G1 ist `fast` die einfachste Wahl. Der 16-Bit-Zweig bis 65 Schritte spart beim Beispiel 404 Takte je vollständiger Stichprobe. Ab 66 Schritten kostet die Verzweigung vier Takte extra. Falls 0032 gerade die längeren Fenster im Zeitbudget absichern muss, deckt `exact` alle Summen mit einer 16-Bit-Division ab. Beide ergeben identische Messwerte. Für den RF2000 kosten sie 36 bzw. 48 der 412 zusätzlichen Flash-Bytes. Bei 1.000 geeigneten G1/s und einer Stichprobe je acht Befehle entsprechen 404 Takten rechnerisch 0,316 % der CPU. Der Nachweis eines Durchsatzengpasses fehlt. **Jetzt keine Firmwareänderung übernehmen.**

## Basis und Trennung der Gegenfälle

[Main ab5d6273](https://github.com/Nibbels/Repetier-Firmware/commit/ab5d6273358746cfc1ffb7d52b3593a1ee1fedc9) änderte gegenüber [f1895773](https://github.com/Nibbels/Repetier-Firmware/commit/f1895773b9d61255afc4535dc4945d5165905d59) nur acht Koordinationsdateien. Der Repetier-Baum ist `46256b1307111771cbbe15219a37e6c65ff0d18d`. Die [frühere Untersuchung](https://github.com/Nibbels/Repetier-Firmware/blob/b56a493da29d5e0a5c67f026e3ed65b8dc15d40e/coordination/tasks/Task0044-refill-research.md) lief auf einer anderen Diagonalprojektion. [historical.py](../../research/task0032-refill/historical.py) wiederholt deren unveränderte drei Kontrollen getrennt über alle 179 Längen von 95 bis 273. Die Hauptmessung übernimmt aus b56a493d nur Eingabegenerator und Hostbeobachtung. Die Diagonalberechnung bleibt im gesamten neuen Vergleich gleich.

| Fall 12, 1,85 ms, L20, +1 µm Y | früher Stock | früher Q7 gentle | früher Q7 precise | heute, alle Varianten | heutige Takte | E netto / rückwärts |
|---|---:|---:|---:|---:|---:|---:|
| 95 G1 | 0,094 % | 6,486 % | 6,464 % | 0,094 % | 4.974.889 | 49 / 3 |
| 273 G1 | 0,480 % | 1,230 % | 0,274 % | 0,480 % | 14.069.583 | 140 / 3 |

Heute **null abgeschlossene Messfenster** in beiden Präfixen und in der 500er-Kontrolle. Die Hauptachse wechselt früh, erstmals bei G1 4 und 5. Bei der Aufnahme von G1 46 liegen erstmals 32 Slots bereit. Dort darf keine neue Schätzung beginnen. Alle drei E-Rückpulse folgen der letzten XY-Flanke. Auch bei allen sieben neuen Zeitprofilen je Präfix sind die acht Ausgaben bytegleich. Diese Fälle allein können auf dem heutigen Algorithmus keine Uhr auswählen.

## Ergebnisse auf der aktuellen Geometrie

3.732 gepaarte Läufe pro Variante, jeweils 1.847.368 logische G1. Jede Variante erhält dieselben Zielkoordinaten, E-Anforderungen und absoluten Sollankünfte. Geprüft sind auch die gerundeten X/Y/E-Schritte pro G1, die Hauptachse und die Folge der XY-Flanken. Gemeinsame Slots werden an den logischen G1-Grenzen ausgewertet. Das Zeitmaß reicht bis zur letzten Queue-Entnahme und schließt Zwischenstopps ein. Der E-Nachlauf wird separat vollständig abgearbeitet.

Geschwindigkeit ist 100 × (Zeit heute / Zeit Versuch − 1). Die beiden Mittelwerte beziehen sich nur auf die schnelleren bzw. langsameren Läufe. Für die Acht-G1-Spanne gilt 100 × (Maximum − Minimum) / (Maximum + Minimum) über alle vollständigen gleitenden Acht-G1-Fenster innerhalb der mittleren 60 % der Befehle. Die Zählungen sind Diagnosefälle mit teils wiederholten Kontrollen, keine Häufigkeiten im Druckbetrieb.

| Variante | schneller / gleich / langsamer | Mittel + / − in % | Extrem + / − in % | Spanne kleiner / gleich / größer | Leerläufe | Leerlauf gesamt in ms | E rückwärts gesamt / Mitte / nach XY |
|---|---:|---:|---:|---:|---:|---:|---:|
| heute, fast, exact | 0 / 3732 / 0 | – | 0 / 0 | 0 / 3732 / 0 | 153 | 10438,78 | 24888 / 5957 / 8796 |
| fine | 607 / 2254 / 871 | +0,170 / −0,262 | +2,02 / −22,33 | 918 / 2473 / 341 | 159 | 10461,80 | 24870 / 5896 / 8810 |
| endpoints | 604 / 2254 / 874 | +0,164 / −0,271 | +2,02 / −22,33 | 918 / 2476 / 338 | 159 | 10456,95 | 24864 / 5894 / 8810 |
| wide | 985 / 2242 / 505 | +0,299 / −0,471 | +29,14 / −16,68 | 507 / 2359 / 866 | 168 | 10794,91 | 25191 / 6167 / 8790 |
| floor | 12 / 3687 / 33 | +0,129 / −0,124 | +0,27 / −0,56 | 3 / 3693 / 36 | 153 | 10438,78 | 24898 / 5960 / 8796 |
| backstop | 352 / 2723 / 657 | +0,166 / −0,502 | +0,75 / −16,65 | 372 / 2890 / 470 | 156 | 10352,69 | 24996 / 6070 / 8795 |

- `fine` verwendet die vorhandene 4-µs-Uhr für Zeitdifferenz, 4-ms-Mindestfenster und 8-ms-Kontinuität. `endpoints` verfeinert nur den Nenner über zwei Fenstergrenzen, nutzt ein zusätzliches 16-Bit-Zeitwort und behält die bisherigen groben Entscheidungen. Beide zeigen denselben größten Verlust.
- `wide` verdoppelt Intervalle, Schrittbudget und Mindestdauer auf 16, 512 und 8 ms. Es erfasst nur 26.334 gültige Messungen gegenüber 56.975. Der größte Gewinn entsteht bei verzögertem Überlaufdienst, 3:4, 1,1 ms und L0. Der größte Verlust entsteht bei Lieferpausen.
- `floor` verwendet für gewöhnliche Hostbewegungen bei q=0/1 die kleinste nicht fallende obere Hülle der bisherigen Zeitvorgabe, also mindestens 750.000 bzw. 375.000 Takte. Das kostet bei paarweise gleicher Belegung höchstens 5 bzw. 6 Schritte/s (−3,25 bzw. −1,73 %), ohne direkten Gewinn dort. Die spätere Belegung kann sich ändern. `backstop` lässt die bisherige zweite Grenze auch bei q=6…9 trotz aktiver Schätzung gelten. Die größte Verschlechterung der Spanne beträgt +57,57 Prozentpunkte bei X, L0 und alternierendem Jitter um 1,45 ms.
- 153 Zwischenentleerungen des Referenzlaufs treten ausschließlich in den 90 Stresstests mit geringer Belegung auf. Die letzte Entleerung zählt nie mit. Die Mitte und der Nachlauf sind Teilmengen der E-Rückpulse. Das E-Netto stimmt überall. Bei `fine` steigen trotz sinkender Gesamtsumme in 168 Läufen die Rückpulse, in 78 die mittleren. Beispiel mit identischem Aufnahmezeitpunkt in beiden Armen bei jedem G1, exakter Diagonale, +0,5 µm Y, 3,55 ms, Jitter, L40. Insgesamt 24 → 53 und in der Mitte 13 → 33.

### Versorgung und verspäteter Dienst

Je Profil 432 Diagonalen aus der alten 162er- und der zusätzlichen 270er-Matrix sowie 81 Kontrollen X, Y, 3:4 mit L0/20/40, je 500 G1. Kein Zwischenleerlauf in diesen 3.591 Läufen pro Variante. Die folgenden Werte vergleichen `fine` mit dem heutigen Stand. Der mittlere absolute Messfehler wird gegen die ganzzahlige, auf 31.250 begrenzte Schrittrate aus den exakten 16-MHz-Takten der tatsächlich aufgenommenen Intervalle desselben Arms berechnet, vor Filterung. Er bewertet gültige Messungen und lässt ausgefallene Fenster separat.

| Profil | Fehler heute → fine in Schritten/s | schneller / gleich / langsamer | Extrem + / − in % | Spanne kleiner / gleich / größer | E rückwärts Mitte heute → fine |
|---|---:|---:|---:|---:|---:|
| konstante Grundintervalle | 79,718 → 0,021 | 88 / 324 / 101 | +0,64 / −3,33 | 138 / 359 / 16 | 724 → 714 |
| abwechselnd ±250 µs | 75,702 → 0,028 | 62 / 321 / 130 | +0,58 / −3,23 | 112 / 357 / 44 | 710 → 731 |
| pseudozufällig ±250 µs | 71,577 → 0,166 | 68 / 312 / 133 | +0,61 / −2,02 | 151 / 338 / 24 | 709 → 701 |
| Bursts | 77,310 → 0,023 | 104 / 318 / 91 | +0,97 / −3,33 | 127 / 350 / 36 | 723 → 704 |
| Vordergrund verspätet | 93,807 → 0,184 | 82 / 333 / 98 | +1,24 / −2,21 | 73 / 366 / 74 | 1275 → 1280 |
| Überlauf verspätet | 71,638 → 0,166 | 83 / 315 / 115 | +0,71 / −0,75 | 108 / 339 / 66 | 719 → 701 |
| Timer1 und E verspätet | 74,356 → 0,165 | 66 / 312 / 135 | +2,02 / −0,60 | 142 / 333 / 38 | 740 → 713 |

Die 162er-Serie enthält auch das definierte 1,1-ms-Profil mit 20 ms Pause je 50 G1. Ein Burst verlängert alle 23 Befehle ein Intervall um 900 µs und verkürzt drei um je 300 µs. Die drei Dienstprofile bauen separat auf der festen pseudozufälligen Folge auf. Der Vordergrund hält alle 67 Befehle einmal 12 ms zurück und holt fällige Aufnahmen nach. Die Überlaufvariante verschiebt die Bedienung um 640 µs. Im Timertest kommt jeder 17. Timer1-Dienst 1.280 Takte später und der E-Vergleich jeweils acht Timer0-Zählerstände später. Diese Störungen modellieren Sensitivität, keine zulässigen Lastgrenzen.

Zusätzlich drei historische Präfixkontrollen, 48 Phasenläufe und 90 Stresstests mit 0 oder 20 sofort vorliegenden G1, danach 1,1/1,85/3,2/7,9/8,1 ms mit unregelmäßiger Ankunft und 0/32/120 ms Zusatzpause je 50 G1. Die 48 Phasenläufe variieren ausschließlich die Messepoche um 0/256/512/768 µs. In acht von zwölf Gruppen ändert sich die heutige Laufzeit, bei `fine` in keiner. Das Modell von `millis()` wertet die zuletzt bediente 1.024-µs-Überlaufgrenze samt Bruchteil aus. Nur die drei historischen Kontrollen verwenden das idealisierte 1-ms-Raster. Alle Varianten bestehen die zwei Zeitüberläufe mit 640 µs Überlaufverzug.

### Zwei verschiedene Ursachen

**1. Verschobene Bremsphase bei unveränderter Aufnahme.** In 481 von 513 unregelmäßigen Läufen bleiben alle Istankünfte gleich. Auch in dieser Teilmenge verschlechtert sich die Spanne 24-mal, 136-mal verbessert sie sich. Bei X, L20 und 6,25 ms sind alle 500 Aufnahmen pünktlich. Die absolute Fehlersumme über 60 Stichproben sinkt von 692 auf 1 Schritt/s. Die Phase mit höchstens fünf Slots verschiebt sich von G1 94–99 auf 102–107. Die mittleren 60 % beginnen bei G1 101. Die Spanne steigt von 2,729 auf 10,953 %. Bei 15 % Beschnitt je Seite sinkt sie von 14,534 auf 14,035 %, bei 25 % von 2,060 auf 1,791 %. Die Gesamtgeschwindigkeit sinkt um 0,091 %. Ein einzelnes Auswertefenster überschätzt hier die Verschlechterung.

**2. Tatsächlicher Leerlauf mit langer Wiederbeschleunigung.** X, 300 G1, 1,1 ms, pseudozufällige Schwankung, 32 ms Zusatzpause, Start mit 20 G1, L20. G1 251 trifft in beiden Armen bei Takt 6.619.520 ein. Die vorausgehende Aufnahmegeschichte unterscheidet sich bei voller Queue. Heute liegen noch elf Slots bereit. Bei `fine` und `endpoints` war die Queue bereits 9.481 Takte (0,593 ms) leer. Für G1 251–254 liegen die Obergrenzen bei 154/347/448/670 statt jeweils 9.142 Schritten/s. Die gesamte Bewegungszeit steigt von 498,749 auf 642,115 ms und die Rückpulse von 7 auf 11. Die sechs zusätzlichen Entleerungen entfallen auf beide Startfüllungen und L0/20/40 dieser Lieferfolge.

### Lokale Änderungen

Paarung an derselben G1- oder Primärflankennummer. Die absoluten und relativen Extrema können aus verschiedenen Paaren stammen. Relative Vergleiche lassen Nullnenner aus. Große lokale Änderungen enthalten Anfahr-, Brems- und Stillstandsverschiebungen. Der Vergleich bleibt von der mittleren Geschwindigkeit über die ganze Fahrt getrennt.

| Größe | fine, Zunahme / Abnahme | wide, Zunahme / Abnahme | floor, Zunahme / Abnahme | backstop, Zunahme / Abnahme |
|---|---:|---:|---:|---:|
| vMax in Schritten/s | +8288 / −8988 | +8694 / −8694 | +7802 / −2101 | +8320 / −8320 |
| Vollendete Primärrate in Schritten/s | +5250 / −6196 | +6404 / −7802 | +1986 / −1971 | +4966 / −5332 |
| Primärrate relativ in % | +502,58 / −100 | +624,78 / −100 | +226,93 / −100 | +551,99 / −100 |
| XY-Bahn je G1 in mm/s | +34,03 / −40,17 | +42,03 / −51,17 | +12,94 / −11,43 | +32,15 / −34,15 |
| Programmierte Periode in Takten | +205218 / −60970 | +195852 / −93670 | +38619 / −34182 | +195852 / −92539 |
| Abstand der Primärflanken in Takten | +215202 / −69000 | +501000 / −94670 | +39619 / −34182 | +211852 / −216000 |

Bei `fine` betragen die X/Y-Extrema +34,03/−40,17 und +30,12/−33,05 mm/s. Auf steigenden Referenzraten ergeben sich +5046/−6152, auf fallenden +5109/−6196 Schritte/s. `endpoints` hat dieselben Extrema in der Tabelle wie `fine` bis auf den kürzeren Flankenabstand (−60970). Bei `fast` und `exact` sind alle Differenzen null. Die Replayprüfung kontrolliert die Ratenobergrenze und vergleicht die Flankenabstände mit den programmierten Perioden. Eine allgemeine Brems- oder IRQ-Garantie folgt daraus nicht.

## Uhr, Aufrufer und Speicher

Die alten [Canonical #2876](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49135326202), [Native #1312](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49135326189) und [Supplemental #1832](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49135326197) für f1895773 sind grün. Das lokale Originalarchiv [16686468704](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49135326202/artifacts/16686468704) stimmt mit SHA-256 `d8cab5820964926fd2a0ff032f888229384525f4b15fb7b35af10dc5f94f3077` und dem SHA in summary.json überein. Auf allen vier gelinkten Bildern ermittelt der AVR-Interpreter dieselben Kosten für die Referenz wie auf den neu erstellten lokalen Native-Bildern. Die Varianten sind ausschließlich lokale Messungen.

Ein Aufruf von `millis()` benötigt 16 Takte einschließlich RET, davon 9 unter Interruptsperre. `micros()` benötigt 96/101 Takte, davon 17/21 gesperrt, ohne/mit einem ausstehenden Timer0-Überlauf. CALL kostet jeweils weitere fünf Takte. Das atomare Lesen schützt den Zusammenhang von Überlaufzustand und Zähler gegenüber dem Überlauf-ISR. Die bisherige SREG-Freigabe wird wiederhergestellt. Multiplikation, Division und Filter laufen außerhalb der Sperre. Zwei verpasste Überläufe lassen sich damit nicht rekonstruieren.

[clocks.py](../../research/task0032-refill/clocks.py) beginnt jeweils beim CALL. Vorbereitung endet vor der ersten Füllstandskorrektur, Aufnahme direkt nach dem letzten Store von `supply.last`. Gemessen werden die aktiven Pfade mit passender Achse, keine gesamte G1-Zeit. Die Aufnahme enthält den Filter und beim Fensterabschluss die Division. Beispiel mit 64 Schritten, 15 ms und alter Rate 4.000. Die letzte Spalte zählt die Summe der getrennten Sperren am G1 mit Stichprobe und die längste einzelne Sperre. Werte in CPU-Takten.

| Variante | Vorbereitung | Aufnahme ohne Abschluss | mit Abschluss | Mittel je aktivem G1 | gesperrt gesamt / längste |
|---|---:|---:|---:|---:|---:|
| heute, floor, backstop | 80 | 88 | 754 | 251,25 | 18 / 9 |
| fast | 80 | 88 | 350 | 200,75 | 18 / 9 |
| exact | 80 | 87 | 364 | 201,625 | 18 / 9 |
| fine | 160 | 190 | 884 | 436,75 | 34 / 17 |
| fine, Überlauf an beiden Lesestellen | 165 | 195 | 889 | 446,75 | 42 / 21 |
| endpoints | 80 | 88 | 919 | 271,875 | 35 / 17 |
| endpoints, Überlauf an der feinen Uhr | 80 | 88 | 924 | 272,50 | 39 / 21 |
| wide, 16 Intervalle | 80 | 88 | 754 | 209,625 | 18 / 9 |

Die Mittelwerte setzen einen laufenden Schätzer und genau einen Fensterabschluss je 8 bzw. 16 Aufnahmen voraus. Ein Neustart von `endpoints` braucht ebenfalls eine feine Uhr. Die Überlauffälle sind getrennte synthetische Eingangszustände der Funktionen. Die Tabelle enthält weder Fremd-ISR-Zeit noch die geänderte Zeitformel von `floor` oder `backstop` nach dem Ausschnitt.

Von den 59.618 abgeschlossenen Referenzfenstern liefern 56.975 einen gültigen Wert. Alle gültigen Summen in dieser Kurzstreckenmatrix liegen bei höchstens 65. Für 44/61/64/65/66/128/256 Schritte in 15 ms misst die Aufnahme heute 764/763/754/760/751/757/757, bei `fast` 354/353/350/352/755/761/761 und bei `exact` 363/367/364/361/360/360/365 Takte.

**Arithmetik.** `fast` nutzt bis 65 den sicheren Zähler 65.000, darüber die bestehende 32-Bit-Rechnung. [exact.inc](../../research/task0032-refill/exact.inc) dividiert zuerst 250 × Schritte durch ms. Bei Quotient q und Rest r ist das gesuchte Ergebnis 4q + ⌊4r/ms⌋. Der Zähler ist höchstens 64.000, der vervierfachte Rest höchstens 252. Zwei Vergleiche liefern die letzten zwei Bits. Die 4-ms-Untergrenze begrenzt das Ergebnis vor dem Abschneiden auf 64.000. Alle 16.705 Kombinationen 0…256 × 0…64 stimmen vor Begrenzung auf dem Host überein. Auf RF2000 wurden für heute, fast und exact je 15.665 gelinkte Fensterabschlüsse mit 16…256 Schritten, 0…64 ms und vorheriger Rate null gegen die unabhängige Rechnung geprüft. Weitere Randwerte mit fallendem Filter und 31.250 sind auf allen Boards geprüft.

### Lokale Native-Builds

AVR GCC 7.3.0, LTO 16, unveränderter Native-Build einschließlich Recovery- und Erneuerungsprüfung, alle 32 Bilder bestanden. Reihenfolge RF1000 / RF2000 / RF2000v2 / RF2000-X44. Referenz-Flash 246092 / 253284 / 253244 / 248228 B, statisches SRAM 5456 / 5590 / 5610 / 5456 B. Die erste Recovery-Lücke bleibt überall bei 256 B. Die Flash-Differenzen gelten daher auch ohne Padding. Extra bezeichnet den Rest nach der zweiten 256-B-Reserve vor dem Bootloader.

| Variante | Δ Flash in B | Δ statisches SRAM je Board in B | Extra in B |
|---|---:|---:|---:|
| heute, wide | 0 / 0 / 0 / 0 | 0 | 7604 / 412 / 452 / 5468 |
| fast | +32 / +36 / +36 / +32 | 0 | 7572 / 376 / 416 / 5436 |
| exact | +48 / +48 / +48 / +48 | 0 | 7556 / 364 / 404 / 5420 |
| fine | +36 / +36 / +36 / +36 | +1 | 7568 / 376 / 416 / 5432 |
| endpoints | +96 / +100 / +100 / +96 | +2 | 7508 / 312 / 352 / 5372 |
| floor | +92 / +92 / +92 / +92 | 0 | 7512 / 320 / 360 / 5376 |
| backstop | −34 / −34 / −34 / −34 | 0 | 7638 / 446 / 486 / 5502 |

## Reproduzierbarkeit und Geltungsbereich

Der [Versuchsordner](../../research/task0032-refill) enthält nur Quellen. [policies.py](../../research/task0032-refill/policies.py) erzeugt je Versuch einen eigenen Planner-Text für die temporäre Kopie. Weder alter Firmwarecode noch ein Laufzeitschalter gelangen in den gemeinsamen Baum.

1. [replay.py](../../research/task0032-refill/replay.py) benötigt im lokalen Git-Objektbestand b56a493da29d5e0a5c67f026e3ed65b8dc15d40e und den geprüften Firmwarebaum. Der Standardlauf baut die acht Programme, prüft [Kontrollen](../../research/task0032-refill/controls.py) und [Gegenfälle](../../research/task0032-refill/witnesses.py) und schreibt 18.660 CSV-Datenzeilen nach stdout. Die beiden arithmetischen Varianten werden direkt byteweise gegen die Referenz geprüft und erhalten keine redundanten Zeilen. Der zweite Durchlauf stimmte sortiert vollständig mit den getrennten Läufen überein. SHA-256 der Standardausgabe `2a9bfaefe5f0033eb75a2056994b77770a87ecc038d276da292a12309dd2b3e7`. Verwendet wurden Linux x86-64, Python 3.12.16, NumPy 2.3.5, pandas 2.2.3 und g++ 14.2.0 mit Assertions.
2. [historical.py](../../research/task0032-refill/historical.py) benötigt zusätzlich 64c42da17c0ee4893487846a4f9d5a4b33d03969 und 421da234adf7309d1fa6f96f936e33a706dd740f. Eigener temporärer Index und alter Hostversuch ausschließlich für die Q7-Referenz.
3. [native.py](../../research/task0032-refill/native.py) erhält Variante, neues Ausgabeverzeichnis, AVR-bin-Verzeichnis und den vom bestehenden Prüfer hashgebundenen Bootloader als Prüfdaten. Es baut aus einer privaten Kopie von f1895773. [clocks.py](../../research/task0032-refill/clocks.py) erhält das jeweilige Ausgabeverzeichnis oder das Originalarchiv und die Variante. Der Schalter `--exhaustive` mit RF2000 prüft zusätzlich die vollständige Eingabematrix für stock, fast oder exact. [summary.py](../../research/task0032-refill/summary.py) liest die Standard-CSV und optional den gemeinsamen Elternordner der acht Ausgaben namens `native-<Variante>`.
4. Die Hostmessung verwendet den Planner, die Queue, die Timer1-Bewegung und die E-Ausgabe des aktuellen Quellstands mit simulierten Registern, 152,38 XY- und 256 E-Schritten/mm. Die gezählten Pulse sind simulierte Flanken. Die vorgegebenen G1 sind dekodiert. Abgesehen von der definierten Verzögerung kostet die Aufnahme im Zeitmodell keine CPU-Zeit. Bei voller Queue können Aufnahmen nachrücken. Es gibt keine UART- oder FIFO-Simulation in dieser Matrix. Die gemessenen AVR-Kosten werden getrennt ausgewiesen.

Der Auftrag ist als isolierter Vergleich abgeschlossen. Eine produktive Änderung erfordert die tatsächliche 0032-Komposition mit UART, E/Advance, DMS, Lastwechseln, Stopp-, Brems-, Stack- und gemeinsamer IRQ-Prüfung sowie den regulären CI-Gates. Keine Produktionsintegration, keine Hardwareversuche und keine Freigabe.
