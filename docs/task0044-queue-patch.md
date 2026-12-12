# Task0044 – Vorschau für kurze G1-Züge auf dem ATmega2560

Stand 12.12.2026. Entwicklungskandidat für [Main 5ce2dcd4](https://github.com/Nibbels/Repetier-Firmware/commit/5ce2dcd4bb47d3b40bd28add8c94e05725445b3d) mit CU070. Der [Firmwarestand daf09760](https://github.com/Nibbels/Repetier-Firmware/commit/daf09760313a6cbcc48d439a08a0941ffed7d671) und der [Teststand 952ff694](https://github.com/Nibbels/Repetier-Firmware/commit/952ff69428e5ae05913f6b6b23a3690ae5f3cef3) haben denselben Repetier-Baum. Der Patch enthält Firmware, Prüfungen und diese Notiz. Das Forschungsarchiv bleibt auf dem Taskbranch.

**Entscheidung für 0032.** Das Geschwindigkeitstal auf der kurzen Geraden ist im Schrittmodell beseitigt. Die Kosten einer vollständigen Neuberechnung sind für dauerhaft sehr kurze, schnelle G1 zu hoch. Vor einer Integration müssen Nachschub, Timer und Speicherreserve gemeinsam nachgewiesen werden. Kein Geräteversuch, keine Freigabe und kein Nachweis der Gleichwertigkeit mit Marlin oder Repetier auf beliebigen Bahnen.

## Ein konkreter Weg

Die [Kontrollstrecke](../coordination/tasks/Task0044-lookahead.md) hat 192 positive X-Schritte. Vorgabe 15.238 Schritte/s und 152.380 Schritte/s². Der Test startet und endet in Ruhe und stellt alle zwölf G1 vorab bereit. Er summiert die berechneten Schrittperioden ohne Wartezeit, UART oder Timerlatenz.

| Variante für 12 × 16 Schritte | Innere Geschwindigkeitstäler | Takte bei 16 MHz | Zeit |
|---|---:|---:|---:|
| Paargrenzen im selben Testlauf | 9 | 1.506.464 | 94,154 ms |
| Vorschau ohne geteilte Plätze | 0 | 1.136.218 | 71,014 ms |
| Vorschau mit geteilten Plätzen | 0 | 1.136.218 | 71,014 ms |

Die nominale Fahrzeit sinkt um 24,58 %. Alle 192 Grenzen stimmen mit der unabhängigen Rechnung `v²(i) = 2 a min(i, 192 − i)` überein. Nach je 16 Schritten ergeben sich 2208, 3122, 3824, 4416, 4937, 5408, 4937, 4416, 3824, 3122, 2208 und 0 Schritte/s. Die älteren Planwerte 4415, 4936 und 5407 verlieren bei der erneuten Quadrierung abgerundeter Wurzeln Energie. Der Executor trägt auf einem gemeinsamen Raster das erreichte Quadrat weiter. Die Wurzel wird nur für die tatsächliche Rate und Periodenberechnung abgerundet. Keine Näherung für Wurzel, Kehrwert oder Ableitung.

Im [ersten Versuch](https://github.com/Nibbels/Repetier-Firmware/commit/327a80f3093f4c29956bc7e3f8dd82742da19b7d) musste der vorletzte Platz noch allein bis zum Stillstand reichen. Das ergab ein Tal ohne und zwei Täler mit geteilter Speicherung. Der neue Test schützt genau diesen Fall.

## Planung und Eigentum

1. Der Produzent prüft jeden Befehl einzeln. Koordinaten, E-Rest, Layer, Warmup und Flusskontrolle bleiben pro Befehl erhalten. Die Belegung für die bestehende Geschwindigkeitsreduktion bei fast leerer Queue zählt weiterhin physische Plätze.
2. Der Paarplaner liest die Länge des bisherigen Endes bei mindestens drei veröffentlichten Plätzen unter Interruptschutz. Er berechnet die beiden Endpunkte ohne Sperre des alten Zuges. Vor dem Schreiben prüft er die Belegung erneut im kritischen Abschnitt. Ist der alte Zug inzwischen vorne oder reservierter Nachfolger, verwirft er beide Änderungen. Nur der Vordergrund darf veröffentlichen. Während der Rechnung kann die Belegung deshalb nur sinken. Das letzte veröffentlichte Segment bleibt durchgehend als Bremsweg verfügbar.
3. Nach Veröffentlichung oder erfolgreicher Doppelnutzung beginnt die Rückwärtsrechnung mit Stillstand am wirklichen Ende. Für den Übergang von A nach B gilt im gemeinsamen Schrittraster `min(vMaxA², vMaxB², AusgangB² + 2 aB nB)`. Bei zwei Kopien zählt die Länge doppelt. Der Zuwachs sättigt bei 2³⁰, oberhalb von 31.250². Der bisherige Kehrwert der Vollgeschwindigkeit wird nach Abschluss der Paarplanung durch die 32-Bit-Grenze ersetzt. Der offene letzte Platz behält seinen Kehrwert.
4. Nur eine neu entstandene Verbindung braucht den Geometrievergleich. Ältere markierte Übergänge sind bereits überprüft. Bei unveränderter Grenze endet die Rechnung, weil das Anhängen nur mehr Bremsweg liefern kann. Vor jedem Schreiben bleiben der erste Platz und sein direkter Nachfolger geschützt. Der Timer begrenzt die Vorwärtsbeschleunigung pro Schritt auf die erreichbare Rate. Es gibt keinen zweiten Profilpuffer.
5. Beim Bremsen bleibt der bereits vorbereitete Schritt gültig. Danach kann der erforderliche Restabbau über mehrere reservierte Übergänge weiterlaufen. Ein positiver Übergang benötigt einen einsatzbereiten Nachfolger. Nachlaufende physische E-Pulse müssen abgeschlossen sein. Beim Wechsel zur zweiten Kopie beginnt die Bresenham-Phase neu. Nach Pause geht es aus dem Stillstand weiter.

**Gültigkeitsbereich.** Nur optimierte gewöhnliche Hostbewegungen mit freigegebenem Paarübergang, gleicher Primärachse, gleicher Richtung, gleichem Motorsatz und identischem räumlichem Schrittverhältnis. Bis 65.535 Primärschritte je Zug. Unterschiedliche E-Anteile sind nur zulässig, wenn die räumliche Projektion erhalten bleibt und der E-Sprung bereits bei der höchsten gemeinsamen Rate ins Jerk-Budget mit Quantisierungsreserve passt. Die bestehende Paarentscheidung bleibt für Richtungswechsel, Rasterwechsel und andere nicht geeignete Übergänge maßgeblich. Eine Folge von Polygonsehnen mit wechselnder Steigung bekommt hier noch keine durchgehende Vorschau.

**Kurze Spitzen.** Für einen erreichbaren, mindestens gleich schnellen Ausgang wird auf kurzen Zügen ab zwei Schritten der überflüssige Anstieg oberhalb des Ausgangs unterdrückt, wenn sein Überschuss im Quadrat höchstens 1/32 des Ausgangsquadrats beträgt. Das entspricht ungefähr 1,55 % in der Geschwindigkeit. Die Grenze ist eine experimentelle Gestaltungsentscheidung. Druckbedingte Reduzierung und Bremsanforderungen bleiben wirksam. Die Beschleunigung bleibt abschnittsweise konstant. S-Kurve und Begrenzung der zeitlichen Ableitung der Beschleunigung sind offen.

## Platzbedarf und Nachschub

Der Ring bleibt bei 24 × 65 Byte plus fünf Byte Verwaltung. Zwei direkt aufeinanderfolgende identische kurze XY- oder XY/E-Züge ohne Z können einen Platz teilen. Erforderlich sind u. a. identische vollständige Achsschritte, Geschwindigkeit, Beschleunigung, Advance, Richtung und passende Flags. Die Grenze liegt bei 255 Primärschritten je Kopie. Weitere Kopien im selben Platz sind ausgeschlossen. Die beiden ältesten Plätze bleiben unveränderlich. Da vor jedem neuen G1 ein freier Platz für die Prüfung benötigt wird, sind höchstens 23 Paare plus ein Einzelzug erreichbar. **47 ist eine Obergrenze für passende Folgen. Für beliebige G1 bleiben es 24.** Die Reststrecke zählt beide Kopien. Die Zeitprognose verwendet weiterhin lokale Rampen und kann von der Vorschau abweichen.

Der Hosttest mit dekodierten G1 und synthetischer Entnahme ergibt folgende Werte. Gezählt werden markierte Ausgänge physischer Plätze. Interne Paargrenzen sind darin nicht enthalten.

| Je 1.024 Befehle | Maximal gepuffert | Geteilte Plätze über den Lauf | Markierte Ausgänge |
|---|---:|---:|---:|
| X16 | 47 | 509 | 514 |
| X16 E2 | 47 | 507 | 514 |
| X16 / X15 abwechselnd, jeweils E2 | 24 | 0 | 1.021 |

### Segmentlänge und Rundung

**Arbeitsannahme vom 12.12.** Für dichte Druckbahnen mit G1 ab etwa 0,05 mm planen und 0,01 sowie 0,025 mm als Belastungsfälle mitführen. Kürzere Befehle behalten ihre bisherige Semantik. Die [Slicer-Analyse vom 27.11.](https://github.com/Nibbels/Repetier-Firmware/blob/2e89bbc5c441c4a0d6607700163421483e37b5bf/coordination/tasks/Task0033.md#L137-L155) fand je nach Profil etwa 0,01 bis 0,025 mm zulässige Konturabweichung. Sie enthält keine gemessene Verteilung der G1-Längen. Bei Radius 1 mm erlaubt eine Pfeilhöhe von 0,012 mm etwa 0,309 mm Sehnenlänge. Daraus folgt keine Untergrenze.

**Prüffrage.** Welche Übergänge erreichen die Vorschau, wenn der Slicer gleich lange Strecken in Millimetern vorgibt und die Firmware erst danach auf Motorschritte rundet?

Der [erweiterte Hosttest](https://github.com/Nibbels/Repetier-Firmware/blob/1ed5030b51d9fa17c0e58f3328761bd323fd9525/tests/task0044-stream.inc) läuft im Szenario `queue-grid` von `pause-sense-offset.py`. Er gibt absolute Ziele ab Ursprung auf X und auf der Geraden X:Y = 3:4 vor. Die Serie umfasst 10, 25, 50, 75, 100, 200 und 500 µm, jeweils höchstens 1.000 Befehle und 100 mm. XY 152,38 Schritte/mm, E 256 oder 280 Schritte/mm, XY-Beschleunigung 1.500 mm/s², Jerk der Testumgebung XY 8 und E 6 mm/s. Angefordert sind 100 mm/s, F nur im ersten Befehl. Die Beispielrate von 0,04 mm Filament je mm Weg ist eine Testwahl. Es gibt Kontrollen ohne E sowie mit genau einem halben und einem ganzen E-Schritt je 50 µm.

Der Test füllt die 24 Plätze ohne Warmup bis zur Kapazität und entnimmt jeweils einen Platz synthetisch. Bei 1.000 G1 sind die ersten zwei Übergänge schon beim Anhängen geschützt. Von den übrigen 997 zählt jede Grenze genau einmal. Eine interne Grenze verbindet die zwei Kopien eines geteilten Platzes. Eine Rastergrenze trägt `FLAG_JOIN_GRID`. Eine Paargrenze hat einen positiven geplanten Ausgang ohne dieses Flag. Die letzte Spalte zählt die Wechsel zwischen aktivem und inaktivem E-Motorbit innerhalb der Paargrenzen.

| Gerade | Länge in mm | E-Schritte/mm | Max. G1 gleichzeitig | Intern | Raster | Nur Paar | Davon E-Wechsel |
|---|---:|---:|---:|---:|---:|---:|---:|
| X ohne Extrusion | 0,050 | – | 32 | 235 | 762 | 0 | 0 |
| X mit Extrusion | 0,050 | 256 | 25 | 2 | 21 | 974 | 974 |
| X mit Extrusion | 0,050 | 280 | 26 | 26 | 93 | 878 | 878 |
| X mit Extrusion | 0,075 | 256 | 27 | 77 | 457 | 463 | 463 |
| X mit Extrusion | 0,100 | 256 | 33 | 259 | 738 | 0 | 0 |
| 3:4 ohne Extrusion | 0,050 | – | 28 | 141 | 1 | 855 | 0 |
| 3:4 mit Extrusion | 0,050 | 256 | 25 | 4 | 0 | 993 | 974 |
| 3:4 mit Extrusion | 0,100 | 256 | 34 | 274 | 156 | 567 | 0 |

**Ursache auf X.** Bei 0,05 mm entstehen 381 Züge mit sieben und 619 mit acht X-Schritten. 0,002 mm Filament ergeben bei 256 Schritten/mm im Mittel 0,512 E-Schritte je G1. Der Restübertrag verteilt 512 Schritte auf 1.000 Befehle. Alle behalten die logische Extrusionsrichtung. [Die Achsenmaske](../Repetier/Motion.cpp#L72-L79) führt E dagegen nur bei einem tatsächlichen Basisschritt. [Die Rasterprüfung](../Repetier/MoveQueue.cpp#L108-L138) verlangt dieselbe Maske. Der Wechsel zwischen null und einem Schritt begrenzt hier 974 Übergänge auf die Paarplanung. Deren höchster gespeicherter Ausgang liegt bei 1.912 X-Schritten/s, rund 12,55 mm/s. Die Anschlüsse bleiben positiv. Bei exakt einem halben E-Schritt fallen alle 997 auf die Paarplanung zurück, bei einem ganzen keiner. Auf der schrägen Geraden wechselt zusätzlich das ganzzahlige XY-Verhältnis.

**Umfang.** Alle 74 Serien mit zusammen 61.000 G1 bestanden die Prüfungen der kumulierten XY- und E-Schritte und der positiven Übergänge. Advance aus und L35 ergaben in den 30 vergleichbaren Serienpaaren gleiche Zähler. Die 21 lokalen Prüfprogramme bestanden erneut. Die Entnahme modelliert weder Pulsabgabe noch Zeitbedarf. Zähler und gespeicherte Raten belegen keine erreichte Fahrgeschwindigkeit oder Druckqualität. Der Firmwarebaum ist unverändert. Eine Abnahme im gelinkten Gesamtprogramm steht aus.

**Nachschub getrennt bewerten.** Bei durchgehend 0,05 mm und 100 mm/s werden 2.000 G1/s benötigt. Ein [nummerierter Binary-V2-Befehl](../coordination/tasks/Task0032-ack-span-window.md#L5-L10) mit X/Y/E und modalem F belegt 22 Byte, also 44.000 B/s. Das übersteigt die 25.000 B/s der seriellen Leitung. Bei 20.000 B/s Planungsziel entsprechen 22 Byte pro Zug rechnerisch 45,45 mm/s oder 17.600 CPU-Takten für alle Arbeiten pro G1. Für 100 mm/s braucht diese Befehlsform im Mittel mindestens 0,11 mm pro Zug beim Planungsziel. Bereits gepufferte kurze Folgen separat prüfen.

**Nächste Abnahmefrage.** Kann die Vorschau die Wechsel 0 ↔ 1 bei durchgehend positiver Extrusionsanforderung und gleichem XY-Raster überbrücken? Je Übergang müssen der tatsächliche E-Sprung, der zulässige Jerk, die Motorfreigabe, Advance, E-Nachlauf und der Bremsweg über reservierte Nachfolger stimmen. Das bloße Ignorieren des E-Bits reicht dafür nicht. Paargrenzen, Perioden und Nachschub gegen diesen Stand vergleichen. Geänderte XY-Verhältnisse getrennt untersuchen.

### Lokale AVR-Messungen

Native Builds mit Recovery und demselben AVR-Werkzeugsatz. Flash enthält das Recovery-Padding. Die Reserve endet vor dem Bootloader. Statischer SRAM umfasst auch `.noinit`. Die gesonderte Entwicklung von 0043 ist nicht eingerechnet.

| Board | Main Flash B | Patch Flash B | Mehrbedarf B | Reserve B | Statischer SRAM B auf beiden Ständen |
|---|---:|---:|---:|---:|---:|
| RF1000 | 240.918 | 243.732 | 2.814 | 10.220 | 4.380 |
| RF2000 | 248.480 | 251.298 | 2.818 | 2.654 | 4.523 |
| RF2000v2 | 248.440 | 251.258 | 2.818 | 2.694 | 4.543 |
| RF2000-X44 | 243.548 | 246.364 | 2.816 | 7.588 | 4.389 |

Das AVR-Modell führt das gelinkte `MoveQueue::extendLookahead` vom Aufrufbeginn bis RET auf synthetisch belegten Ringen aus und prüft alle Queue-Bytes gegen eine unabhängige Minimumsuche. Je Fall 48 Messungen nach Füllung pro Board. Beobachtete Bereiche auf allen vier Boards in Takten.

| Belegung | Minimum | Median | Maximum |
|---|---:|---:|---:|
| X16 oder X4, volle Ausbreitung | 8.818 | 8.818 | 8.822 |
| X16, wechselnde Geschwindigkeitsgrenzen | 1.840 | 2.224 | 2.993 |
| X16, früh gesättigt | 1.457 | 1.457 | 1.461 |
| X16, bereits gelöst | 1.090 | 1.090 | 1.094 |
| X16, künstlich 24 vorgefüllte Paare | 8.839 | 8.839 | 8.843 |

Im isolierten Aufruf wurden bis 82 Byte Stack und 39 Takte zusammenhängende Interruptsperre beobachtet. Das sind Stichproben ohne aufrufenden Kontext, gleichzeitige Interrupts, E-Abweichungen oder G1-Aufbereitung. Keine absolute Laufzeitobergrenze und kein Stack-/Heap-Nachweis. Bei 15.238 Schritten/s dauern vier Schritte rechnerisch etwa 4.200 Takte. Der volle Durchlauf allein überschreitet dieses Intervall. Bei 16 Schritten stehen rund 16.800 Takte für **alle** Arbeiten zur Verfügung. Tatsächliche Beschleunigung, Füllstand und Übertragungsrate bestimmen den erreichten Durchsatz.

## Reproduktion und offene Abnahme

Für den Patch auf einem sauberen Main zuerst `git apply --check Task0044-Queue.patch`, dann `git apply Task0044-Queue.patch`. Für native Builds einen sauberen Commit mit lokalem AVR-Werkzeugsatz und passendem Bootloader verwenden. Je Board ein separates leeres Ausgabeverzeichnis wählen.

```bash
set -eu
for t in task0044-grid \
    task0032-queue-junction \
    task0032-long-wait \
    task0024-step-errors \
    task0027-packing \
    task0041-constants \
    task0043-tagged-join \
    task0043-first-layer-tag \
    pause-sense-offset \
    task0043-queue-cursor \
    task0043-motion-context \
    task0032-tool-motion \
    start-line-motion \
    scan-motion-policy \
    task0032-g1-queue-witness \
    task0032-g1-energy-witness \
    task0032-g1-heterogeneous \
    task0032-g1-junction-scope \
    task0032-g1-multistep-timer \
    task0032-g1-pacing-scope \
    task0032-source-spans
do
    python3 -B "tests/$t.py"
done
export PATH="$AVR_BIN:$PATH"
for board in RF1000 RF2000 RF2000v2 RF2000-X44
do
    python3 tools/task0039-native-build.py "$OUT/$board" \
        --avr-bin "$AVR_BIN" --bootloader "$BOOTLOADER" --board "$board"
    python3 -B tests/task0044-linked.py --artifacts "$OUT/$board" --board "$board" --repeat
done
```

Die 21 lokalen Prüfprogramme bestanden. Der isolierte Schritttest ersetzt die physische Pulsabgabe durch einen Schrittzähler. Bei 3.024 Auslösezeitpunkten über Stopp, Pause und Direktfahrt prüft er jeden vorbereiteten Energie- und Periodenwert. Die längste Bremsung überquert 21 logische Grenzen. Dazu kommen Sperren, Nachlauf, Überfahrt, Druckreduktion und Entnahme während der Planung. Im separaten 0043-Hostmodell ergeben 89 Befehle mit 80 markierten Zügen 4.736 Schrittereignisse. In allen 125 simulierten Abtastphasen ergeben sich je zwei exakte Z-Entscheidungen. Diese Spur belegt weder reale ADC-Abstände noch den späteren 0043-Gesamtstand.

**Vor der Integration durch 0032**

1. Die alte gelinkte G1-Auswertung in `tools/task0032/g1_queue_witness.py` erwartet einen einzigen Belegungslesevorgang, temporäres Blockieren und einen physischen Platz pro Bewegung. Die neue Messung bestätigt zwei geschützte Prüfstellen. Der Beobachter muss Snapshot und Commit, Abbruch bei Entnahme, logische Kopien, geänderte Felder und tatsächliche Perioden unabhängig zuordnen. Die nachgezogenen Quelltextprüfungen decken nur die Belegungspolitik und vorbereitete Einträge ohne beide neuen Modi ab. Frühere CI-Ergebnisse sind nicht übertragbar.
2. Für X4, X16, wechselnde Raster, Advance und reale ASCII-/Binärströme den kompletten Nachschub einschließlich UART, Temperatur, Timer1 und E-Nachlauf messen. Bei Überschreitung zuerst die Ausbreitung pro Aufruf begrenzen und die bisher zulässige konservative Grenze behalten. Qualitätsverlust und Unterläufe gegen den 24er Kontrolllauf vergleichen.
3. Auf dem gemeinsamen Stand mit 0043 die statischen Werte, verschachtelte Interrupts, Stack, Heap, elektrische Zeitgrenzen, Abbruch und Wiederanlauf erneut qualifizieren. Erst dann über Integration und Geräteversuch entscheiden.
