# Task0032/0039 · Schritttakt und Nachschub auf RF2000-X44

**Stand 28.12.2026 · Die Entwicklungsfirmware bleibt unverändert.** Bei 98 mm/s Soll erreicht der [schnellste lokale Einzelschritt](#auswahl-der-aktiven-bewegung) 76,90 mm/s im mittleren Abschnitt der 80-mm-Fahrt. Außerhalb aller Interrupts bleiben dabei 16,90 % der Zeit. Die Referenz erreicht 58,46 mm/s bei 21,47 %. Auf der Referenz gibt es bei 275 ms Sendepause zwei [stationäre Übergänge trotz gefüllter Warteschlange](#vorhalt-bei-unterbrochenem-nachschub). Ein einziger Takt am [Sendestart von N238](#ein-takt-am-sendestart) kann über beide Halte entscheiden. Der Druckertest bleibt zurückgestellt.

Referenz ist [Arduino #2995 mit der M400-Korrektur](Task0032-m400.md). Die verglichenen Builddateien von #2996 und #2997 sind identisch. Alle Versuche verwenden den simulierten RF2000-X44 mit einem Hotend, Vulcano, X44 Auto, gültigem BedMesh und synthetischer Temperatur. Die Geschwindigkeiten beziehen sich auf X. F5880 ist der angeforderte Vergleichswert von 98 mm/s. Die Ergebnisse sind keine Freigabe einer Geschwindigkeit oder eines Geräts.

## Schritte je Timer1-Aufruf

Die [erste Serie](https://github.com/Nibbels/Repetier-Firmware/blob/20727cf4b9a82e39e15421bb66db8a1886d252d6/research/task0032-ports/solo_group_run.md) verwendet für jede Variante drei 20-mm-Fahrten, ohne E, mit E und auf zwei G1 verteilt mit E. Die Ziffer bezeichnet die Obergrenze der physischen Schritte je Aufruf. Jeder Schritt behält die eigene Profil- und E-Rechnung. 1a entspricht dem unveränderten Programm. Die [zweite Serie](https://github.com/Nibbels/Repetier-Firmware/blob/2de140f3c6c6b3f8e9394490bc769db03badc250/research/task0032-ports/solo_group_stop.md) zieht den nächsten Vergleich auf geeigneten X-Abschnitten um 320 Takte vor. Die inneren Vergleiche der Gruppen beginnen ebenfalls früher.

| Obergrenze | Serie a mit E | Serie b mit E | Serie b mit geteiltem E-Weg | Anteil außerhalb aller Interrupts bei b mit E |
|---:|---:|---:|---:|---:|
| 1 | 58,45 mm/s | 69,08 mm/s | 68,97 mm/s | 6,34 % |
| 2 | 61,14 mm/s | 69,44 mm/s | 69,21 mm/s | 1,81 % |
| 3 | 64,72 mm/s | Abbruch | 76,36 mm/s | – |
| 4 | 65,92 mm/s | Abbruch | Abbruch | – |

Die Tabelle umfasst 2.070 X-Abstände im mittleren Abschnitt. Alle 21 beendeten Fahrten erfüllen die Prüfungen. Bei den E-Fahrten sind es netto 224 E-Schritte. Die Eigenzeit von Timer1 für 1a mit E beträgt hier 2.565.607 Takte zwischen den X-Flanken. Die [frühere Rechnung](Task0032-solo-profile.md#vollständige-beschleunigung-und-bremsung) mit 2.565.477 Takten misst zwischen Interruptauswahlen. Die 130 Takte Differenz stammen aus dem Fensterschnitt.

Für die [Kosten der Referenz](https://github.com/Nibbels/Repetier-Firmware/blob/8ab098b6fce325656b9e72a87210ac8b323dc0b0/research/task0032-ports/solo_group_floor.md) fehlen dem Paar unter den dort genannten Annahmen selbst beim günstigsten der drei Einsprünge 33.649 Takte. Die [Prüfung der kürzesten Wege und des IRQ-Budgets](https://github.com/Nibbels/Repetier-Firmware/blob/3f4fb9485af0969319172559d0687eab60117cbf/research/task0032-ports/solo_group_prefix.md) trennt Mindestzeiten und Bedienbarkeit. Nur 1b besteht die reguläre lokale Budgetprüfung der Serie b. Bei 2b bleibt die SREG-Wiederherstellung ungeklärt, bei 3b und 4b entsteht eine zusätzliche Interruptöffnung. Keine Ausnahme am Prüfer.

## Fortschritt und Extrusion

Bei den [drei Abbrüchen](https://github.com/Nibbels/Repetier-Firmware/blob/2de140f3c6c6b3f8e9394490bc769db03badc250/research/task0032-ports/solo_group_stop.md#abbruchfolge) läuft die Timer5-Fortschrittsfrist ab, während die Timer3-Heizfreigabe noch gültig ist. Alle Eingabebytes sind gelesen. Der PWM-Dienst setzt die Sperre. X4 ist bereits niedrig, weitere E-Pulse bleiben aus. Bis zur ersten vollständigen Fehlerzeile treten noch 231 bis 261 X-Anstiege auf, der letzte spätestens 30,0615 ms nach dem Sperrbit. Das ist eine Beobachtung in drei Versuchen. Sie liefert keine allgemeine Reaktionsgrenze, keine Messung des mechanischen Nachlaufs und keinen Nachweis eines solchen Abbruchs in #2995.

Auf [80 mm mit E](https://github.com/Nibbels/Repetier-Firmware/blob/bb0c7186817dceed1907ecbee53de2030294d102/research/task0032-ports/solo_group_long.md) erreichen 1a, 1b und 2b alle 12.191 X-Schritte und netto 896 E-Schritte. Im mittleren Bereich mit 10.190 X-Abständen steigen die Geschwindigkeiten von 58,46 über 69,08 auf 69,60 mm/s. Außerhalb aller Interrupts bleiben 21,47 %, 6,34 % und 1,81 % der Zeit. Der Wechsel von 1b auf 2b kostet dort 704.638 Takte für den Hauptablauf und spart über die vollständige X-Fahrt nur 3,93 ms.

## Kurze Bewegungen und Nachschub

Im [V2-Strom mit 256 G1](https://github.com/Nibbels/Repetier-Firmware/blob/e8a37dc851af3305bffbc1b3d12e83c0746b7bd2/research/task0032-ports/solo_group_feed.md) erreicht 1b in allen vier Fällen die gleiche Endposition wie #2995. Alle 5.734 Bytes je Lauf kommen an. Bei 275 ms Pause bleiben noch zwei Plätze belegt, bei 500 ms läuft die Schlange in beiden Bildern einmal leer. Die 423 vorgezogenen Termine liegen alle im langen Rückweg von N15. Auf N17 bis N269 prüft 1b die Bedingung 7.457-mal je Fahrt ohne einen einzigen Vorlauf. Die Zeiten über diese 7.709 Abstände steigen um 7,20 bis 12,56 ms. Über den gesamten X-Weg liegt die Änderung zwischen −0,34 und +5,03 ms. Die Streuung der Geschwindigkeit steigt in allen vier Fällen, ebenso die Zahl der E-Rückschritte.

Auf der langen 80-mm-Geraden greift der Vorlauf dagegen in allen 10.190 Abständen des mittleren Fensters. Im günstigsten davon braucht Timer1 allein 1.264 Takte. Selbst bei rechnerisch kostenlosen Prüfungen und Abzügen übersteigt die gemessene Eigenzeit im Fenster das Soll von 10.190 × 1.072 Takten noch um 1.744.770 Takte.

Vier [Änderungen an Start und Erholung](https://github.com/Nibbels/Repetier-Firmware/blob/2b193ae56211ab6031ba73da44c14d1068c40eb8/research/task0032-ports/solo_recovery.md) sind nach 5.760 Host-Replays ausgeschieden. Die letzten beiden Regeln verringern in 236 von 936 Rasterfällen die Zahl der Leerläufe und erhöhen sie in 15. Das bleibt auch dann relevant, wenn die sechs Ankerfälle und die 204 Startphasen keinen zusätzlichen Leerlauf zeigen.

## UART während der Rampe

Auf #2995 beträgt bei den [drei 20-mm-Rampen](https://github.com/Nibbels/Repetier-Firmware/blob/fa539c91ce196c3814ab9b2e6057655d36e2de04/research/task0032-ports/solo_ramp_guard.md) das höchste Alter eines zulässigen ersten N20-Bytes bis zum Registerlesen 1.130 Takte. Über 18.950.222 mögliche Zeitlagen bleiben mindestens 150 Takte bis zur strikten Grenze von 1.280. Bei beiden E-Fahrten überlappen in jeweils 155 Fällen drei Dienste. Die 30 Bytes von N20 bis N22 wurden jeweils am Maximum nachgespielt. Die 1.054 Takte [vor N238](Task0032-solo-windows.md) gelten weiter nur im dort definierten Fenster.

Die [eigenen Berechnungen für 1b und 2b](https://github.com/Nibbels/Repetier-Firmware/blob/ec5fa68a368f9d22013d400d3f838ecca83ad6bc/research/task0032-ports/solo_group_rx.md) ergeben für die jeweiligen drei Rampen maximal 1.065 und 1.119 Takte. Diese Ergebnisse lassen sich weder auf andere Programme noch auf beliebige Paketfolgen übertragen.

## Vereinfachte XY-Rechnung

Der [Folgeversuch auf zwei weiteren lokalen Bildern](https://github.com/Nibbels/Repetier-Firmware/blob/856f166d52be8572f40dccd66df1f95a4a7506c5/research/task0032-ports/solo_primary.md) spart auf der führenden X- oder Y-Achse die Aktualisierung eines konstanten Bresenham-Fehlers. Die Schrittfreigabe bleibt erhalten. Je Hostprofil bestehen 17.152 XY-Bewegungen mit 732.160 Schritten und 28 gespiegelte Bremsfälle. Die folgenden Zeiten gelten nur für das verknüpfte RF2000-X44 im Simulator.

| 80 mm mit E, mittlere 10.190 Abstände | Bisher | Vereinfachtes XY | Ersparnis in Timer1 |
|---|---:|---:|---:|
| Ohne Vorlauf | 58,46 mm/s | 59,74 mm/s | 377.030 Takte |
| Mit Vorlauf | 69,08 mm/s | 70,91 mm/s | 377.464 Takte |

Bei der Variante ohne Vorlauf fällt mit 275 ms Sendepause das Minimum der Pufferbelegung von zwei Einträgen auf einen. Auch ohne Pause schwankt das Tempo auf kurzen Linien stärker. Der damalige IRQ-Prüfer konnte den veränderten Y-Einstieg nicht zuordnen. Diese Lücke ist inzwischen geschlossen. Die Streuung bei wechselndem Nachschub bleibt offen.

## Prüfung der Y-Verzweigung

Der [reguläre Prüfer](https://github.com/Nibbels/Repetier-Firmware/blob/22defc3618ba3445c4eafe324529fe8e9aa73f17/tools/task0034/timer1_path_budget.py) erkennt jetzt beide Y-Einstiege. Er prüft die Verzweigung nach dem Y-Bit, den Sprung zum Z-Test, den Nenner mit allen vier Bytes und den Weg zum Schrittpin. In der verkürzten Variante umfasst die Markierung auch die Unterscheidung der führenden Achse. Die Zeitrechnung behält alle Pfade bei. Die Markierung belegt die Zuordnung der Arbeit, die tatsächlichen Schritte prüfen eigene Hostläufe.

Auf den vier bisherigen Bildern sind die Timer1-Berichte unverändert. Die [Inventur auf vier lokalen Varianten](https://github.com/Nibbels/Repetier-Firmware/blob/0d9d043aad1b4f680fbbfc444c8c8fc1c75b95a8/research/task0032-ports/solo_lead.md#reguläre-irq-prüfung) besteht ebenfalls. Im [regulären Bewegungstest](https://github.com/Nibbels/Repetier-Firmware/blob/22defc3618ba3445c4eafe324529fe8e9aa73f17/tools/task0032/current-direct-energy-cases.inc) werden jetzt pro Board 17.152 XY-Linien mit 732.160 Schritten und 56 Brems- und Wiederanläufe überprüft. Der [Advance-Test](https://github.com/Nibbels/Repetier-Firmware/blob/22defc3618ba3445c4eafe324529fe8e9aa73f17/tools/task0032/advance-potential-replay.py) unterscheidet vier Abläufe mit identischem Ziel und einem zwischendurch gebuchten Grundschritt.

## Advance und Nachschub

Eine [frühe Rückkehr beim gleichen ganzzahligen Vorlauf](https://github.com/Nibbels/Repetier-Firmware/blob/0d9d043aad1b4f680fbbfc444c8c8fc1c75b95a8/research/task0032-ports/solo_lead.md) spart 22 Takte pro Schritt auf der langen Geraden. Zusammen mit vereinfachtem XY sinkt die Eigenzeit von Timer1 auf 12.026.052 Takte. Für 10.190 Abstände mit jeweils 1.072 Takten fehlen damit 1.102.372 Takte allein für Timer1. Gegenüber der XY-Variante steigt die Zeit außerhalb aller Interrupts um 222.578 Takte. Die Geschwindigkeit bleibt gerundet bei 59,74 mm/s.

Die [Zeitfolge der kurzen Linien](https://github.com/Nibbels/Repetier-Firmware/blob/0d9d043aad1b4f680fbbfc444c8c8fc1c75b95a8/research/task0032-ports/solo_primary_phase.md) zeigt sieben Veröffentlichungen während der langen ersten Bewegung. N37 bis N44 bringen 213 weitere X-Schritte. Die Belegung steigt dabei von 22 auf 29. Der [Versuch mit begrenztem Abfall der Schätzung](https://github.com/Nibbels/Repetier-Firmware/blob/0d9d043aad1b4f680fbbfc444c8c8fc1c75b95a8/research/task0032-ports/solo_growth.md) greift einmal bei N44 ein und verhindert den zusätzlichen E-Rückschritt nahe N45 auf der vereinfachten XY-Variante. Ohne Sendepause steigt die Streuung der Geschwindigkeit gegenüber der Referenz von 11,96 auf 14,50 Prozent. Bei 275 ms Pause bleibt nur ein Eintrag im Puffer. Eine andere [Regel bei geringem Vorrat](https://github.com/Nibbels/Repetier-Firmware/blob/0d9d043aad1b4f680fbbfc444c8c8fc1c75b95a8/research/task0032-ports/solo_slow.md) vermindert die Leerläufe in 388 von 936 Fällen, erhöht sie aber in vier Fällen. 744 Fahrten dauern länger, im Extremfall um 81,84 Prozent.

Der [Abgleich der zwölf E-Verläufe](https://github.com/Nibbels/Repetier-Firmware/blob/0d9d043aad1b4f680fbbfc444c8c8fc1c75b95a8/research/task0032-ports/solo_feed_debt.md) verbindet die 896 Grundschritte mit den Änderungen des Vorlaufs, dem offenen Auftrag, der Richtung, den beiden Flanken jedes Pulses und dem Abbau vor M114. Je Bild wurden 256 G1 ohne Sendepause und mit 275 ms Pause vor N238 geprüft. In allen zwölf Abläufen stimmen die Nettoschritte. Bei der Referenz bleiben höchstens zwei Schritte in jeder Richtung offen. Die Kombination aus XY und Advance erreicht bei 275 ms Pause drei in jeder Richtung. Zehn Verfälschungen pro Ablauf werden erkannt. Die Vorlaufwerte sind beobachtete Eingänge dieser Auswertung.

## Gemeinsame Zeitfenster

Für die [sechs vollständigen Eingaben auf #2995](https://github.com/Nibbels/Repetier-Firmware/blob/0d9d043aad1b4f680fbbfc444c8c8fc1c75b95a8/research/task0032-ports/solo_joint_cpu.md) wurden die Zeiten aller sechs Interruptdienste zwischen N15 und M114 gemeinsam nachgerechnet. Verschachtelte Aufrufe zählen einmal. Die Suche an den Intervallgrenzen und die getrennte Prüfung jedes einzelnen Takts liefern über 789.441.056 Fenster dieselben kleinsten Restzeiten.

| Fenster in Takten | Verbleibend außerhalb aller Interrupts |
|---:|---:|
| 640 | 0 |
| 4.096 | 0 |
| 16.384 | 247 |
| 160.000 | 6.775 |

Im knappsten 16.384-Takte-Fenster laufen 17 RX-Dienste. Die längste zusammenhängende Folge in Interrupts dauert 6.412 Takte und enthält zehn RX-Dienste. In allen sechs vollständigen Abläufen bleibt die Zeit vom Überlauf bis zur Quittierung bei höchstens 1.013 Takten. Es gehen keine ADC-Wandlungen verloren. Die Restzeiten schließen alle Aufgaben des Hauptprogramms ein. Sie belegen für diese Eingaben weder ein garantiertes Zeitbudget des Planers noch eine Obergrenze für beliebige Eingangsfolgen.

Die [Messung an allen Befehlsgrenzen](https://github.com/Nibbels/Repetier-Firmware/blob/0d9d043aad1b4f680fbbfc444c8c8fc1c75b95a8/research/task0032-ports/solo_joint_admit.md) erfasst ab der Hauptschleife sechs unveränderte Verläufe. Der größte Abstand zwischen zwei Gelegenheiten zur Interruptannahme beträgt 703 Takte. Darin liegen 488 Takte Timer0 COMPB, 213 Takte fortgesetzter Timer1 und zwei Takte im Hauptprogramm. Die Priorität weiterer Quellen und die Zeit bis zur tatsächlichen Registerlesung sind bei der UART getrennt zu berücksichtigen. Das höchste beobachtete RX-Alter beträgt 1.054 Takte. Bei den vier festen Pausen stimmt die Differenz zur Zahl der bisherigen RX-Gelegenheiten exakt mit der Zahl der höher priorisierten Auswahlen überein.

## Bestätigung der Builds

Alle drei Push-Prüfungen auf [22defc36](https://github.com/Nibbels/Repetier-Firmware/commit/22defc3618ba3445c4eafe324529fe8e9aa73f17) sind grün. Geändert wurden zwei Hosttests und der Prüfer für Timer1. [Simulation #1953](https://github.com/Nibbels/Repetier-Firmware/actions/runs/52161912562) bestand mit [161296579371](https://github.com/Nibbels/Repetier-Firmware/actions/runs/52161912562/job/161296579371) und [161296580107](https://github.com/Nibbels/Repetier-Firmware/actions/runs/52161912562/job/161296580107). Übersprungene historische Zusatzjobs sind nicht als ausgeführt gezählt.

| Lauf | Artefakt | Byte | SHA-256 |
|---|---|---:|---|
| [Arduino #2997](https://github.com/Nibbels/Repetier-Firmware/actions/runs/52161912577/job/161296578660) | [17997638792](https://github.com/Nibbels/Repetier-Firmware/actions/runs/52161912577/artifacts/17997638792) | 90.703.143 | `47ad5c08122c866c3744d55097444b50421ae90fbbb17a026231f45fafe94aa6` |
| [Native #1433](https://github.com/Nibbels/Repetier-Firmware/actions/runs/52161912556/job/161296578254) | [17998104001](https://github.com/Nibbels/Repetier-Firmware/actions/runs/52161912556/artifacts/17998104001) | 31.461.018 | `623b472ddb69950ab0dc4dacf5f2fcca96f46da36d6cdf79649624a791e03429` |

Beide ZIPs wurden nach dem Download auf Größe, SHA-256, CRC und doppelte Namen geprüft. Alle 20 Dateien der Arduino-Bildlisten und alle zwölf der nativen Listen sind mit [#2996 und #1432](Task0032-m400.md#bestätigung-des-prüferstands) bytegleich. Die dort aufgeführten Einzelwerte für ELF und HEX gelten weiter. Die Prüfsummen der jeweiligen Map-Dateien wurden gegen ihre eigenen Berichte verifiziert. Beim Inhaltsvergleich der Maps und Listings sind nur wechselnde temporäre Buildpfade und die Zufallsnamen der LTO-Objekte vereinheitlicht. Symbole, Wiederherstellung und Speicherwerte stimmen je Bauweg überein.

Die vollständigen Timer1-Ergebnisse stimmen mit #2996 überein. Das umfasst 38.401 Zustände auf RF1000, jeweils 39.948 auf RF2000 und RF2000v2 und 38.254 auf RF2000-X44. Die vier Protokolle enthalten die neuen XY- und Bremsprüfungen. Auch die vier Fälle mit wiederholtem Advance-Ziel sind im Archiv bestätigt.

### Strenge Nachprüfung

Mit dem Quellstand `22defc36` und den beiden Download-ZIPs die [beiden Prüfkommandos](Task0032-m400.md#strenge-wiederholung-auf-den-fertigen-zips) erneut ausführen. `A` und `N` bezeichnen die beiden Dateien, `AH` und `NH` die Prüfsummen aus der Tabelle.

```sh
set -eu
source_commit=22defc3618ba3445c4eafe324529fe8e9aa73f17
python3 -B tools/task0034/global-a73-evidence.py "$A" "$AH" "$source_commit" --linked --require-p0-proof
python3 -B tools/task0039-compare-builds.py "$A" "$AH" "$N" "$NH"
```

Die strenge P0-Wiederholung ergibt 48 bestandene Softwareprüfungen und 366 abgewiesene Gegenproben. SHA-256 des neu erzeugten Berichts ist `60c77500ce790da9904a0010de4f6e87a485069b3c41f8df7667b603cb6905f7`. Bis auf den Bezug des Feldes `archiveSha256` auf das fertige statt des vorläufigen ZIPs stimmt er mit dem eingebetteten Bericht überein. Der native Vergleich ergibt `88c9d460a05be938c3539d1f60edfeb2ae5dd896cbb7935e7bd459e65f4280aa`. Alle Abweichungen von 562, 548, 621 und 530 Bytes sind aufgelöst. Die Startberichte stimmen je Board überein. Sechs Gegenproben bestanden. Die längerfristig aufbewahrten Eingaben bleiben #2995 und #1431. Die erneute Prüfung mit den Werkzeugen aus `22defc36` und den [Hashwerten des archivierten Paars](Task0032-m400.md#task0039-und-reproduzierbare-eingaben) besteht ebenfalls. Für diese Wiederholung ist `source_commit=1b16d0320fe91624862b47eaf07987b5c74c0f00`. Die Berichte ergeben `de6a3758197e54d42b0a0f630108ae84e94bfcf614f09521e648c4879cd5dd16` für P0 und `fc8d932b69803e2fcefd2f87167d14bcf59a5aa68a5b14e88079e40e5740033b` für den Vergleich. Die Bestätigung gilt für die geprüften Softwarekriterien. Ein gemeinsamer Nachweis der endgültigen Druckleistung und die Hardwareprüfung stehen aus.

## Übergang bei unterbrochenem Nachschub

Der [Abgleich aller sechs Kontrollfahrten](https://github.com/Nibbels/Repetier-Firmware/blob/714f2668e4bb1e3a0b214ed68a8b4f9d47003b30/research/task0032-ports/solo_queue_reserve.md) trennt die Zeit bis zur letzten X-Flanke von der Zeit, in der der Planer den Anschluss noch ändern darf. Bei 275 ms Sendepause wird N238 bei drei Plätzen ausgewählt. Bis zur ersten Prüfung braucht der Hauptablauf 20.303 eigene Takte. Beim Ausscheiden von N235 hat er erst 13.873 davon ausgeführt. Die Prüfung trifft nur noch auf die beiden geschützten Einträge. Wenn N238 eingereiht wird, stehen bis zum Ende von N237 noch 55 X-Schritte aus.

Im [Raster von 271 bis 277 ms](https://github.com/Nibbels/Repetier-Firmware/blob/714f2668e4bb1e3a0b214ed68a8b4f9d47003b30/research/task0032-ports/solo_join_sweep.md) verbinden sich die Bewegungen 38-mal. In 84 Fällen scheitert der Übergang bei der ersten Prüfung und in weiteren 29 bei der zweiten. Die Queue wird in keinem der 151 Versuche bis zur ersten neuen X-Flanke leer. Bei 271,92 / 271,96 / 272,00 ms Pause liegen zwischen den Flanken 7.225 / 49.445 / 7.223 Takte. Die Startzeit allein liefert keine monotone Grenze. Beide Prüfungen bleiben erforderlich.

Bei N238 wirkt die geringe Belegung bereits auf die Geschwindigkeitsvorgabe. Für die vier festen Pausen von 0 / 200 / 275 / 500 ms ist der bisherige Schätzwert mit 5.405 Schritten/s identisch. Dennoch gibt der Planer 6.080 / 5.405 / 2.533 / 3.037 Schritte/s vor. Erst nach der Vorbereitung von N240 wird das laufende Messfenster ausgewertet. Zwei [weitere Regeln für geringe Belegung](https://github.com/Nibbels/Repetier-Firmware/blob/714f2668e4bb1e3a0b214ed68a8b4f9d47003b30/research/task0032-ports/solo_rate_limit.md) verringern die Zahl zusätzlicher Leerläufe im Hostraster von vier betroffenen Fahrten auf zwei. Auch mit begrenzter Absenkung dauert die ungünstigste Fahrt noch 35,21 % länger. Beide Änderungen scheiden aus.

## Perioden und Zweierschritte

Die [neue Prüfung der konstanten Periode](https://github.com/Nibbels/Repetier-Firmware/blob/714f2668e4bb1e3a0b214ed68a8b4f9d47003b30/research/task0032-ports/solo_cruise_host.md) spart 56 Timer1-Takte je Schritt auf dem untersuchten Abschnitt. Der [Vergleich von fünf Varianten](https://github.com/Nibbels/Repetier-Firmware/blob/714f2668e4bb1e3a0b214ed68a8b4f9d47003b30/research/task0032-ports/solo_rate.md) enthält 15 Fahrten über 20 mm, fünf über 80 mm und zehn Druckfolgen mit je 256 G1. Die vier Referenzfolgen stimmen ohne zusätzliche Beobachtungen vollständig mit den bisherigen Spuren überein. Für alle 3.584 Befehle stimmen die nachgerechneten Raten mit den geprüften Bewegungen oder dem gemeinsam genutzten Vorgänger überein.

| 80 mm mit E, mittlere 10.190 Abstände | mm/s | Timer1 über Soll in Takten | Zeit außerhalb aller Interrupts |
|---|---:|---:|---:|
| Unverändert | 58,46 | 1.703.582 | 21,47 % |
| Nur Periodenprüfung | 58,48 | 1.132.942 | 24,56 % |
| Zusätzlich XY und Advance | 59,74 | 531.732 | 26,46 % |
| Zusätzlich früherer Termin | 71,84 | 888.790 | 10,79 % |
| Zwei Schritte, bisheriger Termin, mit allen drei Rechenänderungen | 62,98 | 3.052.382 | 8,07 % |
| Zwei Schritte, frühere Termine, mit allen drei Rechenänderungen | 73,41 | 1.711.304 | 3,37 % |

Das [zweite Abspielen mit Erfassung des Extruderausgangs](https://github.com/Nibbels/Repetier-Firmware/blob/714f2668e4bb1e3a0b214ed68a8b4f9d47003b30/research/task0032-ports/solo_rate_debt.md) bestätigt alle zehn neuen kurzen Folgen mit je 896 Nettoschritten und insgesamt 100 erkannten Gegenproben. Bei der schnellsten langen Variante liegen die X-Flanken am Übergang nach 275 ms nur 7.099 Takte auseinander. Innerhalb von N238 wartet ein positiver E-Auftrag dagegen 59.988 Takte. Davon entfallen 56.841 auf die zweite Buchung, 391 auf den Weg bis zum Richtungswechsel und 2.756 auf den Weg von DIR bis STEP. Die Einzelschrittvariante mit früherem Termin erreicht bei dieser Pause maximal 39.384 Takte Wartezeit nach dem ersten Schritt. Gleichzeitig steigt ihre Geschwindigkeitsstreuung gegenüber der Referenz von 16,94 auf 17,48 %.

Drei Bilder werden vom regulären Prüfer an den bisherigen Quelltextbedingungen für die Bremsphase abgewiesen. Bei beiden Paarvarianten bleibt schon die Wiederherstellung des Statusregisters über einen Speicherplatz im Stack ungeklärt. Die beobachteten Pulsfolgen ersetzen diese Nachweise nicht.

## Einzelschritte mit weniger Rechenaufwand

Die [Taktrechnung für triple](https://github.com/Nibbels/Repetier-Firmware/blob/fca5a4d542f086c97ec761cf1c5b17ef5a491df6/research/task0032-ports/solo_steady_cost.md) rekonstruiert alle 10.191 Timer1-Aufrufe im Messfenster. Vom Mehrbedarf von 531.732 Takten entfallen 427.980 auf den Grundpfad, 98.868 auf E und 4.884 auf Z. Die [nächsten sechs Bilder](https://github.com/Nibbels/Repetier-Firmware/blob/fca5a4d542f086c97ec761cf1c5b17ef5a491df6/research/task0032-ports/solo_due.md) verwenden eine vorab berechnete E-Phase. Bei unzureichender Kapazität bleiben die Phase und die Bewegung unverändert. Je Bild bestehen 1.920 gezielte Hostfälle, 3.996 abgewiesene Wiederholungen und sechs Gegenproben. Dazu kommen insgesamt 36 abgeschlossene AVR-Fahrten.

| X44 mit E auf 80 mm | mm/s | Eigene Timer1-Takte | Außerhalb aller IRQ | Längste spätere E-Wartezeit mit 275 ms Pause auf kurzen Linien |
|---|---:|---:|---:|---:|
| Referenz #2995 | 58,46 | 12.627.262 | 21,47 % | 39.293 |
| Nur E-Vorprüfung (due) | 59,48 | 12.336.838 | 21,85 % | 39.164 |
| Zusätzlich XY, Advance und Periode (stack) | 61,16 | 11.164.990 | 26,56 % | 51.552 |
| Zusätzlich konstanter Vorhalt (steady) | 61,19 | 10.849.100 | 28,34 % | 51.262 |
| Wie steady mit früherem Termin (sooner) | 74,10 | 11.207.058 | 12,42 % | 51.546 |
| Wie steady mit abgekürzter Z-Prüfung (level) | 61,23 | 10.361.372 | 31,09 % | 51.722 |
| Wie level mit früherem Termin (ahead) | 75,22 | 10.717.374 | 14,66 % | 51.597 |

Die [Aufteilung von 24.520 X-Abständen](https://github.com/Nibbels/Repetier-Firmware/blob/fca5a4d542f086c97ec761cf1c5b17ef5a491df6/research/task0032-ports/solo_due_cost.md) erklärt den Abstand zwischen Eigenzeit und Fahrzeit. Bei gleichem Timer1-Aufwand wie in level fehlen selbst bei idealer Planung und den angesetzten Timer0-Mindestkosten noch 346.043 Takte. Für Vordergrund und UART ist dabei noch nichts eingeplant. Die isolierte [Einsparung am Vektoreintritt](https://github.com/Nibbels/Repetier-Firmware/blob/fca5a4d542f086c97ec761cf1c5b17ef5a491df6/research/task0032-ports/solo_frame.md) von 26 Takten pro Aufruf würde selbst bei vollständiger Übertragbarkeit 81.103 Takte offenlassen. Bei einem zeitgleichen Timer0-Ereignis und Löschen des Flags in ahead führen beide Reihenfolgen nach 24 Takten zum selben Zustand.

Nur due besteht die reguläre lokale Timer1-Inventur. Der Gewinn von 100 Byte Flash geht mit einer längeren lokalen E-Sperre und einer von 16,94 auf 17,19 % erhöhten Geschwindigkeitsstreuung bei 275 ms Pause einher. Der [gespeicherte Vorhalt](https://github.com/Nibbels/Repetier-Firmware/blob/fca5a4d542f086c97ec761cf1c5b17ef5a491df6/research/task0032-ports/solo_advance_cache.md) besteht die Vergleichstests. Ab steady wächst die [konservative maximale Sperre](https://github.com/Nibbels/Repetier-Firmware/blob/fca5a4d542f086c97ec761cf1c5b17ef5a491df6/research/task0032-ports/solo_due_masks.md) im direkten Rückweg um 33 Takte. Bei beiden Z-Varianten ordnet der bisherige Pfadprüfer zwei Schreiborte statt eines einzigen zu. Keine Ausnahme am regulären Prüfer.

## Vorhalt bei unterbrochenem Nachschub

Der [Abgleich von Rate und Q16-Produkt](https://github.com/Nibbels/Repetier-Firmware/blob/fca5a4d542f086c97ec761cf1c5b17ef5a491df6/research/task0032-ports/solo_gain.md) bestätigt 36.703 Vorhaltaufrufe der unveränderten Referenz bei 0, 200, 275 und 500 ms Pause. Mit 275 ms fällt die Belegung bei der Vorbereitung von N238 und von N239 jeweils von drei auf zwei. Die veröffentlichten Profile haben an beiden Übergängen die Rate null. Nach Freigabe von N237 bleiben sechs Einträge, nach N238 zwölf. Die X-Lücken betragen trotzdem jeweils 49.214 Takte. Bei 500 ms wird die Schlange nach N237 tatsächlich leer.

Im [erweiterten Raster von 151 Sendestarts](https://github.com/Nibbels/Repetier-Firmware/blob/5d1b0a5477127ee4f4f33be8b87a771e773220bd/research/task0032-ports/solo_dual_join.md) reichen 38 Verbindungen bis N238, aber nur 17 auch bis N239. Bei 21 Fahrten hält die Bewegung erst am zweiten Übergang, bei 113 an beiden. Die Queue bleibt in allen Teilfahrten bis zum ersten X-Schritt von N239 belegt. Bei 271,72 ms Pause gelingt die zweite Prüfung 1.681 Takte vor der Freigabe von N236. Bei Veröffentlichung ist der Pufferstand bereits auf zwei gefallen. Eine Diagnose allein über die Belegung bei Veröffentlichung reicht daher nicht aus.

Alle 151 Teilfahrten enthalten zwischen N237 und N238 zwei E-Rückpulse. Bei den 38 Verbindungen sinkt der Vorhalt von sieben auf sechs bei einem bereits offenen Gegenschritt. Beim Halt sinkt er von zwei auf null bei ausgeglichenem Saldo. Vor N239 treten die zwei Rückpulse nur beim Halt auf. Der erweiterte Vergleich erkennt 1.208 zusätzliche Verfälschungen.

Der [Vergleich von 6.630 Zeilenübergängen](https://github.com/Nibbels/Repetier-Firmware/blob/fca5a4d542f086c97ec761cf1c5b17ef5a491df6/research/task0032-ports/solo_gain_cuts.md) erkennt 21 vollständige Rücknahmen des positiven Vorhalts im laufenden Auftrag. In sechs Fällen war zuvor ein einzelner Gegenschritt offen. Deshalb folgen auf die Rücknahme von zwei Vorhalteschritten drei Rückpulse. Künftige Nachschubvergleiche sollen beide Übergänge, die Vorhaltrücknahme, E-Pulse und Leerläufe getrennt ausweisen.

Bei festgehaltenen Grundbuchungen, Raten und Zeitpunkten darf der Timer0-Dienst innerhalb der bisherigen Annahmen variieren. Die Rechnung bestimmt den Vorhalt für jeden Saldo neu. Zwei Fristrechnungen stimmen an allen betrachteten Grenzen überein. In diesen vier Folgen liegt der offene Saldo bedingt zwischen −2 und +4, im tatsächlich ausgeführten Modell zwischen −2 und +2. Für spätere Forderungen ergeben sich bis zur Flanke oder Rücknahme höchstens 158.403 Takte und 37 X-Flanken. Der erste gehaltene Schritt bleibt gesondert. Rückwirkungen auf Buchungszeiten und Nachschub sind weiter offen.

## Rechenzeit und Sendefenster

Die [302 Planerentscheidungen](https://github.com/Nibbels/Repetier-Firmware/blob/a7b6c599e11b9f9d6bf21189fa6b9218925c7c08/research/task0032-ports/solo_dual_cost.md) im Raster von 271 bis 277 ms zeigen 58 Fälle, in denen der erste Zugriff zulässig ist und die zweite Prüfung die Verbindung verwirft. Bei 275 ms fehlen schon für die erste Prüfung 6.430 Takte vor N238 und 6.489 vor N239. Bei N238 stehen ab Ankunft des letzten Bytes nur 19.990 Takte zur Verfügung. Schon der Abschnitt ab Befehlsaufruf braucht 20.303. Zwischen dem Einreihen von N238 und dem Aufruf von N239 belegt der periodische Dienst 23.302 von 29.536 Takten außerhalb der Interrupts, darin 12.008 für Temperatur und 4.069 für die Z-Korrektur.

Der [Versuch mit verkürzter Vorbereitung](https://github.com/Nibbels/Repetier-Firmware/blob/493a87596db88848d431a948621188e6efed5202/research/task0032-ports/solo_prepare.md) spart bei identischen Eingaben 3.255 und 3.256 eigene Takte in fünf Aufrufen. Vor N238 erreicht er die erste Prüfung 37.374 Takte früher. Die vorangehenden Bewegungen haben aber schon mehr Reserve verbraucht. Die Prüfung findet nur noch einen bzw. zwei Einträge. Beide Halte bleiben bestehen.

Bei [einem, zwei und fünf offenen V2-Befehlen](https://github.com/Nibbels/Repetier-Firmware/blob/0eb776e94949916baf422ac6d3a9493b2ab2438d/research/task0032-ports/solo_credit.md) kommen in zwölf vollständigen Simulationen alle 68.808 Bytes an. Bei 275 ms läuft nur das Fenster mit einem Befehl leer. Zwei offene Befehle ergeben trotz durchgehend belegter Queue drei X-Lücken von je rund 49.000 Takten. Die 3.072 Momentaufnahmen des Empfangsrings zeigen, warum ein fester Bytegrenzwert keine verlässliche Pausenerkennung liefert.

## Erholung nach langsamem Nachschub

Ein [halbierter Zuschlag ab 32 Einträgen](https://github.com/Nibbels/Repetier-Firmware/blob/c8d51e39305759de7812462515d0b6fff536ebbc/research/task0032-ports/solo_deep_supply.md) vermeidet bei 275 ms beide Halte. Vor N238 und N239 bleiben 4.979 und 5.164 Takte zwischen den X-Flanken. Die E-Rückpulse fallen von 20 auf acht. Ohne Pause fällt das X-Tempo auf kurzen Abschnitten von 30,47 auf 29,52 mm/s. Bei der Pause steigt die längste spätere E-Wartezeit von 39.293 auf 41.630 Takte. Ohne Zuschlag bricht entweder die Schätzung ab oder die Zahl der Halte steigt in zwei weiteren Blockprofilen.

Der [neue Langtest](https://github.com/Nibbels/Repetier-Firmware/blob/0ad833a09761cac0da21727cfc97873fe7e89e45/research/task0032-ports/solo_rise.md) reproduziert eine feste Schätzung von 48 Schritten/s bei vier X-Schritten je Zeile ohne E. Bei 39 belegten Plätzen misst die Firmware 53 oder 54 Schritte/s. Der Anstieg bleibt nach ganzzahliger Division durch acht null. Ein Mindestanstieg von eins bei positiver Differenz am letzten freien Platz löst diesen Fall. Mit Extrusion und Advance 20 sinkt die Laufzeit bei 73 ms Vorlauf von 144,90 auf 113,16 s. In 2.596 kürzeren Kontrollfällen ändern sich die erfassten Werte nicht.

Entscheidend ist der zweite Einbruch. Bei 50 ms vor Zeile 4.000 bleiben in der Referenz 18 Einträge, im Versuch nur einer. Die nächsten fünf Belegungen sind 1, 2, 2, 3 und 4. Es entstehen drei zusätzliche Halte ohne zusätzlichen Leerlauf. Bei 150 ms vor Zeile 3.200 kommt ein Leerlauf hinzu. In 21 von 176 Zusatzfahrten steigt die Zahl der Leerläufe. Diese beiden Fälle mit 73,0 und 73,3 ms Vorlauf bleiben neben dem 256-Zeilen-Strom Teil des Nachschubvergleichs. Die langen Folgen sind Hosttests. Die AVR-Versuche prüfen den Filterzweig isoliert sowie vier vollständige kürzere Fahrten pro Bild. Die Firmware bleibt auf #2995.

## Altersgrenze der Nachschubschätzung

Im [Vergleich an der Sekundengrenze](https://github.com/Nibbels/Repetier-Firmware/blob/6119db59c7ee20855dcb613467eedf20e9e716f1/research/task0032-ports/solo_low.md) unterscheiden sich zwei Hostfahrten der unveränderten Referenz nur um eine Mikrosekunde vor G1 953. Bei 39 belegten Plätzen und gleicher Vorgeschichte steigt das gemessene Alter von 1.000 auf 1.001 ms. Die geplante Obergrenze steigt von 36 auf 14.939 Schritte/s, weil die Schätzung verfällt. Die spätere Ankunft verkürzt die Modellzeit um 1,741 s. Daraus folgt kein unmittelbarer Sprung der Motordrehzahl.

Bei 497 von 693 Fahrten ohne E bleibt die Referenzschätzung auf den letzten 301 Zeilen bei Belegung 39 unverändert. Sowohl die Begrenzung des Mindestanstiegs auf Raten unter 64 als auch das Abwarten von fünf passenden Messfenstern lösen alle 497 Fälle. Sie erzeugen aber bei acht bzw. sieben Fahrten zusätzliche Leerläufe und Halte. Die erste Variante ändert in vier vollständigen lokalen AVR-Simulationen keinen erfassten Vergleichswert gegenüber dem vorherigen Versuch mit Mindestanstieg.

Das Abwarten besteht zunächst den Vergleich der 176 Zusatzfahrten. Bei 1.452 weiteren Hostfahrten mit Extrusion nehmen in 159 Fällen die E-Rückpulse zu, acht Fahrten dauern länger und zwei haben mehr Leerläufe und Halte. Bei E = X/9 steigen die inneren Halte selbst ohne zweite Sendepause von elf auf 25. Für die nächste Änderung getrennt erfassen, wie lange ein G1 auf einen freien Platz wartet, wie alt das Messfenster ist und wie lange die verbleibende Bewegung noch einen Übergang zulässt. Beide Änderungen bleiben außerhalb der Firmware.

## Warten auf Bewegungsplätze

Der [Hosttest mit der Warteschleife der Firmware](https://github.com/Nibbels/Repetier-Firmware/blob/4c47e3e48d6af6a0863afd084231fb13bf2ecf08/research/task0032-ports/solo_space_host.md) bestätigt 50.500 Aufnahmen in elf Fahrten. Bei 48 Schritten/s und vier X-Schritten je G1 dauern acht angebotene Abstände zusammen 8 ms. Viermal muss der Planer auf einen Platz warten, der zwei Bewegungen enthält. Dadurch kommen 584,59 ms hinzu.

Auf dem [kompilierten RF2000-X44](https://github.com/Nibbels/Repetier-Firmware/blob/df14551822d3e3c4fab4cdea4485c6a131b44b05/research/task0032-ports/solo_wait_admission.md) wartet der Planer in vier vollständigen Fahrten bei 286 von 1.024 G1. Der Abzug der gemessenen Wartezeit würde in 39 von 144 Fenstern die nächste Schätzung erhöhen. Bei N177 ergäbe er 6.903 Schritte/s gegenüber 4.006 auf der Leitung. Vor N238 und N239 wartet die Firmware bei 275 ms Sendepause überhaupt nicht auf einen Platz.

Das [Zählen kurzer Aufnahmeabstände](https://github.com/Nibbels/Repetier-Firmware/blob/2b6645b2aedbd1949f353424cf395a5722b63af0/research/task0032-ports/solo_burst.md) löst die 497 feststehenden Schätzungen im Hostmodell. Bei gleichmäßigem E-Anteil bleiben 1.456 Vergleichsergebnisse unverändert. Von 248 weiteren Fahrten mit vorgegebener E-Schrittzahl pro Zeile verschlechtern sich 30, davon 23 mit mehr E-Rückpulsen. Auch diese Regel bleibt außerhalb der Firmware.

## Geänderte Zwischenziele

Der [Vergleich bei gleicher Endlage](https://github.com/Nibbels/Repetier-Firmware/blob/dd5126b0d5186d5df9bee758e5f24839df8f3bb4/research/task0032-ports/solo_transitions.md) verschiebt die X-Ziele von G1 1200, 1202 und 1204 um je einen Schritt zurück. Statt vier Doppelplätzen werden im Messfenster bis G1 1209 sieben frei. Die Wartezeit lässt das Alter von 593 auf 1.037 ms steigen. Dadurch verfällt die Begrenzung, die Modellzeit für 20.000 X-Schritte sinkt von 375,18 auf 98,03 s. Bei Beginn der Extrusion ab G1 1200 verfällt die Schätzung schon bei G1 1208. Beide Übergänge gehören ab jetzt zum Nachschubvergleich.

Der [Filter für wechselnde Abstände](https://github.com/Nibbels/Repetier-Firmware/blob/409cf38a0225fb0ddddfd1967983f0c28043e99d/research/task0032-ports/solo_phase.md) verkürzt die gleichmäßige Leerfahrt von 375,18 auf 209,09 s. Bei drei verschobenen Zielen bleibt die Schätzung dafür gültig. Die Modellzeit steigt von 98,03 auf 174,24 s. Beim Wechsel zur Extrusion steigt sie von 104,33 auf 141,52 s und es kommen zwei E-Rückpulse hinzu. Die 1.456 Fahrten mit gleichbleibendem E-Verhältnis und 248 weitere mit fester E-Schrittzahl pro Zeile zeigen diese Verschlechterung nicht. Keine Übernahme.

## Getrennte Fristen

[Bei G1 5800 im Hostmodell](https://github.com/Nibbels/Repetier-Firmware/blob/a4294da46eaf979103c0a6b1c190f0dc833eb17d/research/task0032-ports/solo_supply_limits.md) bleiben bei allen drei Regeln 312 X-Schritte auf 39 Doppelplätzen. Der größte Abstand in ganzen Mikrosekunden mit positiver Eintrittsrate beträgt in der Referenz 5.481.494 µs, nach Zählen kurzer Abstände 455.103 µs und nach Vergleich wechselnder Abstände 319.588 µs. Bei der Referenz verfällt die Schätzung vor dem letzten möglichen Anschluss. Bei beiden Versuchen verfällt sie erst nach Leerstand. Am Übergang von drei auf zwei Plätze entsteht in allen Fällen ein zusätzlicher Halt, obwohl 16 X-Schritte offen sind.

Die [gemeinsame Rechnung über N238 und N239](https://github.com/Nibbels/Repetier-Firmware/blob/aacd646b19fb50121adc3c24d6bad9b930b9bb44/research/task0032-ports/solo_join_budget.md) auf dem verknüpften Programm zählt ab dem letzten Paketbyte von N238. Bei 275 ms Pause müssen unter festgehaltenen Interruptzeiten und Freigaben mindestens 11.099 eigene Takte bis zur Übernahmeprüfung von N238 und insgesamt 15.723 bis zur Übernahmeprüfung von N239 eingespart werden. Selbst vollständig kostenlose Arbeit vom jeweiligen Befehlsaufruf bis zum Eintritt in die Profilvorbereitung ließe 48 der 151 ersten Übergänge außerhalb des Zeitfensters. Die frühere Ausführung verändert ihrerseits die Zeitvorräte.

## Uhren der Bewegungsplanung

Der [isolierte AVR-Vergleich](https://github.com/Nibbels/Repetier-Firmware/blob/db640da04ab7047938e8a5a2b5f636fef51d9d1f/research/task0032-ports/solo_filter_linked.md) bestätigt die Nachschubgrenzen und den vollständigen Schätzerzustand für 25.000 Aufnahmen der fünf Langtests. Er übernimmt die Zeit und die Belegung aus dem Hostmodell. Bei [1.024 G1 mit laufenden Interrupts](https://github.com/Nibbels/Repetier-Firmware/blob/e474f753880a9ed85a7959865f3b58bce3021495/research/task0032-ports/solo_filter_clocks.md) unterscheiden sich 987 von 988 Paaren der Uhren für Planung und Eintrag. Der Abstand beträgt bis zu 8 ms. Wird nur für eine Zeile der frühe Wert übernommen, ändern sich 78 Schätzungen. Bei [fortlaufender Ersetzung](https://github.com/Nibbels/Repetier-Firmware/blob/e05cb1e20fe84a5f058f75b32031b8b002092636/research/task0032-ports/solo_stamp_chain.md) sind es 140 von 144 Fensterenden mit festgehaltenen Belegungen und Zeiten. 3.072 zusätzliche Überlaufproben bleiben nach Verschieben des Uhrursprungs gleich.

Das [lokale Programm mit gemeinsamer Uhr](https://github.com/Nibbels/Repetier-Firmware/blob/c8d51e39305759de7812462515d0b6fff536ebbc/research/task0032-ports/solo_stamp.md) verändert bei idealem Zeitgeber keine der 52.000 Aufnahmen. In allen vier vollständigen AVR-Fahrten sinkt das X-Tempo leicht und seine Streuung steigt. Bei 275 ms sinkt die Zahl der E-Rückpulse auf 19 und die längste spätere E-Wartezeit auf 39.192 Takte. Beide Halte bleiben. Die Entwicklungsfirmware behält die beiden Uhrabfragen.

## Ein Takt am Sendestart

Bei 4.350.900 Takten Pause vor N238 fährt das unveränderte RF2000-X44 im AVR-Modell durch beide Übergänge. Bei 4.350.901 Takten hält es zweimal. Das sind 62,5 ns Unterschied bei 16 MHz. Beide Pakete kommen vollständig an. Die X-Abstände von 7.222 und 7.498 Takten steigen auf jeweils 48.881. Die Bewegungswarteschlange bleibt bis zum ersten X-Schritt von N239 belegt.

Die [78 Teilfahrten auf #2995](https://github.com/Nibbels/Repetier-Firmware/blob/9613ee172b818f0e82cb4c0b085c99d086e146c6/research/task0032-ports/solo_join_clock.md) grenzen die acht Wechsel des bisherigen Rasters auf sieben Paare benachbarter Starttakte ein. In sechs Paaren liegt das Lesen des Empfangsstands einmal vor und einmal nach dem RX-Dienst. Beim Doppelhalt betrifft das das letzte Byte von N238. Im siebten Paar liegen 5.240 Takte mit einem Timer1-Aufruf einschließlich acht RX-Diensten und zwei Timer0-COMPB-Diensten zwischen den Abfragen der beiden Läufe. Der Prüfer erkennt 936 gezielte Verfälschungen. Auch die umgekehrte Wirkung kommt vor. Bei 4.346.584 Takten fällt der zweite Übergang aus, einen Takt später gelingt er. Die Pausenlänge allein erlaubt daher keine monotone Vorhersage.

Für den nächsten Vergleich die sieben Paare mitsamt der jeweiligen Vorgeschichte erneut auf dem zu prüfenden Programm ausführen. Die neuen Aufnahmen müssen die Belegung vor beiden Prüfungen, die verbleibende Zeit bis zum Schutz des Vorgängers, den Aufwand bis zur nächsten Befehlsausführung und die E-Flanken einschließen. Feste Quelladressen und die genaue Lage der Wechsel gelten nur für das geprüfte Bild.

## Beide Übergänge bis zum Druckende

Die [32 vollständigen AVR-Fahrten](https://github.com/Nibbels/Repetier-Firmware/blob/72e3676ad1a9e58b6b62e0eecd900e8f92710ba8/research/task0032-ports/solo_clock_feed.md) umfassen die sieben Startpaare und zwei Kontrollfahrten je Programm. Alle enden nach 5.734 empfangenen Bytes, 9.174 X-Schritten und 896 Netto-E-Schritten mit abgeschlossenem M400 und korrekter Positionsmeldung. Bei den 14 gezielt gewählten Startzeiten gelingen mit #2995 fünfmal beide Übergänge, sechsmal nur der erste und dreimal keiner. Halbiert man ab 32 belegten Plätzen den Zuschlag zur geschätzten Schrittrate von 1/8 auf 1/16, gelingen beide Übergänge bei allen 14 Startzeiten. Beide Prüfungen sehen jeweils sechs Plätze. Bis zur Schutzgrenze bleiben mindestens 154.648 Takte des Hauptprogramms.

Dabei sinkt das X-Tempo um 1,01 bis 1,83 %. Die Zahl der E-Rückpulse fällt von 11 bis 20 auf acht pro Auftrag. Die längste spätere Wartezeit bis zur E-Flanke verkürzt sich elfmal und steigt dreimal um bis zu 2.669 Takte. Den größten Teil der längsten Wartezeiten beansprucht jeweils das Warten auf die zweite Anforderung für den Richtungswechsel. In vier früheren Blockprofilen erzeugt der halbierte Zuschlag zusätzliche Rückpulse. Daher bleibt #2995 die Referenz. Bei der nächsten Variante beide geschützten Plätze erhalten und die Zeit bis zur zweiten Anforderung getrennt von der anschließenden Ausführung prüfen. Die sieben Startpaare und vier Blockprofile gemeinsam auswerten.

## Reihenfolge von Grundschritt und Vorhalt

Im [Blockprofil mit 52 Vorschüben](https://github.com/Nibbels/Repetier-Firmware/blob/9e2799a6ae0a585318a9208c163d5594114d3af8/research/task0032-ports/solo_block_lead.md) erzeugt der halbierte Zuschlag in vier Fällen ein zusätzliches E-Schrittpaar. In zehn anderen entfällt genau dieses Paar. Bei X-Schritt 4.899 in G1 160 entscheidet das Produkt aus Schrittrate und Faktor 152, ob der Vorhalt den neuen Grundschritt ausgleicht. In 208 isolierten Gegenproben ergibt der lokale Wert 4.311 stets 30 Rückpulse und 4.312 stets 31. Den zusätzlichen Vorwärtsschritt nimmt der Extruder in G1 161 zurück. X-Zeitpunkte, 734 Netto-E-Schritte und elf Richtungswechsel nach der ersten Ausrichtung bleiben beim isolierten Eingriff gleich. Der Hosttest verwirft 832 Verfälschungen.

In den [32 vollständigen AVR-Fahrten](https://github.com/Nibbels/Repetier-Firmware/blob/eac081dff61991e085407a1bde691d27be100504/research/task0032-ports/solo_lead_order.md) erfüllen 9.196 von 28.672 Grundbuchungen die Vergleichsbedingung. Bei einem offenen Schritt liegt der ganzzahlige Teil des nächsten Ziels genau eins unter dem Vorhalt und es bleibt ein Bruchteil. Timer0 gibt den Schritt 3.550-mal vor X und 5.540-mal nach X aus, jeweils noch vor dem Aufruf der Vorhaltberechnung. 106-mal gleicht der Vorhalt den Grundschritt aus. Alle drei Reihenfolgen sind in jeder Fahrt belegt. Der Prüfer erkennt 544 Verfälschungen.

Die AVR-Fahrten enthalten unter diesen Buchungen keine mit Vorhalt zehn und Faktor 152. Die [anschließenden Blockfahrten](#gemischte-blöcke-im-vollständigen-avr-lauf) erfassen deshalb auch die E-Flanke zwischen Grundbuchung und geschütztem Vorhaltzugriff. Aus dem Hostvergleich folgt keine neue Geschwindigkeitsgrenze.

## Vorhalt an der Rundungsgrenze

Die [unabhängige Geometrieprüfung](https://github.com/Nibbels/Repetier-Firmware/blob/d5296751fb692f56e68c2710ec0dca75d38bca3c/research/task0032-ports/solo_block_geometry.md) bestätigt für acht Vorschübe dieselben 256 absoluten Ziele, 734 E-Grundbuchungen und die Faktoren aller Zeilen. G1 160 entspricht im V2-Strom N174. Der vierte Grundschritt dieser Zeile ist die 564. Buchung des Auftrags. Sie liegt unmittelbar vor X-Schritt 4.899.

Bei der [isolierten Ausführung des verknüpften X44-Programms #2995](https://github.com/Nibbels/Repetier-Firmware/blob/b8f0d9d07df7ebb47ead12128095ac937bf67420/research/task0032-ports/solo_block_linked.md) startet der Versuch mit positivem Saldo eins, Vorhalt zehn und Faktor 152. Bei 4.311 Schritten/s entsteht ein Puls, wenn der E-Dienst vor dem Sperren läuft. Läuft er erst nach der Freigabe, sinkt der Vorhalt auf neun und der Puls entfällt. Bei 4.312 Schritten/s entsteht der Puls in beiden Reihenfolgen. 972 Platzierungen des E-Dienstes und 3.224 weitere Aufrufe prüfen die lokale Wirkung. Die Häufigkeit und der tatsächliche Zustand auf der vollständigen Fahrt hängen von den Paketzeiten und den übrigen Diensten ab.

## Gemischte Blöcke im vollständigen AVR-Lauf

In den [16 vollständigen Blockfahrten](https://github.com/Nibbels/Repetier-Firmware/blob/99fbdc745e5be3c26af291e64228605230ffbd5e/research/task0032-ports/solo_block_serial.md) mit je 5.737 Bytes folgt auf den 564. Grundschritt immer ein E-Puls vor dem gesperrten Zugriff. Bei F5880 geschieht das nach 374 Takten, die X-Flanke folgt nach 512 Takten. Die vollständigen Aufzeichnungen stimmen je Vorschub zwischen #2995 und dem halbierten Zuschlag überein. Vor der Ratenberechnung sind höchstens 31 Plätze belegt. Der Unterschied ab 32 Plätzen kommt hier nicht zum Tragen. Bei F6060 und F6120 erreicht der offene E-Saldo kurz +3. Die frühere Beobachtung bis +2 galt für die andere Geometrie.

Die [44 Fortsetzungen und zwei Langkontrollen](https://github.com/Nibbels/Repetier-Firmware/blob/99fbdc745e5be3c26af291e64228605230ffbd5e/research/task0032-ports/solo_block_gap.md) verändern die Zusatzpause vor G1 162 bei 98 mm/s Soll. Bei 265 ms entsteht ein Puls und der Vorhalt sinkt von elf auf zehn. Bei 275 ms gleicht die 564. Buchung die seit 3.963 Takten offene Gegenforderung aus. Bei 285 ms gelingt der Übergang noch, bei 290 ms hält X trotz zweier belegter Plätze, bei 320 ms läuft die Queue leer. Bei 330 und 350 ms plant die Firmware vier Anlaufplätze ein. Die 400-ms-Kontrollen enden mit je 734 Netto-E-Schritten und 19 Rückpulsen. Die Zeitpunkte sind einzelne Proben.

## Auswahl der aktiven Bewegung

Die [drei kombinierten Varianten](https://github.com/Nibbels/Repetier-Firmware/blob/a379b4c58704d6ba2d4b8453266279f80b5e2b3c/research/task0032-ports/solo_dispatch.md) nutzen die Brems- und Pausenentscheidung nur innerhalb derselben Interruptsperre erneut. Das schnellste Bild erreicht 76,897 mm/s auf der langen Fahrt mit 16,90 % der Zeit außerhalb aller Interrupts. Gegenüber dem früheren Bild mit 75,222 mm/s spart Timer1 über 10.190 X-Abstände 550.948 Takte. Für das Raster von 1.072 Takten fehlen selbst mit der bedingten Timer0-Untergrenze noch 151.097 Takte. Die reguläre Inventur lehnt beide auf `ahead` aufbauenden Bilder weiterhin ab. Das dritte Bild besteht die Inventur, verlängert aber bei unterbrochenem Nachschub die spätere E-Wartezeit um 12.451 Takte.

Die [zwei isolierten Varianten auf Basis von #2995](https://github.com/Nibbels/Repetier-Firmware/blob/e99fa199f3e0edd6ff9ea45fd224cffa6ec39647/research/task0032-ports/solo_reuse.md) bestehen beide die reguläre bedingte IRQ-Inventur. Der reine Eingriff in HAL.cpp spart im Mittel 26 Takte vor jeder X-Flanke, mit erzwungenem Einbau der Bremsabfrage insgesamt 54 Takte je Abstand. Beide Varianten erhöhen bei kurzen Zeilen die Streuung mit und ohne Sendepause. In N45 entsteht ein zusätzlicher Rückpuls. Bei unterbrochenem Nachschub entfällt dafür ein anderer in N238. Die unveränderte Summe von 20 Rückpulsen verdeckt den geänderten Verlauf. Keine Übernahme.

## Nachschub und offene E-Schritte bei verschobenen Buchungen

Die [zehn Fahrten mit geänderten ersten Pausen](https://github.com/Nibbels/Repetier-Firmware/blob/c6b89087893e6676b15d8d881c699a50549a6295/research/task0032-ports/solo_block_supply.md) erreichen 38 oder 39 Plätze vor der Planung. Bei der ersten Abweichung sind jeweils 32 Plätze belegt. Ohne die ersten beiden Zusatzpausen erzeugt der halbierte Zuschlag elf statt acht E-Rückpulse. Bei 0 und 150 ms bleibt die Rückpulszahl bei 13, die längste später erfüllte E-Anforderung steigt aber von 64.394 auf 111.077 Takte. Bei X-Zähler 3.847 erlaubt die Motorrichtung auf der Referenz den nächsten Schritt sofort. Die Variante hat die vorherige Forderung mit dem Abbau des Vorhalts zurückgenommen. Sie wartet jetzt 107.575 Takte auf eine zweite Grundbuchung.

Bei den jeweils längsten später erfüllten Anforderungen der 28 vollständigen Blockfahrten entfallen 94,88 bis 98,41 % auf die zweite Buchung. Im längsten Fall liegen zwischen N66 und N68 bei F7260 genau 195.639 Takte. N67 enthält sieben X-Schritte ohne E-Grundbuchung. Nach der zweiten Buchung folgen 344 Takte bis DIR und 2.809 bis STEP. Beide Timer0-A-Aufrufe beginnen zum geplanten Zeitpunkt.

Die [Zeitrechnung mit verschobenen Buchungen](https://github.com/Nibbels/Repetier-Firmware/blob/075f715d8420e04ea79001ee1b4bb458fbc10844/research/task0032-ports/solo_block_jitter.md) umfasst dieselben 28 Folgen. Sie hält Reihenfolge und Eingangsprodukte fest und berechnet den Vorhalt für jeden möglichen Saldo neu. Unter den bedingten Dienstfristen bleibt der Saldo auch bei ±640 Takten je Buchung zwischen −2 und +4. Bei F5880 auf #2995 sind es bis zur Flanke oder Rücknahme höchstens 135.231 Takte, über alle Vorschübe und beide Programme 216.504. Die Entleerung benötigt ab Eintritt höchstens 25.196 Takte. Eine unabhängige Gegenrechnung prüft 3.159 kurze Zeitfolgen mit 130.707 Zustandsvergleichen. Der tatsächliche Versatz sowie die Rückwirkung auf Raten, Buchungsreihenfolge und Nachschub bleiben offen.

## Vorhalt bei veränderlichen Raten und Intervallen

Die [Rekonstruktion der Raten](https://github.com/Nibbels/Repetier-Firmware/blob/96373eff8ea477998677a35ada72904df73ab104/research/task0032-ports/solo_block_envelope.md) trifft 179.006 Aufrufe in den 28 vollständigen Blockfahrten. Sie verwendet die veröffentlichten Obergrenzen und die Lage der Leerläufe. Von 171.808 inneren Stellen lassen sich 618 mit den ganzzahligen Randraten und den benachbarten Beschleunigungsgrenzen nur bis auf einen Schritt pro Sekunde bestimmen. Keine dieser Alternativen ändert die Rundung des Vorhalts. Die Rekonstruktion hat im Rückblick alle Obergrenzen zur Verfügung. Beim laufenden Planer hängen Änderungen zusätzlich von den noch erreichbaren Plätzen ab.

Die [Rechnung mit variablen Intervallen und Raten](https://github.com/Nibbels/Repetier-Firmware/blob/0858d636129eb01a72b1172509c5084c8df00e55/research/task0032-ports/solo_block_intervals.md) prüft alle 199.558 Ereignisse einzeln gegen die bisherigen Folgen. Die 26 durchgehenden Fahrten haben dieselbe Reihenfolge aus 734 Grundbuchungen und 6.393 Vorhaltaufrufen. Dürfen die Intervalle und quadrierten Raten zwischen ihren jeweiligen Extremwerten wechseln, ergibt sich bei höchstens 457.140 Änderung des Quadrats pro X-Schritt eine äußere Grenze von −5 bis +12 offenen Schritten. Ohne diese Kopplung sind es −11 bis +14. Die Modellgrenzen erlauben Wechsel, die eine einzelne Fahrt möglicherweise nie ausführt. Eine allgemeine Zusage für den tatsächlichen Nachschub folgt daraus nicht.

## Timer0 und ADC im gleichmäßigen X-Takt

Die [beiden Versuche ohne früheren X-Vergleich](https://github.com/Nibbels/Repetier-Firmware/blob/7c60f879b441f654e2a42df75eab5b940186f68c/research/task0032-ports/solo_level.md) sparen über 10.190 X-Abstände 264.940 und 550.260 Takte Eigenzeit von Timer1 gegenüber `level`. Auf der langen Fahrt mit Extrusion steigt das Tempo von 61,232 auf 62,216 bzw. 62,893 mm/s. Die vier zusätzlichen E-Rückpulse mit Sendepause in N239 fallen bei beiden Varianten mit der späteren Veröffentlichung von N240 zusammen. Bei `levelinline` kommt ein Rückpuls in N44 hinzu. Beide scheitern an der unveränderten IRQ-Inventur. Keine Übernahme.

Die [gemeinsame Rechnung für X, E und Timer0](https://github.com/Nibbels/Repetier-Firmware/blob/7c60f879b441f654e2a42df75eab5b940186f68c/research/task0032-ports/solo_steady_timer0.md) bindet fünf AVR-Bilder. Auf der Geraden ergeben sich unter den dort genannten Voraussetzungen 749 positive E-Pulse und mindestens 748 Abschaltaufrufe. Zwischen einem Timer0-B-Flag und dem Ende seines Dienstes liegt höchstens eine X-Flanke. Eine wegen noch laufender Wandlung fehlende ADC-Probe erfordert bei ihrem Vorgänger mindestens 385 Takte zusätzlich zu zwei X-Perioden. Die erste Probe bleibt frei. Bei genau 10.190 × 1.072 Takten müssen mindestens 2.664 von 2.665 vollständigen B-Diensten einen Wert erhalten.

Timer0 beansprucht damit mindestens 1.146.528 Takte. Für Timer1 verbleiben höchstens 9.777.152 Takte vor UART und Hauptprogramm. Bei unveränderter Timer1-Eigenzeit fehlen selbst `levelinline` noch 33.960 Takte. Für längere Zeiträume können mehr Proben ausfallen. Die Suche über die Wechselpunkte beider Zähler liefert für diese Variante eine früheste Dauer von 10.957.424 Takten, entsprechend höchstens 97,647 mm/s. Das ist eine bedingte rechnerische Obergrenze für diese Arbeit. Die bekannte Ablehnung des Programms bleibt bestehen.

## Acht Wechsel im gemischten Profil bis M400

Die [drei Fenster bei N176](https://github.com/Nibbels/Repetier-Firmware/blob/f05b45144ff4afb77b78dbe1674f795b7d9a750a/research/task0032-ports/solo_block_phase.md) umfassen je 640 aufeinanderfolgende Startzeiten und insgesamt 24 weitere Suchpunkte. Nach einer Grundpause von 285 ms hält X bei den ersten 80 Starts, fährt bei den nächsten 240 durch und hält bei den letzten 320 erneut. Die Belegung bei der Planung und bei der ersten Prüfung beträgt immer drei. Die [zweite Prüfung](https://github.com/Nibbels/Repetier-Firmware/blob/f05b45144ff4afb77b78dbe1674f795b7d9a750a/research/task0032-ports/solo_block_visibility.md) entscheidet, ob N176 noch rechtzeitig verbunden wird. Die beiden anderen Fenster betreffen die Nachschubschätzung und die Verrechnung der 564. E-Grundbuchung.

Der [vollständige Abgleich](https://github.com/Nibbels/Repetier-Firmware/blob/662cbf22ea412860d90714199146adb673e19f57/research/task0032-ports/solo_block_finish.md) verfolgt beide Seiten aller acht Wechsel bis M400, M114 und zum Abschalten des Extruderziels. Bei den zwei Halten wächst der X-Abstand nach Schritt 4.937 von 24.473 auf 49.269 bzw. 49.602 Takte. Die Gesamtfahrt endet dabei 36.089 bzw. 33.523 Takte früher. Es entstehen 19 statt 17 E-Rückpulse. Die spätere E-Wartezeit erreicht ihr Maximum von 196.003 Takten ausgerechnet bei einem durchgehenden Übergang. Davon entfallen 192.692 auf das Warten auf die zweite Grundbuchung.

In allen 16 Fahrten stimmen 5.737 Eingangsbytes, 6.392 X-Schritte und 734 Netto-E-Schritte. Die Queue bleibt bis zum regulären Ende belegt. Für alle 102.290 Vorhaltaufrufe stimmen die aus der begrenzten Vorschau berechneten Raten. Die 400 Gegenproben zu den Vollfahrten werden verworfen. Grenzen für andere Pausen folgen daraus noch nicht.

## Folgerung für den Abschluss

Der bisherige einzelne Schritt bleibt die Referenz. Die kürzere Rechnung reicht für das untersuchte 98-mm/s-Profil nicht aus. Vor der Übernahme einer geänderten Taktung muss der Vergleich auch die unterbrochene Folge, die E-Wartezeit und den verbleibenden Anteil des Hauptprogramms einschließen. [H1 bis H4](Task0032.md#h-completion-gate--all-open-until-exact-image-closure) bleiben offen. Es fehlen eine tragfähige Ausführungs- und Nachschubregel, der allgemeine gemeinsame Zeitnachweis, die unabhängige Prüfung des endgültigen Builds und der kombinierte Abschluss mit [Task0039](Task0039.md).
