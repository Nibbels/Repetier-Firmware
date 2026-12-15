# Task0032 · Schrittdauer am Segmentende und RX unter Last

**Getrennter Versuch nach [PR #282](Task0032-rx-thermal-gap.md).** Alle Angaben hier stammen aus lokalen nativen AVR-Programmen und begrenzten Simulationen. Keine Integration, Hardwareprüfung oder Freigabe. Kann die Warteschlange die bereits veröffentlichte Schrittdauer häufiger unverändert verwenden und so die mit wechselnden Temperaturen noch offene Empfangslücke schließen?

## Gültigkeit der Wiederverwendung

Im [Versuch](https://github.com/Nibbels/Repetier-Firmware/commit/68fde8ccd716957025641003f1cb764255a7bd99) gelten weiter alle bisherigen Bedingungen für eine konstante Periode. Die Skalierung bleibt gleich, beide bisherigen Wurzeln treffen die gewünschte positive Rate, die Energie ist exakt deren Quadrat und es liegt kein Bremsauftrag vor. Aktivierung und erneutes Scharfstellen entwerten den gespeicherten Skalierungswert.

Innerhalb des Bremshorizonts kommt nur ein Fall hinzu. Sind Eingangs- und Zielenergie gleich und höchstens so groß wie die reservierte Austrittsenergie, so liefert die vorhandene erste Verzweigung von `queuedNextBoundary` das Ziel auch beim letzten Schritt. Der Zuwachs ist nicht negativ und seine Summe passt im zugelassenen Bereich in 32 Bit. Beide Wurzeln sowie der aufgerundete Quotient bleiben gleich. Die vorherige Dauer darf deshalb stehen bleiben. Anker, tatsächliche Laufzeit, Vergleichsregister und Schutzabstand werden für jeden Schritt neu bestimmt.

Die [Grenztests](https://github.com/Nibbels/Repetier-Firmware/commit/452be9ffa5611d3cce5f35dc5b8c0bc310b0659c) unterscheiden einen Austritt von 1.000 und 999 bei einem Ziel von 1.000 Schritten/s. Sie prüfen 11 feste Slots mit 19 Wartezyklen, drei vollständige 448er-Ketten, 18 Gegenproben, 7.168 heterogene Slots, die Gitterfälle und 15.092 Folgen im Zeitfenstermodell. Die Rechenobergrenze bleibt vorsichtig und belastet das Ende weiter mit Neuberechnungen. Die Kosten der geänderten Verzweigung sind an den neuen Programmen zu qualifizieren.

## Lokale Messungen am RF2000

Referenz ist die Firmware von [a1e592e7](https://github.com/Nibbels/Repetier-Firmware/commit/a1e592e731444e92471f03e789d60582bb7eda89). Die beiden ELF-Prüfsummen stehen im [Prüfer für die Perioden](https://github.com/Nibbels/Repetier-Firmware/blob/b6c81a2ed9c4ffb625d83f5d3231e75a5bbc73e9/tools/task0032/g1_cruise_cache.py). Die Vergleiche verwenden 0, 640, 4.096 und 16.000 Takte Startversatz. Der Kommentarstrom nach sechs binären G1 liefert 20.000 Bytes/s. Das angegebene Tempo ist die Vorgabe.

| Fall | Referenz | Mit Wiederverwendung |
|---|---:|---:|
| 60 mm/s ohne Advance, fest, größter Rückstand je Start in Bytes | 123 / 120 / 122 / 121 | 106 / 98 / 117 / 85 |
| 60 mm/s ohne Advance, veränderlich, größter Rückstand je Start in Bytes | 128 / 128 / 128 / 128 | 107 / 112 / 104 / 106 |
| 44 mm/s mit Advance, veränderlich, größter Rückstand je Start in Bytes | 121 / 123 / 121 / 125 | 98 / 98 / 96 / 97 |
| 60 mm/s mit Advance, fest, angebotene Kommentarbytes bis zum ersten Verlust | 7.721–7.797 | 9.156–9.174 |

**Gegenfälle.** Bei 75 mm/s mit und ohne Advance laufen sämtliche acht Phasen beider Stände über. Der erste Verlust tritt viermal früher auf. Mit Advance ohne Startversatz trifft es schon das 355. statt des 398. Kommentarbytes. Alle Fälle mit 42 und 44 mm/s mit Advance bleiben erfolgreich. Eine unbeschränkte Datenrate ist daraus nicht ableitbar.

Bei 60 ohne Advance und ohne Versatz beanspruchen die 3.066 internen Timer1-Intervalle des festen Laufs zusammen 4.226.482 → 3.984.813 eigene Takte ohne verschachtelte Interrupts. 914 zusätzliche Intervalle der Referenz sind für die Abkürzung geeignet. Im geänderten Programm wird sie 910-mal genutzt. Die tatsächlichen Skalierungszeitpunkte hängen vom Ablauf ab. Pro Lauf rechnet der Prüfer die Energie und Dauer mit der jeweils beobachteten Skalierung nach. Er verlangt für jeden internen Schritt die passende Veröffentlichung, den korrekten Registerwert und die passende nächste Vergleichszeit. Er erkennt die absichtlich vertauschte Regel in allen 51 abgeschlossenen Läufen. Die 28 abgebrochenen Mitschnitte liefern keinen Nachweis über eine vollständige Bahn.

- Referenz mit 16 vollständigen von 32 Mitschnitten, 49.056 interne Schritte.
- Versuch mit 35 vollständigen von 47 Mitschnitten, 102.074 interne Schritte. Davon 18.789 zusätzliche Wiederverwendungen, 1.900 mit gesetzter Skalierung und 225 unmittelbar vor der Segmentgrenze.
- Der Versuch enthält zusätzlich zwölf Startphasen bei 150 mit Advance, eine ohne Advance und zwei kurze G1-Folgen. Gegenüber dem integrierten Stand aus [#281](Task0032-rx-calibration.md) steigt die mittlere X-Rate bei 150 mit Advance je nach Phase um 3,32 bis 3,45 Prozent. Alle zwölf schließen mit 3.072 X- und netto 384 E-Schritten ab.

Die absolute Belegung des RF2000 beträgt 253.394 Bytes Flash und 5.594 Bytes statisches SRAM. Der Versuch kostet hier 42 zusätzliche Flashbytes. Der Prüfstand vergleicht interne Schritte im Normalbetrieb. Aktivierung, Segmentübergänge, lange Wartezeiten und Abbruchpfade erfordern eigene Nachweise.

## Kombinierter Versuch mit kürzerem Leser

Der [erste Leser](https://github.com/Nibbels/Repetier-Firmware/commit/c58fbe9b247a2b637949644d745360f2dff6637d) reicht den Rückgabewert des Empfangsrings als `int` durch die HAL. So kann der Leser nach dem ersten Byte auf den zweiten Verfügbarkeitstest verzichten. Ein leeres Ergebnis beendet die Schleife vor jeder Änderung am Präfix oder Teilbefehl. Die [Gegenproben](https://github.com/Nibbels/Repetier-Firmware/commit/ea2dbb1b7721fa6a842427a05e72e6c43c72f71e) unterscheiden an jeder Ringposition das echte Datenbyte 255 von −1 und verwerfen beide absichtlichen Verwechslungen. Die simulierte Leitung beliefert auch einen Leseversuch direkt. Die Zwischenversion spart 14 Flashbytes, verliert bei 75 aber weiter in vier von acht Fällen früher als die Firmware von #282.

Die [zweite Variante](https://github.com/Nibbels/Repetier-Firmware/commit/9ee9213ff4e3e0a903adba0734daa86061247b87) liest die Position des einzigen Verbrauchers einmal und prüft den veröffentlichten Kopf vor dem Byte. Die Speicherbarrieren vor dem Lesen und vor der Freigabe bleiben unverändert. Eine reine Kommentarzeile kann am Ende direkt in den leeren Zustand zurückkehren. Bei vorangehendem Befehl bleibt der vollständige Framer zuständig. NUL, CR und LF bleiben gültige Abschlüsse. Der [geprüfte Quellstand](https://github.com/Nibbels/Repetier-Firmware/commit/4d7d5ed3fb164da4f5f812dee1a67e6f45ac71ac) enthält auch die erneute Bindung der Quellen. Der erste lokale Build wurde wegen einer gleichzeitigen Änderung am Prüfskript verworfen. Die Messungen verwenden den sauberen Neubau im separaten Checkout.

| RF2000, zweiter Leser mit Timer1 | 0 | 640 | 4.096 | 16.000 |
|---|---:|---:|---:|---:|
| 60 ohne Advance, fester Eingang | 82 | 83 | 85 | 83 |
| 60 ohne Advance, veränderlich | 105 | 102 | 104 | 103 |
| 60 mit Advance, fester Eingang | 115 | 105 | 128 | 119 |
| 60 mit Advance, veränderlich | 127 | 128 | 128 | 116 |

Die Spalten bezeichnen den Startversatz in Takten. In jeder Zelle steht der höchste beobachtete Rückstand in Bytes. 128 markiert den Verlust. Bei 75 erreichen ohne Advance 512 / 507 / 517 / 538 und mit Advance 404 / 446 / 450 / 399 angebotene Kommentarbytes den jeweiligen ersten Verlust. Gegen die Referenz aus #282 verlieren sechs Phasen später und eine am selben Byte. Bei 4.096 Takten ohne Advance fällt der Wert von 531 auf 517. Kein Lauf mit 75 wird als erfolgreich gewertet.

In der [zweiten Auswertung](https://github.com/Nibbels/Repetier-Firmware/blob/921770916156953479d39804635a63db3cd412ef/tools/task0032/g1_cruise_cache.py) bestehen 40 von 51 Läufen der Variante einschließlich vier zusätzlicher Rampen mit Advance bei 60. Die 117.404 internen Schritte enthalten 23.342 zusätzliche Wiederverwendungen. Die Zeit- und Registerprüfungen sowie die Gegenprobe mit vertauschter Regel bestehen. Der RF2000 benötigt 253.384 Bytes Flash und 5.594 Bytes statisches SRAM. Gegen die integrierte Firmware aus #281 steigt die X-Rate im mittleren Abschnitt bei 150 mit Advance in allen zwölf Starts um 3,36 bis 3,44 Prozent. Der Test nach der Temperaturregelung prüft zusätzlich 832 Belegungsfälle, der Test vor der Regelung 28 Grenzfälle.

**Zwischenstand vor dem nächsten Versuch.** Die neue Variante ist ein eigener Entwicklungsstand. Vorrang hat der Verlust mit 4.096 Takten Startversatz bei 60 mit Advance. Auch die zusätzlichen wechselnden Eingänge und die frühere Verlustposition bei 75 müssen überprüfbar bleiben. Fristen, Aufnahmegrenzen, Druckschritte und Fehlerreaktion sind am exakten neuen Testmerge auf allen vier Boards neu zu prüfen.

## Kapazität nach einem unvollständigen Befehl

Ein [Versuch mit erzwungener Einbettung](https://github.com/Nibbels/Repetier-Firmware/commit/f3876d6cd6d453c1210c17b25cccd436619e0f83) verbraucht auf RF2000 253.532 Flashbytes und verliert bei 60 mit Advance wieder in allen vier Startphasen. Dieser Stand wird verworfen.

Die [nächste Variante](https://github.com/Nibbels/Repetier-Firmware/commit/759afc85bd7b831462b91da73e4c3c9707277b64) prüft die Kapazität vor Eintritt und nach der einzigen Operation, die das Befehlsfeld vergrößern kann. Nach einer angeforderten Wiederholung muss der Leser auch dann anhalten, wenn das Feld immer noch voll ist. Der [zusätzliche Test](https://github.com/Nibbels/Repetier-Firmware/commit/5ce02a9cc380466653d0ed5d7ad30652d8591b98) setzt an allen 128 Ringpositionen ein Folgebyte und verwirft die absichtlich fehlende Sperre. Die Prüfungen für 255, das leere Ergebnis, den Leseumfang, die Verlustmarkierung und die 832 und 28 Fälle rund um den Temperaturdienst bestehen erneut.

| RF2000, maximale Tiefe in Bytes | 0 | 640 | 4.096 | 16.000 |
|---|---:|---:|---:|---:|
| 42 mit Advance, fest | 78 | 77 | 77 | 77 |
| 44 mit Advance, fest | 78 | 76 | 78 | 78 |
| 44 mit Advance, veränderlich | 98 | 98 | 97 | 98 |
| 60 ohne Advance, fest | 82 | 84 | 83 | 84 |
| 60 ohne Advance, veränderlich | 107 | 102 | 103 | 105 |
| 60 mit Advance, fest | 114 | 113 | 114 | 91 |
| 60 mit Advance, veränderlich | 127 | 119 | 116 | 127 |

Alle 28 Folgen werden vollständig empfangen. Bei 60 mit Advance und veränderlichem ADC bleiben zweimal null freie Ringplätze. Die vier ursprünglichen Versätze reichen damit zur Beurteilung der Reserve nicht aus.

Bei 75 ohne Advance verschiebt sich der erste Verlust von 512 / 491 / 531 / 512 auf 568 / 559 / 542 / 551 angebotene Kommentarbytes. Mit Advance sind es 398 / 408 / 404 / 398 gegenüber 449 / 419 / 430 / 480. Alle acht Verluste treten später ein, alle acht bleiben Verluste. Die Werte gelten für den festen Eingang.

## Speicher der lokalen Neubauten

Gegenüber dem Prüfstand von #282 wächst das Programm auf allen vier Boards um je 16 Bytes. Die statische SRAM-Belegung bleibt unverändert. Die Messungen der zusätzlichen Phasen verwenden den ersten nativen RF2000-Bau mit ELF-SHA-256 `65e75f1159fe198d39624f980b0a38721f904102b67112144a54fd98abbd2152`. Nach der anschließenden Teständerung und Neubindung der Quellen stimmen auf RF2000 das komplette HEX und EEP überein. Die beiden ELF-Dateien unterscheiden sich in den Debugdaten. Nach Entfernen der Debugdaten sind sie bytegleich mit SHA-256 `a38f09ae1e263576d7aefd6af65891a3505c8091fb556e92a03422d8941f6b0d`.

| Board | Flash in Bytes | Projektreserve | Statisches SRAM |
|---|---:|---:|---:|
| RF1000 | 246.422 | 7.274 | 5.460 |
| RF2000 | 253.368 | 328 | 5.594 |
| RF2000v2 | 253.328 | 368 | 5.614 |
| X44 | 248.292 | 5.404 | 5.460 |

## Bewegung im lokalen Vergleich

Die [zusätzliche Auswertung](https://github.com/Nibbels/Repetier-Firmware/blob/a7a6eba47d316bdfb92fcbc44e0a17e637a8d321/tools/task0032/g1_cruise_cache.py) prüft 51 Aufnahmen. Die acht Überläufe bei 75 sind ausgeschlossen. Die 43 vollständigen Aufnahmen enthalten 126.602 innere Schritte. Bei 26.072 Schritten greift die zusätzliche Wiederverwendung, davon 2.380 mit Skalierung und 265 vor dem letzten Schritt. Die vertauschte Regel wird in allen 43 Aufnahmen erkannt. Die Prüfung umfasst die jeweiligen inneren Übergänge und die vom Timer veröffentlichten Registerwerte. Aktivierungen, Abbrüche und lange Warteketten brauchen weiterhin eigene Nachweise.

Bei 150 mm/s Solltempo mit Advance schafft RF2000 in allen zwölf Starts 3.072 X-Schritte, netto 384 E-Schritte und sieben Rückpulse ohne Zwischenstopp. Die X-Rate im mittleren Abschnitt steigt gegenüber dem Testmerge von #282 um 3,35 bis 3,52 Prozent auf 8.077 bis 8.087 Schritte/s. Die kleinste Fortschrittsreserve beträgt 59,967 ms, die kleinste verbleibende Heizfreigabe 4.830 Ticks. Die längste gemessene Dauer des Temperaturdienstes einschließlich Unterbrechungen steigt von 35,021 auf 35,369 ms.

Die lokale Interruptanalyse der vier Neubauten meldet für Timer1 jeweils 103 Bytes bedingte Stackgrenze einschließlich Rücksprungadresse. Die betrachteten azyklischen Pfade mit gesperrten Interrupts bleiben bei 2.160 / 2.166 / 2.166 / 2.141 Takten. Die Analyse weist weiterhin 116 unaufgelöste Fälle für die Eigenzeit pro Board aus. Die berechneten RX- und UDRE-Werte liegen bei 83 und 84 Takten. Die reguläre CI und der Vergleich der gelinkten Endprogramme bleiben erforderlich.

## Besetzung des letzten Ringplatzes

Der [gesicherte Entwicklungszweig](https://github.com/Nibbels/Repetier-Firmware/tree/5ce02a9cc380466653d0ed5d7ad30652d8591b98) ist aus dem Head von #282 abgeleitet. Für RF2000 mit Advance, 60 mm/s Solltempo und veränderlichem ADC ergänzt der [Phasenprüfer](https://github.com/Nibbels/Repetier-Firmware/blob/19fae27e280ab99129a0657eeba9ffb22d3a49c2/tools/task0032/g1_rx_phase_edges.py) die vier ursprünglichen Startzeitpunkte um 16 weitere. Diese 16 Aufnahmen enthalten 49.056 innere Schritte mit 14.560 zusätzlichen Wiederverwendungen, davon 755 bei gesetzter Skalierung und 80 vor dem letzten Schritt. Alle 16 Gegenproben mit vertauschter Regel werden erkannt.

| Startversatz in Takten | Höchster Rückstand in Bytes |
|---|---:|
| 0 / 1 / 80 / 160 / 320 | 127 / 127 / 127 / 127 / 118 |
| 480 / 640 / 800 / 1.280 / 2.048 | 118 / 119 / 116 / 118 / 115 |
| 4.096 / 4.800 / 8.000 / 12.000 / 15.360 | 116 / 120 / 119 / 115 / 116 |
| 15.920 / 16.000 / 16.080 / 16.640 / 32.000 | 120 / 127 / 124 / 127 / 115 |

Alle 20 Läufe empfangen und verbrauchen jeweils 10.108 Bytes. In sechs Läufen erreicht der Rückstand genau einmal die gesamte nutzbare Ringkapazität. Die [Prüfung des letzten Platzes](https://github.com/Nibbels/Repetier-Firmware/blob/efa38704a1e24d053c6ca549f3d8bcae95956ad4/tools/task0032/g1_rx_last_slot.py) ordnet für jedes Byte den Leseabschluss des UART-Datenregisters dem gelesenen Byte und der Freigabe seiner Ringposition zu. Sie verwirft sechs absichtlich verspätete Freigaben. Der Vergleich erhält zuerst die vier Standardphasen, danach die 16 zusätzlichen Verläufe.

Bei 0 / 1 / 80 / 160 / 16.640 Takten erfolgt die nächste Freigabe 207 Takte nach Eintritt in den vollen Zustand. Es verbleiben 364 Takte bis zum nächsten vollständig eingetroffenen Zeichen und 583 bis zum nächsten UART-Leseabschluss. Bei 16.000 Takten betragen die Abstände 225, 382 und 415 Takte. Das kleinste beobachtete Intervall zwischen Freigabe und folgendem UART-Leseabschluss ist damit 25,94 µs. Diese Abstände sind phasenabhängig und erlauben keine pauschale Zusatzverzögerung.

In allen sechs kritischen Fenstern treffen ab der letzten Leerung 254 Bytes ein und es werden 127 freigegeben. Der Temperaturdienst läuft in keinem dieser Fenster. Der DMS-Dienst belegt dort 4.219 oder 4.276 Vordergrundtakte. Bei Versatz 16.080 treffen 251 Bytes ein, 127 werden freigegeben und der Rückstand erreicht 124. Die übrigen 13 Höchststände fallen in Fenster mit Temperaturdienst. Ein nächster Versuch sollte den Abstand zwischen zwei RX-Besuchen bei fälliger DMS-Messung untersuchen. Alter und Takt der Messungen, Notfallvorrang und die Heizüberwachung sind beizubehalten.

**Noch offen.** Die Messungen dieses Dokuments betreffen den lokalen Versuch. Die CI auf dem neuen Testmerge, der Abgleich aller vier Boards und neue Vergleiche unter Last, bei Abschaltung, mit Fehlern und mit unterschiedlichen Extrusionsanteilen stehen aus. Alle noch offenen Nachweise aus [#282](Task0032-rx-gap-proof.md) bleiben bestehen.
