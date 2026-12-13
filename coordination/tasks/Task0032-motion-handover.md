# Task0032 · Prüfung und Übergabe der drei Bewegungsaufträge

## Aktueller Stand

0032 koordiniert 0039 und 0044 und integriert allein auf `ai-firmware-review`. [CU070](Task0032-cu070-closeout.md) ist bis [33548cc5](https://github.com/Nibbels/Repetier-Firmware/commit/33548cc5aaf08be3882e8217510e077a3ce61707) integriert. Die drei folgenden Arbeiten liegen getrennt als Test- und Forschungsquellen vor. Die Produktionslogik für Bewegungsplanung und Nachschub bleibt unverändert. Die vorliegenden Untersuchungen müssen nicht neu vergeben werden.

| Auftrag | Ergebnis der Gegenprüfung | Entscheidung |
|---|---|---|
| 2.1 XE | Ursprünglich sechs von acht Kombinationen mit H1 bei 40/40 über mehrere Startphasen. Mit regulärer DMS-Regelung erreichen alle acht H1 und H2 bei vollem Ring. | [Erweiterte Prüfung](Task0032-xe-flow.md) für 8X/4E einschließlich Bremsen und Verwerfen abgenommen. Der [Folgeversuch](Task0032-xe-ratios.md) deckt wechselnde E-Anteile, Rückzug mit X, Nachschublücken und Wiederanlauf ab. Testquellen getrennt halten. |
| 2.2 Hauptachse | Die lokale Regel hilft nur bestimmten Schrittfolgen. Der Vier-G1-Gegenfall erzeugt einen zusätzlichen E-Rückpuls. | [Forschungsstand](https://github.com/Nibbels/Repetier-Firmware/blob/a08654b1652c486ad054862cff18a47e58a525dc/research/task0032-short-diagonals/README.md) erhalten und die lokale Freigabe zurückstellen. |
| 2.3 Nachschub | Bei feinerer Messung treten sechs zusätzliche Leerläufe auf. | [Forschungsstand](https://github.com/Nibbels/Repetier-Firmware/blob/73a6969623fd9206b462f5d34083f9e05c51c57a/coordination/tasks/Task0032-refill-pacing.md) erhalten. Zeitbasis, Schätzer und Pacing beibehalten. |

Die Basis [f1895773](https://github.com/Nibbels/Repetier-Firmware/commit/f1895773b9d61255afc4535dc4945d5165905d59) und der damalige Dokumentationsstand [ab5d6273](https://github.com/Nibbels/Repetier-Firmware/commit/ab5d6273358746cfc1ffb7d52b3593a1ee1fedc9) haben dieselben Firmware- und Testeingaben. Für die Wiederholung diente der Testmerge [35106795](https://github.com/Nibbels/Repetier-Firmware/commit/35106795d6110b9783ffe8c0b499b084e7c3145f) mit [Canonical #2879](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49146632854) und [Originalarchiv 16691834503](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49146632854/artifacts/16691834503). SHA-256 `b5427928e9ad11ee8779ab7146831a3a6b92c84c3762cd7f2126b1a03e236e81`. Sein gesamter Git-Baum und alle 20 verglichenen Canonical-Bilddateien einschließlich ELF stimmen mit dem abschließend geprüften Main überein. Die Hostversuche verwenden dessen Firmwarebaum `d51cbddd3be9398444ef7cbb1295cc128e371041`.

## 2.1 Mehrschrittbetrieb mit Extrusion

Die folgenden Versuche dokumentieren den Ausgangsstand. Der [Folgeversuch auf Canonical 2880](Task0032-xe-flow.md) ergänzt die fehlenden Treffer und die Prüfung unter geregelter Last.

Die elf Dateien des isolierten [XE-Patches](https://github.com/Nibbels/Repetier-Firmware/commit/50499f08406a60f9d1b3d415d003cd10c8bf2d84) wurden gegen [f1895773](https://github.com/Nibbels/Repetier-Firmware/commit/f1895773b9d61255afc4535dc4945d5165905d59) geprüft. Patch-SHA-256 `b35624eac35edc6a0e43088764cf78ec58cb22fc560eeab46276f1b70f7308e2`. Die Ergebnisse der vollständigen Basis-Matrix und der historischen X44-Kontrolle stimmen einschließlich der SHA-256 ihrer Zusammenfassungen mit der Übergabe überein. Die zwölf G1-Programme und beide USART-Programme bestehen auch mit den elf Testdateien auf der neuen Firmware. Keine Testquellen aus älterer Firmwarehistorie dazumischen.

- **Eingabe.** Nach drei vorbereiteten X-Fahrten zu je 144 Schritten bei maximal 1.000 Schritten/s folgen 128 Repetier-Binary-V2-Befehle zu je acht X- und vier E-Schritten bei 10 mm/s. Advance aus oder 20 ms, 127 Byte Kredit, 250.000 Baud. Das Modell trennt logische Bewegungen, belegte Ringplätze und elektrische Impulse.
- **Vergleich.** Je acht XE-Konfigurationen, darunter zwei UART-Reihenfolgen für RF2000v2 ohne Advance, plus X44 mit X allein. Alle zehn Ausführungen behalten die geprüften Bewegungs- und Zeitwerte. Die Adresse des Schreibzugriffs für den Wechsel in die Auslaufphase wurde aus jedem Bild unabhängig bestimmt. Die historischen X44-Reihenfolgen sind ein eigener Lauf.
- **Ring.** Je 59 interne Übergaben, 69 Veröffentlichungen, 29 wiederverwendete Plätze, 68 Grid-Transaktionen, 1.456 X-Schritte einschließlich Vorlauf, 1.024 neue Perioden und 127 Übergänge. Je XE-Ausführung wurden 35 Manipulationen verworfen, zusammen 315 pro Matrix.
- **E-Bilanz.** Ohne Advance 512 positive Impulse. Mit Advance 525 positive und 13 negative Impulse, netto ebenfalls 512. Am Ende des durchgehenden Falls sind Vorhalt und offene E-Schritte null. Jeder Stopp umfasst sieben X-Impulse. Die zwei Stopps beginnen in unterschiedlichen Hälften. Die Reduktion und die Stopps wurden bei 15 belegten Plätzen ausgelöst. Die Reduktion beginnt in H1 und reicht in H2. Ein eigener Start der Reduktion in H2 steht noch aus.

H1 und H2 zählen verschiedene logische Zeilen mit mindestens einem schrittausgebenden Timer1-Aufruf bei 40 belegten Plätzen. Die Periodenspalte zählt Schreibzugriffe und Wiederverwendungen. Verlängerung und kleinster E-Anstiegsabstand sind in CPU-Takten angegeben. Die letzte Spalte enthält die ersten 16 Zeichen der SHA-256 der Aufnahme auf dem Testmerge.

| Board | Advance | H1 / H2 | Perioden neu / wiederholt | Verlängerung | E-Abstand | TX-Folgen | SHA-256 |
|---|---|---:|---:|---:|---:|---:|---|
| RF2000v2 | aus | 3 / 21 | 861 / 163 | 273 | 22113 | 2 | `bbadfde9e06b6265` |
| RF2000v2 | an | 1 / 21 | 861 / 163 | 445 | 2824 | 1 | `2403fb9786655d00` |
| RF1000 | aus | 4 / 21 | 861 / 163 | 605 | 22113 | 1 | `70432759f4418efa` |
| RF1000 | an | 0 / 21 | 861 / 163 | 447 | 2556 | 1 | `7bb4652b805c735d` |
| RF2000 | aus | 0 / 21 | 861 / 163 | 614 | 22113 | 1 | `d16ce4c4884a57b5` |
| RF2000 | an | 0 / 21 | 862 / 162 | 1035 | 2589 | 1 | `87fcc9b8b857d469` |
| RF2000-X44 | aus | 0 / 21 | 861 / 163 | 629 | 22113 | 1 | `af849905eabbb3f0` |
| RF2000-X44 | an | 0 / 21 | 861 / 163 | 789 | 2556 | 1 | `08337674f2048874` |

### Getrennte Prüfung der Startphase

Für die fünf Kombinationen ohne H1-Treffer im Ausgangsversuch hat 0032 ausschließlich den ersten UART-Start verschoben. Alle Eingabebytes und das getestete AVR-Bild je Board blieben identisch. Von 35 zusätzlichen Versuchen wurden 26 vollständig ausgewertet. Für diese 26 Ausführungen bestehen alle 910 XE-Negativkontrollen. Über die geprüften Starts zusammen ist ein H1-Schritt bei 40 belegten Plätzen für **6 von 8** Kombinationen belegt. H2 erreicht je nach Start 20 oder 21 Zeilen.

Die Zellen nennen die logischen Zeilennummern mit H1-Schritt bei 40/40. Null bedeutet keinen Treffer, ein Strich einen ausgelassenen Versuch. Der ursprüngliche Start bei 4,096 ms ist in der vorangehenden Tabelle erfasst.

| Board | Advance | 2 ms | 4 ms | 4,875 ms | 5 ms | 5,125 ms | 6 ms | 7 ms | 8 ms |
|---|---|---|---|---|---|---|---|---|---|
| RF1000 | an | 0 | 0 | – | 19 | – | 0 | – | 0 |
| RF2000 | an | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| RF2000 | aus | 0 | 0 | – | – | – | – | – | 50 |
| RF2000-X44 | an | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| RF2000-X44 | aus | 0 | 44 | – | – | – | – | – | – |

**Drei zusätzliche Treffer.** Der [getrennte Prüfstand für die Startphasen](https://github.com/Nibbels/Repetier-Firmware/commit/db24c80fb404993f52bedb43f7f5d577fa13d266) enthält vier geänderte Testdateien auf dem XE-Prüfstand. Die vier geänderten Dateien des Folgecommits nach den elf Dateien aus dem ersten Testcommit auf die geprüften Quellen legen. Für die Treffer die benannten Fälle `xe-eight-128-64000-off` auf RF2000-X44, `xe-eight-128-128000-off` auf RF2000 und `xe-eight-128-80000-on` auf RF1000 verwenden. Sie wurden zusammen mit dem ursprünglichen RF1000-Fall auf den gelinkten Bildern des Testmerges vollständig wiederholt. Alle Messdaten der jeweiligen Ausführung einschließlich Ring, IRQs, E-Flanken und Abbruchspuren stimmen nach Abgleich der Fallnamen überein.

Bei 5 ms auf RF1000 mit Advance brach der ursprüngliche Prüfer wegen seiner festen Erwartung von 21 H2-Zeilen ab. Im Vergleich zum Start bei 65.536 verschiebt sich eine einzeln gespeicherte Bewegung von Zeile 17 auf 25. Die Zeilen 19 und 20 bilden jetzt ein Paar. Zeile 19 erreicht volle Belegung in H1. H2 erreicht 20 Zeilen. Die neue Gegenrechnung leitet die Belegung für jeden der 1.024 Schritte aus den Lebensdauern der 72 physischen Einträge einschließlich Vorlauf ab. Sie muss der Rekonstruktion aus Ringindizes und Timerereignissen entsprechen. Für alle drei Zusatzfälle sind die vollständigen H1- und H2-Zeilenlisten fest vorgegeben. Die 21er-Prüfung bleibt für den Ausgangsversuch erhalten. Fünf weitere lokale Gegenproben pro Zusatzfall verändern je eine H1- oder H2-Liste, die Belegung, den Zeitpunkt der Veröffentlichung oder den der Freigabe. Die unabhängige Rechnung weist alle 15 Manipulationen zurück.

Für RF2000 und RF2000-X44 mit Advance wurden zusätzlich nur die Anfänge mit 10, 12, 15, 18, 20 und 22 ms bis zum Eintritt in Zeile 52 untersucht. Dort gab es vor dieser Grenze keinen weiteren H1-Treffer. Diese zwölf Teilspuren und eine dazugehörige RF1000-Kontrolle sind von den vollständigen Durchläufen getrennt.

**Neun abgebrochene Versuche.** Bei 25, 50 und 100 ms mit Advance auf RF1000, RF2000 und RF2000-X44 verletzt der Zweig `reduce` seine eigene Vorbedingung. Der Prüfer schreibt nach dem ersten Schritt der Generation 100 direkt 2048 in die Intervallskala und erwartet den Wert bis zum zweiten Schritt der Generation 101. Ein zusätzlicher passiver Mitschnitt zeigt in allen neun Fällen bereits in Generation 100 den Rückschreibzugriff von `updateDigitCompensation(int)` auf 0, nach 18161 bis 58856 Takten ab Eingriff. Der 16-Bit-Wert wird in zwei Schreibzugriffen aktualisiert. Die beiden Befehlsadressen im jeweiligen ELF sind 0x89b2 und 0x89b6, 0xc120 und 0xc124 sowie 0x24082 und 0x24086 in obiger Boardreihenfolge.

`DigitCompensation::observe` veröffentlicht bei neutralem Faktor oder ohne aktive Bettkompensation den Wert 0. Die direkte Vorgabe kann daher durch den regulären Ablauf aufgehoben werden. Die Kontrolle `scale changed outside the declared schedule` bleibt aktiv. Die neun Versuche sind aus der Tabelle und der Abnahme ausgeschlossen. Dieser Befund allein weist keinen Bewegungsfehler nach.

Zur Reproduktion der ursprünglichen Versuchsreihe pro Start eine isolierte Kopie der elf XE-Dateien auf dem Testmerge verwenden. In den XE-Falldefinitionen von `g1_stream_linked.py` und `g1_eight_step.py` den Parameter `start` auf Millisekunden × 16.000 setzen. In `g1_multistep_ring.py` den erwarteten ersten `wireStart` auf denselben festen Wert setzen. Die übrigen Bedingungen einschließlich des tatsächlichen Eingangstakts, der getrennten Timerprüfung und der Negativkontrollen bleiben bestehen. Die Ergebnisse sind Einzelbelege für die beobachteten Startphasen.

**Wiederholung.** Für [Canonical 2876](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49135326202) die elf Testdateien auf der Basis [f1895773](https://github.com/Nibbels/Repetier-Firmware/commit/f1895773b9d61255afc4535dc4945d5165905d59) mit `tools/task0032/g1_xe_matrix.py`, Original-ZIP über `--archive` und neuem Verzeichnis außerhalb des Quellbaums über `--work` verwenden. Der Schalter `--historical-x44` gehört ausschließlich zu [Canonical 2853](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49051238814) und dessen passenden Quellen. Auf neueren Bildern pro Board und Fall direkt `g1_stream_linked.py` und anschließend `g1_multistep_ring.py` verwenden. Archiv, Prüfsumme, entpackte Nachweise und getestete Revision des jeweiligen Laufs zusammenhalten. Die Fälle heißen `xe-eight-128-off`, `xe-eight-128-on` und `x-eight-128-slow-prefix-1000`. Bei gleichzeitigen TX-Ereignissen beide Reihenfolgen prüfen.

## 2.2 Kurze Diagonalen und Hauptachsenwechsel

[Studie und Quellen](https://github.com/Nibbels/Repetier-Firmware/tree/a08654b1652c486ad054862cff18a47e58a525dc/research/task0032-short-diagonals) über `study.py --export` mit den geprüften Firmwarequellen, Hosttests, FastRoot98 und dem [Adapter 1c7b4e28](https://github.com/Nibbels/Repetier-Firmware/tree/1c7b4e28f69273d0957bdfe7a549e0722177769f/research/task0044-lookahead) ausgeführt. 463 Eingaben mit acht Varianten, 220 unveränderte Kontrollen. Die 192 Bremsverläufe umfassen 148.224 Eingriffe und 297.456 überschrittene Grenzen. Die Ausgabe vor und nach CU070 stimmt bytegenau überein.

Bei vier G1 und L28 sinkt die nominelle XY-Zeit von 336.168 auf 327.980 Takte. Für netto zwei E-Schritte steigt die Folge von sechs Vor- und vier Rückpulsen auf sieben Vor- und fünf Rückpulse. Eine zusätzliche Bestätigung ergibt 327.984 Takte und ebenfalls fünf Rückpulse. Beim ursprünglichen Versatz von 1 µm bleiben trotz 77 freigegebener Spiegelungen alle 25.643.999 Takte erhalten. Ein späterer Ansatz muss mehr als das lokale gerundete Schrittpaar berücksichtigen und diese beiden Gegenfälle bestehen. Die Grenzentscheidung des bestehenden Planers bleibt erhalten.

## 2.3 Nachschubmessung und Pacing bei kurzer Queue

[Versuch und Quellen](https://github.com/Nibbels/Repetier-Firmware/tree/73a6969623fd9206b462f5d34083f9e05c51c57a/research/task0032-refill) mit `replay.py` und `summary.py` einschließlich der 95- und 273-G1-Präfixe, Überlaufkontrollen und 16.705 Rechenfälle wiederholt. Der historische Eingabegenerator stammt aus [b56a493d](https://github.com/Nibbels/Repetier-Firmware/tree/b56a493da29d5e0a5c67f026e3ed65b8dc15d40e/research/task0044-lookahead). Für die zweite Ausführung wurde in einer isolierten Kopie nur die erwartete Git-ID des geprüften Firmwarebaums aktualisiert. Pro Variante 3.732 Vergleiche mit 1.847.368 logischen G1. Die Ergebnistabelle und die Kontrollen blieben bytegleich.

| Messung | Bestand | 4-µs-Uhr |
|---|---:|---:|
| Mittlerer absoluter Fehler in Schritten/s | 80,52 | 0,12 |
| Vorzeitige Leerläufe | 153 | 159 |
| Zusätzlicher Verlust im ungünstigsten Geschwindigkeitsvergleich | 0 % | 22,33 % |

Die feinere Uhr verschiebt den Eingriff bei knapper Queue. Die bisherige Messung über acht Abstände mit ¼-Korrektur und zweiter Grenze bis einschließlich fünf Plätzen bleibt bestehen. Für die unveränderte Berechnung hat 0032 je Board 15.665 Stichproben auf beiden Bildständen mit `clocks.py` geprüft. Die Kosten stimmen überein. Die beiden Divisionsversuche erzeugen im Hostversuch für alle 3.732 Fälle einzeln identische Ablaufdaten.

**Flash-Entscheidung.** Der [lokale Native-Vergleich des Workers](https://github.com/Nibbels/Repetier-Firmware/blob/73a6969623fd9206b462f5d34083f9e05c51c57a/coordination/tasks/Task0032-refill-pacing.md) nennt für `fast` bei 64 Schritten 404 gesparte Takte je abgeschlossener Stichprobe, ab 66 Schritten vier zusätzliche Takte. Auf RF2000 kostet der Versuch 36 Byte Flash. Bei 1.000 geeigneten G1/s und einer Stichprobe je acht Befehle wären das rechnerisch 0,316 % der 16 MHz. Die Variantenbilder wurden hier nicht erneut gebaut. Vor einem Einbau den realen Anteil kurzer Fenster und den Nutzen unter gemeinsamer Last nachweisen.

## Nächste Abnahme durch 0032

Die [Prüfung mit regulärer DMS-Aktualisierung](Task0032-xe-flow.md) schließt für 8X/4E die fehlenden H1-Treffer auf RF2000 und X44 mit Advance. Die Stopps beginnen bei 40/40 in beiden Hälften. Queue und E-Schuld werden vollständig abgebaut. Die [nächste Messreihe](Task0032-xe-ratios.md) ergänzt Rückzug mit X, verzögerte Befehlsgruppen und einen leeren Ring. Der bestätigte Stopp bis zum Folgeauftrag ist separat auf dem Host geprüft. Die [gemeinsame Prüfung](Task0032-joint-service.md) bestätigt reine E-Übergänge und zeigt zwei Lastgrenzen auf dem RF2000. Die Temperaturregelung verpasst bei hohem Solltempo die Fortschrittsfrist. Bei ungebremstem Empfang kann der Softwarepuffer volllaufen. Beide Fälle bleiben für 0032 offen.

Alle Ergebnisse gelten für die genannten Eingaben und Modelle. Reale Drucklast, DMS, UART, Nachschub, E/Advance, kombinierte IRQ-Grenzen, Stack und Hardware bleiben in der gemeinsamen Abnahme. Keine neue Uhr, Bewegungsregel oder Freigabe für einen Hardwareversuch.
