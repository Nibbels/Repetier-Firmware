# Task0032/0039 · Schritttakt und Nachschub auf RF2000-X44

**Stand 27.12.2026 · Die Entwicklungsfirmware bleibt unverändert.** Für weitere Vergleiche bleibt der einzelne physische Schritt die Referenz. Die vereinfachte XY-Rechnung spart messbar Prozessorzeit. Ein früherer Termin hilft bei langen Geraden, kostet auf kurzen Linien aber Zeit und Laufruhe. Mehrere Schritte im selben Aufruf erhöhen hier die Belastung von Timer1. Drei lokale Versuchsfahrten enden mit einer thermischen Fehlermeldung. Der Druckertest bleibt zurückgestellt.

Referenz ist [Arduino #2995 mit der M400-Korrektur](Task0032-m400.md). Die verglichenen Builddateien von #2996 sind identisch. Alle Versuche verwenden den simulierten RF2000-X44 mit einem Hotend, Vulcano, X44 Auto, gültigem BedMesh und synthetischer Temperatur. Die Geschwindigkeiten beziehen sich auf X. F5880 ist der angeforderte Vergleichswert von 98 mm/s. Die Ergebnisse sind keine Freigabe einer Geschwindigkeit oder eines Geräts.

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

Bei der Variante ohne Vorlauf fällt mit 275 ms Sendepause das Minimum der Pufferbelegung von zwei Einträgen auf einen. Auch ohne Pause schwankt das Tempo auf kurzen Linien stärker. Der reguläre IRQ-Prüfer erwartet am Y-Einstieg noch die alte Befehlsfolge. Eine getrennte Prüfung ordnet beide neuen Zweige zu und lässt alle Pfade im Graphen. Die schnellere Rechnung bleibt ein Kandidat. Eine Übernahme erfordert die reguläre Prüfung und eine Bewertung unter wechselndem Nachschub.

## Folgerung für den Abschluss

Der nächste Entwurf muss die Rechenarbeit pro X-Schritt im Timer1-Pfad senken und die Auswirkung auch auf kurzen Linien prüfen. Die Fristen und die regulären Prüfer bleiben unverändert. [H1 bis H4](Task0032.md#h-completion-gate--all-open-until-exact-image-closure) bleiben offen. Vor einer Übernahme fehlen eine tragfähige Ausführungs- und Nachschubregel, der gemeinsame Zeitnachweis, die unabhängige Prüfung des endgültigen Builds und der kombinierte Abschluss mit [Task0039](Task0039.md).
