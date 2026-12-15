# Task0032 · RX-Rückstand während der Rampen

**Entwicklungsversuch vom 15.12.2026.** [PR #285](https://github.com/Nibbels/Repetier-Firmware/pull/285) baut auf #283 auf. Die Hauptfrage ist, ob der RF2000 bei den bisher fehlgeschlagenen 75-mm/s-Lasten alle 10.108 Bytes verarbeitet und die unveränderte X/E-Bewegung abschließt. [Messaufbau, ältere Überläufe, Phasen und Frequenzvergleich](Task0032-rx-takt.md). Alle Funktionen bleiben aktiv. Weder der offene Kommentarstrom noch sechs vorausgehende Bewegungen belegen dauerhaften G1-Durchsatz auf einem realen Server.

## Wo fehlt CPU-Zeit?

[Beobachter d651501a](https://github.com/Nibbels/Repetier-Firmware/blob/d651501a877349e0d3e7b83dd94540bfab567f4c/tools/task0032/g1_rx_loss_clock.py) am unveränderten breiten RF2000-Bild e3d7597c (gleicher Baum wie be46905a), festes ADC-Profil, Start B 64, G1-Versatz 0. Beide lokalen Nachläufe reproduzierten bis zum ersten Verlust die vollständige dekomprimierte Ausgangsspur bytegenau. Es zählt die Zeit vom ersten UDR-Abschluss nach dem letzten leeren Ring bis zum UDR-Abschluss des verlorenen Bytes. Das angefangene Interruptintervall ist enthalten. Verschachtelte Interrupts sind aus Timer1 herausgerechnet. Beschädigte letzte Vordergrund-, Interrupt- und Lesestempel wurden in beiden Fällen abgewiesen.

| Takte bei 16 MHz | 75 ohne Advance | 75 mit Advance |
|---|---:|---:|
| Fenster | 305.280 | 305.993 |
| Timer1 exklusiv | 223.130 | 232.093 |
| UART-Empfang | 31.324 | 31.324 |
| Timer0 B | 23.812 | 23.532 |
| Timer0 A | 5.775 | 3.875 |
| Timer0 Überlauf | 1.520 | 1.440 |
| Vordergrund insgesamt | 19.719 | 13.729 |
| davon serielles Lesen | 7.860 | 7.858 |
| davon Notfallvorschau | 4.778 | 1.649 |
| davon DMS | 2.305 | 2.067 |
| davon Temperaturregelung | 0 | 0 |

Jeweils 383 Bytes empfangen und 127 freigegeben. Das 256. ausstehende Byte geht verloren. Timer1 verbraucht in diesem Fenster 73,1 bzw. 75,8 Prozent. Die Differenz zwischen den Spalten ist **kein Preis für Advance**. Startzeit, Schrittlage und Nebenlast unterscheiden sich. Reproduktion mit dem in der Timerakte gebundenen wide-fixed-64, build-wide.zip, build-wide, originaler Sweep-Datei, freiem Ausgabeziel, Advance-Modus, 75 und 0 als Argumenten in dieser Reihenfolge.

## Exakter Grenzwert der Bremsrampe

[Änderung 40c85f7f](https://github.com/Nibbels/Repetier-Firmware/commit/40c85f7fdcfee5a9c5271a76c67cd935d210f98d). Für einen normalen Abschnitt gilt nach Erreichen der wirksamen Grenze E = Eₐᵤₛ + 2a · Restschritte. Im nächsten Schritt sinkt diese Obergrenze um 2a. Um genau denselben Betrag darf die Energie höchstens abnehmen. Damit fallen die erreichbare Untergrenze und die Bremsobergrenze zusammen. Der einzige zulässige Folgewert ist E − 2a, auch bei geänderter Reduktion oder Bremsanforderung. Nach dem letzten Schritt folgt keine weitere Subtraktion. Beide abgeflachten Sonderprofile und die unbegrenzte Phase bleiben ausgeschlossen. Timer1 löscht die Markierung bei jeder Initialisierung, einschließlich Übergang, Wiederholung und Wiederanlauf. Die bereits verwendete Aufwärtsrechnung für E ≤ Ziel ≤ Austritt steht jetzt vor dem allgemeinen Funktionsaufruf. Wurzeln, Ganzzahlperioden, Taktfrequenz und E-Führung bleiben gleich.

[Prüfer f78fedb5](https://github.com/Nibbels/Repetier-Firmware/commit/f78fedb53f0ec461e9f8a5672d4ea99bf9d16876). Die unabhängige 64-Bit-Projektion auf das erreichbare Intervall vergleicht 16.285 logische Schritte auf 12 Pfaden mit 50 Übergängen und drei Wiederanläufen. Sechs absichtliche Fehler erkannt. Der bestehende Grid-Test, der lange Wartefall, 168 Nachschub-Manifeste mit je 21.504 Teil- und Endfenstern und die Quellbindungen bestehen lokal. Die Zeiterfassung zählt die allgemeine Grenzberechnung und beide direkten Aufrufe zur Periodenberechnung aus der Queue. Ein einzelner logischer Pfad mit mehreren Treffern wird einmal gezählt. Der erste, verworfene Entwurf hielt die Restlänge zu lange in Registern und löste eine zusätzliche Stackpointer-Schreibfolge aus. Die ursprüngliche IRQ-Prüfung wies ihn ab.

Lokale vier AVR-LTO16-Builds mit Recovery. Messstand 9e0b570b hat denselben Repetier-Baum a603b1e75f31053c8e5343f567681f4a65fefd54 wie der PR-Kopf f78fedb5. Auswertung mit dessen aktualisierten IRQ-Prüfern. Gegenüber dem 255er-Bild ohne Rampenänderung kommen überall 70 Byte Flash und 1 Byte statisches SRAM hinzu. Engster Flashrest 426 Byte auf dem RF2000, engster freier SRAM vor Stack und Laufzeitbedarf 2.449 Byte auf v2. Der Timer1-Stack im Kontrollflussgraphen bleibt bei 103 Byte inklusive Rücksprungadresse. Die hergeleitete bedingte Obergrenze des Timer1-Funktionskörpers steigt auf allen vier Boards um 34 Takte, auf dem RF2000 von 13.236 auf 13.270. Sie ist keine gemessene Schrittdauer. Die längsten bedingten Sperren bleiben gleich. Ein vollständiger Stack- oder Fristnachweis ist damit offen.

## DMS als eigener Vergleich

[Nachprüfung #284 gegen #2899](https://github.com/Nibbels/Repetier-Firmware/blob/d651501a877349e0d3e7b83dd94540bfab567f4c/tools/task0032/g1_rx_gauge_boundary.py) anhand der 88 ursprünglichen RF2000-Rohspuren. 36 vollständige Paare mit identischen ersten 18 TWI-Transaktionen hinsichtlich Funktion und Daten. Pro Bild 432 zugehörige Lesevorgänge nach Fertigstellung der jeweiligen Wandlung. Die siebte Wandlung beginnt im Kandidaten um 195.825 bis 435.643 Takte früher. In zehn Fällen werden zusätzliche Ergebnisse noch vor Ende der Aufzeichnung gelesen, davon fünf Leseabschlüsse erst nach 940 ms im zugelassenen Nachlauf. Der strenge Gleichlängentest bleibt als Unterschied ausgewiesen. Für die gemeinsame Folge sinkt das maximale Alter bis zum Ende des Lesevorgangs in allen 36 Paaren.

Trotz 235 bis 255 weiterer Aufrufe sinkt die gesamte DMS-Eigenzeit je vollständigem Fenster um 705.007 bis 751.603 Takte. Der mittlere Anteil an der Fensterzeit sinkt von 16,64 auf 11,86 Prozent. Auf allen vier Boards kostet die Änderung acht zusätzliche Byte Flash, kein zusätzliches statisches SRAM. Acht Verlustpaare bleiben. Einzelne UART-Reserven sinken. Die ursprünglichen ADC-Profile erreichen die Solltemperatur nicht. Im isolierten zulässigen Zustand beträgt die Änderung nur −5 bis +1 Takt je Aufruf. Der Vergleich begründet eine heiße Gegenprobe, keine Übertragung auf #285.

## Heißes Hotend als zusätzliche Last

**Neuer Abnahmefehler im lokalen Modell, kein Hardwareversuch.** Das RF2000-Modell startet mit 200 °C am ersten Hotend und 200 °C Soll, ADC 90 an Kanal 13 und I-Anteil 64. Sonstige Eingänge bleiben auf dem festen Profil. Bei 60 mit Advance und 320 Takten Versatz beendet der breite Vergleich ohne Rampenoptimierung die Fahrt, Rückstand höchstens 136 und UART-Reserve nur neun Takte. Innerhalb des 500-ms-Kommentarfensters sind alle 257 begonnenen DMS-Besuche zulässig. Die zweite Temperaturprüfung zu überspringen, wenn der erste Kontext bereits gesperrt war, würde in diesem Teilfenster nichts sparen.

Mit derselben Last im Rampenversuch 9e0b570b geht Byte-ID 8.810 bereits beim Empfang verloren. UDR-Leseabschluss für 8.808 bei Takt 8.913.971, drittes Zeichen fertig bei 8.913.896, Folgestart bei 8.913.920. Abstand −75 zum dritten Abschluss und −51 zum nächsten Start, DOR-Flag 8. Nur 14 Ringplätze belegt. Kurz zuvor lief die zweite gesperrte Kontextprüfung für SenseOffset. Die Kollision hängt von der konkreten zeitlichen Lage ab. Den Pfad als echten Gegenfall erhalten und die längsten Sperren bei gültigem heißen Kontext untersuchen.
