# Task0044 · Die gesamte Bewegungsqueue vorausschauend planen

**Forschungsstand vom 11.12.2026 · RF1000, RF2000, RF2000v2 und RF2000-X44**

## Entscheidung und Wiedereinstieg

1. **Ziel.** Dieselbe Gerade soll bei ausreichend gefüllter Queue nahezu denselben Geschwindigkeitsverlauf haben, egal in wie viele G1 der Slicer sie aufteilt. Bei Kurven, Zickzack und echtem Geschwindigkeitswechsel soll der Drucker nur so weit abbremsen, wie es die Bahn, die Maschine und der verfügbare Bremsweg verlangen. Eine glattere Oberfläche ist die spätere physische Abnahmefrage.
2. **Basis.** [Main de05cafd](https://github.com/Nibbels/Repetier-Firmware/tree/de05cafd8ebd027636b58f34dd9d47d58209cdf0) für den Quellvergleich. [7b8ddb51](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48799119987) für die bisherige Speicherbelegung. Dazwischen änderten sich nur Texte. Kein qualifizierter Task0044-Firmwarestand. Vor dem Produktivstart die tatsächliche 0032/0039-Basis einschließlich der integrierten Änderungen von 0043 und CU070 neu festhalten.
3. **Ergebnis.** Den Effekt bei kurzen Geraden im Hosttest isoliert, sieben Unterteilungen geprüft und Quellstände von sechs Vergleichsfirmwares festgehalten. Kein Nachweis der realen Druckqualität und noch kein Leistungsvergleich ausgeführter Fremdfirmwares.
4. **Als Nächstes.** Zuerst beweisen, dass eine angefangene Bremsung auch über zwei oder mehr Segmentgrenzen sicher endet. Dann die gesamte veränderbare Queue mit unveränderten Eckgrenzen planen. Die weitergehende Vergleichsvariante führt auch die Beschleunigung über G-Code-Grenzen fort. Aktualisierte Reihenfolge vom 12.12.: aktive 0044-Implementierung parallel zu 0043 und unabhängigen 0032-Arbeiten; Main-Integration ausschließlich serialisiert durch 0032/0039. Danach gemeinsame abschließende 0032-Qualifikation auf der gewählten Architektur, Task0038, 0036 und Abschlussaudit. Siehe [verbindlichen Arbeitsplan](../TASKS.md#owner-approved-work-order--2026-12-12). Keine Geräteversuche ohne gesonderte Freigabe.

## 1 · Wo die Geschwindigkeit heute verloren geht

[MotionPlanner.cpp](https://github.com/Nibbels/Repetier-Firmware/blob/de05cafd8ebd027636b58f34dd9d47d58209cdf0/Repetier/MotionPlanner.cpp#L263-L359) verknüpft das bisherige Queue-Ende mit dem neuen, noch unveröffentlichten Eintrag. Der Übergang wird festgeschrieben. [limitRestProfileSpeed](https://github.com/Nibbels/Repetier-Firmware/blob/de05cafd8ebd027636b58f34dd9d47d58209cdf0/Repetier/MotionNumericDomain.h#L50-L82) begrenzt beide Seiten zusätzlich so, dass jede ihre Rate innerhalb des eigenen Segments aus dem Stillstand erreichen oder auf null abbauen kann. Auch bei einer vollkommen geraden Bahn bleibt diese Grenze aktiv. Der folgende Test isoliert genau diesen Anteil.

### Kontrollversuch auf einer identischen Geraden

192 positive X-Schritte bei 152,38 Schritten/mm ergeben 1,260008 mm. Soll 100 mm/s, Beschleunigung 1.000 mm/s². Start und Ende im Stillstand. Vorbereitete Einträge, ideal versorgte Übergänge, keine E-Achse. Die Paarspalte nutzt den echten RFx-Planer und dessen nominelle Schrittperioden. Die dritte Spalte ist eine unabhängige ganzzahlige Rechnung über die gesamte Strecke.

| Teilstücke × Schritte | Paarplanung, Host | Volle Vorschau, Modell |
|---|---:|---:|
| 1 × 192 | 71,014 ms | 71,014 ms |
| 2 × 96 | 71,014 ms | 71,014 ms |
| 3 × 64 | 71,014 ms | 71,014 ms |
| 4 × 48 | 72,787 ms | 71,016 ms |
| 6 × 32 | 77,863 ms | 71,019 ms |
| 8 × 24 | 83,391 ms | 71,018 ms |
| 12 × 16 | **94,154 ms** | **71,020 ms** |

Bei zwölf Teilen liegen alle elf Übergänge bei 2.208 Schritten/s, also 14,49 mm/s. Die zehn inneren Abschnitte beschleunigen jeweils bis 17,75 mm/s und bremsen wieder. Der Einzelzug erreicht 35,50 mm/s. Der Zeitaufschlag der Paarplanung gegenüber dem Einzelzug beträgt **32,59 %** in diesem Versuch. Die Vorschau würde hier rechnerisch 24,57 % der bisherigen Zeit sparen. Der Unterschied der Prozentwerte folgt aus der unterschiedlichen Bezugszeit.

Für die Reproduktion die [Junction-Fixture](https://github.com/Nibbels/Repetier-Firmware/blob/de05cafd8ebd027636b58f34dd9d47d58209cdf0/tests/task0032-queue-junction.py) mit `q.n=q.write=10` und festem Ende an Slot 9 benutzen. Für jeden Teil `make` mit X-Schritten, Maximalrate 15238, Primärbeschleunigung 152380, dann `updateLookahead` und Veröffentlichung. [PreparedQueuedProfile](https://github.com/Nibbels/Repetier-Firmware/blob/de05cafd8ebd027636b58f34dd9d47d58209cdf0/Repetier/PreparedQueuedProfile.h) mit flexiblem Ende, Ziel an der Obergrenze und ganzzahligen Wurzeln schrittweise auswerten. Jeder Schritt des Paarfalls stimmt mit der unabhängigen Rechnung überein. Das sind 1.506.464 Takte für zwölf Teile gegenüber 1.136.218 für einen Zug sowie 1.136.322 im Modell mit zwölf Teilen bei 16 MHz. Die 20.000 vorhandenen Paarfälle bestehen weiterhin. Hier sind weder serieller Empfang noch echte Timerinterrupts, Pulsgruppen oder Motoren beteiligt.

### Zwei weitere Effekte getrennt messen

- [Kurze Queue](https://github.com/Nibbels/Repetier-Firmware/blob/de05cafd8ebd027636b58f34dd9d47d58209cdf0/docs/motion-timing.md#lookahead-short-moves-and-extrusion-transitions). Ein angeforderter 2-ms-Zug wird bei neun belegten Einträgen auf 6,0875 ms gestreckt, bei zehn bleibt er bei 2 ms, jeweils vor weiteren Grenzen. Die Vorschau allein entfernt diese Stufe nicht. Änderungen der Geometriewurzel, Warmup-Belegung und tatsächliche Unterversorgung einzeln kontrollieren.
- **Richtungswechsel.** Bei einer Ecke hat der Geschwindigkeitsvektor einen Sprung, selbst wenn der Betrag konstant bleibt. Die normale Beschleunigung in einer Kurve wächst mit dem Quadrat der Geschwindigkeit. Daher Geraden, Kreisbögen aus Sehnen, Zickzack und echte Ecken getrennt testen. Eine geometrische Verrundung würde die Druckbahn verändern und braucht eine eigene Entscheidung.

## 2 · Was die Referenzfirmwares tatsächlich tun

Die Links fixieren die gelesenen Quellstände. Das [Arbeitsblatt zu Task0044](https://github.com/Nibbels/Repetier-Firmware/blob/de05cafd8ebd027636b58f34dd9d47d58209cdf0/coordination/tasks/Task0044.md) hält den bisherigen Auftrag fest. Für reproduzierbare Vergleiche zusätzlich Konfigurationsdateien, Buildwerkzeuge, aktivierte Optionen und das Befehlsprotokoll des jeweiligen Laufs festhalten.

| Referenz | Beobachtung | Folgerung für RFx000 |
|---|---|---|
| [RFx community 49a60a97](https://github.com/Nibbels/Repetier-Firmware/blob/49a60a97eefb5dbd5b5eeea4344f090979c2d070/Repetier/motion.cpp#L477-L787) und [Repetier AVR 7cb37413](https://github.com/repetier/Repetier-Firmware/blob/7cb3741323ba45537eceb4d54e99b1cbdedf2739/src/ArduinoAVR/Repetier/motion.cpp#L763-L851) | Schon der alte Planer läuft [rückwärts und vorwärts](https://github.com/repetier/Repetier-Firmware/blob/7cb3741323ba45537eceb4d54e99b1cbdedf2739/src/ArduinoAVR/Repetier/motion.cpp#L1058-L1158) über mehrere Einträge. Mindestgeschwindigkeiten, feste Enden und die Ausführungsreserve beeinflussen das Ergebnis. | Beide als getrennte Referenzen verwenden. Den Mehrsegmentdurchlauf übernehmen. Die alte Mindestgeschwindigkeit ist kein Beweis für einen sicheren Halt. |
| [Marlin 2.1.3](https://github.com/MarlinFirmware/Marlin/blob/1f3bcf236341b088251353026ab3757dd101e4d4/Marlin/src/module/planner.cpp#L970-L1207) | Bremsgrenzen rückwärts, Vorwärtsdurchlauf beim Erneuern der Trapeze, Abbruch an unveränderten Grenzen und Schutz bereits belegter Blöcke. [Junction Deviation und kurze Sehnen](https://github.com/MarlinFirmware/Marlin/blob/1f3bcf236341b088251353026ab3757dd101e4d4/Marlin/src/module/planner.cpp#L2479-L2661) bestimmen zusätzlich die lokale Eckgrenze. | Erst die Vorschau bei identischem Eckgesetz vergleichen. Danach Eckmodelle isoliert prüfen. Ein zusätzlicher Kurvengrenzwert darf die RFx-Achsgrenzen nur weiter einschränken. |
| [Marlin 2.1.3 · Constant Jolt](https://github.com/MarlinFirmware/Marlin/blob/1f3bcf236341b088251353026ab3757dd101e4d4/Marlin/src/module/ft_motion/constant_jolt_planner.cpp#L30-L232) | Der optionale Fixed-Time-Planer führt Geschwindigkeit **und Beschleunigung** über die Blockgrenze, betrachtet kompatible Blöcke gemeinsam und [prüft innere Übergänge und Bremsweg](https://github.com/MarlinFirmware/Marlin/blob/1f3bcf236341b088251353026ab3757dd101e4d4/Marlin/src/module/ft_motion/constant_jolt_planner.cpp#L236-L388). | Wichtigste weitergehende Referenz. Gemeinsamen Zeitverlauf planen, jede geometrische Teilstrecke und jedes lokale Limit behalten. Keine pauschale Toleranz für abweichenden Vorschub übernehmen. |
| [Klipper v0.14.0](https://github.com/Klipper3d/klipper/blob/c9559fa04ec6b11fb1a9a1610903546319fcf310/klippy/toolhead.py#L66-L195) | Separate Übergangsgrenzen, vorausschauende Freigabe und eine zweite Betrachtung für den Mindestanteil konstanter Fahrt. [Kurze Zickzackbewegungen](https://www.klipper3d.org/Kinematics.html#minimum-cruise-ratio) können dadurch geringere Spitzen erhalten. | Spitzen dämpfen, die nur für wenige Schritte entstehen. Zeitverlust und Materialfluss messen. Keine künstliche Mindestfahrt in jedem einzelnen G1 erzwingen. |
| [Grbl 1.1h](https://github.com/gnea/grbl/blob/40eb439bf2afc4c6f3003836c396e183ba72c45b/grbl/planner.c#L90-L197) | Quadratgeschwindigkeiten und eine Grenze für den bereits optimalen Teil des Ringpuffers sparen Arbeit. | Geeignete AVR-Optimierung nach Gleichheitsbeweis zum vollständigen Durchlauf. Extrusion und Advance bleiben RFx-spezifisch. |
| [RepRapFirmware 3.7.1](https://github.com/Duet3D/RepRapFirmware/blob/197a393117f34a7d1ac18ee68c394ee2dd3791dc/src/Movement/DDARing.cpp#L25-L44) | [Lookahead](https://github.com/Duet3D/RepRapFirmware/blob/197a393117f34a7d1ac18ee68c394ee2dd3791dc/src/Movement/DDA.cpp#L843-L932) verändert vorläufige Züge. Vor der Ausführung werden Parameter verbindlich. | Veränderbare und bereits garantierte Bewegung klar trennen. Die Freigabe auch in verbleibenden Millisekunden bewerten. |

### Welche „Spline“-Variante lohnt sich?

[Marlin G5](https://marlinfw.org/docs/gcode/G005.html) beschreibt eine andere **Geometrie**. Die [klassische S-Kurve](https://github.com/MarlinFirmware/Marlin/blob/1f3bcf236341b088251353026ab3757dd101e4d4/Marlin/src/module/stepper.cpp#L892-L959) glättet den zeitlichen Verlauf der Geschwindigkeit. Die [neueren Optionen](https://github.com/MarlinFirmware/Marlin/blob/1f3bcf236341b088251353026ab3757dd101e4d4/Marlin/Configuration_adv.h#L1235-L1264) umfassen auch eine siebenteilige Rampe mit begrenzter Änderung der Beschleunigung. Die drei Ansätze lösen verschiedene Probleme.

Für RFx ist entscheidend, dass eine Rampe an einer unauffälligen G1-Grenze weiterlaufen kann. Eine eigene S-Kurve pro Miniatursegment kann das Auf und Ab sogar erhalten. Ein klassischer Jerk-Parameter in mm/s begrenzt den Geschwindigkeitssprung. Physikalischer Ruck in mm/s³ ist die zeitliche Änderung der Beschleunigung. Selbst ein glatter skalarer Verlauf beseitigt keinen abrupten Richtungswechsel. [Input Shaping](https://www.klipper3d.org/Resonance_Compensation.html) gegen mechanische Resonanzen separat bewerten, falls tatsächlich Ringing verbleibt.

## 3 · Umsetzungsplan mit Abnahme je Schritt

### A · Reproduzierbare Basis und unabhängige Referenzrechnung

1. Den obigen Kurzfall als eigenen Regressionstest übernehmen. Auch 1-Schritt-Fälle, wechselnde Längen, Einspeisung in Teilschritten und eine harte Ecke am Ende einer langen Geraden aufnehmen. Altes Paarverhalten als kontrollierte Referenz behalten. Die bisherigen Behauptungen zur Einzelsegmentbremsung erst für nachweislich abgesicherte Ketten durch die stärkere Kettenprüfung ersetzen.
2. Zunächst mit 24 Bewegungsslots, zwei interpretierten G-Codes, unverändertem Pacing und unveränderter Eckregel arbeiten. Ein Durchlauf mit fertigen Zügen isoliert die Planung. Ein zweiter beginnt bei leerer Queue mit realem G-Code. Nie auf künftig erhoffte UART-Daten planen.
3. Für kleine Fälle alle zulässigen ganzzahligen Übergangsraten und deren Erreichbarkeit unabhängig enumerieren. Den kürzesten zulässigen Weg durch die Zustände mit den tatsächlichen quantisierten Perioden als Zeitkosten ermitteln. Für große Ketten als zweite Kontrolle jeden Knoten gegen alle davor und dahinter liegenden Grenzen mit aufsummierten Beschleunigungs- bzw. Bremswegen prüfen. Die Referenz darf weder die RFx-Rundungsroutine noch die spätere Abkürzung des Durchlaufs aufrufen.

**Abnahme.** Das alte Modell zeigt den Effekt reproduzierbar. Die neue eindimensionale Referenz erreicht die angegebenen Raten und Zeiten. Fehler durch vertauschte Primärachse, falsches Vorzeichen, um eins zu hohe Eintrittsrate oder fehlenden Endhalt werden mit gezielten Gegenproben erkannt.

### B · Zuerst eine garantiert ausführbare Bremsstrecke sichern

Heute darf [reserveQueuedExit](https://github.com/Nibbels/Repetier-Firmware/blob/de05cafd8ebd027636b58f34dd9d47d58209cdf0/Repetier/StepExecutor.cpp#L558-L613) einen positiven Ausgang verweigern. Bei höherer Eintrittsrate kann ein auf null gesetztes Ende innerhalb desselben Zugs unerreichbar sein. Dann liefert die Energieberechnung einen ungültigen Zustand. Allein den Aufruf von `limitRestProfileSpeed` zu entfernen wäre falsch.

- Vor jeder höheren Freigabe den kürzesten bereits vorhandenen, ausführbaren Weg bis zum sicheren Stillstand nachweisen. Berücksichtigen, was an Pulsen bereits fest eingeplant ist, wann ein Bremswunsch wirksam wird und welche Folgemotoren schon bereit sein müssen. Eintritt mit der tatsächlich erreichten Rate berechnen. Für jede erreichbare Absenkung eine zulässige Fortsetzung nachweisen.
- Aktive Front, reservierten Nachfolger und jede bereits für das Abbremsen benötigte Fortsetzung schützen. Kein Überschreiben, Entfernen oder Blockieren auf diesem Weg. Wenn weitere Abschnitte nicht garantiert werden können, vor deren Grenze bremsen. Ein kompletter Stillstand am Ende der veröffentlichten Queue muss immer ohne Nachlieferung möglich sein.
- **Den Horizont beim Nachfüllen weiterschieben.** Ein einmal zugesicherter Halt darf nicht nach jedem Pufferfenster einen neuen Stillstand erzwingen. Aktives Profil und reservierter Eintritt bleiben fest. Den hinteren Bremsweg nur dann gemeinsam durch einen weiter reichenden ersetzen, wenn der neue Plan ab genau demselben verbindlichen Zustand vollständig bremsbar ist und Timer1 den alten Teil noch nicht übernommen hat. Anderenfalls bleibt der alte Bremsweg gültig. Als Gegenprobe über mindestens vier Ringumläufe gleichmäßig nachliefern und auf künstliche periodische Einbrüche prüfen.
- Pause, regulärer Stop und direkte Bedienbewegung fordern sofortiges kontrolliertes Bremsen an. Nur die dafür benötigte gesicherte Reststrecke darf noch laufen. Nach Stillstand Restweg, E-Bilanz und Wiederanlauf eindeutig behandeln. Notabschaltung, Fehlerverriegelung, Endstopps und Schutzreaktionen behalten ihren bisherigen Vorrang. Kein zusätzliches Nachlaufen in einem Fehlerzustand erlauben. Ist der bestehende Stop-Vertrag für einen Fall unvereinbar, bleibt seine Freigabe konservativ.
- An echten Sperren die Planung trennen. Dazu gehören feste Enden, Warmup, Queue-Aufträge, geschützte Bewegungen, inkompatible E-/Retract-Wechsel und fehlende Motorbereitschaft. Die vorhandenen Unterschiede mit und ohne Advance auswerten. Positiven Materialauftrag vor Schrittrundung erhalten. SenseOffset und Layerwechsel erst bei wirklicher Aktivierung auslösen.

**Abnahme.** Bremsanforderungen an jeder möglichen bereits programmierten Schrittgruppe prüfen, einschließlich leer laufender Queue, wegfallender Reserve vor Freigabe, Pause/Wiederaufnahme, Stop, Richtungswechsel und Queue-Umlauf. Ein Verlust einer garantierten Reserve nach Freigabe muss als Fehler erkannt werden. Kein normaler Ablauf darf darauf angewiesen sein. Zeit und Weg bis zum Stillstand gegen den geltenden 0032-Vertrag ausweisen.

### C · Rückwärts bremsen, vorwärts beschleunigen

Für einen veränderbaren Abschnitt aus N Zügen gibt es N+1 Grenzen. Die linke Grenze ist fest, die letzte hat bei Queue-Ende oder Haltepunkt den Wert null. Alle Größen der folgenden Rechnung sind physische Bahngrößen. `C[i]` ist die maximale **quadrierte** Geschwindigkeit an Grenze i aus beiden Vorschüben, Achsgrenzen und Richtungswechseln. `L[i]` ist die Weglänge, `a[i]` die Beschleunigung und `b[i]` die positive Bremsverzögerung.

```text
R[N] = 0
für i von N−1 bis 0
    R[i] = min(C[i], R[i+1] + 2 b[i] L[i])

V²[0] = verbindlicher Eintritt²
falls V²[0] > R[0] ist der Entwurf unzulässig

für i von 0 bis N−1
    V²[i+1] = min(R[i+1], V²[i] + 2 a[i] L[i])
```

Der vollständige Durchlauf ist linear in N. Die lokale Spitzenrate ergibt sich aus dem kleinsten Wert von Vorschubgrenze, vorwärts erreichbarer Geschwindigkeit und rückwärts nötiger Bremsgrenze an jeder Position. Zwei niedrige Endraten allein verhindern noch keine kurze unnötige Spitze.

Auf dem AVR die gemeinsame physische Grenze auf **beide** Primärraten abbilden. Bei einem Achswechsel nie rohe Schritte/s gleichsetzen. Nach der Rundung in jedem Segment die beiden Ungleichungen für die Differenz der quadrierten Raten gegen `2 × Primärbeschleunigung × Schritte` prüfen. Produkte vor Überlauf schützen. Die tatsächlichen signierten XY-, Z- und E-Komponenten einschließlich der reduzierten Übergaberate nochmals prüfen. Eine abgesenkte Grenze kann Nachbarkorrekturen erzwingen. Für den eindimensionalen Testfall lautet die größte erreichbare nächste Ganzzahlrate bei n Schritten und Eintritt r genau `min(vMax, isqrt(r² + 2 a n))`. In beiden Richtungen an jeder Segmentgrenze ganzzahlig abrunden und die kleineren Raten verwenden. Ein begrenztes Verfahren mit nachgewiesener Obergrenze oder Verwerfen des Entwurfs ist erforderlich.

**Abnahme.** Ohne aktive Nebenlimits soll die volle Kette 12 × 16 die inneren Raten 2208, 3122, 3824, 4415, 4936, 5407 und spiegelbildlich zurück erreichen. Kein inneres Tal auf dieser Geraden außerhalb erklärter Quantisierung. Abweichungen zur unabhängigen Rechnung pro Schritt ausweisen.

### D · Planung und Timer1 atomar verbinden

- Im Vordergrund zuerst den ganzen zulässigen Bereich rechnen. Das heutige Festschreiben jedes Paares durch die klare Unterscheidung zwischen physisch fest, als Bremsweg garantiert und noch optimierbar ersetzen. Eine Geschwindigkeitsänderung darf keine Wirkung auf Geometrie, E-Rundungsreste oder die Reihenfolge der Befehle haben.
- Erster Versuch mit getrennten, kompakten Entwürfen für Eintritt und Austritt. Zu Beginn Positionen im Ring, Generationen, gültigen Bereich und verbindliche Eintrittsdaten aufnehmen. Nur unveränderliche Geometrie lesen. Kein Timerzugriff auf einen halben Entwurf. Nach erneuter Gültigkeitsprüfung in einem kurzen kritischen Abschnitt auf den fertigen Plan umschalten. Lebensdauer beider Speicherbereiche bis zur letzten Nutzung belegen. Ringumlauf einschließlich gleicher Slotnummer nach Wiederbelegung prüfen.
- Bei überholtem Entwurf den gültigen Plan beibehalten. Bereits angenommene Bewegungen genau einmal mit sicherer Trennung anfügen oder vor der logischen Annahme warten. [Motion.cpp](https://github.com/Nibbels/Repetier-Firmware/blob/de05cafd8ebd027636b58f34dd9d47d58209cdf0/Repetier/Motion.cpp#L170-L214) schreibt Ziel und E-Zustand bereits vor dem bisherigen Lookahead fort. Ein verworfener Rechenversuch darf weder einen Zug verlieren noch E doppelt buchen.
- Erst nach Gleichheit zum vollständigen Durchlauf Arbeit sparen. Rückwärtssuche an nachweislich unveränderten Grenzen beenden, vorwärts nur betroffene Profile erneuern. Keine unbeschränkte Wiederholung, keine Komplettkopie unter gesperrten Interrupts und kein Queue-Durchlauf in Timer1.

**Abnahme.** Zwischen jedem Lese-, Schreib- und Freigabeschritt Frontwechsel, Pause, Stop, Abbruch, Überlauf der Generation und Ringumlauf erzwingen. Timer1 muss stets einen vollständigen gültigen Plan sehen. Maximale Arbeit pro Einfügen, Neuberechnung, Verbrauch und Abbruch sowie längste IRQ-Sperre am gelinkten Programm erfassen.

### E · Welche Glättung bringt mehr als die Vorschau allein?

Drei Kandidaten auf demselben Testkorpus nacheinander vergleichen. Die Versuche E2 und E3 jeweils direkt gegen E1 auswerten. Nur die ausgewählte Lösung kommt in die Firmware.

| Versuch | Gezielte Änderung | Entscheidung |
|---|---|---|
| E1 · gesamte Queue | Trapez- bzw. Dreiecksprofil mit den Grenzen aus C. Keine zusätzlichen Filter. | Mindestkandidat und Basis für Kosten und Nutzen. Eine lange Gerade soll ohne erneutes Beschleunigen an inneren Grenzen durchlaufen. |
| E2 · unnötige Spitzen | Für kurze wechselnde Züge eine zweite, sanftere Erreichbarkeitsrechnung wie bei Klipper ausprobieren. Als Vergleich auch Marlins [lokale Begrenzung der Spitzengeschwindigkeit](https://github.com/MarlinFirmware/Marlin/blob/1f3bcf236341b088251353026ab3757dd101e4d4/Marlin/src/module/ft_motion/trajectory_trapezoidal.h#L50-L77) prüfen. | Nur übernehmen, wenn die zusätzliche Geschwindigkeitsvariation und die Extrusionsschwankung messbar sinken. Kein pauschales Absenken aller Vorschübe. |
| E3 · gemeinsame ruckbegrenzte Rampe | Erst exakt kollineare Züge mit gleichen Vorgaben und gleichem E-Verhältnis. Zustand aus Geschwindigkeit und Beschleunigung weitergeben, Ruck abschnittsweise konstant. Anschließend kompatible Sehnen unter allen lokalen Grenzen prüfen. | Bevorzugen, wenn die tatsächlichen Beschleunigungswechsel sinken, ohne unzulässige Zeit-, Bahn-, E- oder Kostenfolgen. Auch über kurze Segmente ohne Konstantfahrt testen. |

**E3 braucht einen eigenen Bremsnachweis.** Bei positiver Eintrittsbeschleunigung dauert es, bis die Verzögerung einsetzt. Die Formel aus C reicht dann allein nicht. Mit dem Zustand `(s,v,a)` je Phase und konstantem Ruck `j` für die Dauer `t` gelten

- `s' = s + vt + at²/2 + jt³/6`
- `v' = v + at + jt²/2`
- `a' = a + jt`

Die Phasen bis zum Halt mit `v=a=0` aus jedem erreichbaren Zustand einschließlich angefangener Schrittgruppen verifizieren. Bei zu kurzem Weg entfallen Phasen. Alle inneren Geschwindigkeits- und Beschleunigungsextrema, Übergaben, quantisierten Perioden und Extremwerte unter verringerter Sollrate prüfen. Das einfache Modell einer gesamten geraden Rampe mit 250 m/s³ und 1.000 mm/s² ergibt für die Strecke aus Abschnitt 1 rund 75,106 ms. Das ist eine frei gewählte Sensitivitätsrechnung und kein Maschinenparameter. Für die symmetrische Gerade ohne Konstantfahrt gilt in diesem Beispiel mit erreichter Maximalbeschleunigung `L = vSpitze²/a + vSpitze × a/j` und `T = 2 × (vSpitze/a + a/j)`. Eine Glättung kann Zeit kosten.

Bei unveränderter Rampendauer erreicht die normierte quintische Geschwindigkeit `10u³−15u⁴+6u⁵` den 1,875-fachen Spitzenwert der mittleren Beschleunigung. Daher reale Spitzen bei identischen mechanischen Grenzen vergleichen. Keine versteckte Beschleunigungserhöhung. Gemeinsame Zeitplanung darf weder geometrische Stützpunkte entfernen noch Extrusion, Z-Kompensation oder Ereignisse zusammenfassen. An echter Richtungsänderung zusätzlich die vektoriellen Achsgrenzen prüfen. Stetige Bahngeschwindigkeit allein garantiert keine stetige Achsgeschwindigkeit.

### F · Nachschub, Drosselung und SRAM getrennt entscheiden

1. **Nur die Planung ändern.** Zuerst 24 Bewegungen und zwei G-Codes beibehalten. Belegte, noch veränderbare und bereits garantierte Einträge getrennt ausweisen. Bei 23 veröffentlichten Einträgen plus neuem Zug und zwei geschützten Einträgen sind höchstens 22 veränderbar. Weitere Bindungen verkürzen diesen Bereich. Zusätzlich die nutzbare Strecke in mm und Zeit in ms messen. Der [RX-Ring](https://github.com/Nibbels/Repetier-Firmware/blob/de05cafd8ebd027636b58f34dd9d47d58209cdf0/Repetier/UsbSerial.h#L23-L29) puffert 127 nutzbare Bytes. Die Befehlsqueue puffert geparste Befehle. Bei 20.000 angebotenen Bytes/s und beispielsweise 20 Byte pro G1 kommen höchstens 1.000 G1/s aus diesem Strom. Für 100 mm/s auf 0,05-mm-Stücken wären 2.000 G1/s nötig. Mehr Puffer kann eine solche Dauerlücke nicht schließen. Nur ausführbare Bewegungen liefern Bremsweg.
2. **Nur die Drosselung ändern.** Für Belegung 0 bis 11, Warmup, Füllwechsel 9↔10 und zufällige Bursts die bestehende Regel gegen eine monotone, von gesicherter Restzeit und gemessener Nachfüllzeit abhängige Grenze vergleichen. Pacing darf bei mehr verfügbarem Vorrat nicht sprunghaft neue Täler erzeugen. Eine günstige ETA ist kein Bremsnachweis. Positive und negative Geschwindigkeitsänderungen getrennt melden.
3. **Erst dann Speicher umverteilen.** Am Referenzstand belegen Bewegungsqueue und Befehlsqueue je Board 1.565 bzw. 93 Byte, entsprechend 24 × 65 + 5 bzw. 2 × 45 + 3. Bei statisch gleichem Layout wären drei weitere Bewegungsslots 195 Byte, vier zusätzliche G-Codes 180 Byte. Vergleichspunkte im Hostmodell als Bewegungen/G-Codes sind 24/2, 27/2, 24/6 sowie ein gemeinsamer Kandidat nur bei nachgewiesenem Nutzen. Diese Werte sind Versuchsgrößen. Eine zusätzliche Bank mit zwei 16-Bit-Raten je Bewegung würde schon bei 24 Slots 96 Byte zuzüglich Verwaltung benötigen. Vor AVR-Versuchen Layout, Indexannahmen, Stack und ISR-Verschachtelung neu belegen. Die 3.649 Byte vor dem Stack auf RF2000v2 sind kein freies Budget.
4. **Distanz entscheidet.** Bei 100 mm/s und 1.000 mm/s² sind idealisiert 5 mm Bremsweg nötig, also 50 Stücke zu 0,1 mm. Selbst 24 vollständig nutzbare Stücke ergeben nur 2,4 mm. Bei 60 mm/s reichen rechnerisch 18 Stücke. Deshalb die Ursache jedes Einbruchs markieren und mehr Slots nur wählen, wenn sie den tatsächlich wirksamen Horizont verlängern. Keine spekulative Ausführung zustandsändernder G-Codes und keine Kürzung der benötigten DMS-Historie.

## 4 · Vergleich, der die Aussage „mindestens so gut“ prüfbar macht

**Vor dem ersten Kandidaten** Korpus, Konfigurationen, Messauflösung und zulässige numerische Abweichungen festschreiben. Zwei Versuchsreihen trennen die Algorithmen von den jeweiligen Systemgrenzen.

- **Planervergleich.** Identischer signierter Weg, gleiche realisierbare Übergangsgrenzen, Eintritt, Endhalt, nomineller Vorschub, Achsenlimits, verfügbare Vorschau in mm und gleiche Barrieren. Aus den fixierten Marlin- und Repetier-Quellen echte Kernel oder Firmware-Replays verwenden und gegenüber der Originalausgabe validieren. Eine nachgebaute Formel separat kennzeichnen. Klipper, Grbl und RepRapFirmware dienen zusätzlich als Verfahrensreferenzen.
- **Systemvergleich.** Eigene native Eckmodelle und aktivierte Optionen protokollieren. Bei Marlin Standardplaner mit klassischem Jerk und separat Junction Deviation samt Kurzsegmentoption, klassische S-Kurve sowie Fixed-Time mit Constant Jolt getrennt auswerten. Bei Repetier AVR und RFx-Altstand Mindestgeschwindigkeiten, feste Bereiche und tatsächlichen Vorschauumfang festhalten. Ortsabweichung, vereinigte oder ausgelassene Züge, Mindestschritte und andere Endgeschwindigkeiten offenlegen. Fehlende, nicht ausführbare oder ungleichartige Fälle bleiben offen. Fremde Host-CPU-Zeit nicht als AVR-Budget verbuchen.

| Lastfall | Vorgehen | Primäre Messgröße |
|---|---|---|
| Gerade und spätes Bremsziel | Einzelzug und identische Zerlegung bis zur vollen Queue, wechselnde Längen, nachträglich sichtbare langsame Ecke, Ende ohne neuen Befehl | Innere Täler, Zusatzzeit, frühester und spätester nötiger Bremspunkt |
| Kurve und Richtungswechsel | Gleiche Polygonzüge pro Vergleich, mehrere Radien und Sehnenlängen, 45°/90°/180°, kurze Zickzackfüllung, Achswechsel | Vektoränderung, zusätzliche Geschwindigkeitsvariation, Zahl der Beschleunigungswechsel |
| Material und erste Schicht | XY/E mit kleinen E-Resten, Travel, Retract, E-only, Wechsel der E-Richtung, Advance an/aus, Z, ECMP, SenseOffset, Feedwechsel einschließlich M220 | Soll/Ist je Achse, vorzeichenrichtige E-Bilanz je Grenze, Druckvorlauf, E-Rückstand und spätester Ausgleich |
| Versorgung und Unterbrechungen | Leerstart und vorbereiteter Vorrat getrennt, dichte und stoßweise ASCII- und Binary-V2-Folgen, Resend, Queue leer/voll/Umlauf, kalte Achse, Pause, Stop, Fehler | ACK und Übernahme, Mindestvorrat, Leerlaufdauer, Bremsweg, Dienstlücken und Fristüberschreitungen |

**Messvorschrift.** Zuerst mit dem ungegliederten bzw. unabhängig begrenzten Sollprofil vergleichen. Für gleiche Wegpositionen die Gesamtvariation `Σ |v[k+1]−v[k]|` und deren Überschuss gegenüber der Referenz bilden. Zusätzlich tiefstes unnötiges Tal, Zeit unter der erreichbaren Geschwindigkeit, Gesamtzeit und Anzahl der Wechsel zwischen Beschleunigen und Bremsen angeben. Bewusste Halte separat erfassen. An den tatsächlichen Pulsen identische Weg- bzw. Zeitfenster zur Rekonstruktion benutzen und Rohabstände aufbewahren. Gruppierung und Rundung dürfen weder als Schwingung fehlinterpretiert werden noch echte Dienstlücken verdecken.

**Entscheidungsregel.** Bei identischen zulässigen Bedingungen pro Lastklasse mit jeder gültigen Referenz vergleichen. Glatter durch bloßes Langsamerfahren genügt nicht. Bei gleicher Fahrzeit darf die vermeidbare Variation nicht größer sein, bei gleicher Glätte die Zeit nicht länger. Zusätzlich die absoluten Werte für feste Vorgaben berichten. Bei Zielkonflikten die Kurve aus Fahrzeit gegen Variation vorlegen. Keine Mittelung über kritische Einzelfehler, keine nachträglich gewählte Toleranz. Unerfüllte Gleichwertigkeit, unerreichbare Ziele oder untragbare Kosten erfordern eine begründete Ownerentscheidung. Erst dann darf Task0044 abgeschlossen werden.

## 5 · Prüfreihenfolge und Übergabe

- [Bestehende Replays](https://github.com/Nibbels/Repetier-Firmware/tree/de05cafd8ebd027636b58f34dd9d47d58209cdf0/tests) für Queue-Junction, Energieperioden, Stop-Tail, G1-Pacing, Queue-Witness, heterogene Ketten, Task0043-Cursor und Pause beibehalten und gezielt erweitern. Historische Paarergebnisse und neue Kettengarantien getrennt nachvollziehbar halten.
- Den [96-G1-Nachweis](https://github.com/Nibbels/Repetier-Firmware/blob/de05cafd8ebd027636b58f34dd9d47d58209cdf0/coordination/tasks/Task0032-g1-stream.md) und die [Nachfüllmessung](https://github.com/Nibbels/Repetier-Firmware/blob/de05cafd8ebd027636b58f34dd9d47d58209cdf0/coordination/tasks/Task0032-planner-refill.md) ausbauen. 250.000 Baud, 127 Byte Hostkredit und 20.000 angebotene Bytes/s als bestehendes Lastprofil. Empfang bis zum letzten ausgegebenen Schritt verfolgen. Vorbereitete Historie getrennt von real empfangenen Befehlen zählen. Zusätzlich 64/128/256-Schrittfolgen und kurze, nicht gleichartige Segmente aufnehmen.
- Für jedes Board Zeit auf dem gelinkten Programm, analytische Obergrenzen und synthetische Annahmen getrennt ausweisen. Vordergrundarbeit pro Nachlieferung, Timer1/Advance, UART, Stack, SRAM, Flash, Thermik, DMS, Watchdog und Erholung nach Lastspitzen gemeinsam prüfen. Alle bestehenden kanonischen, nativen, CMake-, Recovery-, Paar- und Simulationsprüfungen für den ausgewählten Kandidaten und den integrierten Stand ausführen.
- Eine Produktionslösung und eine feste Queue-Aufteilung auswählen. Kein dauerhafter zweiter Planer, kein Modusmenü. Die spätere physische Prüfung vergleicht identische Testkörper, Material, Vorschub und Maschineneinstellungen auf Ringing, sichtbare Segmentgrenzen und Extrusionsgleichmäßigkeit. Softwaredaten allein belegen keine wackelfreie Mechanik.
