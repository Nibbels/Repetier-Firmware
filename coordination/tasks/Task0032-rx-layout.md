# Task0032 · RX-Leselimit und Dauer der Temperaturregelung

[Fortsetzung mit PR #281](Task0032-rx-calibration.md) prüft den kompakten Empfangsrahmen und die kürzere Sensorumrechnung ohne weiteren Empfang vor der Temperaturregelung.

**Getrennter Entwicklungsversuch auf Grundlage von [PR #280](Task0032-mesh-transport.md).** Keine dieser Varianten ist in die Firmware des Integrationszweigs übernommen. Die Zeitmessungen stammen aus lokal gelinkten AVR-Programmen mit 16 MHz im Modell. Separate Hosttests prüfen die Fehlerreaktion. Für diese Versuche fehlt die vollständige Qualifikation auf GitHub. Die Eingaben wurden über ihre Prüfsummen abgeglichen. Der Grundversuch überträgt sechs G1 und danach 10.000 Kommentarbytes in 500 ms. Der Bezugspunkt der Verlustzeiten ist der Beginn dieses Kommentarstroms. Der Test mit kurzen G1 verwendet separat 64 Binärbefehle und Hostkredit.

**Ergebnis.** Ein größeres Leselimit verliert bei 44 mm/s mit Advance weiterhin alle vier Phasen. Eine günstigere Feldanordnung verbessert 54 auf 60 von 66 Fällen. Ein zusätzlicher Empfang vor der Regelung erreicht 62, kann dort aber auf die Ausgabe langer Fehlermeldungen warten. [Entscheidung und nächste Abnahme](#entscheidung-und-nächste-abnahme).

## Reicht ein längerer Leseaufruf?

**Bei 44 mm/s mit Advance scheitern alle vier Phasen auch mit dem [Limit 255](https://github.com/Nibbels/Repetier-Firmware/commit/157c36d79d7fe44735d6a479650d70ab11ce39d0).** Geändert ist nur das maximale Lesebudget pro Aufruf. Der Ring behält 127 nutzbare Plätze. Flash und statisches SRAM bleiben gleich. Die Eingabeversätze betragen 0, 640, 4.096 und 16.000 CPU-Takte. Die jeweilige Verlustposition steht in Takten ab Beginn der Kommentarfolge.

| Solltempo mit Advance | Versatz | #280 | Nur Leselimit 255 | Nur kompakte Anordnung |
|---|---:|---:|---:|---:|
| 42 mm/s | 0 | 4.669.555 | 2.989.760 | vollständig |
| 42 mm/s | 640 | 4.664.991 | vollständig | vollständig |
| 42 mm/s | 4.096 | 6.364.329 | vollständig | vollständig |
| 42 mm/s | 16.000 | 6.361.216 | vollständig | vollständig |
| 44 mm/s | 0 | 7.905.322 | 4.551.711 | vollständig |
| 44 mm/s | 640 | 7.866.883 | 6.218.911 | vollständig |
| 44 mm/s | 4.096 | 7.908.512 | 6.209.952 | 7.847.806 |
| 44 mm/s | 16.000 | 7.905.324 | 4.549.153 | 4.583.712 |

Mit dem Limit 255 liest die Firmware in jedem der vier 44er-Läufe mindestens einmal 255 Bytes in einem Aufruf. Vom letzten leeren Empfang bis zum jeweiligen Verlust übernimmt sie dagegen **kein einziges Byte**. Die längste Pause ohne Leseaufruf dauert in diesen Fenstern 98.013–101.708 Takte. In den letzten Fenstern entfallen jeweils 24.528–24.661 Vordergrundtakte auf die Temperaturregelung. Bei 42 ohne Versatz liegt der höchste Aufruf im ganzen Lauf bei 226 Bytes. Im letzten Fenster werden sechs Bytes übernommen. Alle vier zusätzlichen Fälle bei 60 und 75 mm/s mit und ohne Advance verlieren weiter Bytes.

Der unabhängige Prüfer verwirft sechs zunächst unter falschem Startversatz erzeugte Aufnahmen. Die Tabelle verwendet ausschließlich die neu aufgenommenen Läufe mit geprüftem Starttakt, Eingabe, ELF, Profil und tatsächlicher Verluststelle. Für die Kandidaten gelten getrennte Leselimits. Der bestehende Prüfer für #280 bleibt bei 127.

## Kleinere Zugriffe auf den Empfangszustand

Im [einfachsten Versuch](https://github.com/Nibbels/Repetier-Firmware/commit/a24d70f051124a39ea59b5d91ec0f55c16beab70) stehen Länge, erwartete Länge, Binärmodus, Kommentarstatus und Textbesitz vor dem 96-Byte-Datenfeld. Der Rahmen bleibt 101 Bytes groß. Die Prüfer lesen die geänderten Feldabstände aus dem gelinkten Programm gegen die erwartete DWARF-Struktur. Protokoll, Lesepolitik, Interruptbehandlung und Schutzfristen bleiben unverändert.

- Der RF2000 beendet **60 von 66** Lastfällen. Alle 54 bisherigen Erfolge bleiben erhalten. Alle vier Phasen bei 42 und zwei Phasen bei 44 kommen hinzu. Bei 42 beträgt der größte Rückstand je Phase 125 / 123 / 127 / 124 Bytes, bei den beiden vollständigen 44er-Läufen je 127. Gemessen wird von der UART-Registerlesung bis zur Veröffentlichung des Lesepunkts. Dies schließt eine laufende Übergabe aus der ISR ein.
- Bei 44 und 4.096 Takten Versatz geht das erste Byte 60.706 Takte früher verloren, bei 16.000 Takten Versatz sogar 3.321.612 Takte früher (207,601 ms). In den vier übrigen Verlustfällen bei 60 und 75 verschiebt sich der Verlust um 4 bis 3.597.492 Takte nach hinten. Keiner dieser vier Fälle schließt ab.
- Die Variante spart auf jedem Board 120 Bytes Flash bei gleichem statischem SRAM. Auf dem RF2000 wären das 384 Bytes zusätzliche Reserve. Die Gesamtabnahme bleibt offen.
- Bei den acht Läufen mit kurzen G1 bleiben jeweils 512 X-Schritte, 128 E-Nettoschritte, keine Zwischenstopps, abgearbeitetes Advance und höchstens 126 ausstehende Bytes erhalten. Mit Advance sind es neun E-Rückpulse, ohne Advance null. Der Sonderfall mit zwei TX-Reihenfolgen bei Takt 3.474.048 im Referenzlauf RF2000 ohne Advance entfällt nachweisbar im neuen Programm. Der Referenzprüfer verlangt weiter beide Reihenfolgen.

| Board | Byte/s bis letztes ACK mit Advance | Byte/s ohne Advance | Rahmenfehler unter Heizlast, Takte | Überkredit bis Fehlersperre, Takte |
|---|---:|---:|---:|---:|
| RF1000 | 4.593,5 → 4.614,2 | 4.683,9 → 4.723,9 | 3.042 → 3.075 | 2.907 → 1.448 |
| RF2000 | 4.483,3 → 4.520,9 | 4.589,0 → 4.601,0 | 2.640 → 2.585 | 917 → 4.864 |
| RF2000v2 | 4.541,4 → 4.579,9 | 4.626,6 → 4.664,6 | 2.191 → 2.131 | 3.618 → 170 |
| RF2000-X44 | 4.537,0 → 4.532,2 | 4.643,1 → 4.685,1 | 3.114 → 3.058 | 1.603 → 4.899 |

Bis zum ACK steigen sieben Durchsätze um 0,26–0,91 %, der X44 mit Advance verliert 0,11 %. Die mittlere X-Rate steigt in allen acht Fällen um 0,08–0,63 %. Beim Überkredit ist die erste verlorene Byte-ID auf dem RF2000 166 → 167 und auf dem X44 217 → 177. Der X44 verliert also 40 Bytes früher. Die Zeitwerte ab dem Verlust allein würden diese Verschiebung verdecken. Die Diagnose prüfte zusätzlich je Board FE und M112 mit und ohne Heizanforderung, Überkredit sowie fünf normale Speicherabläufe bzw. Kontrollfälle.

Drei Vorversuche decken jeweils 18 Geschwindigkeits- und Advance-Kombinationen ohne Startversatz ab. [Einmaliges Abfragen des Rings](https://github.com/Nibbels/Repetier-Firmware/commit/e52cc7cfec4c5d37596b6731860189ea171efd8e) spart 14 Bytes auf dem RF2000, scheitert aber bei 42 und 44 mit Advance. [Erzwungenes Inlining zusätzlich zur Abfrage](https://github.com/Nibbels/Repetier-Firmware/commit/150c3cefbf34db274b7c6a7172ee15fecb54e09d) kostet 162 Bytes, [die kombinierte Abfrage und Feldanordnung](https://github.com/Nibbels/Repetier-Firmware/commit/1dbd7b91d67254cf08841641f00f564e0cddde5f) spart 134. Beide bestehen bei 42 und verlieren bei 44. Deshalb wurde die reine Feldanordnung separat untersucht.

## Zeitpunkt der Dienstpause

In den beiden offenen 44er-Phasen der kompakten Variante zeigt ein passiver Beobachter den zeitlichen Ablauf an den drei Heizkanälen. Er prüft die ursprüngliche erste Verlustmeldung einschließlich Zeitstempel und RX-Zustand gegen die unveränderte Aufnahme. Die Zwischenpunkte sind Rückkehrstellen der jeweiligen Leistungsanforderung. Eine noch laufende Funktion am Verlustzeitpunkt wird ausdrücklich als unvollständig markiert.

| Versatz | Eintritt Temperaturregelung | Nach Kanal 1 | Nach Kanal 2 | Kanal 3 | Ende der Regelung |
|---:|---:|---:|---:|---:|---:|
| 4.096 | 17 | 58 | 91 | 128, Verlust im Aufruf | nicht mehr erfasst |
| 16.000 | 15 | 57 | 88 | 122 | 125 |

Bei 4.096 Takten Versatz wurden zuvor im selben Belegungsfenster bereits 127 Bytes übernommen. Die Pause umfasst 94.539 Takte, davon 23.845 Vordergrundtakte der bis zum Abbruch beobachteten Regelung. Bei 16.000 Takten Versatz erfolgt im letzten Fenster keine Übernahme. In der Pause von 97.674 Takten entfallen 24.635 auf die vollständige Regelung. Die CPU-Anteile bis zu den drei Rückkehrpunkten und danach betragen 9.757 / 7.097 / 7.037 / 744 Takte. In der gesamten Regelung gibt es keine Veröffentlichung des RX-Lesepunkts.

Auch bei #280 ohne Startversatz steigt der Rückstand während der Regelung. Bei 42 sind es am Anfang, nach den drei Kanälen und bei der Rückkehr 14 → 56 → 89 → 118 → 122 Bytes, bei 44 entsprechend 8 → 51 → 83 → 115 → 116. Der reine CPU-Aufwand beträgt 24.687 bzw. 24.683 Takte. Im selben Belegungsfenster werden vor dem Verlust jeweils 127 Bytes übernommen. Damit erklärt das erreichte Limit allein die Verluste nicht.

## Zusätzlicher Empfang vor der Temperaturregelung

Im [dritten Vergleich](https://github.com/Nibbels/Repetier-Firmware/commit/73615acda6af007d998bb1bef5af04026091cb70) nutzt die Firmware die kompakte Feldanordnung und ruft vor dem fälligen Temperaturdienst einmal den normalen Empfänger auf. Voraussetzung sind `NotBusy`, ein anstehender Temperaturtakt und Daten im Ring. Der Aufruf liegt nach der Z-Kompensation und vor der bestehenden Transportprüfung. Der nachgelagerte Empfang bleibt erhalten. Je Aufruf gelten weiter 127 Bytes und höchstens ein vollständiger Befehl. Die maximale Arbeit der gesamten Runde steigt.

**62 von 66 Verläufen enden vollständig.** Alle 54 Erfolge aus #280 bleiben erhalten. Bei 42 mit Advance sinkt der höchste Rückstand je Phase auf 119 / 121 / 119 / 120 Bytes, bei 44 auf 123 / 124 / 121 / 122. Zur ersten Überlaufmeldung bei 128 fehlen im engsten dieser Modellläufe nur vier weitere Zugänge ohne Entnahme. Das ist keine garantierte Reserve.

| Tempo | Advance | Erster Verlust #280 | Erster Verlust Versuch | Verschiebung in Takten |
|---|---|---:|---:|---:|
| 60 mm/s | an | 203.809 | 204.191 | +382 |
| 60 mm/s | aus | 968.351 | 4.586.912 | +3.618.561 |
| 75 mm/s | an | 203.551 | 203.675 | +124 |
| 75 mm/s | aus | 248.991 | 283.552 | +34.561 |

### Was bei 60 und 75 mm/s fehlt

Für jeden der vier Verlustfälle wurde der letzte Zeitraum vom leeren Empfang bis zum Verlust erneut abgespielt. Vom ersten abgeschlossenen Lesen des UART-Registers bis zum Verlust zählt der Prüfer alle Ankünfte und Entnahmen. Er zieht sämtliche Interruptphasen von der Gesamtzeit ab. Der Quotient aus den verbleibenden Vordergrundtakten und den Ankünften ist das in diesem Zeitfenster verfügbare Budget je ankommendem Byte **für die gesamte Hauptschleife**.

| Tempo | Advance | Takte je Ankunft #280 | Takte je Ankunft Versuch | Ankünfte / Entnahmen im Versuch | Regelung / gesamte Vordergrundtakte |
|---|---|---:|---:|---:|---:|
| 60 mm/s | an | 115,54 | 116,98 | 256 / 128 | 0 von 29.948 |
| 60 mm/s | aus | 166,63 | 171,30 | 128 / 0 | 21.445 von 21.927 |
| 75 mm/s | an | 106,81 | 109,37 | 255 / 127 | 0 von 27.889 |
| 75 mm/s | aus | 135,33 | 125,91 | 354 / 226 | 0 von 44.573 |

Als günstiger Rechenvergleich dient die Summe der niedrigsten beobachteten CPU-Kosten je Position eines Acht-Byte-Kommentars im jeweiligen Lauf bis zum Verlust. Gezählt wird zwischen aufeinanderfolgenden Veröffentlichungen des Lesepunkts im selben Aufruf. Aufrufgrenzen, die erste Entnahme und andere Dienste gehen nicht in die Modellrechnung ein. Bei #280 kostet die Folge 1.289 Takte (161,125 je Byte), beim Versuch 1.140 Takte (142,5 je Byte).

Bei 60 mit Advance sowie bei 75 mit und ohne Advance liegt bereits dieser günstige Vergleich über den jeweils verfügbaren Takten. In den letzten Fenstern beider Programme läuft hier kein Temperaturdienst. Allein der äußere Timer1-Interrupt einschließlich verschachtelter Interrupts belegt im Versuch 165.004 von 203.525 bzw. 167.381 von 203.026 und 227.281 von 282.262 Takten. Das spricht für eine Untersuchung von Schrittlast und Kosten des regulären Lesers. Die Rechnung hält den beobachteten Interruptverlauf fest. Sie liefert keine beweisbare Untergrenze für andere Abläufe.

**60 ohne Advance ändert den Charakter.** Bei #280 enden 509 Ankünfte und 381 Entnahmen ohne Temperaturdienst im Verlust. Der Versuch kommt weiter. Im entscheidenden Fenster trifft dann ein ganzer Ring während einer langen Pause ein. Die Regelung beansprucht 97,8 % der verfügbaren Vordergrundzeit. Kein einziges Byte wird in diesem Fenster übernommen. Dieser Fall gehört bei der nächsten Prüfung zu den langen Dienstpausen.

### Aufwand und Verschiebung

Der RF2000 führt in den 62 vollständigen Kommentarversuchen 308 zusätzliche Aufrufe aus. Der längste davon übernimmt 53 Bytes und kostet 8.399 Vordergrundtakte bzw. 32.226 Takte einschließlich Interrupts (2,014 ms). Die Messstelle ist der Aufruf bei `0x2544a` mit Rückkehr nach `0x2544e` in genau diesem Programm. Der engste beobachtete Rest zur vorigen Watchdog-Frist am Schreiben der neuen Frist beträgt 1.502.690 Takte (93,918 ms), zur Heizfreigabe 5.833 Timer-Takte (93,328 ms). Beide Rechnungen ziehen vier Timer-Takte ab. Die drei Extremwerte treten bei 44 mit Advance und 4.096 Takten Versatz auf.

Im Vergleich mit der reinen Feldanordnung enden 60 Verläufe auf beiden Seiten vollständig. Bei neun Regelungen je Verlauf ergeben sich 540 Paare. Durch die unterschiedliche zeitliche Lage von Arbeit und Interrupts kann die Verschiebung größer ausfallen als die Dauer eines einzelnen Empfangsaufrufs.

| Beobachtung | Später | Größte Verzögerung | Früher | Größter Vorsprung |
|---|---:|---:|---:|---:|
| Beginn der Regelung | 331 | 91.742 Takte (5,734 ms) | 209 | 49.083 Takte (3,068 ms) |
| Schreiben der Watchdog-Frist | 327 | 90.068 Takte (5,629 ms) | 213 | 47.714 Takte (2,982 ms) |

Die größte Verzögerung liegt jeweils bei 42 ohne Advance mit 4.096 Takten Versatz in der fünften Regelung, der größte Vorsprung bei 50 ohne Advance ohne Versatz in der sechsten. Diese Phasenvergleiche ergeben keine allgemeine Zeitobergrenze.

### Kurze G1 und echte Befehlsannahme

In den acht regulären Läufen mit 64 kurzen G1 wird die neue Aufrufstelle **kein einziges Mal erreicht**. Der höhere Durchsatz dieses Gesamtprogramms lässt sich daher nicht dem zusätzlichen Lesen zuschreiben. Pro Lauf bleiben 512 X-Schritte, 128 E-Nettoschritte, neun bzw. null E-Rückpulse mit bzw. ohne Advance, keine Zwischenstopps und maximal 126 ausstehende Bytes erhalten. Gegenüber #280 steigt der Durchsatz bis zum letzten ACK um 0,30–1,21 %, bis zur Befehlsübergabe um 0,29–1,17 % und die mittlere X-Rate um 0,01–0,54 %.

| Board | Byte/s mit Advance | Byte/s ohne Advance | Flash in Bytes | Änderung zu #280 | Zusätzliche Reserve |
|---|---:|---:|---:|---:|---:|
| RF1000 | 4.610,8 | 4.727,6 | 246.382 | −94 | 7.314 |
| RF2000 | 4.522,1 | 4.602,6 | 253.340 | −92 | 356 |
| RF2000v2 | 4.596,2 | 4.662,2 | 253.298 | −94 | 398 |
| RF2000-X44 | 4.558,6 | 4.681,6 | 248.264 | −94 | 5.432 |

Das statische SRAM bleibt unverändert. Gegenüber der reinen Feldanordnung kostet der zusätzliche Aufruf 26 / 28 / 26 / 26 Bytes Flash. Die lokale Teilanalyse der gelinkten Programme beider Varianten ergibt beim Vordergrund-Stack 1.668 / 1.682 / 1.682 / 1.680 Bytes, bedingt frei bleiben 921 / 772 / 752 / 908 Bytes. Die bedingte Reaktion ab Compare-Gleichheit bleibt bei 22.940 / 23.796 / 23.796 / 23.183 Takten. Die lokalen Native-Pakete enthalten keine vollständigen Canonical-Hostnachweise. Daraus ergibt sich keine abgeschlossene A73- oder P0-Prüfung.

Für die gezielte Überlappung starten dieselben 64 G1 auf dem RF2000 mit Advance bei Takt 1.587.200, 1.593.600, 1.595.200, 1.596.800, 1.598.400 und 1.600.000. Beim ursprünglichen Vorlauf mit 3 × 48 Schritten leerte sich die Queue in drei Startlagen vor der ersten Bewegung. Der Beobachter wies den nach vier Warmlaufeinträgen verschobenen Schreibplatz 7 statt 3 zurück. Für den getrennten Versuch erhalten beide Programme deshalb 3 × 96 Schritte Vorlauf bei 2.000 Schritten/s und 844 ms Beobachtungszeit. Die ursprüngliche Prüfung bleibt unverändert.

Alle zwölf Läufe schließen ab. In den ersten beiden Phasen erfolgt kein früher Aufruf. In den nächsten beiden nimmt der Empfänger einen Befehl an und veröffentlicht das ACK im TX-Puffer. In den letzten beiden übernimmt er nur einen Teil des Rahmens. Die vier Aufrufe umfassen 4–8 Bytes und dauern 2.734–5.624 Takte. In den zwei vollständigen Fällen beginnt die Ausführung erst nach Rückkehr der Regelung.

| Starttakt | Befehl angenommen | ACK veröffentlicht | Beginn Regelung | Ende Regelung | Erste Ausführung |
|---:|---:|---:|---:|---:|---:|
| 1.595.200 | 1.611.184 | 1.612.021 | 1.612.924 | 1.645.280 | 1.664.962 |
| 1.596.800 | 1.610.930 | 1.611.684 | 1.612.587 | 1.644.943 | 1.664.556 |

### Fehlerpriorität und blockierende Antworten

Die [28 neuen CU062-Fälle](https://github.com/Nibbels/Repetier-Firmware/commit/1b979ba9ae45151ac277c684468038ba37aee1c5) erzwingen am Aufrufübergang je Board sieben Abläufe. Der Temperaturfehler behält auch bei gleichzeitigem UART-Fehler die Zuständigkeit. Der Aufruf unterbleibt bei bereits gesetztem Fehler, im Zustand Processing oder WaitHeater, bei fehlendem Takt und ohne empfangenes Byte. Der Hosttest ersetzt den Leser zur gezielten Fehlerinjektion. Die verknüpften AVR-Läufe prüfen den tatsächlichen Empfänger getrennt.

Die zusätzlichen [832 Hostfälle](https://github.com/Nibbels/Repetier-Firmware/commit/de1bebd6214ac2499e57461bfd2a3e1252bba4a8) prüfen 13 Eingaben mit jeweils 0 bis 63 freien TX-Plätzen. Die Schnittstelle des frühen Aufrufs stammt direkt aus `Commands.cpp`. Der Test verwendet den echten Empfänger und TX-Treiber. Er modelliert die Textformatierung und den Druckstopp. Die Interruptfreigabe bleibt gesetzt, während der Test die Entnahme durch die TX-ISR gezielt aussetzt. So wird sichtbar, welche Pfade vor der Regelung auf TX-Fortschritt angewiesen sind. Das Ergebnis ist ein erzwungener Fehlerfall ohne Aussage über die Häufigkeit oder Dauer auf einem laufenden Gerät.

- Normale ASCII- und Binärbefehle sowie ein geteilter ASCII-Befehl lassen das sechs Byte lange ACK bei Platzmangel vollständig ausstehen. Nach Entleerung wird es genau einmal geschrieben. Ein unvollständiges Paket, M112 und ein früher Rahmenfehler bleiben getrennt geprüft. Bei falscher ASCII-Prüfsumme wartet der Resend auf die bestehende Freigabe ab 25 freien Bytes.
- M110, eine doppelte Zeile und eine fehlerhafte Binärprüfsumme benötigen für die jeweilige direkte Antwort 4, 12 und 22 freie Bytes. Reicht der Platz bei angehaltenem Versand nicht, läuft das bestehende Schreibbudget ab. Der Transportstopp übernimmt.
- Der ungesicherte Wechsel von Binär- zu ASCII-Betrieb erzeugt 64 Bytes. Bei G20 und M111 mit gesetztem Bit 3 umfassen allein die Ablehnungen 73 bzw. 76 Bytes einschließlich Zeilenende. Die zusätzliche Arbeit eines echten Druckstopps ist darin nicht enthalten. **Selbst der leere Ring mit 63 nutzbaren TX-Plätzen reicht für keine dieser drei Zeilen aus.** Der Test weist nach, dass beim erzwungenen Sendestillstand jeweils genau der passende Anfang der Antwort veröffentlicht wird und der Transportfehler greift.

Weitere 20 lokale AVR-Fehlerläufe prüfen Rahmenfehler und M112 jeweils mit und ohne Heizlast sowie Überkredit. Dazu kommen 20 reguläre Speicher- und Kontrollfälle mit der frühen Ereignisreihenfolge. Die folgenden Zeiten enden an der Übernahme, vor dem weiteren Abschaltpfad. Die Messpunkte entsprechen der [Vier-Board-Tabelle von #280](Task0032-mesh-transport.md#vier-boards).

| Board | FE ohne Heizlast | FE unter Heizlast | M112 ohne Heizlast | M112 unter Heizlast | Überkredit | Erste verlorene Byte-ID |
|---|---:|---:|---:|---:|---:|---:|
| RF1000 | 24.994 | 3.066 | 6.854 | 5.592 | 567 | 217 |
| RF2000 | 58.628 | 2.579 | 27.266 | 5.800 | 889 | 167 |
| RF2000v2 | 60.560 | 2.649 | 27.018 | 5.826 | 1.725 | 207 |
| RF2000-X44 | 44.470 | 3.084 | 15.447 | 5.959 | 865 | 217 |

Der beheizte RF2000v2 benötigt bis zur FE-Sperre 458 Takte (28,6 µs) mehr als #280. Für diese Variante fehlt der Nachweis bis LOW. Auf dem RF2000 verschiebt sich der erste Überkreditverlust um ein Byte nach hinten. Die Vorverlagerung der Annahme bleibt ein gesonderter Versuch.

## Entscheidung und nächste Abnahme

**Die Variante mit vollständigem Empfänger vor dem Temperaturdienst bleibt außerhalb des Integrationszweigs.** Die Verbesserung auf 62/66 rechtfertigt keine zusätzliche direkte Ausgabe an dieser Stelle ohne belastbare Zeitgrenze. Eine bloße Prüfung auf einen leeren TX-Ring löst die drei langen Antworten nicht. Das Leselimit 255 scheidet ebenfalls aus. Die kompakte Feldanordnung bleibt ein eigener Vergleichspunkt mit 120 Bytes Flashgewinn und zwei früheren Verlusten bei 44.

Als Nächstes ist zu prüfen, ob eine kürzere zusammenhängende Arbeit im bestehenden Empfangs- oder Regelpfad die acht Phasen bei 42 und 44 und den verschobenen 60er-Fall ohne Advance zuverlässig abdeckt. Die fällige Regelung soll dafür keinen weiteren vollständigen Parser- und TX-Pfad vor sich bekommen. Die 54 bisherigen Erfolge, echte G1 mit Hostkredit, M112, Resend, Temperaturpriorität, Bewegungsqualität und beide Schutzfristen bleiben Abnahmekriterien. Für 60 mit und 75 mit und ohne Advance muss zusätzlich die verfügbare Rechenzeit verbessert werden. Den verbleibenden LCD-Aufbau, reale Hostlast, kombinierte Sensor- und Wartepfade sowie die bisher offenen Grenzen der [Gesamtabnahme](Task0032.md) weiterführen.

Vor jeder Integration bleiben die vollständigen Pflichtprüfungen, die unabhängigen Vergleiche der gelinkten Images einschließlich A73, der erzwungenen Stillstände, der Anzeige, der tatsächlichen Abschaltung und der exakten Main-Qualifikation erforderlich. Keine Hardwareabnahme oder Freigabe.

## Reproduktion

1. Referenz sind das [gesicherte Originalarchiv #2891 und die gekoppelten Prüfungen](Task0032-mesh-transport.md#reproduktion). Für die Versuche getrennte Checkouts und externe Ausgabeordner verwenden. Die jeweiligen Firmwarestände sind [Feldanordnung](https://github.com/Nibbels/Repetier-Firmware/commit/a24d70f051124a39ea59b5d91ec0f55c16beab70), [Leselimit](https://github.com/Nibbels/Repetier-Firmware/commit/157c36d79d7fe44735d6a479650d70ab11ce39d0) und [zusätzlicher Empfang einschließlich der Hosttests](https://github.com/Nibbels/Repetier-Firmware/commit/de1bebd6214ac2499e57461bfd2a3e1252bba4a8). Die letzten beiden Teständerungen am dritten Versuch belassen den Baum `Repetier` bei `0dcdc91ef1d17efce70258dea3db12e7c0155681`.
2. Mit dem jeweiligen `tools/task0039-native-build.py`, den regulären AVR-Werkzeugen und dem vorgesehenen Bootloader alle vier Boards nativ bauen. Die [getrennten Prüfskripte](https://github.com/Nibbels/Repetier-Firmware/tree/060ab3cf662a16d87d1bbcf9c11dbc98e86f69f6/tools/task0032) benötigen aktive Python-Assertions. `g1_rx_native.py` erhält Variante (`layout`, `budget` oder `prior`), Checkout und Native-Verzeichnis. Es erzeugt das zugehörige lokale Paket und die IRQ- und Transportdaten. Mit `--check` werden die Bindungen nochmals geprüft. Für die verwendeten Images prüft der Lauf die hinterlegten HEX-Hashes und die ELF-Hashes des jeweiligen Buildmanifests.
3. `g1_rx_probes.py` erhält dieselben drei Eingaben und danach das Aufnahmeverzeichnis. Der Versuch mit größerem Leselimit prüft zwölf Fälle. Die beiden anderen Varianten prüfen je 66 Empfangsläufe und acht G1-Läufe. Der unabhängige Leser hat die 160 ausgewerteten Verläufe aus den Aufnahmen erneut mit identischem Ergebnis geprüft. Pro Variante nur zusammengehörige Aufnahmen verwenden.
4. `g1_rx_thermal.py` schlüsselt eine Verlustaufnahme nach Profil, Tempo und Versatz auf. `g1_rx_prior_cost.py` erhält die beiden Zusammenfassungen von Feldanordnung und frühem Empfang sowie alle zugehörigen Aufnahmeverzeichnisse. `g1_rx_loss_cost.py` erhält den Checkout des frühen Empfangs, sein Native-Verzeichnis, den ursprünglichen Bericht der 18 Empfangsfenster von #2891 und die Aufnahmeverzeichnisse des Versuchs. Alle vier Verlustpräfixe müssen der alten Aufnahme des jeweiligen Versuchs exakt entsprechen. Je Präfix werden drei veränderte Beobachtungen verworfen.
5. `g1_rx_thermal_start.py` erzeugt und prüft je sechs verschobene Läufe von `layout` und `prior` in eigenen Verzeichnissen. Am letzten Versuchsstand prüfen `tests/serial-protocol.py` und `tests/cu062-machine-fault.py` die erzwungenen Übergänge. Die bisherigen acht Mutationsprüfungen des Empfängers bleiben erhalten.
