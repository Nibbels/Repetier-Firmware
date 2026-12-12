# Task0044 – Vorschau für kurze G1-Züge auf dem ATmega2560

**Historischer Versuch.** [Ausgewählter 40er-Stand, Ergebnisse und offene Abnahme](task0044-selection.md)

Die [Zwischenmessung mit L20, geraden Kurzsegmenten und realen Ausschnitten](task0044-advance.md) aktualisiert Glättung, Testumfang und Speicherbedarf.

Stand 12.12.2026. Entwicklung auf [Main 7b7110fd](https://github.com/Nibbels/Repetier-Firmware/commit/7b7110fd4ab08449385cd429d1f0bc191e2d6585). [Voller Kandidat](https://github.com/Nibbels/Repetier-Firmware/commit/84fd201154c8a65abc298277a623a2759452183a) mit [Tiefenvergleich](https://github.com/Nibbels/Repetier-Firmware/commit/46b7157685bbc9d9c3f91bafebf84fba479f8226), Firmwarebaum `31d07826be4abad3601b71e39360784dd74ffb62`. Die [frühere Untersuchung](https://github.com/Nibbels/Repetier-Firmware/blob/dcf1a098339e41eb3bdc371ecb373cdec3f14dd4/docs/task0044-queue-patch.md) hält die 74 Ausgangsserien und die damaligen Leistungsdaten fest.

**Entscheidung vom 12.12.** Den Planungshorizont erhalten und Flash separat optimieren. Die [platzsparende Variante](https://github.com/Nibbels/Repetier-Firmware/commit/2bae2f42e9db579d0d9e4a3e410128fcb6419de2) mit nur einem G1 pro Platz, höchstens 255 Primärschritten je Rasterzug und ausschließlicher XY-Vorschau bleibt ein Vergleich. Sie ließ im gemeinsamen nativen Probelink mit SenseOffset nur 6 bzw. 48 Byte oberhalb beider Reserven. Dieser frühere Stand verwendete die volle Vorschau mit Doppelnutzung und 24 physischen Plätzen. Der anschließende Vergleich mit 32 und 40 Plätzen steht in der Auswahl oben. Die Task0032-Integration bleibt separat. Keine Gerätefreigabe.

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

**Gültigkeitsbereich.** Nur optimierte gewöhnliche Hostbewegungen mit freigegebenem Paarübergang, gleicher Primärachse, gleichen Richtungsbits und identischem räumlichem Schrittverhältnis. Der Wechsel des E-Motorbits ist nur bei durchgehend positiver Extrusionsanforderung, XY-Primärachse, ohne Z und mit gleichem Advance-Faktor zulässig. Der Executor weckt den Extruder auch bei auf null gerundeten Zügen frühzeitig. Nur die ursprüngliche Schrittmaske erzeugt Basispulse. Bis 65.535 Primärschritte je Zug. Unterschiedliche E-Anteile sind nur zulässig, wenn die räumliche Projektion erhalten bleibt und der E-Sprung bereits bei der höchsten gemeinsamen Rate ins Jerk-Budget mit Quantisierungsreserve passt. Die bestehende Paarentscheidung bleibt für Richtungswechsel, Rasterwechsel und andere nicht geeignete Übergänge maßgeblich. Eine Folge von Polygonsehnen mit wechselnder Steigung bekommt hier noch keine durchgehende Vorschau.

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

0,05 mm ist der Auslegungsfall. 0,01 und 0,025 mm sind Belastungsfälle. Kürzere Befehle behalten ihre bisherige Semantik. Die [Slicer-Analyse](https://github.com/Nibbels/Repetier-Firmware/blob/2e89bbc5c441c4a0d6607700163421483e37b5bf/coordination/tasks/Task0033.md#L137-L155) belegt Konturtoleranzen und enthält keine garantierte Mindestlänge. Die Auslegung steuert Tests und Rechenbudget. In der Firmware entscheidet die zulässige Bewegung nach der Rundung auf Schritte.

Der [G1-Test](../tests/task0044-stream.inc) führt 243 Serien mit insgesamt 198.800 Befehlen aus. Absolute Ziele auf X und X:Y = 3:4, 10/25/50/75/100/200/500 µm, XY 152,38 Schritte/mm, E 256 und 280 Schritte/mm, XY-Beschleunigung 1.500 mm/s², 20/60/100 mm/s, E-Jerk 6 und 12 mm/s, Advance aus und L35. Der Test prüft die kumulierten XYZ/E-Ziele und positive Verbindungen bei synthetischer Entnahme. Die Tabelle verwendet 0,04 mm Filament pro mm Weg und 256 E-Schritte/mm. Bei 1.000 Befehlen waren die ersten beiden Übergänge bei der Veröffentlichung geschützt. Die 997 übrigen setzen sich aus internen Kopien, Rasterausgängen und Paargrenzen zusammen.

| Bahn | Feed mm/s | E-Jerk mm/s | Advance | Intern | Raster | Nur Paar |
|---|---:|---:|---|---:|---:|---:|
| X 0,010 mm | 100 | 12 | aus | 37 | 758 | 202 |
| X 0,025 mm | 100 | 12 | aus | 201 | 290 | 506 |
| X 0,050 mm | 20, 60 und 100 | 12 | aus | 2 | 995 | 0 |
| X 0,050 mm | 100 | 12 | L35 | 2 | 256 | 739 |
| X 0,050 mm | 100 | 6 | aus | 2 | 29 | 966 |
| X 0,050 mm | 60 | 6 | aus | 2 | 995 | 0 |
| 3:4 0,050 mm | 100 | 12 | aus | 4 | 138 | 855 |
| X 0,100 mm | 100 | 12 | aus | 259 | 738 | 0 |

Im Auslegungsfall ergeben sich 7.619 X- und 512 E-Schritte. Die neue Vorschau überbrückt bei J12 ohne Advance alle 974 Wechsel zwischen 0 und 1 E-Schritt. Für abweichende E-Anteile vergleicht sie die beiden ganzzahligen Verhältnisse bei der kleineren Primärgrenze. Drei E-Schritte/s bleiben als Rundungsreserve. Bei L35 unterscheiden sich häufig die quantisierten Advance-Faktoren. Bei 3:4 wechseln die ganzzahligen XY-Verhältnisse. Beide Fälle bleiben begrenzt. Die Projektion der externen Geschwindigkeit auf ein wechselndes Raster ist noch offen.

### Gemeinsame Prüfung mit SenseOffset

488 von 1.000 G1 auf X enthalten trotz positiver Filamentvorgabe keinen E-Basisschritt. Höchstens zwei Befehle mit realem E-Basisschritt folgen direkt aufeinander. [0043 b4437c31](https://github.com/Nibbels/Repetier-Firmware/blob/b4437c31ebc37355e4111cd8f09b1ca9408c1753/Repetier/SenseOffsetMinimum.h#L20-L67) verlangt ein positives E-Motorbit. [Beim Aktivieren](https://github.com/Nibbels/Repetier-Firmware/blob/b4437c31ebc37355e4111cd8f09b1ca9408c1753/Repetier/StepExecutor.cpp#L733-L739) widerruft ein Abschnitt ohne gültigen Kontext die Beobachtung. Die maximalen 0,10 mm entsprechen nominell 5 ms bei 20 mm/s. Der [DMS-Treiber](https://github.com/Nibbels/Repetier-Firmware/blob/b4437c31ebc37355e4111cd8f09b1ca9408c1753/Repetier/StrainGauge.cpp#L5-L13) prüft den Abschluss frühestens nach 120 ms. In so einer durchgehend dichten Folge bei dieser tatsächlichen Geschwindigkeit kann keine vollständige Beobachtung liegen. Dieser Schluss folgt aus Schrittmuster und Quellcode. Die Zeitanteile in realen ersten Schichten sind offen.

Mit 0043 die Anzahl gültiger Wandlerfenster und Z-Entscheidungen über gerundete Nullschritte prüfen. Positive Anforderung, ausgeführte positive Schritte und Abbau des E-Rückstands getrennt belegen. Ein Vorwecken oder ein gesetztes Host-Flag allein darf keine Z-Korrektur erlauben. Die ältere Hostspur mit 80 markierten 0,25-mm-Zügen, 4.736 Ereignissen und zwei exakten Entscheidungen in jeder der 125 Phasen bleibt eine gesonderte Kontrolle.

### Mehr echte Plätze

[Der Kapazitätstest](../tests/task0044-depth.py) ersetzt in temporären Kopien nur Ringgröße und zugehörige Größenannahmen. Er verwendet die echten Queue- und Executor-Funktionen des Hosttests. Bei ständig nachgefüllter 0,05-mm-X-Bahn (V100, E256, J12, Advance aus) wird nach 100 Zügen bis vor das Leerlaufen die gespeicherte Bremsgrenze am Ausgang des vordersten physischen Platzes ausgewertet. Das ist eine obere Grenze für den Übergang. Der Test simuliert weder UART noch erreichte Fahrgeschwindigkeit. Die Spalte für identische G1 stammt aus dem separaten X16-Test. Bei 1.500 mm/s² braucht ein Stopp von 60 mm/s idealisiert 1,20 mm und von 100 mm/s 3,33 mm. Zwei bereits geschützte Plätze und Rastergrenzen beschränken den verfügbaren Vorlauf.

| Plätze | Peak G1 bei 0,05 mm | Peak identische G1 | Bremsgrenze mm/s | Bremsfälle | SRAM v2 mit 0043 | Frei vor Stack |
|---:|---:|---:|---:|---:|---:|---:|
| 24 | 25 | 47 | 55,949–57,511 | 5.544 | 4.571 B | 3.621 B |
| 32 | 33 | 63 | 65,812–67,145 | 7.656 | 5.091 B | 3.101 B |
| 40 | 41 | 79 | 74,379–75,561 | 9.768 | 5.611 B | 2.581 B |
| 48 | 49 | 95 | 82,056–83,129 | 11.880 | 6.131 B | 2.061 B |

An jeder der vier Tiefen bestanden alle 243 Serien. Insgesamt bestanden 34.848 Bremsfälle. Mit 40 Plätzen trat erstmals die erwartete Abflachung des mittleren Zugs im symmetrischen Test auf. Die unabhängige Rechnung prüft dafür die Schwelle ab 16 vollen Zügen je Seite. Stopp, Pause und Direktfahrt werden an jedem vorbereiteten Schritt geprüft, einschließlich des E-Pulszählers auf X8/E und des doppelten X16-Zugs.

Der native RF2000v2-Probelink mit 0043 ergab bei allen vier Tiefen 253.752 B Text plus 776 B Daten. Ein Platz kostet 65 B SRAM. Überträgt man nur als Szenario 1.679 B Vordergrund und 137 B IRQ aus der [älteren A73-Auswertung zu #2822](https://github.com/Nibbels/Repetier-Firmware/blob/b4437c31ebc37355e4111cd8f09b1ca9408c1753/docs/first-layer-control/research/runtime-main-pair-20261212.md#L5-L22), blieben rechnerisch 1.805/1.285/765/245 B. Der tatsächliche Stack des gemeinsamen Kandidaten ist offen. 32 Plätze zuerst mit 40 vergleichen. Vor einer Umstellung auch die festen Annahmen für Ringgröße, Metadaten und Überlauf in den gelinkten Beobachtern und den 0043-Tests nachziehen.

### Lokale AVR-Messungen

Native Builds mit dem AVR-Werkzeugsatz 7.3.0-atmel3.6.1-arduino7 und Standard-Recovery. Alle Werte in Byte für 24 Plätze. Die ersten beiden Firmwarestände bestehen den lokalen Build mit Layout auf allen Boards. Ihr statischer SRAM ist jeweils identisch. Bei der Kombination stehen die beiden fehlgeschlagenen Größenproben ausdrücklich **vor** Padding. Der Bootloader beginnt bei 253.952 B. Es gelten mindestens 256 B Trennung am Recovery-Einstieg und weitere 256 B vor dem Bootloader.

| Board | Main 7b7110fd Flash | Voller 0044 Flash | SRAM beider | 0043 + 0044 Flash | Fehlbetrag mindestens |
|---|---:|---:|---:|---|---:|
| RF1000 | 240.912 | 243.804 | 4.380 | 247.598 mit Padding | 0 |
| RF2000 | 248.476 | 251.370 | 4.523 | 254.568 vor Padding | 1.128 |
| RF2000v2 | 248.436 | 251.328 | 4.543 | 254.528 vor Padding | 1.088 |
| RF2000-X44 | 243.544 | 246.436 | 4.389 | 249.880 mit Padding | 0 |

Für die lokale Kombination wurde zum Firmwarebaum von [0043 b4437c31](https://github.com/Nibbels/Repetier-Firmware/commit/b4437c31ebc37355e4111cd8f09b1ca9408c1753) der vollständige Firmwareunterschied von 7b7110fd zu 84fd2011 übernommen. Beim Übergang in StepExecutor bleiben der Widerruf bei Eintritt mit null und zusätzlich ein Widerruf bei null vor der zweiten Kopie erhalten. Kein Merge in einen fremden Branch. Repetier-Bäume für 24/32/40/48 Plätze in dieser Reihenfolge

- `503e109933a45460b12d398b058926f36ef4b11e`
- `8db070bcd8130bd73fc02e20b52e6269e5ec28f1`
- `6f195826589c2654619fda6a46df636096c43935`
- `bd5e0df84ae0f43560eb8f5822f209d8ba15ad56`

Die [isolierte Digit-CMP-Untersuchung](https://github.com/Nibbels/Repetier-Firmware/blob/b4437c31ebc37355e4111cd8f09b1ca9408c1753/docs/z-offset/digit-cmp-flash-reserve.md#L42-L53) ermittelte 358 B auf beiden RF2000. Selbst bei unveränderter Ersparnis fehlten im gemeinsamen Bild noch mindestens 770 bzw. 730 B. LTO und Layout erneut messen. Weder Digit-CMP noch SenseOffset oder Texte wurden für den Vergleich entfernt.

### Nachschub und Zeitbedarf

Der [gelinkte AVR-Test](../tools/task0044/task0044-linked.py) prüft in den vier Bildern von 0044 ohne 0043 die beiden Belegungsprüfungen der Paarplanung und führt `MoveQueue::extendLookahead` vom Eintritt bis RET aus. Er vergleicht jedes Byte des Rings mit einer unabhängigen Minimumsuche. 48 Messungen je Fall nach Füllung, 24 Plätze, keine parallelen Interrupts. Der E-Test verwendet sieben oder acht X-Schritte aus gerundeten Zielen und abwechselnd null oder einen E-Schritt bei fester Primärgrenze 15.238 Schritte/s. Er isoliert die Halbschrittfolge ohne die anfängliche Drosselung des G1-Tests.

| Belegung | Minimum | Median | Maximum in Takten |
|---|---:|---:|---:|
| X4, X8 oder X16 mit voller Ausbreitung | 8.836 | 8.836 | 8.840 |
| X16 vorgepaarte Plätze | 8.857 | 8.857 | 8.861 |
| X16 wechselnde Grenzen | 1.858 | 2.242 | 3.011 |
| X16 früh gesättigt | 1.475 | 1.475 | 1.479 |
| X7/8 E0/1 J12 volle Ausbreitung | 10.130 | 10.136 | 10.149 |
| X7/8 E0/1 J6 abgelehnt | 2.090 | 2.096 | 2.109 |

Beobachtet wurden bis 82 B zusätzlicher Stack und 39 Takte zusammenhängende Interruptsperre. Dies sind Stichproben im isolierten Aufruf. Es fehlt eine obere Schranke für den Gesamtpfad mit Aufrufer, E-Nachlauf, IRQ, Temperatur und UART. Bei 0,05 mm und 100 mm/s bleiben insgesamt 8.000 Takte je G1. Ein voller Durchlauf allein kann dieses Budget überschreiten. Bei 60 mm/s sind es rund 13.333 Takte.

Für dauerhaft 100 mm/s sind bei 0,05 mm 2.000 G1/s erforderlich. Nummeriertes Binary V2 mit X/Y/E und modalem F belegt 22 Byte, entsprechend 44.000 B/s. Bei 250 kBaud 8N1 beträgt das Leitungslimit 25.000 B/s. Beim Planungswert 20.000 B/s ergeben sich rechnerisch 45,45 mm/s oder mindestens 0,11 mm mittlere Länge für 100 mm/s. X/E allein mit 18 Byte ergibt beim gleichen Planungswert 55,56 mm/s. Kurze gepufferte Folgen, längere dichte Bereiche und Durchschnittslast getrennt bewerten.

## Reproduktion und offene Abnahme

Die 26 lokalen Programme sind in den Tests des [früheren Prüfsatzes](https://github.com/Nibbels/Repetier-Firmware/blob/dcf1a098339e41eb3bdc371ecb373cdec3f14dd4/docs/task0044-queue-patch.md#reproduktion-und-offene-abnahme) und fünf Ergänzungen erfasst. Alle 21 dort genannten Hostprogramme sowie `task0032-g1-timer-commit.py`, `task0032-refill-arrival.py`, `task0043-cmp-homeaxis.py`, `task0043-epoch-reopen.py` und `cu-028-extruder-identity.py` bestanden. Dazu kommen `tests/task0044-depth.py` und die vier Prüfungen mit `tools/task0044/task0044-linked.py` einschließlich der Option `--repeat`. Die nativen Bilder stammen aus `tools/task0039-native-build.py`. Voller Firmwarebaum, Testrevision und Diagnosebäume stehen oben. Keine Gesamtqualifikation oder Hardwaremessung.

1. Reale G1-Folgen für erste Lage, schräge Geraden und Bögen auswerten. Die Versorgung in Bytes/mm, Dauer dichter Folgen und Tastgrad der gültigen DMS-Fenster erfassen. Bei 20/60/100 mm/s den bisherigen 24er Stand mit 32 und 40 Plätzen vergleichen. Das Ziel sind kleinere Geschwindigkeitseinbrüche bei korrekten XYZ/E-Schritten und wirksamer Bremsung bis zum Stillstand.
2. Die Ausbreitungskosten je neuem G1 senken. Für wechselnde XY-Verhältnisse und Advance-Faktoren den tatsächlichen Geschwindigkeits- und E-Sprung prüfen. Bestehende geometrische, Jerk- und Beschleunigungsgrenzen einhalten.
3. Main enthält bereits die beiden getrennten Belegungsprüfungen der Paarplanung. Für die Vollversion fehlen im gelinkten Nachweis Rastergrenzen, Doppelnutzung, echte Ausführung, E-Motorfreigabe und Nachlauf, Regler, Übertragungsreserve und Stack. 0032 koordiniert Main und die Pflichtprüfungen je Integration. Die abschließende Gesamtqualifikation auf dem gemeinsamen Stand mit 0043 und ausgewählter Vorschau durchführen.
