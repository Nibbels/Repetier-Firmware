# Task0032 · Zu schneller Anlauf bei gruppierten G1

[PR #306](https://github.com/Nibbels/Repetier-Firmware/pull/306) behandelt die [Zweiergruppen auf #305](Task0032-refill-window.md#zweiergruppen-mit-langer-pause). Die [Nachschubmessung](../../Repetier/MotionPlanner.cpp) reagiert auf einen überschätzten Startwert früher, wenn die folgenden drei Bedingungen zusammentreffen.

- Vor Veröffentlichung der neuen Bewegung ist genau ein physischer Eintrag belegt. Das ist eine Momentaufnahme. Sie sagt weder die Zahl der noch ausstehenden logischen Befehle noch die Restfahrzeit voraus.
- Alle acht Intervalle wurden gemessen. Ein wegen der Schrittsumme früher geschlossenes Fenster bleibt geglättet.
- Die bisherige Rate liegt nach Abzug der Belegungsreserve höchstens bei der Geschwindigkeitsgrenze der aktuellen Bewegung. Eine andere, engere Grenze kann bereits für ausreichende Verzögerung sorgen.

Nur dann ersetzt eine kleinere Messung den alten Schätzwert sofort. Die neue Rate wirkt frühestens bei der nächsten Vorbereitung. Die vorbereitete Bewegung und die vorhandene Bremsplanung bleiben unverändert. Die übrigen Absenkungen um ein Viertel der Differenz, die Anhebung um ein Achtel und der Schutz bei hoher Belegung bleiben erhalten. Keine neue Einstellung, kein zusätzlicher Zustand und keine Änderung im Interrupt oder in der Hostkommunikation.

## Annahmen zur Gleichmäßigkeit

**Was begrenzt den Druckfluss?** Bei 250.000 Baud mit 8N1 trägt die Leitung unter idealen Bedingungen 25.000 Byte/s. Die 22 Byte pro Befehl aus den V2-Fahrten sind ein Beispiel. 0,05 mm bei 75 mm/s würden 1.500 solche Befehle pro Sekunde und 33.000 Byte/s verlangen. Bei gleichem Vorschub mit 0,20 mm reichen 375 Befehle und 8.250 Byte/s. In beiden Fällen brauchen Parser, Planung, Schrittausgabe und Heizung zusätzlich Rechenzeit. Diese Überschlagsrechnung setzt gleichförmige Bewegung voraus. Weder die Paketgröße noch der Byte-Durchsatz sind Sollwerte für die Firmware.

**Wie verlässlich ist die letzte Messung?** Bei aufeinanderfolgenden kurzen XY-Wegen auf derselben Hauptachse nehmen wir an, dass die Zahl der zugelassenen Hauptachsenschritte pro Zeit den nächsten Nachschub annähert. Der Regler berücksichtigt normale Hostbewegungen mit zwei bis 64 Hauptachsenschritten ohne Z-Bewegung. Ein Wechsel der Hauptachse, eine ungeeignete Bewegung oder ein überaltertes Zeitfenster beendet diese Folge. Die Zeit einer leeren Queue ist für diese Schätzung aufschlussreich. Die Wartezeit vor einer vollen Queue kann dagegen vom Drucker selbst verursacht sein.

**Wie reagiert die Planung?** Bei weniger als 14 von 40 belegten Plätzen zieht sie von der lokalen Obergrenze rund ein Achtel ab, damit wieder ein Vorrat entstehen kann. Ab 32 Plätzen sind bis zu ein Achtel Zuschlag auf diesen Schätzwert möglich. Die Geschwindigkeitsvorgabe und die weiteren Bewegungsgrenzen bleiben wirksam. Die bestehende Verlangsamung sehr kurzer Wege bei weniger als zehn Einträgen bleibt aktiv. Die Glättung um ein Viertel beziehungsweise ein Achtel bezieht sich auf die Differenz zwischen Messung und Schätzung. Das ist von der Belegungsreserve zu unterscheiden.

**Wann reicht das nicht?** Ein Eintrag kann mehrere Wiederholungen enthalten. Zwei Einträge können Millisekunden oder ein Vielfaches davon abdecken. Als nächsten Vergleich die verbleibende geplante Fahrzeit bei gleicher Belegung und wechselnder Weglänge erfassen. Erst prüfen, ob diese Größe einzelne Verzögerungen und anhaltenden Mangel besser trennt. Eine beliebig lange Pause des Hosts lässt sich mit endlicher Reststrecke nicht ausgleichen. Der vorhandene Bremsweg bis zum letzten bekannten Ziel muss erhalten bleiben.

Die Lastfälle sind bewusst gewählte Grenzfälle. Ihre Häufigkeit auf einem echten Drucker ist unbekannt. Für die Bewertung zählen gemeinsam die Zahl und Dauer vorzeitiger Leerstände, die Streuung über acht G1, seltene und längste X-Schrittabstände, E-Rückpulse, Endpositionen und Gesamtdauer. Die Simulation misst die ausgegebenen Schritte. Mechanische Schwingungen und sichtbare Spuren im Druckbild brauchen eine gesonderte Prüfung.

## Alternativen und Prüfungen

Würde jede langsamere Messung bei weniger als 32 Einträgen sofort übernommen, stiege die Dauer bei 0,15 mm, 3,2 ms Abstand und 950 ms Zusatzpause nach jeweils 128 G1 um 102 %. Bei direkter Übernahme mit einem verbleibenden Eintrag auch vor Abschluss der acht Intervalle steigen die E-Rückpulse im erweiterten Feld in einem Fall von 18 auf 33. Bei vollständigem Fenster ohne Prüfung der aktuellen Grenze kosten 16 Schritte alle 8 ms mit einer Pause von 120 ms nach je 32 Befehlen 23,05 statt 18,62 Millionen Takte. Die Zahl der inneren Nullwerte steigt von vier auf fünf. Mit dem zusätzlichen Vergleich bleiben in diesem Fall alle Messwerte gleich.

[Grenztests](../../tests/task0044-grid.cpp) prüfen null, einen und zwei belegte Plätze, sieben und acht Intervalle, den Wiederanstieg und eine Rate von 800 mit Reserve gegen 699 und 700 Schritte/s. Der [Native-Test](../../tools/task0044/task0044-timed-admission.py) führt neben dem bisherigen Viererfall die Zweierfolge aus. Der neue Test scheitert auf dem unveränderten RF1000 von #1404 mit 25 Leerständen und 72 inneren Nullwerten. Der Viererfall bleibt dort mit zwei und sechs erfolgreich.

## Hostvergleich mit #305

Der [Treiber](https://github.com/Nibbels/Repetier-Firmware/blob/d30feef75352c84747cc3e283de5020829850220/tools/task0032-low-fill.py) und die [Auswertung](https://github.com/Nibbels/Repetier-Firmware/blob/d30feef75352c84747cc3e283de5020829850220/tools/task0032-compare-flow.py) verwenden für die erste und zweite Zeile die Eingaben und Messfenster von [#305](Task0032-refill-window.md). Die Gruppe burst ergänzt 96 gleich lange Befehle aus dem Stand bei warmen Motoren, Advance L20 und angeforderten 60 mm/s. Zwölf Weglängen von zwei bis 64 Primärschritten, zehn Intervalle von 1,1 bis 125 ms, sieben Gruppengrößen von zwei bis 32 und zehn Pausen von null bis 500 ms. Bei Pause null wiederholen sich die Zeitpläne. 8.400 Kombinationen entsprechen 7.680 verschiedenen Vorgaben. Die X-Auswertung umfasst die inneren 80 % des Weges.

| Eingaben | Fälle | Vorzeitige Leerstände | Innere Nullwerte | E-Rückpulse | Gesamtzeit |
|---|---:|---:|---:|---:|---:|
| Mit Vorfüllung | 6.891 | 360.676 → 359.154 | 96.645 → 96.513 | 90.677 → 90.677 | +0,32 % |
| Anlauf bei 0,05 mm | 612 | 2.503 → 1.706 | 8.004 → 3.571 | 161 → 161 | +3,51 % |
| Anlauf mit verschiedenen Weglängen | 8.400 | 105.757 → 99.963 | 202.640 → 166.372 | 140.652 → 140.648 | +1,70 % |

In keinem der 15.903 Paare steigen die Zahl der Leerstände, die gesamte Leerlaufzeit oder die Zahl der inneren Nullwerte. Alle X- und E-Endsalden stimmen. In sechs der 8.400 Fälle kommt ein E-Rückpuls hinzu. Bei zwei G1 mit 25 ms Abstand und 150 ms Zusatzpause sinken die Leerstände im Hostmodell von 30 auf fünf und die inneren Nullwerte von 74 auf sechs. Die Viererfolge bei 15 ms mit 80 ms Zusatzpause bleibt identisch.

Die größten relativen Zeitaufschläge in den drei Gruppen sind 6,70 %, 16,10 % und 38,97 %. In 77 der 8.400 Fälle dauert der Lauf über 20 % länger. Im extremsten Fall mit drei Schritten je G1, 24 ms Abstand und 500 ms Zusatzpause nach 32 Befehlen steigt die Dauer von 3,76 auf 5,22 s. Die Zahl der Leerstände sinkt dabei von zwei auf einen. Das Testfeld betont absichtlich lange Pausen. Es erlaubt keine Hochrechnung auf eine Druckdatei.

## Gelinkter RF1000

[Wiederholung](https://github.com/Nibbels/Repetier-Firmware/blob/d30feef75352c84747cc3e283de5020829850220/tools/task0032-refill-trace.py) der [absoluten Zeitpläne](Task0032-refill-window.md#zweiergruppen-mit-langer-pause) mit den Native-Programmen #1404 und #1407. Die Angebotszeiten und die Zahl der Wege bleiben gleich. Innere Werte stammen aus den mittleren 80 % des Weges. Das Maximum umfasst auch Start und Ende.

| Zusatzpause | Leerstände #305 → #306 | Nullwerte innen | 99. Perzentil innen in ms | Größter X-Abstand gesamt in ms | Laufzeit in s |
|---|---:|---:|---:|---:|---:|
| 120 ms | 23 → 5 | 66 → 5 | 84,05 → 25,68 | 116,03 → 120,51 | 8,42 → 9,43 |
| 150 ms | 25 → 5 | 72 → 5 | 103,99 → 29,89 | 146,04 → 154,75 | 9,82 → 10,98 |
| 175 ms | 29 → 5 | 74 → 5 | 126,04 → 33,94 | 170,99 → 183,87 | 11,06 → 12,45 |
| 200 ms | 24 → 13 | 48 → 35 | 209,24 → 209,98 | 243,48 → 244,81 | 11,96 → 11,82 |
| 250 ms | 47 → 47 | 77 → 77 | 264,51 → 264,51 | 264,84 → 264,84 | 14,19 → 14,19 |

Über alle zwölf Zweierfolgen sinkt die Summe der Leerstände von 335 auf 110. Bei 150 ms sinkt die gesamte Leerlaufzeit vor der letzten Zulassung von 1,43 auf 0,51 s. Das 99. Perzentil liegt wieder auf dem Niveau von #304 und der längste Abstand bleibt unter dessen 186,05 ms. Gegenüber #305 wachsen der längste Abstand und die Auslaufzeit. Bei 200 ms verschwinden elf Leerstände und der einzelne E-Rückpuls, das 99. Perzentil steigt leicht. Bei 250 ms bleibt jeder Gruppenwechsel ein Leerstand.

Alle 17 Versuche behalten ihre X- und E-Endsalden. Je 96 Wege ergeben 731 X- und netto 49 E-Schritte. Die separate Folge mit dem Sprung von zwei auf 64 Schritte endet bei 260 X- und 17 E-Schritten. Bei gleichmäßigen 50 ms bleibt es bei einem Leerstand und 8,03 ms größtem innerem Abstand. Die Viererfolge bei 15 ms mit 80 ms Zusatzpause bleibt bei zwei Leerständen und sechs Nullwerten.

## Gesamtsystem und Druckfluss

Der [V2-Vergleich](Task0032-refill-window.md#heizlast-voller-puffer-und-übertragungsfehler) verwendet dieselben zwölf beheizten Simulationen mit 250.000 Baud. Alle 3.072 Quittungen bei 67.584 Bytes folgen der richtigen Reihenfolge. Keine vorzeitige Leerung, keine zu frühe X-Flanke, gleiche Endsalden und E-Reste. In den acht kürzeren Fällen warten 646 von 2.048 G1 bis zu 31,97 ms auf freien Platz. Längster Abstand der Quittungen in diesen acht Fällen 36,028 ms. Über alle Fälle liegen bis zu 115,66 ms zwischen dem Ende eines Frames und seiner Quittung. Die konservative Ringbelegung erreicht 110 von 127 Bytes.

| Mittel der zwölf Messungen | #303 | #305 | #306 |
|---|---:|---:|---:|
| X-Geschwindigkeit in mm/s | 21,868 | 22,250 | 22,281 |
| Streuung der Geschwindigkeit über acht G1 | 6,865 % | 5,073 % | 5,105 % |
| Streuung der X-Flankenabstände | 13,946 % | 13,426 % | 13,452 % |
| 99. Perzentil der X-Abstände in µs | 576,86 | 576,02 | 576,69 |
| Größter X-Abstand in µs | 713,48 | 712,13 | 712,04 |
| G1 ohne Wartefunktion, Takte für 128 Befehle | 3.865.611 | 3.827.318 | 3.819.190 |
| Davon Lookahead, Takte | 1.030.781 | 991.637 | 985.023 |
| Verstrichene Takte im CPU-Fenster | 10.824.299 | 10.856.558 | 10.858.722 |

Die Streuung über acht G1 sinkt gegenüber #303 im Mittel relativ um 25,64 %. Gegenüber #305 steigt sie um 0,62 %. Die G1-Arbeit ohne Wartefunktion sinkt gegenüber beiden Ständen in allen zwölf Messungen. Der RF2000 braucht bei 0,0625 mm noch 3.833.489 Takte für 128 Befehle ohne Wartefunktion. Die rechnerische Fahrt bei 75 mm/s böte nur 1.706.666 Takte. Der CPU-Bedarf bleibt ein wesentlicher Grund für die Geschwindigkeitsbegrenzung.

Die kleinste beobachtete Reserve bis zum übernächsten UART-Byte sinkt von 294 auf 137 Takte. Zum Vergleich waren es 132 auf #303. Längster beobachteter Abstand bis UDR 1.143 Takte, längste Vordergrundsperre 689 Takte. Bei 0,2 mm auf X44 treffen Schreibzugriff und Sendeschluss zusammen. Die umgekehrte Reihenfolge zieht eine Quittung und einen Sendebeginn um jeweils 64 Takte vor. 70 von 19.212 X-Flanken und vier von 912 E-Pulsen bekommen andere Zeitstempel. Reihenfolge und Vorzeichen bleiben erhalten. Beide Varianten erfüllen die Bewegungs- und Empfangsprüfungen. Wie bisher zählt der Lauf mit Sendeschluss zuerst im Mittelwert.

Der offene E-Saldo bleibt zwischen −2 und +2 bei Spitzenvorlauf 17. Mindestens zwei Schritte gleichen Vorzeichens liegen höchstens 5.827 Takte am Stück an, genau einer bis zu 3.645.207 Takte. Alle zwölf Lastfälle und die zusätzliche Reihenfolge auf X44 erfüllen beide [Bedingungen für gemischte Extrusion](Task0032-junction-search.md#gemischte-extrusionsfolgen). Der [Prüfer für gleiche Basisschritte](https://github.com/Nibbels/Repetier-Firmware/blob/b191cffc9cb20b305244cb2e7cf67ec362c01c31/tools/task0032-v1-reverse.py) ist an die neue RF2000v2-ELF gebunden. Der dafür maßgebliche Projektionscode ist gleich geblieben.

Die Native-Folgen über 1.000 Befehle auf RF1000 ergeben 15,369 mm/s gerade, 18,750 mm/s gemischt und 14,222 mm/s auf der langen Diagonale. Keine Nullwerte im Messfenster, 16, 30 und 790 Täler nach 15, 30 und 790. E-Salden 512, 668 und 512 sowie Rückpulse 3, 3 und 17 bleiben gleich.

## Platzbedarf und Quellstand

Der [erste Native-Lauf](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50672113194/job/156358288946) auf dem [Testmerge](https://github.com/Nibbels/Repetier-Firmware/commit/0c7f612f64d9ad2d3cb7ebc1396f3ed3abb45bae) zum [Kopf 430a6483](https://github.com/Nibbels/Repetier-Firmware/commit/430a648349d32281994073e5746a5c4d01b0726f) fand für RF2000 keine Aufteilung mit beiden 256-Byte-Abständen. Die Korrektur nutzt den Primärschrittzähler des noch unveröffentlichten Eintrags. [setSegmentGeometry](../../Repetier/Motion.cpp) setzt ihn auf das Delta der Primärachse. Der Timer kann den Eintrag zu diesem Zeitpunkt noch nicht verbrauchen. Das Fensteralter und der Vergleich mit der Belegungsreserve werden jeweils einmal berechnet. Alle 15.903 Testzeilen des Hostvergleichs stimmen bytegenau mit dem ersten Entwurf überein. Beide Flash-Anforderungen gelten unverändert.

| Board | Ungepolstert | Padding | Flash gesamt | Frei bis 253.952 | Statisches SRAM | Bedingt frei nach Stapelansatz |
|---|---:|---:|---:|---:|---:|---:|
| RF1000 | 246.364 | 256 | 246.620 | 7.332 | 5.590 | 787 |
| RF2000 | 253.370 | 256 | 253.626 | 326 | 5.722 | 640 |
| RF2000v2 | 253.330 | 258 | 253.588 | 364 | 5.742 | 620 |
| RF2000-X44 | 248.166 | 256 | 248.422 | 5.530 | 5.590 | 774 |

Der [Vergleich zum Stand #303](https://github.com/Nibbels/Repetier-Firmware/blob/ec80be4077225ada07e7511d54677ca06c355271/tools/task0032-junction-images.py) findet je Board dieselben 135 Resultate an Übergängen und dieselben 117 direkten Register-Schreibstellen ohne SREG. Der Linker nummeriert auf X44 die beiden lokalen Namen von cutMachineOutputsForReset und failHeaterLease wie auf #304 von 1213/1214 auf 1206/1207 um. Je sechs manipulierte Varianten werden abgewiesen. Die bedingten Reserven sind keine globale Stapelgarantie. Indirekte Zugriffe, P0 bei 19/48 und H1 bis H4 bleiben offen.

## Prüfstand und Herkunft

| Ereignis | Geprüfter Commit | Canonical | Native/CMake | Simulation |
|---|---|---|---|---|
| [PR #306](https://github.com/Nibbels/Repetier-Firmware/pull/306), Kopf [99b2406b](https://github.com/Nibbels/Repetier-Firmware/commit/99b2406b744dec0fac383327afd40f4480dc4f6d) | [d382700b](https://github.com/Nibbels/Repetier-Firmware/commit/d382700be9c05e2dc7ef75573116e5ce4f56abf4) | [#2971](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50672702650/job/156360273996) | [#1407](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50672702624/job/156360184983) | [#1927](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50672702587/job/156360185913) · [Phase](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50672702587/job/156360186191) |
| Push ai-firmware-review | [792c1a92](https://github.com/Nibbels/Repetier-Firmware/commit/792c1a92e7dab48e4b44c8278dfbae279cb2fb34) | [#2972](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50678552818/job/156378670925) | [#1408](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50678552870/job/156378671140) | [#1928](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50678552834/job/156378671333) · [Phase](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50678552834/job/156378671507) |

Beide Ereignisse sind grün. Eltern `3f93190bb518096c79cf6f79a84b6de1cb41835e` und `99b2406b744dec0fac383327afd40f4480dc4f6d`, Baum `de81200d74963b08d8ae31d75186c732dd78ab00`. Die aktiven Zusatzprüfungen decken archivierte Kosten und den Taktvergleich ab. Die Kennung in beiden Archivberichten und der Canonical-Digest im Paarvergleich stimmen je Ereignis. Die Bewegungsmessungen auf dem Testmerge gelten für dieselben acht Programme auf der Integration. Alle 16 ELF- und HEX-Prüfsummen wurden einzeln verglichen.

| Board und Programm | Canonical SHA-256 | Native SHA-256 |
|---|---|---|
| RF1000 Repetier.ino.elf | `383be79378e7b4a8a37fe473b2b1a69084901b00416c4f71154dc022d746a6c0` | `7a8ce611428756a11d5996d4382ec1f53ef479896bccfb9f2ab40874d109b57d` |
| RF1000 Repetier.ino.hex | `9020d02917618d920098114e78148abc424bb8fe44329c40c465798864d2bd15` | `459b5aa3b446cca907fdcb2526d1cfcda1f7311d6bd05adca41abcddafada15d` |
| RF2000 Repetier.ino.elf | `c457745618e8c059eae7904034d552b9cc93459dcd0f8b3cbd9d5ecac9f6e3d3` | `35ed279ebaa4ac4c56cc578c9427b6ab9bff215d097191d0d07870f77784dd31` |
| RF2000 Repetier.ino.hex | `20f6a98aae6e309e29836b9cdb5462a18eaa56675d5fdb64188c5b28400a09b1` | `3d65bce4e09f53634d4e98513530d24e83014c65f3696c35f1745184519ac07e` |
| RF2000v2 Repetier.ino.elf | `9f8869dd62021e18493f1a5fa6118d790dcc8c9cdfa302a8212aa904c5653e67` | `ee69deec2ebb05eaf4322f77423ee9e3862020cee0dbae76cbac0889922e07d8` |
| RF2000v2 Repetier.ino.hex | `b2b632f7a79027177b2d898d7637825078cabce078d4942d30eb30c6a992c23a` | `4ce4eecead763486b057afb6d825cef96b6f4c6a7c3b92a8757aefbec23f7aec` |
| RF2000-X44 Repetier.ino.elf | `1f6c8e6f54a4ece7a3e5c0f7d658ebb3d4f6a906feaf3d1867ea60036f9552ee` | `5c0079f00bd4bf258281289fd077649d111a0b75e9c4b456ec623244ff8c61bc` |
| RF2000-X44 Repetier.ino.hex | `ea6e976ab39cfaf6497ca06eaac84be5da7498594cd3328eba291a97cf36b9dc` | `0f9c3339197086ea672b6929bffaada8f86276825c700297ca76c4077589141b` |

Nur die Integrationsarchive liegen unter `Repetier-Firmware-Archive/new-evidence/Task0032/`. Die Rücklesung bestätigt jeweils Bytezahl und SHA-256. Die Testmerge-Archive sind nur über ihre Herkunft dokumentiert.

| Ereignis und Datei | Bytes | SHA-256 | Rücklesung |
|---|---:|---|---|
| [PR #2971 · 17386326733](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50672702650/artifacts/17386326733) | 90119874 | `1e8836044f663da201e8e96c55ed1bd97598408ca9978b9a118d9f6c38833f08` | – |
| [PR #1407 · 17386293364](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50672702624/artifacts/17386293364) | 31457942 | `be2117f71a43cc5db56c7b6d49d89002d64ae7f9dcc9b6a1a4ce34a2c8858b0e` | – |
| [canonical-2972-792c1a92-artifact-17388749074.zip](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50678552818/artifacts/17388749074) | 90120081 | `2dd5d53540b8ea118196727c6d32f64694c936fd42754fca651ab4e688d5c0cb` | 50683834410 |
| [native-1408-792c1a92-artifact-17388483523.zip](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50678552870/artifacts/17388483523) | 31457959 | `04b80a6aa7b132c100132c869e882d361684ba8beaedd7ba0c7a2df7fc2d53a7` | 50683917754 |
