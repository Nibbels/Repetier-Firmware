# Task0044 · Wie weit reicht ein kleiner AVR-Planer?

**[AVR-Rechenbudget, HAL und Näherungsfehler](ARITHMETIC.md)** · [Versuch mit bis zu 48 Zügen](QUEUE48.md) · Die folgenden Zahlen beschreiben die ältere Variante mit fester Satzgröße.

**Zwischenstand 12.12.2026 · Erster Hostversuch auf dem Forschungsbranch**

**[Fortsetzung mit kombiniertem Ring und SRAM-Bilanz](COMBINED.md)** · 24 bis 52 Plätze im Modell, reserviertes Vorderende, gezielte Glättung und Bremsversuche ohne Nachschub. Die Firmware bleibt bei 24 Plätzen.

**Empfehlung.** Zuerst eine komplette Vorschau mit quadrierten Raten für kompatible Bewegungen untersuchen. Für geradlinige X-Folgen auf demselben Schrittraster entfallen damit die Wurzeln im Vorwärts- und Rückwärtsdurchlauf und die Rundung an G-Code-Grenzen. Eine eigene Tabelle für regelmäßig wiederkehrende Raten würde ich vorerst weglassen. Der nächste Engpass ist der sichere Übergang zwischen unterschiedlichen Schrittrastern.

[Auftrag und Wiedereinstieg](../../coordination/tasks/Task0044.md) · [Umsetzungsplan mit Firmwarevergleich](../../coordination/tasks/Task0044-lookahead.md) · [Quellbasis 48ecaa87](https://github.com/Nibbels/Repetier-Firmware/tree/48ecaa87baaece0993b8f18b1390ae9154ce965f)

## Was der Versuch trennt

1. **Einzelsegmentgrenze.** Kann ein gerader Weg ohne erneutes Abbremsen an jeder G-Code-Grenze durchlaufen werden?
2. **Rechenaufwand.** Wie viel Arbeit entfällt, wenn ein bereits optimaler Bereich beim Nachfüllen unberührt bleibt?
3. **Endlicher Vorrat.** Was passiert, wenn der Planer am Ende der bekannten Strecke jederzeit anhalten können muss und ständig nur ein Zug nachkommt?
4. **Ruckbegrenzung.** Wie teuer ist die Vorgabe, dass die Beschleunigung an jeder Segmentgrenze wieder null sein soll?

Getestet werden vorbereitete, positive X-Züge mit identischem Maßstab. Weder die Firmware noch der Timer werden umgeschaltet. Alle Zeiten sind nominelle Bewegungszeiten im Modell. Es wurden keine CPU-Takte des AVR-Planers, realen STEP-Flanken, Stack-Höchststände oder Oberflächen gemessen. Die verwendeten Grenzraten sind synthetisch und keine Empfehlung für die Maschine.

## Reproduktion

Vom Repository-Stamm aus genügt ein Aufruf. Er benötigt Python 3, Git-Historie bis zur Referenz, einen C++11-Compiler mit UBSan und ein beschreibbares temporäres Verzeichnis.

```sh
python3 research/task0044-lookahead/run.py
```

[run.py](run.py) baut isoliert und hinterlässt keine Binärdateien im Repository. Stand der lokalen Prüfung war GCC 14.2 und Python 3.12. Die drei C++-Versuche bestanden außerdem mit AddressSanitizer und UBSan. Die separate Leckprüfung war unter der Prozessüberwachung nicht verfügbar. Keine GitHub Actions angefordert. Keine zusätzlichen Workflows.

| Datei | Aufgabe und Kontrollrechnung |
|---|---|
| [pair.py](pair.py) | Die bestehende RFx-Paar-Fixture temporär um sieben gerade Bahnen ergänzen. Jeden Schritt mit einer separaten Python-Rechnung vergleichen. Ein Quellabgleich mit `de05cafd` verhindert eine unbemerkte Änderung der zentralen Eingaben. |
| [window.h](window.h) und [check.cpp](check.cpp) | 24 Slots, Ganzzahlraten, kompletter und verkürzter Durchlauf. Kleine Aufgaben vollständig aufzählen und Ringumlauf gegen den vollständigen Durchlauf testen. |
| [brake.cpp](brake.cpp) | Das vorhandene [PreparedQueuedProfile](../../Repetier/PreparedQueuedProfile.h) mit den geplanten Eintritts- und Austrittsraten verwenden. An jeder Schrittgrenze bremsen und den Fall ohne garantierte Fortsetzung provozieren. |
| [energy.cpp](energy.cpp) | Zweite Darstellung mit durchgehendem Ratenquadrat. Unabhängige Kontrolle gegen alle erreichbaren Grenzen, Vergleich jeder Teilung mit dem Einzelzug und Nachfüllversuch mit 96 Bewegungen. |
| [jolt.py](jolt.py) | Kontinuierliche Siebenphasenrechnung mit integrierter Wegkontrolle und unabhängiger Suche nach der Spitzengeschwindigkeit. |

## 1 · Den Effekt der Segmentgrenzen isolieren

192 X-Schritte bei 152,38 Schritten/mm, Obergrenze 15.238 Schritte/s und Beschleunigung 152.380 Schritte/s². Der Weg ist ca. 1,26 mm lang. Das Ziel von 100 mm/s wird dabei nicht erreicht. Start und Ende sind stationär. Alle Abschnitte des Wegs sind im ersten Versuch bekannt.

| Zerlegung | Heutige Paarplanung | Ganze Kette, ganzzahlige Rate | Ganze Kette, Ratenquadrat |
|---|---:|---:|---:|
| 1 × 192 | 71,014 ms | 71,014 ms | 71,014 ms |
| 4 × 48 | 72,787 ms | 71,016 ms | 71,014 ms |
| 8 × 24 | 83,391 ms | 71,018 ms | 71,014 ms |
| 12 × 16 | 94,154 ms | 71,020 ms | 71,014 ms |

Die heutige [Paarplanung](../../Repetier/MotionPlanner.cpp#L263-L359) erlaubt bei 12 × 16 an allen elf Übergängen 2.208 Schritte/s. Die vollständige Ganzzahlplanung ergibt von links bis zur Mitte 0, 2.208, 3.122, 3.824, 4.415, 4.936 und 5.407 Schritte/s, dann spiegelbildlich zurück. Sie braucht 1.136.322 statt 1.506.464 nominelle Takte. Das Verfahren mit Ratenquadraten erreicht exakt die 1.136.218 Takte des Einzelzugs. Die Zeitersparnis des ganzen Horizonts gegenüber dem Paarverfahren beträgt in diesem speziellen Kurzfall rund 24,6 %.

Bei der Paar-Fixture sind zehn Einträge vorab belegt und das vorherige Ende ist fest. Die neuen Einträge werden nacheinander dem echten Paarplaner übergeben. Weder diese Belegung noch der theoretisch verfügbare Bremsweg belegen realen Nachschub. Die größte Aufteilung in dieser Fixture hat zwölf Teile. Die weiteren Teilungen in [energy.cpp](energy.cpp) werden separat mit dem ungeteilten Zug verglichen.

## 2 · Warum das Ratenquadrat interessant ist

Ein Zug mit n Primärschritten und Beschleunigung a kann sein Geschwindigkeitsquadrat um höchstens `g = 2 a n` ändern. Für den Abschnitt i sind links und rechts unterschiedliche Grenzen möglich. Der erste Eintritt ist unveränderlich. Ganz rechts gilt null. Jede innere Grenze hat ein lokales Maximum C aus den beiden Vorschüben und der Übergangsvorgabe.

- Rückwärts begrenzen auf `min(C², E_rechts + g)`.
- Einen fest zugesagten Eintritt über der rückwärts erreichbaren Grenze als unzulässigen Entwurf zurückweisen. Ein abgelehnter Entwurf darf nie sichtbar werden.
- Vorwärts begrenzen auf `min(E_rechts, E_links + g)`.

Der langsame Gegencheck wählt für jeden Knoten das Minimum aus **allen** lokalen Grenzquadraten zuzüglich der Summe aller dazwischenliegenden g. Das ist bei gleichem Raster und symmetrischer Beschleunigung eine unabhängige Formulierung desselben Problems. Das kleine Ganzzahlmodell zählt zusätzlich für alle 7.776 Fünferketten aus sechs Zugarten jede zulässige Folge ganzzahliger Übergangsraten auf. Alle 38.880 Präfixe erreichen die jeweiligen koordinatenweisen Maxima und bleiben als Gesamtfolge zulässig.

**Abrundung.** Ein Übergang mit `E=2` ergibt als Ganzzahlrate 1. Wenn danach mit `1²` neu begonnen wird, geht eine Einheit des Ratenquadrats verloren. Auf demselben Raster kann der folgende Zug den exakten Zustand 2 übernehmen und trotzdem zur Periodenberechnung die ganzzahlige Wurzel verwenden. Im Test werden die Wurzeln weiterhin zur Schrittausgabe benötigt. Nur die beiden Planungsläufe in `Energy::solve` kommen ohne sie aus.

**Speicher und Kosten.** Ein Vektor für 24 Eintrittsgrenzen benötigt 48 Byte als 16-Bit-Raten oder 96 Byte als 32-Bit-Quadrate. Das sind Rohdaten einer Darstellung. Die Differenz von 48 Byte ist kein gemessener Mehrbedarf der Firmware. Geometrie, Besitznachweis, Veröffentlichung, mögliche zweite Bank und Stack sind getrennt zu bilanzieren. Die Hostvektoren der Tests gehören nicht auf den AVR. Derzeit benutzt die Rechnung ein breites Produkt mit Sättigung. Ein AVR-Kandidat sollte den Zugewinn einmalig vorbereiten oder aus schon vorhandenen Daten beziehen und die Kosten gegen die gesparten Wurzeln messen.

Das gültige Maximum von 31.250 Schritten/s ergibt 976.562.500 als Ratenquadrat. Vor einer Addition lässt sich prüfen, ob der Zugewinn bereits die Differenz zur Obergrenze abdeckt. Sonst genügt die schmale Addition. Das setzt gültige Eingaben und eine geprüfte Produktbildung voraus.

## 3 · Wie viel bringt das Überspringen schon optimaler Teile?

Ein Eintritt ist für künftiges **reines Anhängen** fest, wenn seine unveränderliche lokale Obergrenze erreicht ist. Das gilt auch, wenn der Vorgänger bereits festliegt und die nächsthöhere Ganzzahlrate in der verfügbaren Strecke unerreichbar wäre. Dann kann kein späterer Anhang diese Grenze verbessern. Das alte Ende null bleibt als zulässige Fortsetzung erhalten. Bei geänderten Grenzen, anderer realer Eintrittsrate, Abbruch oder Neuplanung gilt die Annahme nicht mehr. Die Markierung muss verworfen oder aus dem nun verbindlichen Zustand neu hergeleitet werden.

Alle Zeilen umfassen je 4.096 Einfügungen in einen Ring mit 24 Plätzen. Bei voller Queue wird zuerst der vorderste Zug nominal verbraucht. Im gemischten Fall treten zusätzlich Bursts beim Entnehmen auf. Ein Besuch ist die Bearbeitung einer Grenze in einer Richtung. Die Wurzelzahlen betreffen die Planung, ohne Schrittausgabe. Die letzte Spalte verwendet zusätzlich eine exakte Tabelle für den unbeschnittenen, gleichförmigen Bremsweg vom Queue-Ende.

| Folge | Besuche komplett → verkürzt | Wurzeln komplett | Verkürzt | Mit Tabelle |
|---|---:|---:|---:|---:|
| 16 Schritte je Zug | 187.864 → 187.358 | 94.185 | 93.679 | 23 |
| 192 Schritte je Zug | 187.864 → 32.736 | 12.345 | 12.279 | 3 |
| 16 Schritte, Übergangslimit 1.000 alle acht Züge | 187.864 → 24.558 | 114.395 | 13.301 | 3.580 |
| Wechsel 15 und 16 Schritte | 187.864 → 187.358 | 94.203 | 93.697 | 93.697 |
| Gemischte Längen, Beschleunigungen, Grenzen und Halte | 161.020 → 11.982 | 35.316 | 3.803 | 3.803 |

Über alle sieben Folgen inklusive Einzelschritten und Extremwerten stimmen die drei Varianten bei 28.672 Einfügungen überein. Im ungünstigen Fall bleiben 46 Grenzbesuche pro Anhang. Der initiale Stillstand und das implizite Nullende brauchen dabei keinen eigenen Besuch.

**Entscheidung.** Das von Grbl inspirierte Überspringen lohnt die weitere Untersuchung. Die Tabelle benötigt 23 Werte, Schlüssel und Länge, zusammen 51 Byte Nutzdaten. Schon ein Wechsel zwischen 15 und 16 Schritten beseitigt ihren Vorteil im Versuch. Erst den einfacheren Durchlauf mit Ratenquadraten bewerten, bevor dafür eine eigene Tabelle vorgesehen wird. Die Kombination aus verkürztem Durchlauf und Ratenquadraten wurde noch nicht implementiert.

## 4 · Der entscheidende Bremsfall

Beim Übergang in der Mitte des 12 × 16-Beispiels beträgt der Eintritt 5.407 Schritte/s. Das entspricht einem Bremsbedarf von `ceil(5407² / (2 × 152380)) = 96` Schritten. Der nächste Zug enthält nur 16. Es werden für diesen Halt sechs weitere Züge mit fünf inneren Übergängen benötigt.

Der [aktuelle Executor](../../Repetier/StepExecutor.cpp#L558-L613) kann beim Eintritt in einen neuen Zug unter Bremsanforderung dessen Austritt auf null setzen. Die bisherige Paarplanung wurde genau dafür begrenzt. Im Gegenversuch mit den **höheren neuen** Eintrittsraten scheitert diese Kombination an 136 von 193 Bremspositionen. Die Schutzprüfung lehnt zu Recht ab. Das ist kein nachgewiesener Fehler der heutigen Firmware.

Der Forschungsversuch hält den geplanten Austritt als **Obergrenze** aufrecht, fordert aber ab der Bremsposition die Zielenergie null. Ein bereits programmierter Schritt wird vorher verbraucht. Bei tatsächlicher Energie null endet die Fahrt, auch mitten im Zug. Eine Übergabe darf nur die erreichte Bewegung weitergeben. Bei der Ganzzahlvariante wird [continuationRate](../../Repetier/PreparedQueuedProfile.h) benutzt. Bei gleicher Schrittachse mit gleicher Skalierung übernimmt der zweite Versuch die verbleibende Energie direkt.

- Ganzzahlvariante mit 193 Positionen der Referenzgeraden und 40.295 Bremspositionen aus 256 gemischten Fenstern geprüft.
- Quadratische Variante mit neun Teilungen zu je 193 Bremspositionen geprüft. Für jede Position stimmen Pulszahl und Periodensumme mit dem Einzelzug überein. Zusätzlich stimmt die Energie an jeder verbrauchten Schrittgrenze mit dem ungeteilten Modell überein. Weitere 39.766 Bremspositionen in 256 gemischten Fenstern geprüft.
- Die Zufallsfolgen der beiden Versuche sind verschieden. Sie belegen jeweils interne Konsistenz. Ein direkter Vergleich der Darstellung erfolgt am gemeinsamen Geradenfall.

**Offene Grenze.** Die Folgestrecke wird in diesen Tests als vollständig verfügbar vorausgesetzt. Vor einem realen höheren Eintritt ist zu beweisen, dass sie bereits gegen Entzug geschützt ist, die Motoren bereit sind und der zugesicherte Weg auch bei Pause, Überlauf oder verzögerter Planung erhalten bleibt. Die 96 Schritte beginnen nach der bereits verbrauchten Gruppe. Fristen und der zusätzliche Weg bis zum Wirksamwerden einer Anforderung sind am echten System zu bestimmen. Notabschaltung und Fehlerverriegelungen haben unverändert Vorrang.

## 5 · Warum auch ein voller Lookahead noch pendeln kann

96 gleich lange Bewegungen mit je 16 X-Schritten. Zu jedem Zeitpunkt sind H Züge inklusive des jetzt auszuführenden verfügbar. Nach jedem Zug rückt der Horizont um genau einen Zug nach. Der letzte sichtbare Zug muss bei Bedarf anhalten können. Der Versuch kennt keine verspätete Lieferung. Bei H=22 ist die Größe des nutzbaren Fensters eine Annahme und keine Aussage über die reale Zahl freier Slots.

Die schnelle Referenz beschleunigt zwischen zwei gleichen Eintritts- und Austrittswerten so weit wie möglich. Der Glättungsversuch hält die Geschwindigkeit nur dann konstant, wenn beide Grenzen exakt dem wiederkehrenden endlichen Bremsweg `(H−1) × 2 a n` als Ratenquadrat entsprechen. Alle anderen Profile bleiben unverändert. Damit werden weder beliebige Ecken noch komplette Züge mit zwei stationären Enden gedrosselt.

| H | Plateau → lokale Spitze in mm/s | Überflüssige Spitzen | Maximale Fahrt | Ruhiges Plateau |
|---:|---:|---:|---:|---:|
| 2 | 14,491 → 17,748 | 94 | 641,437 ms | 710,210 ms |
| 4 | 25,100 → 27,111 | 90 | 412,318 ms | 426,864 ms |
| 8 | 38,341 → 39,686 | 82 | 297,458 ms | 301,301 ms |
| 16 | 56,125 → 57,053 | 66 | 234,787 ms | 235,768 ms |
| 22 | 66,408 → 67,194 | 54 | 217,771 ms | 218,284 ms |

Im Glättungsversuch verschwinden alle gezählten inneren Spitzen. Bei H=22 kostet das 0,513 ms bzw. 0,24 %, bei H=2 rund 10,7 %. Die Aussage betrifft dieses idealisierte Muster. Die Schwelle ist kein universeller Filter. Der laufende Versuch gibt ein quadratisches Ziel an den Profilkern. Die echte Zielrate des Executors ist ganzzahlig und braucht dafür noch eine passende Darstellung. Eine Regel für ungleich lange Segmente muss ohne Kenntnis der künftigen Nachlieferung auskommen.

## 6 · S-Kurve über mehrere G-Codes

Im separaten kontinuierlichen Modell ist der physikalische Ruck die Änderung der Beschleunigung pro Zeit. Gleiches Wegstück wie in Abschnitt 1, maximal 1.000 mm/s² und 100 mm/s, Ruhe an beiden Enden. Gleiche Ruckgrenze für beide Verfahren. Das erste integriert eine gemeinsame Rampe über alle Teilstücke. Das zweite plant positive Übergangsgeschwindigkeiten voraus, erzwingt jedoch an jeder Grenze Beschleunigung null. Die Geschwindigkeiten werden dabei nicht auf null gesetzt.

| Ruck in m/s³ | Gemeinsame Rampe | 12 Teile, a=0 je Grenze | 24 Teile, a=0 je Grenze |
|---:|---:|---:|---:|
| 50 | 93,757 ms | 144,825 ms | 179,210 ms |
| 250 | 75,106 ms | 90,441 ms | 107,014 ms |
| 800 | 72,254 ms | 76,532 ms | 82,628 ms |

Für eine Geschwindigkeitsänderung Δv mit anfangs und abschließend ruhender Beschleunigung ergibt sich bei kurzer Rampe die Zeit `2 √(Δv/J)`. Sobald die volle Beschleunigung A erreicht wird, gilt `Δv/A + A/J`. Aus mittlerer Geschwindigkeit und Zeit folgt der nötige Weg. Das Skript kontrolliert eine geschlossene Lösung unabhängig durch Phasenintegration und Spitzensuche für sieben Distanzen und drei Ruckgrenzen. Die Vergleichsvariante ist ein konkretes Verfahren, kein Optimalitätsbeweis über alle ruckbegrenzten Verläufe.

**Schlussfolgerung.** Für eine spätere S-Kurve lohnt die gemeinsame Rampe über kompatible G1. Der Vergleich von 75,106 und 90,441 ms ist ein kontinuierliches Rechenbeispiel. Er enthält keine Zykluskosten, Timerquantisierung oder geprüfte Wiederaufnahme bei laufender Beschleunigung. Die drei Ruckwerte dienen der Sensitivitätsanalyse. Kein Wert ist als Maschinenparameter freigegeben.

## 7 · Nächster kleiner Forschungsauftrag

1. Zwei unterschiedliche Primärschrittraster auf derselben Bahn zulassen. Einen gezielten Gegenfall für die direkte Übergabe von E bestimmen, bevor eine Umrechnung ausgewählt wird. Die physische Geschwindigkeit hängt von Schritten pro Weg ab. Ein ungeprüft kopiertes Quadrat kann eine echte Beschleunigung erzeugen. Einen kleinen unabhängigen Zustandsraum einschließlich Rundung und reduzierter Übergabe aufbauen.
2. Bewegungsgrenzen und Energieübergabe mit einem real festgehaltenen Eintritt und austauschbarem Bremsweg prüfen. Zwischen Planaufnahme und Freigabe den Ausführer fortschreiten lassen. Ein überholter Plan muss ohne Verlust oder doppelte Ausführung verfallen. Bestehende Schutzwege und Advance nicht lockern.
3. Erst bei tragfähigem Ergebnis einen kleinen AVR-Kostenvergleich vorbereiten. Vollständiger Durchlauf gegen übersprungenen Präfix, breite Produkte gegen vorbereitete Grenzen, maximaler Arbeitsaufwand bei Ringumlauf, SRAM und längste Dienstlücke. Danach über weiteren CI-Aufwand entscheiden. Eine Zertifizierung oder Übernahme in die Firmware ist hier nicht erfolgt.
