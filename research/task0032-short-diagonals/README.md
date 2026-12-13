# Task0032 · Kurze Diagonalen · 13.12.2026

**Empfehlung für 0032 – die lokale Sonderregel zurückstellen.** Beim dauernden Wechsel von 5×6 und 6×5 verkürzt die enge Freigabe die nominelle XY-Zeit um 49,83 %. Im ursprünglichen Fall mit 1 µm Versatz spart selbst die Freigabe aller 77 reinen Spiegelungen keinen Takt. Eine zusätzliche Bestätigung beseitigt die Nachteile bei wechselnder Sehnenlänge und Advance ebenfalls nicht. Die Paargrenze auf Main beibehalten.

[Prototyp 6ee780b2](https://github.com/Nibbels/Repetier-Firmware/tree/6ee780b21bb3fd2a78a1c725211001c81b3d8934/research/task0032-short-diagonals) · [Firmware f1895773](https://github.com/Nibbels/Repetier-Firmware/commit/f1895773b9d61255afc4535dc4945d5165905d59) · [Live-Abgleich ab5d6273](https://github.com/Nibbels/Repetier-Firmware/compare/f1895773b9d61255afc4535dc4945d5165905d59...ab5d6273358746cfc1ffb7d52b3593a1ee1fedc9) mit acht reinen Koordinationsänderungen. Die bisherigen Main-Läufe [2876](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49135326202), [1312](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49135326189) und [1832](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49135326197) waren erfolgreich. Alle neuen Ergebnisse hier stammen aus lokalen Host-Replays. Kein Integrations-PR, kein neues AVR-Image.

## Zwei G1 genügen für die Mehrdeutigkeit

Die folgenden absoluten Sollpositionen sind in Millimetern angegeben. Alle Werte haben drei Nachkommastellen. Bei gemeinsamer Kalibrierung von 152,38 Schritten/mm treffen beide Bahnen **jeden** angegebenen Motorpunkt.

| Punkt | Gerade X / Y | Echte Ecke X / Y | Motor X / Y |
|---|---|---|---|
| Start | 10,001 / 10,003 | 10,001 / 10,003 | 1524 / 1524 |
| 1 | 10,037 / 10,039 | 10,034 / 10,042 | 1529 / 1530 |
| 2 | 10,073 / 10,075 | 10,073 / 10,075 | 1535 / 1535 |

Der Sollwinkel ändert sich um 0° bzw. 9,527°. Die Motoren sehen jeweils (5,6) und (6,5). Das Muster lässt sich wiederholen. Auch eine Mehrheitsentscheidung über weitere gerundete Schritte kann diese beiden periodischen Eingaben allein nicht unterscheiden. Die strenge Prüfung vor der Rundung trennt beide Beispiele. Bei drei Dezimalstellen kann sie eine andere, ursprünglich gerade Bahn abschnittsweise ablehnen, wenn die gelieferten Koordinaten oder ihre binäre Darstellung die Gleichheit verlieren.

## Kleinste Gegenfälle in der geprüften Präfixfamilie

[cases.py](cases.py) führt die Gerade je G1 um 0,036 mm in X und Y weiter. Die zweite Bahn verschiebt jeden ungeraden Zwischenpunkt um −0,003 / +0,003 mm. Verglichen wurden alle Längen von eins bis fünf, Start und Ende in Ruhe, 60 mm/s, E jeweils +0,002 mm bei 256 Schritten/mm und Anfangsrest null. Die XY-Flankenfolgen sind gleich. Das zusätzliche Vorzeichenwechselrisiko betrifft E.

| Gerade | Variante | XY-Takte | Höchster beobachteter Vorhalt | E vor / zurück | Netto |
|---|---|---:|---:|---:|---:|
| 4 G1, L28 | Main | 336 168 | 4 | 6 / 4 | 2 |
| 4 G1, L28 | Streng | 327 980 | 5 | 7 / 5 | 2 |
| 4 G1, L28 | Mit Bestätigung | 327 984 | 5 | 7 / 5 | 2 |
| 5 G1, L20 | Main | 388 294 | 3 | 5 / 2 | 3 |
| 5 G1, L20 | Streng | 366 696 | 4 | 6 / 3 | 3 |
| 5 G1, L20 | Mit Bestätigung | 366 700 | 4 | 6 / 3 | 3 |

Bei L28 fällt der zusätzliche Rückpuls in den vierten G1. Je zwei Rückpulse verbleiben im Ausgleich. Bei L20 entsteht der zusätzliche Rückpuls erst im Ausgleich. Bis einschließlich drei G1 bleibt der Zeitverlauf der strengen und verzögerten Varianten identisch zu Main. Die echte Ecke bleibt in beiden Varianten gesperrt. Die Gegenprobe ohne Sollprüfung gibt auch an der echten Ecke frei. Der isolierte Eingriff in den Vorhalt von Variante 7 erhöht schon bei **einem** G1 und L20 die Rückpulse von eins auf zwei, ohne Zeitgewinn. Das ist ein anderer Mechanismus.

## Was die Freigabe prüft

Der [Versuch](mirror.inc) belässt die reale Taktachse beim jeweils größeren Schrittbetrag. Er erweitert nur die Bremsvorschau. Für n und n−1 Schritte mit 2 ≤ n ≤ 64 bleibt der Weg pro Takt bei einer Spiegelung gleich. Bei gemeinsamer Primärrate U ändert sich jeder Motoranteil um U/n Schritte/s. Die Summe beider Beträge ergibt 2U/n. Mit XY-Jerk J und Kalibrierung S gilt im Versuch U ≤ floor((J S − 7)n/2). Sechs Schritte/s entsprechen der bisherigen Rundungsreserve, einer ist im Versuch zusätzlich abgezogen. Bei J = 8 und n = 6 sind das 3636 Schritte/s an der Grenze. Die mittlere Geschwindigkeit innerhalb einer Sehne kann wegen der Beschleunigung darüber liegen.

Beide Segmente müssen die vorhandene Paarprüfung bestehen. Die strenge Variante verlangt gleiche Beträge der XY-Sollinkremente in binary32, unveränderte Restkoordinaten, unverändertes Z, passende Vorzeichen, gespiegelte Motorbeträge und identische Advance-Koeffizienten. E-Maske, E-Jerk und Bereitschaft bleiben geprüft. Ein bereits doppelt belegter linker Slot erhält keine neue Spiegelfreigabe. Die Rückwärtsrechnung begrenzt jede freigegebene Kante erneut. Der Host hält den Grenzwert in einem zusätzlichen 16-Bit-Feld je Profil. Eine direkte Ablage würde allein bei 40 Slots 80 Byte Nutzdaten beanspruchen. Das ist keine AVR-Layout- oder Taktmessung. Timer1 und die Nachschubmessung bleiben unverändert.

### Die 220 Fälle des ursprünglichen Versuchs

Die Zählungen beziehen sich auf dieselbe ungetaktete [Versatzmatrix](https://github.com/Nibbels/Repetier-Firmware/blob/1c7b4e28f69273d0957bdfe7a549e0722177769f/docs/task0044-diagonal.md) mit 500 G1. Geschwindigkeit aus der Länge der tatsächlich gerundeten Sehnen pro nomineller Ausführungszeit. Über acht G1 werden Längen und Zeiten jeweils summiert. Relative Spanne (Maximum − Minimum) / (Maximum + Minimum) über die mittleren 300 G1. Jede Spalte zählt Fälle gegenüber Main.

| Nr. und Eingriff | Schneller / gleich / langsamer | Spanne 1 G1 größer | Spanne 8 G1 größer | Mehr E-Rückpulse gesamt / Mitte |
|---|---:|---:|---:|---:|
| 1 · Streng, nur wenn die kleinere Maximalrate passt | 0 / 220 / 0 | 0 | 0 | 0 / 0 |
| 2 · Streng mit eigener Kantengrenze | 80 / 140 / 0 | 80 | 80 | 40 / 28 |
| 3 · Wie 2 ohne Prüfung der Sollrichtung | 168 / 52 / 0 | 168 | 168 | 100 / 82 |
| 4 · Wie 2, erst nach einer weiteren passenden Spiegelung | 80 / 140 / 0 | 64 | 76 | 10 / 0 |
| 5 · Kleine Toleranz und Übergänge zur Gleichverteilung bei gleichem Vorhaltfaktor | 124 / 96 / 0 | 124 | 124 | 74 / 60 |
| 6 · Kleine Toleranz allein | 124 / 96 / 0 | 124 | 124 | 74 / 60 |
| 7 · Wie 5 mit Vorhalt aus dem ungerundeten Achsweg | 164 / 44 / 12 | 144 | 144 | 86 / 26 |

Variante 4 verschlechtert die Acht-G1-Spanne in 76 der 80 schnelleren Fälle. Bei Variante 7 sinkt sie in 20 und bleibt in 56 Fällen gleich. Die Toleranz von 0,000031 mm für die Differenz der Achsbeträge dient der Empfindlichkeitsprüfung. In einem echten 50-mm-Bogen akzeptiert Variante 6 damit einen Wechsel, Variante 3 sogar 22. Varianten 2 und 4 lassen die geprüften Bögen mit Radien 2, 5, 10, 20 und 50 mm in allen vier Vorzeichenkombinationen bei 30 und 60 mm/s zeitlich unverändert. Auch 90°-Ecken und Umkehr wurden mit den signierten Anteilen geprüft.

### Warum der schnelle Sonderfall täuscht

- Je 5,5 angeforderte Schritte pro Achse und ein passend gewählter Start erzeugen 499 Spiegelungen. Variante 2 benötigt bei L20 0,821256 statt 1,636917 s, mit vier statt zwei Rückpulsen. Die beiden zusätzlichen fallen in den letzten G1. Netto bleiben 256 Schritte. Alle gleitenden Acht-G1-Fenster in der Mitte haben dieselbe mittlere Geschwindigkeit. Für dieselbe, auf 0,001 mm gerundete Eingabe öffnet die strenge Variante nur 111 Übergänge. Trotz identischer Motorpunkte steigt die Acht-G1-Spanne von null auf 4,87 %. Auch mit zusätzlicher Bestätigung bleiben 2,66 %.
- Im Original mit 0,05 mm, Y +1 µm und L20 sind nur 77 der 154 Achswechsel reine Spiegelungen. Variante 2 öffnet zehn, Variante 3 alle 77. Jeder dieser Anschlüsse bleibt durch die benachbarten Übergänge begrenzt. Alle drei Verläufe einschließlich Main brauchen exakt 25 643 999 Takte. Das Öffnen einer isolierten Kante schafft hier keinen längeren wirksamen Bremsweg.
- Variante 7 verbindet auch die Gleichverteilung. Bei L20 sinkt die Zeit auf 11 565 875 Takte, die Acht-G1-Spanne steigt von 1,12 auf 12,11 % und die Rückpulse von zwei auf vier. Bei L40 steigen sie von 10 auf 56, davon in der Mitte von zwei auf 26. Zwischen 5×6 und 5×5 ändert sich der Weg pro Takt von √61/6 auf √2 Motorteilungen. Eine gemeinsame Primärrate glättet diese Bahn nicht zuverlässig.

## Prüfumfang und Grenzen

[study.py](study.py) ruft die vorhandene G1-Aufnahme, den Planer, die Queue, den Executor und die Timer0-E-Ausgabe über den historischen Hostadapter in einem temporären Baum auf. Die Eingaben stehen ohne Wartezeit bereit. Bei jeder Aufnahme sind mindestens zehn Plätze belegt und die zusätzliche Nachschubgrenze ist null. Die Vergleichsläufe prüfen das per Assertion. Vorfüllplatzhalter werden vor dem ersten Timertakt entfernt. Keine neue Uhr, keine neue Filterung. 95 und 273 G1 sind hier ungetaktete Präfixe. Die [getakteten Gegenfälle](https://github.com/Nibbels/Repetier-Firmware/blob/1c7b4e28f69273d0957bdfe7a549e0722177769f/docs/task0044-diagonal-clock.md) bleiben separat offen.

- **3 704 Hostläufe** aus 463 Eingaben mit je acht Varianten einschließlich Kontrolle. Zusätzlich 220 Kontrollläufe mit einem separat kompilierten Programm aus unverändertem Firmwarequelltext. Alle ursprünglichen Ergebnisfelder dieser 220 Kontrollen stimmen überein. Für die neuere Kalibrierung verwendet der historische Adapter den gemeinsamen XY-Makronamen.
- [Beobachter](watch.inc) prüfen je G1 die erreichten signierten XY-Endpunkte, den Verlauf über einen Hash aller XY-Schrittpositionen, Flankenbilanzen, E-Rest, E-Netto, Vorhaltabbau, Stillstand, beide signierten XY-Sprünge und E. Die größte Endpunktabweichung blieb in jedem Lauf unter 4,66 µm. Auch der größte Abstand der beobachteten Schrittpunkte zur jeweiligen Sollsehne blieb je Eingabe gleich. Beim 1-µm-Fall betrug er 3,996 µm, beim genannten Bogen 6,245 µm. Die Messung betrachtet diskrete Motorpunkte ohne Mechanik.
- **DMS** mit simulierten Beobachtungen, echtem Digit-Flow-Filter, Anstiegsbegrenzung und Aktivierung des SenseOffset-Minimums bei nominal Z = 448 Schritten. Auf der positiven Dauerdiagonale mit L20 bleiben bei 50 % Tempo und 50 % Menge 128 E-Schritte, bei 5 % Tempo und voller Menge 256. Im letzten Fall ergeben Main und Variante 2 jeweils 136 846 168 Takte. Bei Lastwechseln nach logischem G1-Index bleiben 192 E-Schritte. Die Rückpulse steigen von zwei auf vier. Geprüft sind L0/20/28/32/40, Fahrt ohne E, verschiedene Geschwindigkeiten und alle vier Richtungen. Keine Aussage zu realen DMS-Werten, ADC-Frische, Druckkraft, Lernen oder dynamischem Mesh.
- [Bremsprüfung](cuts.py) auf Basis des [0044-Orakels](https://github.com/Nibbels/Repetier-Firmware/blob/1c7b4e28f69273d0957bdfe7a549e0722177769f/research/task0044-lookahead/xy_braking.inc) mit vorbereitetem Primärtakt, Modi 0/2/4/7, sechs Geometrien, vier Vorzeichenkombinationen, mit und ohne Reduktionsfolge. **192 Verläufe, 148 224 Eingriffe, 297 456 beim Bremsen überschrittene Grenzen.** Stop, Pause und Direktanforderung nach jedem armierten Schritt. Präfix, Periode, Energie, exakte Abnahme bis zum Stillstand, Paarumrechnung, Wiederholung, nominelles E und gesperrtes Ende bestanden. Separater synthetischer Test ohne physisches E oder Advance. Kein Nachweis eines verriegelten Vollabbruchs.
- Reproduktion über den Python-Einstieg [study.py](study.py) mit Assertions, C++11 und den beiden oben genannten Git-Objekten. Der alternative Parameter `--export` nimmt einen vorbereiteten Baum aus Firmware, Tests und FastRoot98-Referenz von f1895773 sowie den fünf verwendeten Forschungsdateien von 1c7b4e28 an. Geprüft mit diesem Export, Python 3.12.16 und GCC 14.2.0. Nur die temporäre Kopie erhält Versuchscode. Die Ausgabe der Einzelreihen enthält nach Name und Modus die geöffneten Wechsel, alle Achswechsel, Takte, Spitzenvorhalt, E vor/zurück/Mitte/netto, Min/Max über 1 und 8 G1 in nm/s und beide Positionsfehler in µm. Ohne vollständiges Achterfenster steht dort 0/0.

Das allgemeine Wegmaß aus der [Bremsstudie](https://github.com/Nibbels/Repetier-Firmware/blob/1c7b4e28f69273d0957bdfe7a549e0722177769f/docs/task0044-xy-braking.md) bleibt ein eigener Forschungsansatz. Weder Q7 noch 139/128 sind hier Produktionsparameter. Erst ein gemeinsamer Nachweis für Weg, Bremsreserve, E und Laufzeit rechtfertigt eine erneute Integrationsprüfung. UART, reale IRQ-Last, Flash, SRAM, Stack und Hardware wurden in diesem Versuch nicht qualifiziert.
