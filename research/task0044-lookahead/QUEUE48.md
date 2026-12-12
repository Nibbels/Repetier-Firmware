# Task0044 · Wie passen bis zu 48 Züge in den heutigen Queue-Speicher?

**Forschungsbranch · 12. Dezember 2026**

[Fortsetzung mit AVR-Messungen](ARITHMETIC.md) · Der nächste Versuch nutzt Vierergruppen mit drei oder fünf Profilen. Die folgende Rechnung beschreibt die frühere Variante mit sechs Profilen.

Das Ziel bleibt **48 kurze Züge**. Das Hostmodell mit sechs geteilten Profilen und Achtergruppen kommt auf 1.518 Byte einschließlich angesetzter Zusatzfelder. Mit einem zusätzlichen Übergabefeld ergibt sich die Arbeitszahl **1.523 Byte** gegenüber dem bisherigen Symbol von 1.565 Byte. Die reale Firmware hat unverändert 24 Plätze. Vor einem Einbau fehlen die Freigabe des Speicherlayouts, die Übergabe zwischen Schrittrastern, die Nebenläufigkeit und die Messung der gelinkten AVR-Programme.

[Wiedereinstieg](../../coordination/tasks/Task0044.md) · [Vorversuch mit fester Satzgröße](COMBINED.md) · [Lokaler Testlauf](run.py)

## Der entscheidende Unterschied bei kurzen Zügen

Der [Ring](cells.h) besitzt 48 Speicherzellen zu je 24 Byte. Seine Kapazität hängt von den tatsächlich vorbereiteten Daten ab. Jeder Zug bleibt einzeln ausführbar. Das Verfahren vereinigt weder G-Codes noch verschiebt es Endpunkte.

1. Bis zu sechs Profile enthalten jeweils Vorschub, Betrag der XYZ-Geschwindigkeit, Betrag der E-Geschwindigkeit, Primärbeschleunigung, maximale Schrittrate und Advance. Nur bitgleiche Werte teilen sich ein Profil. Die Zahl der Nutzer schützt belegte Profile bis zum letzten Verbrauch. Bei einem Treffer passen vier 16-Bit-Schrittzahlen und die gespeicherte Änderung von v² in eine Zelle.
2. Ist das Profilfeld voll, kann der Zug seine eigenen Werte mitbringen. Dafür muss jede Achse mit höchstens 255 Schritten auskommen. Die vier kleinen Achszahlen, die unveränderte Distanz, maximale Rate, Advance und Beschleunigung passen dann zusammen mit Eintrittslimit und Steuerdaten in eine Zelle. Die drei Geschwindigkeitswerte für die Anzeige werden aus den eingefrorenen Achsskalen rekonstruiert. Die Aufnahme prüft alle drei bitgenau. Der Planer braucht dafür keine Gleitkommarechnung beim Lesen. Beim Einfügen kostet diese Prüfung unter anderem eine Division und eine Wurzel.
3. Bei größeren Deltas, fehlender Skala oder einer Abweichung genügt ein zweiter Datensatz. Er bewahrt alle hohen Hälften und das vollständige Profil. Eine 256-Schritt-Bewegung kann bei einem Profiltreffer weiterhin in eine Zelle passen. Zwei Zellen dürfen über das Ringende reichen. Reicht der Platz für den nächsten Zug nicht, bleibt die Queue unverändert. Der Zug wartet, die Reihenfolge bleibt erhalten. Bei ausschließlich großen Datensätzen passen 24 Züge.

Die Geometrieannahmen stammen aus [Motion.cpp](../../Repetier/Motion.cpp) und [MotionPlanner.cpp](../../Repetier/MotionPlanner.cpp). Die Geschwindigkeitsbeträge dienen unter anderem der [Restwegabfrage](../../Repetier/MoveQueue.cpp). Die zwei rohen Geschwindigkeitsvektoren für das neueste Paar sind separat angesetzt. Ob die Firmware sie tatsächlich so früh freigeben kann, muss für alle Leser und Änderungen am Fahrprofil nachgewiesen werden.

### Belegung mit der Bewegungsvorbereitung aus dem Repository

[prepared.py](prepared.py) verwendet die bestehende [Hostfixture](../../tests/pause-sense-offset.py), ihre Quellauszüge und die [separate Messung](prepared.inc). Die Originaldateien bleiben unverändert. Pro Muster werden 2.048 Bewegungen mit tatsächlicher Auslastung an die Geometrie- und Profilvorbereitung übergeben. Die konservative Distanzberechnung ab der vorhandenen Füllschwelle bleibt aktiv. Nach jedem Verbrauch füllt der Versuch bis zum nächsten Platzmangel auf. Die mittleren 1.024 Entnahmen ergeben die Belegung. Die letzte Spalte zählt Kurzformen über den ganzen Lauf.

| Eingabe | Nur geteilte Profile, Ø Plätze | Mit Kurzform, min. bis max. | Kurzformen von 2.048 |
|---|---:|---:|---:|
| X, 16 Schritte | 48 | 48–48 | 42 |
| X, abwechselnd 16 und 15 | 48 | 48–48 | 42 |
| X, fünf Vorschübe 96 bis 100 mm/s | 48 | 48–48 | 42 |
| X16 und abwechselnd 1 oder 2 E-Schritte | 48 | 48–48 | 42 |
| Kreispolygon | 33,66 | 48–48 | 1.140 |
| Kreispolygon mit E | 29,45 | 48–48 | 1.544 |

Die Kreise haben 512 Sehnen bei einem Radius von 1.304 Schritten im XY-Raster der Fixture. Es handelt sich um erzeugte Schrittdeltas. Geprüft sind die Belegung und die verlustfreie Speicherung nach der Vorbereitung. Die integrierte Bahnplanung über wechselnde Primärachsen, der Transport vom Host und eine echte Druckdatei sind eigene Versuche. Gerade beim Kreis mit E ist der Anteil der teureren Kurzform hoch.

## Rechenarbeit pro neuer Freigabe begrenzen

Der erste [Planer](combined.h) überspringt feste Eintritte. Er beendet den Vorwärtslauf jetzt zusätzlich, sobald hinter der letzten wirksamen lokalen Grenze ein Punkt der rückwärts berechneten Bremsrampe unverändert erreichbar ist. Der Punkt direkt auf der Grenze kann selbst ein Tal sein. Der Abbruch ist deshalb erst dahinter zulässig.

Der [Gruppenversuch](groups.h) verschiebt die Berechnung eines Austritts zu dem Zeitpunkt, an dem er verbindlich wird. Bei gleichem Raster hat jedes Segment eine Rückwärtsfunktion `B(x) = min(C, G + x)`. C ist das lokale quadratische Eintrittslimit und G die erlaubte Änderung von v². Zwei Nachbarn lassen sich exakt zusammenfassen.

`B1(B2(x)) = min(C1, G1 + C2, G1 + G2 + x)`

Eine Gruppe benötigt deshalb nur zwei 32-Bit-Zahlen. Die Summe wird an der höchsten darstellbaren Profilenergie gesättigt. Beim Anhängen wird höchstens eine Gruppe fortgeschrieben. Ein unvollständiger Rest am vorderen Ende wird einzeln gelesen. Die physische Zellnummer und der logische Zugindex bleiben getrennt. Auch beim Umlauf darf eine jüngere Gruppensumme niemals für das alte Reststück verwendet werden.

Für den nächsten Austritt beginnt die Suche mit dem vom festen Eintritt erreichbaren Wert. Jede spätere Grenze kann diesen Wert auf ihr Limit plus die bis dahin aufsummierte Änderung absenken. Sobald die Summe den Kandidaten erreicht, kann selbst eine unmittelbar folgende Null ihn nicht mehr senken. Am bekannten Ende gilt immer Halt. Im Achtermodell umfasst der Rest höchstens 47 Züge. Bei r einzelnen Anfangszügen sind höchstens `r + ceil((47-r)/8)` Abfragen nötig, mit r zwischen 0 und 7. Das Maximum ist **12 pro neu festgelegtem Austritt**. Zwei erstmalig festgelegte Austritte können zwei solche Abfragenfolgen brauchen.

Bei höchstens 255 Schritten und einer Beschleunigung bis 8.421.504 passt das doppelte Produkt in 32 Bit. Die übrigen Fälle verwenden das breite Produkt. Eine gespeicherte Änderung pro Zug ist bei der Kurzform und im großen Datensatz entfallen. Dort sind zusätzliche Produkte bei Einzelabfragen nötig.

### Vergleich bei dauerhaftem Nachschub

[refill.cpp](refill.cpp) vergleicht dieselben angenommenen Eingänge, reservierten Züge und Austritte. Gemessen werden 2.048 synthetische X-Züge zu je 16 Schritten bei 152,38 Schritten/mm, 100 mm/s und 1.000 mm/s². Nach der Füllung wird je verbrauchtem Zug nachgeliefert. Die Zeiten sind nominelle Schrittperioden. Die logischen Begrenzungen 24 bis 44 verwenden denselben Speicher wie 48.

| Plätze | Spitze mm/s | Zeit ms | Vollständige Grenzbesuche | Mit festem Präfix | Zusätzlich früher Abbruch | Achtergruppen und Einzelabfragen | Höchstzahl je Austritt |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 24 | 66,41 | 3.306,348 | 85.560 | 85.134 | 44.614 | 12.466 | 9 |
| 32 | 78,04 | 2.834,666 | 117.920 | 117.102 | 60.598 | 14.460 | 10 |
| 36 | 83,25 | 2.667,831 | 134.052 | 132.990 | 68.542 | 15.451 | 11 |
| 40 | 88,15 | 2.529,361 | 150.152 | 148.814 | 76.454 | 16.438 | 11 |
| 44 | 92,79 | 2.411,154 | 166.220 | 164.574 | 84.334 | 17.421 | 12 |
| 48 | 97,21 | 2.311,087 | 182.256 | 180.270 | 92.182 | 18.400 | 12 |

Bei 48 bestehen die 18.400 Abfragen aus 11.000 Gruppen und 7.400 Einzelgrenzen. Dazu kommen 2.048 Gruppenaktualisierungen. Ein Vergleich der Anzahlen ergibt keinen Taktgewinn in gleicher Höhe. Profilsuche, Einfügen, Nachberechnungen, Übergabe und Interrupts kosten ebenfalls Zeit. Im gleichen Lauf ergeben Gruppenbreiten 4, 6 und 12 insgesamt 25.581, 20.140 und 18.721 Abfragen. Acht ist der erste Kandidat für einen AVR-Vergleich.

Bei Nachschub nur alle acht verbrauchten Züge bewegt sich die Füllung des 48er-Rings zwischen 41 und 48. Die nominelle Zeit steigt auf 2.439,830 ms. Bei regelmäßig eingebauten Eintrittslimits und Halten liefern 24 und 48 dieselben 7.741,069 ms und 7.434 Abfragen. Größere Puffer helfen dort kaum. Diese Muster modellieren keine UART-Datenrate.

### Prüfungen und Bremsweg

- [cells.cpp](cells.cpp) vergleicht nach 50.000 Einfügungen und 32.911 Wiederholungen nach Platzmangel die Felder und Eintrittswerte mit einer unkomprimierten Referenz. Weitere 4.096 wechselnde X-Eingaben treffen den Kurzpfad. Enthalten sind 255/256 und 65.535/65.536 Schritte, große Werte, ein einzelnes verändertes Bit, geänderte Skala, Teilgruppen, leere und volle Ringe und Umlauf. Das Testprogramm behält eigene Referenzen außerhalb des modellierten Budgets.
- Das Modell prüft die geplanten Eintritte nach Einfügen und Entnehmen. [combined.cpp](combined.cpp) vergleicht den vollständigen Durchlauf separat mit dem direkten Minimum über alle Grenzen. Die Dauerläufe vergleichen alle bereits zugesagten Austritte und die nominellen Schrittzeiten.
- Bei 6.485 Bremspositionen über fünf kurze X-Pfade endet der Nachschub vor dem jeweiligen Schritt. Nach den zwei zugesagten Austritten sieht der Bremsversuch nur die lokalen Grenzwerte und das bekannte Ende. Der tatsächlich verbleibende Wert fällt bei jedem Schritt maximal. Alle Fälle enden bei null. Der längste Halt braucht Teile von **46 Zügen**. Weder ein zusätzlicher Planungslauf noch ein nachgelieferter Zug wird dafür vorausgesetzt.
- Diese Versuche haben einen einzigen Besitzer. Vor Übernahme muss der Executor auch bei ausbleibendem Vordergrundzugriff rechtzeitig an die Daten gelangen. Noch offen sind die Atomizität beim Veröffentlichen und Verwerfen, der Unterlauf mit bereits programmiertem Schritt, Stop/Pause/Advance, Queue-Aufträge, Warmup, Endschalter, Z-Korrektur und die tatsächliche Stepperlast. Gruppenabfragen gehören in den Vordergrund.

## Primärschrittraster wechseln

[scales.py](scales.py) ist ein unabhängiges Rechenmodell mit rationalen Zahlen. Die Kreisversuche oben testen die Speicherung. Dieser Versuch behandelt die physische Geschwindigkeit beim Wechsel der Schrittachse. Die C++-Gruppierung bleibt auf einem gemeinsamen Raster.

**Gegenbeispiel.** Mit 160 X-Schritten/mm entsprechen 40 mm/s einer Schrittrate von 6.400/s. Auf einer 45°-Diagonalen bei gleicher XY-Kalibrierung genügen rund 113,137 Primärschritte/mm. Unveränderte Übernahme der quadrierten Rate 40.960.000 ergäbe dort 56,57 mm/s. Eine korrekte Übergabe liefert 20.480.000 und damit 40 mm/s. Dieser Gegenfall betrifft den ungeprüften Umbau auf geteilte Ratenquadrate.

Für das Quadrat S der Primärschritte pro Millimeter und die quadratische Schrittrate E gilt `v² = E/S`. Der Versuch plant in physischem v² mit 4.096 Einheiten je (mm/s)². Jede verfügbare Änderung und jedes Eintrittslimit wird abgerundet. Ein exakter Vergleich über alle Grenzpaare prüft, dass die geplante Hüllkurve darunter bleibt. Die experimentelle Skalierung ist keine Entscheidung über das AVR-Zahlenformat.

An der Übergabe gilt `E_neu = floor(E_tatsächlich × S_neu / S_alt)`. Die Abrundung stellt sicher, dass die skalare Bahngeschwindigkeit am Übergang nicht steigt. Ein niedrigerer Eintritt kann den erreichbaren Austritt reduzieren. Deshalb begrenzt der Versuch die nächste Beschleunigung vom tatsächlichen Eintritt aus. Bloßes unabhängiges Abrunden desselben physikalischen Sollwerts auf beiden Seiten erzeugt im alternierenden Versuch zwölf kleine Aufwärtssprünge und bei wechselnden Steigungen 23.

- 3.225 Übergaben wurden durch vollständige Suche über kleine Zielenergien geprüft.
- Drei Wege zu je 48 Zügen mit 16 Schritten ergaben je 769 Bremspositionen. Alle 2.307 kamen am oder vor dem bekannten Ende zum Stillstand. Der größte unmittelbar am Übergang gemessene Geschwindigkeitsverlust war in diesen Wegen rund 0,00000114 mm/s. Die Lasten sind synthetisch, die lokalen Grenzen vorgegeben.
- Ein positiver Rest kann auf einem gröberen Raster auf null fallen. Der Test zeigt das für E = 1 beim Übergang von X zur Diagonalen und schließt es für die drei nominellen und gebremsten Beispielwege aus. Solche Fälle brauchen eine bewusst geplante Haltgrenze oder einen nachgewiesenen feineren Übertrag. Ein künstlicher Mindestwert würde den Nachweis verletzen.
- Offen bleiben reelle Achskalibrierungen, die genaue RFx-Rundung, Zwischenproduktbreiten, Kosten der Umrechnung, Achssprünge, Z/E und die Kopplung an das gruppierte Bremsmodell. Python verwendet beliebig große Ganzzahlen. Die Zahlen sind keine Aussage zur tatsächlichen Schrittperiode.

### Zwei Fenster aus der realen Bewegungsvorbereitung

Der Test übernimmt die Züge 513 bis 560 der beiden Kreismuster. Für jedes der 48 Stücke kommen Primärschrittzahl, maximale Rate und Beschleunigung aus dem entpackten Datensatz. Die reale XY-Strecke im Modell wird unabhängig aus den beiden binär32-Achsdistanzen der Fixture bestimmt. Die physikalische Obergrenze ist das kleinere der beiden benachbarten Zuglimits. Dieser Versuch isoliert die Umrechnung, die späteren mechanischen Eckgrenzen und die Extruderregelung kommen zusätzlich hinzu.

Je Fenster ergeben sich 724 Schritte und 725 Bremspositionen. Die getestete Übergabe hält die skalare Geschwindigkeitsgrenze in beiden Fenstern ein. Unabhängige Abrundung beider Seiten erzeugt je 19 kleine Anstiege. Bei Übergabe der tatsächlich erreichten Rate beträgt der größte unmittelbar am Übergang gemessene Verlust je rund 0,00000082 mm/s. Diese Zahlen sind Rechenergebnisse vor Timerquantisierung.

## Freigabe bei fortschreitender Ausführung

Der [Übergabeversuch](handover.cpp) folgt 2.001 aufeinanderfolgenden Verschiebungen des vollen Rings. Eine Folge von 15 und 16 Schritten enthält alle 97 Züge eine Haltgrenze. Ein alter Austritt kann nach dem Weiterrücken an einer solchen Stelle positiv sein, obwohl der neu fällige Austritt null sein muss. Der absichtlich fehlerhafte Vergleich prüft die Gültigkeit, lässt dann eine Entwertung zu und veröffentlicht anschließend anhand des früheren Prüfergebnisses. In 20 Fällen nimmt der Leser dadurch einen positiven Wert an einer Haltgrenze an. Es handelt sich um einen Gegenversuch zum Forschungsentwurf.

Die Alternative kennt leer, Entwurf und bereit. Der einzige Schreiber füllt vier Bytes in einem unveröffentlichten Feld. Die abschließende Gültigkeitsprüfung und der Zustandswechsel müssen unteilbar zusammengehören. Ein Entwertungsereignis oder ein verfrühter Lesezeitpunkt verwirft den Entwurf. Eine Lücke bedeutet Bremsen. Ein rechtzeitig freigegebener Wert ist genau einmal konsumierbar, auch wenn er null ist.

Je Verschiebung werden eine Entwertung und ein Lesezeitpunkt an sechs Stellen zwischen Beginn, vier einzelnen Schreibvorgängen und abgeschlossener Freigabe geprüft. Alle 24.012 Abläufe einschließlich Wiederverwendung des Felds bestehen. Der Versuch setzt die Unteilbarkeit der Zustandsentscheidungen und stabile Daten während der Berechnung voraus. Er simuliert weder reale Interrupts noch Compilerreihenfolge. Die nötige Zuordnung zu jeder Entwertung, die Lebensdauer der Zellen und die Maskierungsdauer sind am späteren Zielprogramm offen.

## Speicherentscheidung

| Bestandteil bei sechs Profilen und Achtergruppen | Byte |
|---|---:|
| 48 Zellen zu 24 Byte | 1.152 |
| Sechs Profile zu 20 Byte | 120 |
| 48 Positionen, sechs Benutzerzähler und zwei Ringwerte | 56 |
| Vier eingefrorene Achsskalen | 16 |
| Sechs Gruppenzusammenfassungen zu 8 Byte | 48 |
| Drei feste Energien, drei Indizes und Ausrichtung im Hostmodell | 16 |
| **Hostobjekt** | **1.408** |
| Angesetzter aktiver PrintLine, zwei Vektoren mit Kehrwert, alte Steuerdaten | 65 + 40 + 5 |
| Projektion vor Übergabefeld | 1.518 |
| Zusätzliches Austrittsfeld und Zustand | 5 |
| **Arbeitszahl mit Übergabe** | **1.523** |
| Bisheriges Archivsymbol | 1.565 |

[budget.py](budget.py) prüft die Feldrechnung. Mit vier statt acht Zügen pro Gruppe läge der Entwurf schon vor dem Übergabefeld bei 1.566 Byte und damit ein Byte über dem heutigen Symbol. Der größere Referenzplaner mit zwei Energiefeldern pro Zug dient nur dem Hostvergleich. Die 42 Byte Differenz sind keine Freigabe für weitere Verbraucher. Die Lebensdauer des vorbereiteten Eingangs, die aktive und reservierte Bewegung, Veröffentlichung, Skalenwechsel und temporäre Rechenwerte können zusätzliche Bytes erfordern. Die Anzahl der Züge allein zu begrenzen spart in diesem Versuch kein SRAM. Bei einem echten Speicherengpass muss die physische Zahl der Zellen sinken. Dabei ist zu beachten, dass z. B. 40 Zellen nur 20 ausschließlich große Züge garantieren. Die Mindestkapazität und alle Wartebedingungen sind vor einer solchen Wahl erneut zu prüfen.

### Das eingesparte KiB Flash

Die [Referenz](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48799119987) und der [CU-070-Build](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48884697742) sind getrennt von der [Task0043-Messung](https://github.com/Nibbels/Repetier-Firmware/blob/1e2388c5d84c6b9524d6d6d27b2fe2c64904a855/docs/first-layer-control/research/runtime-preparation.md#L55-L61). Verglichen wird der freie Bereich bis zum Bootloader in Byte. Die optionale Archivprüfung ist auf die drei Quellstände festgelegt.

| Board | Referenz 7b8ddb51 | CU-070 05773c4d | Einsparung | Task0043 separat 36e26a90 |
|---|---:|---:|---:|---:|
| RF1000 | 11.528 | 12.910 | 1.382 | 7.938 |
| RF2000 | 4.270 | 5.644 | 1.374 | 770 |
| RF2000v2 | 4.310 | 5.684 | 1.374 | 810 |
| RF2000-X44 | 9.224 | 10.592 | 1.368 | 5.720 |

CU-070 lässt die statische SRAM-Belegung unverändert. Die Flash-Ersparnis ist im separaten Build nachweisbar. Der Speicherstand der Kombination erfordert ein gemeinsam gelinktes Programm. Durch Linkzeitoptimierung können sich die Einzelbeträge ändern.

**Vor einer Integration** stehen noch die gemeinsame Zeitachse von G1-Nachschub und Verbrauch sowie die Speicherprüfung aus. Die Übergabe mit realen Reservierungs- und Abbruchpfaden erst nach der Abstimmung mit 0032/0039 integrieren. Anschließend auf identischer kombinierter Basis Flash, statisches SRAM, Stack samt Interruptverschachtelung, Heap, Rechenzeit, längste Vordergrundlücke und tatsächlichen Nachschub messen. Eine kleinere Queue bleibt eine Option, falls die Kosten der 48 Zellen oder der Planungsarbeit zu hoch sind. Die reale Firmware bleibt bis dahin unverändert.
