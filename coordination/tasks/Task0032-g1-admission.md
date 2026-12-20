# Task0032 · G1-Ziele und Vorschub

## Stand vom 20. Dezember 2026

[PR #300](https://github.com/Nibbels/Repetier-Firmware/pull/300) ist ein Entwicklungskandidat für den gemeinsamen Arbeitsbereich 0032/0039/0044. Die Referenz [#2943](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49956613411) bleibt der integrierte Firmwarestand. Der Vergleich der Git-Bäume bis zur Basis [e85202a6](https://github.com/Nibbels/Repetier-Firmware/commit/e85202a6b448db744b06d07fcbdf8ec6d21c3ccf) zeigt ausschließlich acht Dokumentationspfade.

### Zwei Änderungen im Vordergrund

Die [Messung auf vier Boards](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50565965155) weist im mittleren Abschnitt N79–206 pro Zeile 4.363 bis 4.367 Takte für die drei Achsziele und 38 Takte für die Prüfung auf einen freien Platz aus. Timer1 belegt 69,6 bis 70,8 % der Interruptzeit. Der [vollständige Kostenvergleich](https://github.com/Nibbels/Repetier-Firmware/blob/e85202a6b448db744b06d07fcbdf8ec6d21c3ccf/coordination/tasks/Task0032-point5.md) enthält die Grenzen der modellierten Rückkopplung.

- [XYZ-Ziele](https://github.com/Nibbels/Repetier-Firmware/commit/80ff3f5815cdce66e08b2103fa2c47f84687adaf). Wurde das Ziel nicht begrenzt und ist der gespeicherte XY-Versatz exakt +0, sind die Zielkoordinate und die um die manuelle Verschiebung ergänzte Koordinate bereits auf Endlichkeit und die zweite auf die Obergrenze geprüft. Die zusätzliche Addition von +0 ändert höchstens das lokale Vorzeichen von null. Vergleich und ganzzahliges Rundungsergebnis bleiben gleich. Bei Begrenzung, −0 oder jedem anderen Versatz bleibt die vollständige Behandlung einschließlich der Jog-Referenz erhalten. Ein ausgeschaltetes Profil allein wäre als Bedingung zu schwach.
- [Vorschub](https://github.com/Nibbels/Repetier-Firmware/commit/0349348b3c490794b1aeb5664df9531c052ad859). Der aktive FIFO-Eintrag bleibt bis zur Rückkehr aus der Ausführung erhalten. Bei positivem F hängt der bereits geprüfte Wert nur vom angegebenen F und dem Multiplikator ab. Ändert sich der Multiplikator beim Warten, wird erneut skaliert. Bei fehlendem oder nichtpositivem F gilt weiterhin der aktuelle modale Vorschub. Beide Kalibrierprüfungen bleiben bestehen.

[Die Kontrollprüfung](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50567569284) auf dem Testmerge vergleicht die extrahierten Funktionen mit derselben Ausgangsversion der fünf Header. Je 366.912 Zielfälle mit zwei Rechengenauigkeiten der Begrenzung sowie 24.000 Vorschubfälle mit nachgebildetem Wartepfad stimmen überein. Zwei lokal absichtlich falsche Kürzungen wurden erkannt. Die Tests enthalten Ersatzfunktionen. Aus ihnen folgt keine AVR-Beschleunigung.

### Watchdog und Ereignisprotokoll

Der erste Testmerge [346d8934](https://github.com/Nibbels/Repetier-Firmware/commit/346d89342d6125e4d60c1eba50ffddbe013aa3d0) zu [0349348b](https://github.com/Nibbels/Repetier-Firmware/commit/0349348b3c490794b1aeb5664df9531c052ad859) scheiterte in [Native #1380](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50566779124) auf X44. Das Wort 0x95a8 bei 0x12ade ist die letzte Wortadresse der Tabelle von 0x12aa0 bis ausschließlich 0x12ae0. Es verweist auf 0x12b50, wo der Code für Ursache 12 beginnt. Die lineare Disassemblierung las das Wort als vierten Watchdog-Befehl. Der damalige Canonical-Lauf #2944 wurde beim Folgecommit abgelöst.

Der [ergänzte Prüfer](https://github.com/Nibbels/Repetier-Firmware/commit/bef8a4fa13ae5ce6b2ad1ed9f3def8b9ba02fd49) verlangt den begrenzten Index, den vollständigen Tabellenaufruf, alle 32 Einträge, die zwölf Fallziele und den Standardzweig. Die Prüfung verbietet direkte Quereinstiege und verlangt weiter genau drei ausführbare Watchdog-Stellen. Die Firmwareabschaltung blieb unberührt. Die [zwölf Gegenproben](https://github.com/Nibbels/Repetier-Firmware/blob/a6dd56f6c5e697948f39be05f8f37843950d4c0e/tools/task0032-g1-event.py) einschließlich zusätzlicher Watchdog-Befehle wurden abgewiesen. Die lokale Prüfung erfasste zusätzlich die drei weiteren Native- und vier Canonical-Listings der Referenz bzw. des ersten Versuchs.

**Reproduktion des Fehlalarms.** Das ursprüngliche fehlgeschlagene Listing ist die gebundene Eingabe der Gegenproben. Nibbels/Repetier-Firmware, Artefakt 17341173453 des oben angegebenen Native-Laufs, 25.211.646 Byte, SHA-256 `21635062b4d98e3a09ef26baff1b47379947270e0372f761c6c468d4b42b275e`. [Schreiben und Rücklesen](https://github.com/Nibbels/RFx000-Evidence-Access/actions/runs/50567489212) stimmten in Größe und Prüfsumme überein. Ziel war `Repetier-Firmware-Archive/new-evidence/Task0032/native-eventlog-1380-346d8934-artifact-17341173453.zip`.

### Zusätzliche Abschaltprüfung auf #2943

Die [ELF- und HEX-Prüfung](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50567838794) bindet nun die Adressen von Fehlerflag, Fortschritt, Leistungsanforderungen und Abschaltfunktion direkt an die ELF-Symbole. Sie prüft beide Befehlsfolgen bis zum Nullsetzen aller verbauten Heizkanäle und von TIMSK3. Auf allen vier Boards wurden 192 Änderungen an Befehlen oder Operanden und acht Vertauschungen zweier gültiger SRAM-Adressen erkannt.

| Board | Timer1 | COMPA | COMPB | Timer3 | Terminal |
|---|---:|---:|---:|---:|---:|
| RF1000 | 92 | 59 | 96 | 62 | 37 |
| RF2000 | 96 | 63 | 102 | 66 | 41 |
| RF2000v2 | 96 | 63 | 102 | 66 | 41 |
| RF2000-X44 | 87 | 56 | 93 | 57 | 32 |

Die Werte zählen Takte ab erster ISR-Instruktion bzw. ab SREG-Sicherung im terminalen Zweig bis einschließlich TIMSK3-Schreibzugriff. Die Portausgänge werden davor gelöscht. Es gelten die bisherigen Voraussetzungen einschließlich der beim Lesen sichtbaren Fristüberschreitung und des Nullregisters r1 im Vordergrund. Eintrittsverzug, spätere Schreiber, elektrische Wirkung und unabhängige Gesamtprüfung bleiben offen. P0 bleibt bei 19 von 48 positiven Kriterien.

### Laufende Qualifikation

[PR-Stand bef8a4fa](https://github.com/Nibbels/Repetier-Firmware/commit/bef8a4fa13ae5ce6b2ad1ed9f3def8b9ba02fd49) und [Testmerge ad576442](https://github.com/Nibbels/Repetier-Firmware/commit/ad576442c8c9f0f836c51a27762f39fc308b0424). [Simulation #1901](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50567354739) bestanden. [Canonical #2945](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50567354699) und [Native #1381](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50567354728) beim Schreiben noch offen. [Die Referenzkontrolle](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50566613043) reproduziert alle 84 festen Ankünfte auf RF2000v2 mit mindestens acht Takten Reserve, den offenen Rückschritt auf RF2000 und dessen Ausgleich. In diesem Fall kommt die Quittung 18 Takte vor dem Rückimpuls.

Vor der Integration müssen die drei Pflichtläufe und die ergänzenden Vergleiche auf genau dem vorgesehenen Stand ausgewertet sein. Dazu gehören die 400 Bewegungsfolgen, die Paarauswertung mit Stack und Zeitgrenzen, die vollständigen 60- und 75-mm/s-Spuren, die festen und adaptiven V2-Ankünfte sowie alle drei Prüfungen mit offenem Saldo und ausdrücklichem Abschluss. Keine Hardware- oder Veröffentlichungsfreigabe.
