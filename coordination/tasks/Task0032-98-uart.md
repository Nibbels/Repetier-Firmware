# Task0032 · UART unter Heizlast und Übergaben am Extruder

Stand 26. Dezember 2026. **Im engsten neuen Paket bleiben bei X19 On 42 Takte, bei X44 Auto 57 Takte.** Das sind 2,625 bzw. 3,5625 µs im AVR-Modell. Die kleinsten Abstände liegen jeweils beim ersten Byte. In beiden Fällen läuft beim Eintreffen des zweiten Bytes noch die ADC-Veröffentlichung mit Tastenabfrage im PWM-Dienst. Die folgende Rechnung deckt bestimmte Reihenfolgen ab. Die allgemeine Zeitgarantie für den Druckbetrieb bleibt offen.

## Zwei weitere Paketfenster

Gemeinsames Einzelprofil RF2000-X44, X45 Auto, Heizkanal 0 mit Anforderung 255, 16 MHz, 250.000 Baud, Binary V2 mit 127 Byte Kredit und 22 Byte pro Befehl. F5880 ist der [angeforderte Prüfpunkt von 98 mm/s](Task0032-98-refill.md). Die kurze Fahrt erreicht diesen Wert nicht. Ein Byte beansprucht 640 Takte. Der Empfänger meldet es im Modell 616 Takte nach Beginn des Rahmens. Die Prüfung verlangt den ersten UDR-Zugriff **vor** der übernächsten Fertigmeldung. Bei einem bereits wartenden Byte bleiben ab der zweiten Meldung weniger als 640 Takte. Gleichstand verfehlt die Lesefrist.

Ausgehend vom [Lauf mit früher Entleerung](Task0032-98-refill.md#vollständige-folgen) beginnt jeder Versuch mit leerem RX-Puffer. Nur die Sendezeit ändert sich. Die Paketnummern beginnen bei null.

| Port | Situation vor dem neuen Empfang | Frühester getesteter Start | Alter bei UDR in Phase 0 | Phasen mit höchstens 100 Takten Abstand |
|---|---|---:|---:|---:|
| X19 On | 256 Befehle bestätigt, Queue zuvor einmal leer, Zusatzpaket 256 mit N271, 22 Byte belastet | 43.253.042 | 1.238 | 59 |
| X44 Auto | Paket 223 von Takt 29.008.001 vorgezogen, ältere Bestätigung noch unterwegs, 110 Byte belastet | 24.902.919 | 1.223 | 44 |

Für beide Fenster wurden alle 640 Startlagen bis zum letzten UDR-Zugriff separat durchlaufen. Alle **28.160** Zugriffe lieferten die erwarteten Bytewerte mit gültigem Status innerhalb der Frist. Die geringsten Abstände bei Byte 1 waren 513 / 558 Takte, über die Bytes 2 bis 21 waren es 677 / 602 Takte. Das Ende dieser Teilversuche liegt vor der weiteren Verarbeitung des Pakets. Die beiden Fenster stammen aus verschiedenen Zeitabschnitten und erlauben keinen Geschwindigkeitsvergleich der Ports.

Vier weitere Läufe gingen jeweils über alle 256 Befehle einschließlich Ausführung. Beim ursprünglichen Paket 214 / 222 mit 316 Takten Versatz blieb der geringste Abstand bei 61 / 59 Takten. Die Zusatzpause gilt erst für das bereits belastete Folgepaket. In allen vier Fällen blieb der Übergang in Bewegung.

| Port | Fall | Pause in Takten | PWM-Aufruf beim Folgepaket | Maskierte Takte am Anfang | Alter des ersten Bytes bei UDR |
|---|---|---:|---:|---:|---:|
| X19 | ADC und Tasten | 2.405.746 | 6.400 | 212 | 889 |
| X44 | ADC und Tasten | 1.998.972 | 6.496 | 50 | 884 |
| X19 | Lange Sperre | 267.615 | 5.878 | 365 | 664 |
| X44 | Lange Sperre | 1.044.487 | 6.263 | 208 | 507 |

## Welche PWM-Arbeit anfällt

Die beheizte Versuchsanordnung setzt den Heizungszähler auf **204**. Beim n-ten Dienst zählt für die Rahmengrenze der alte Wert `(204 + 2·(n−1)) mod 256`, für die Tastenabfrage Bit 2 des neuen Werts. Bei den beobachteten Veröffentlichungen jedes 32. Aufrufs ist dieses Bit gesetzt. Mit Startwert null käme man irrtümlich auf die reine ADC-Maske 4. Die beiden relevanten Stellen im Einzelprofil liegen bei `0x126f6` und `0x1273e`. Die Tastenabfrage hebt die Maske auf 12. Der Prüfer vergleicht sowohl die tatsächlichen Programmadressen als auch die gezählten Aufrufe.

Für die folgenden Grenzen gelten die fehlerfreien Pfade des [bisherigen Nachweises](Task0032-98-refill.md#welche-fälle-abgedeckt-sind), ohne Heizrahmen, Kompensationsereignis oder Timer3-Synchronisierung. Die engeren Tastenfälle verlangen elf losgelassene Tasten, unveränderte leere Auswahl, kein Bremsen oder Stoppen einer Direktbewegung, X24 aus und durchgehend freies TOV3 einschließlich der Wiederholungsabfrage. X24 ist unabhängig von der Wahl X19 oder X44. ADC-Rohwert und Kanal sind in dieser Rechnung frei.

| Obergrenze im Einzelprofil, einschließlich Eintritt und Rückkehr | Ohne Tick | Temperatur | Scan | Beide |
|---|---:|---:|---:|---:|
| Nur ADC, Maske 4 | 554 | 564 | 560 | 570 |
| ADC mit stabilen Tasten, Maske 12 | 572 | 582 | 578 | 588 |
| Zusätzlich alle gespeicherten Heizwerte ungleich dem alten PWM-Zähler | 566 | 576 | 572 | 582 |

Die dritte Zeile prüft die tatsächlich übernommenen Vergleichswerte von Hotend und Bett. Alle sechs beobachteten Aufrufe mit Maske 12 erfüllen diese Zusatzbedingung. Eine aktuelle Sollanforderung reicht dafür nicht. Auch der Gleichheitszweig mit unterdrücktem Ausschalten bei voller Leistung zählt als Treffer. Die unveränderte breite Rechnung für Maske 12 mit null Synchronisierungen liefert 756 Takte. Sie reicht für die folgenden Fenster nicht aus. Die Aufrufe 5.792, 5.984, 6.080, 6.400, 6.496 und 10.560 liegen jeweils außerhalb der Temperatur- und Scan-Speicherungen. Die beiden reinen Sperrversuche haben Maske 0. Bei ununterbrochener Veröffentlichung alle 32 Aufrufe und Zählern ab null können beide periodischen Speicherungen erstmals bei Aufruf 487.968 mit einer Veröffentlichung zusammenfallen. Das gemeinsame Vielfache von 32, 391 und 39 liegt weit hinter diesen beiden Paketfenstern.

## Vom ersten Byte bis zum leeren Empfänger

Zeitnull ist die erste Fertigmeldung. B bezeichnet Timer0 COMPB mit PWM, O den Überlauf, A den E-Dienst COMPA. In der gesamten betrachteten Folge sind je ein B und O zugelassen. Höchstens ein A darf nach der ersten Auswahl von RX hinzukommen. Sonstige Konkurrenz, weitere Timer1-Aufrufe, Eigentümerwechsel, gestörte Takte und Störabschaltungen sind ausgeschlossen. Die alte und die neue Timer1-Ausführung im Bewegungsfall werden getrennt gezählt. Für jeden anstehenden RX-Dienst werden 33 Takte bis UDR und höchstens 86 bis zur Rückkehr angesetzt. Eine Rückkehr genau bei der nächsten Meldung verlängert die Folge. Die Rechnung endet erst bei einer Rückkehr davor.

**Bewegung.** Ab der letzten CLI vor der Korrekturentscheidung kostet der alte Timer1 bei ausgeglichener Z-Korrektur und nominellem TOP unter 65.280 höchstens 215 Takte. Hinzu kommen zwei Vordergrundabschnitte zu höchstens sechs Takten. Im neuen Timer1 mit X-Flanke, E-Anteil, ohne Z-Schritt und ohne ausstehende Wartezeit liegen die ersten beiden Möglichkeiten bei 172 und 347 eigenen Takten einschließlich Eintritt. B im Vordergrund und O in Timer1 können ihre Plätze tauschen. Es gilt `215 + 12 + 572 + 87 + 347 + 33 = 1.266`.

**Leerlauf nach Heizfreigabe.** Nach der positiven CLI für Kanal 0 bei `0x12a2c` reichen 365 Takte bis zur Wiederherstellung von SREG bei `0x12a48`. Die Rechnung belastet zusätzlich den folgenden Sprung mit zwei Takten. Alle übrigen Heizkanäle sind aus. Die Freigabe läuft ohne Fristfehler oder Timer3-Überlauf bei der Zeitaufnahme. Der inaktive Timer1 hat keine Restwartezeit, ein gesättigtes physisches Z-Alter von `0xffffff` und ausgeglichene Korrektur. B und O laufen darin vor RX. Die drei Öffnungen liegen bei 145, 208 und 210 eigenen Takten. Es gilt `367 + 572 + 87 + 210 + 33 = 1.269`. Für den gesamten Vordergrund bleiben höchstens **377** Takte. Die 379 aus der separaten ADC-Rechnung setzen Maske 4 voraus.

| Situation beim zweiten Byte | B insgesamt im Modell | Rest im Modell | Obergrenze für den Rest bei B ≤ 572 | Zulässiger Rest |
|---|---:|---:|---:|---:|
| X19, Paket 214, B in Timer1 nach O | 554 | 373 | 418 | 431 |
| X44, Paket 222, B im Vordergrund | 554 | 128 | 153 | 166 |
| X19, Zusatzpaket nach Leerlauf | 557 | 423 | 444 | 454 |
| X44, vorgezogenes Paket | 554 | 131 | 153 | 166 |

Die zweite Rechnung setzt bei noch laufendem B mit einem bereits wartenden Byte an. Sie zählt nur den verbliebenen B-Dienst, den Rückweg ab der tatsächlichen Timer1-Öffnung oder im Vordergrund und gegebenenfalls das noch ausstehende O. Beim X19-Zusatzpaket beginnt B im Modell bei 506 und endet bei 1.063. Von 557 bleiben also 423 Takte. Rechnerisch kann B bei 367 + 145 beginnen. Mit 572 Takten Dauer bleiben höchstens 444. Der anschließende Weg benötigt bis zu 65 eigene Timer1-Takte, 87 für O und 33 für RX. Die Summe ist 629, also elf Takte unter 640.

| Bedingung im Einzelprofil | UDR-Zeitpunkte ab erster Fertigmeldung, jeweils spätestens | Abstand der ersten Lesung zur Frist |
|---|---|---:|
| Bewegung mit B ≤ 572 | 1.266 / 1.699 / 1.787 | 14 |
| Leerlauf mit B ≤ 572 | 1.269 / 1.779 / 1.866 | 11 |
| Bewegung ohne Heizwerttreffer, beide Ticks zugelassen | 1.276 / 1.709 / 1.797 | 4 |
| Leerlauf ohne Heizwerttreffer, beide Ticks zugelassen | 1.279 / 1.789 / 1.876 / 1.963 | **1** |

Der letzte Fall erfordert die vierte Lesung, weil die obere Schranke der dritten Rückkehr bereits die nächste Fertigmeldung erreicht. Die Obergrenze für B liegt bei 585 in Bewegung und 582 im Leerlauf. Je ein zusätzlicher Takt darüber muss den Test scheitern lassen. Der Abstand zur Frist und die Zahl noch zusätzlich zulässiger Takte unterscheiden sich um eins. Bei einem Bruchteilzähler unter 122 vor O genügen 82 statt 87 Takte. Diese Verbesserung setzt die normale Zählerfortschreibung voraus und ist in der Tabelle ungenutzt.

**Offene Gegenfälle.** Beliebiges Z-Alter kostet bis zu 27 Takte mehr. Derselbe Nachweis scheitert dann. Die Heizfreigabe von Kanal 0 mit weiteren aktiven Heizungen braucht bis zu 380 Takte, ein beliebiger Kanal bis zu 393. Bei RF1000 ergeben sich mit stabilen Tasten ohne Tick 1.260 / 1.257 Takte für Bewegung / Leerlauf. Bei beiden Dualprofilen erreicht Bewegung bereits 1.279, der Leerlauf bleibt offen. Eine verfehlte Obergrenze belegt für sich keinen Byteverlust.

## Weitere Sperren und physische Z-Wiederholung

Die Rechnung für längere Sperren summiert Vordergrundarbeit über die wirklich verfügbaren offenen Instruktionen. Eine ausgesparte Transaktion muss im gesamten betroffenen Abschnitt fehlen, auch vor der ersten betrachteten Öffnung. Die reguläre Klasse schließt Heizungswiderruf und E-Drain aus. In der kurzen Klasse fehlen zusätzlich Heizungsfreigabe, DMS-Dienst, EEPROM-Dienst, geschützte Fahrt und Bewegungswartefunktion. Die folgenden Beispiele für das Einzelprofil starten ohne altes Byte. Jede angegebene Konkurrenz ist in der gesamten Folge höchstens einmal zugelassen.

| Fall | Eingeschlossene Konkurrenz | UDR spätestens |
|---|---|---|
| Alle berücksichtigten nichtterminalen Sperren | Keine | 1.029 / 1.117 |
| Regulär, kein Timer3-Abgleich | ADC allein oder mit Kompensation | 1.181 / 1.511 / 1.601 |
| Regulär, höchstens ein Abgleich pro Zeitaufnahme | A und O | 1.136 / 1.226 |
| Kurz, kein Abgleich | ADC wie oben, O und ein bereits laufender TX-Dienst | 1.249 / 1.337 / 1.424 |
| Kurz, kein Abgleich | Neuer Timer1 mit X/E, A und O | 1.205 / 1.293 / 1.383 |

Die ADC-Zeilen dieser Tabelle enthalten keine Tastenabfrage. Für die beheizten Paketfenster gelten die enger definierten Reihenfolgen im vorigen Abschnitt.

Die [bisherige Rechnung für Abweisungen](Task0032-98-refill.md#timergrenzen-mit-wiederholung) umfasst jetzt auch die Rückkehr wegen eines noch nicht zulässigen physischen Z-Schritts auf dem aktiven Eintrag. Der Eintrag bleibt erhalten. Der Aufruf kann vor der Buchung zurückkehren und dabei bis zu 913 eigene Takte ohne Eintritt kosten. Die Voraussetzungen zu festem E-Intervall I, intakten Vorgängern, zulässigen Bewegungswegen und unverändertem Besitzer bleiben bestehen. Die neue Rechnung betrachtet bis zu fünf aufeinanderfolgende PWM-Dienste einschließlich eines laufenden. Heizrahmen, Kompensation und Veröffentlichung sind darin jeweils höchstens einmal möglich. Die Zahl der Tastenabfragen folgt aus dem Zweierschritt des Zählers. Eine zweite, vollständige Enumeration der Ereignispositionen kontrolliert die Summen.

Die Dreiergruppen geben die PWM-Antwort bei null, einem und zwei früheren B-Ereignissen an. Jede Antwort muss unter 4.032 Takten, der Weg vom Überlauf bis zur Bestätigung unter 16.384 Takten bleiben.

| Profil | I 18 bis 254 | Überlauf | I ab 255 | Überlauf |
|---|---:|---:|---:|---:|
| RF1000 | 3.866 / 2.774 / 1.494 | 14.938 | 3.705 / 2.454 / 899 | 13.806 |
| RF2000 mit einem Hotend | 3.817 / 2.855 / 1.562 | 14.991 | 3.755 / 2.545 / 971 | 13.872 |
| RF2000 und RF2000v2 | 4.005 / 3.342 / 2.156 | 15.730 | 4.021 / 2.969 / 1.488 | 14.490 |

Im lokalen UART-Test passt ein A-Dienst zur aktiven Z-Abweisung. Bei anfänglich freiem Vergleichsflag und danach nur weiteren Abweisungen oder Fortsetzungen passen alternativ ein Basis-PWM-Dienst oder O mit TX. Die breiteren Kontrollen mit ADC oder bereits belegtem Puffer bleiben offen. Daraus folgt keine allgemeine Zeitgarantie für Z-Fahrten.

## Werkzeug, Kalibrierung und letzter Rückschritt

Der gemeinsame Quellentest führt Werkzeugwahl, Menüänderung, EEPROM-Speicherung, Wartebedingung, Druckzustand und E-Ausgabe zusammen aus. Er umfasst **113.408 Versuche**, davon je 24.320 auf RF1000 und dem gemeinsamen Einzelprofil sowie je 32.384 auf RF2000 und RF2000v2. In 25.600 Versuchen startet die Ausgabe ohne Advance. Die Prüfung umfasst beide Vorzeichen, 64 Phasen, aktive und inaktive Werkzeuge sowie die E-Mikroschritte. 177.408 verschachtelte Warteversuche wurden abgewiesen.

- Bei 8.192 angenommenen Übergaben mit genau einem offenen Rückschritt ging der Puls an den ursprünglichen Antrieb. Die nächste Ausgabe hielt den neu berechneten Abstand ein.
- Bei Pause vor der Richtungsänderung bleibt der Rückschritt bis zum ausdrücklich erneuerten Ausgleich offen. Nach dem Wechsel von DIR kann er bereits während der Pause erfolgen.
- In 7.680 Fällen mit regulärem Stopp wurde der Rückschritt genau einmal am bisherigen Werkzeug ausgeführt. In 7.680 Fällen mit dazwischen ausgelöstem thermischem Notfall wurde er sofort verworfen. Die Ausgabe blieb auch nach vier weiteren Timer0-Umläufen gesperrt. Kein Folgewerkzeug durfte den Schritt übernehmen.
- Bei den beiden Dualprofilen gab es 7.168 Versuche mit vorzeichenabhängigem XY-Versatz. In allen 5.376 um einen Schritt auf X, Y oder beiden Achsen verkürzten Fällen verlangte die Werkzeuglogik eine erneute Referenzfahrt der betroffenen Achsen.

Der Versuch nutzt den echten Stopppfad bis einschließlich E-Sperre. Beim E-Mikroschritttest wird die Maschine zunächst im Leerlauf betreten. Die Testumgebung wechselt für den Stopp während des Wartens in einen aktiven Auftragszustand. Die Testumgebung liefert Queue-Fortschritt, Achswege, Motorzustand, Unterbrechungszeiten und den thermischen Fehler. Mechanik, übriger Stoppablauf, Druckerantwort und Gesamtzeit sind damit offen.

## Eingaben und Fortsetzung

[Ausführbare Prüfer und Aufrufreihenfolge](https://github.com/Nibbels/Repetier-Firmware/blob/53b4ab9aa30e76b39203ce7ec3f5c7199f152110/research/task0032-ports/README.md#adc-long-masks-and-the-second-completion) im Diagnosezweig. [Archiviertes Arduino-Paket aus #2988](Task0032-p0-ownership.md#gemeinsames-einzelprofil-am-26-dezember-2026) zu `ce532c78757fd675aa8905cb166600bee2ee52e3`, SHA-256 `d54c0c85719cac0ee9d306e1fd1dc7a2a3d04f938aa0f8cca69046e920d152ef`. ELF des Einzelprofils `4d9df1aa1ee7299bbb3ae03a7d720a0e7e2b521ce3cb51d8ba35f0f36a251cdb`. Der [Beobachter](https://github.com/Nibbels/Repetier-Firmware/tree/0e71ea8a15103c89ce9c47b9260db9541e0947a2) bleibt unverändert. Die verwendeten Arduino- und Native-ELF und HEX stimmen erneut mit den jeweiligen Nachfolgern aus [#2989 und #1425](Task0032-ack-phase.md#integrationsnachweis-vom-26-dezember-2026) überein. Reine Diagnose, kein neuer Firmwarestand.

Die bisherigen 5.760 Paketphasen und 13 vollständigen Protokolle sowie 16 Nachschubläufe mit 776 Teilversuchen wurden erneut ausgewertet. Für die neuen Fenster kontrolliert der Auswerter die UDR-Folgen, die tatsächlich betretenen PWM-Zweige und die Restkosten beim zweiten Byte. Alle 129 gezielten Verfälschungen wurden erkannt. Davon betreffen 36 die vollständigen Läufe, 66 die beiden Phasenreihen und 27 einzelne Programmadressen. Die Gleichheit an der Lesefrist wurde an jeder der 22 Bytepositionen separat geprüft.

**Als Nächstes** die mögliche gemeinsame Ankunft von Timer3-Überlauf, Heizfreigabe und PWM mit ADC vor der ersten RX-Auswahl begrenzen. Zunächst im Einzelprofil mit laufendem Hotend zwischen gesättigtem und noch nicht gesättigtem Z-Alter unterscheiden. Dabei den ersten nicht abgedeckten Zustand gegen die verknüpfte Firmware spielen und die nachfolgende RX-Kette bis zum freien Empfänger verfolgen. Danach fehlen weiterhin echte Bedienereignisse, beliebige zulässige Ankünfte einschließlich TX und COMPA, volle Bewegungs- und Kalibrierungsdomäne, der Nachschub bei geringer Belegung sowie [H1 bis H4](Task0032.md#h-completion-gate--all-open-until-exact-image-closure). Keine Hardwareprüfung oder Freigabe.
