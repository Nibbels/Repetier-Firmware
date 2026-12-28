# Solo X44 · Welche SenseOffset-Zweige passen zusammen?

**Drei der vier Aufrufe von `senseContextLocked` benötigen höchstens 224 statt 279 eigene Takte.** Diese Grenze gilt auch während einer laufenden Queue-Fahrt mit aktiver Kompensation. Am vierten Aufruf bleiben 279 Takte möglich. Weder eine stehende Achse noch eine leere Queue wird für die Spalte `any` vorausgesetzt.

Der [Prüfer](solo_tx_sense.py) übernimmt den [Vordergrund](solo_tx_foreground.md) von #2995 und untersucht die [31 auffälligen DMS-Adressen](solo_tx_spacing.md). Er wertet die 1.409 Zustände in `Commands::serviceStrainGauge` für jede Fortsetzungsadresse und jede der ersten sieben Öffnungen erneut aus. Die Gegenprobe `raw` reproduziert alle 217 bisherigen Grenzen. F(n) enthält die eigenen Takte des Vordergrunds bis zur n-ten Auswahl. Weitere Timer1-Aufrufe und andere Unterbrechungen kosten zusätzlich Zeit.

| Beginn und Grenze | raw | any | running | still | off |
|---|---:|---:|---:|---:|---:|
| 0x91e0 F(1) | 341 | 286 | 286 | 160 | 43 |
| 0x92aa F(1) | 352 | 297 | 297 | 173 | 57 |
| 0x9338 F(1) | 323 | 323 | 323 | 148 | 26 |
| 0x93aa F(1) | 453 | 377 | 377 | 162 | 45 |
| 0x9d1e F(1) | 244 | 244 | 244 | 171 | 63 |
| 0x9d1e F(3) | 698 | 502 | 502 | 471 | 109 |

## Ableitung für `any`

Es gelten die gewöhnlichen Register- und Speicherregeln des gelinkten Programms. Die Interrupts stellen die unterbrochenen Register wieder her. Stackrahmen und Objekte bleiben beim vorgesehenen Eigentümer. Der DMS-Dienst läuft im Vordergrund ohne Wiedereintritt. Der Prüfer kontrolliert die direkten Schreibstellen. Die Zuordnung indirekter Zugriffe folgt den Eigentümern im Quelltext.

- **Aufrufargument.** Bei 0x9460 und 0x97c0 lädt der Vorgänger null in r24. Bei 0x93c4 ist r24 das unveränderte Nullergebnis von `ANDI` und `BREQ` bei 0x93b0/0x93b2. Damit bleibt `requireExecuted` in r17 null. Die Sprünge 0x206bc → 0x206c4 und 0x206e0 → 0x20732 umgehen die zusätzliche Prüfung bereits ausgeführter Schritte. Bei 0x9368 wird eins übergeben. Hier bleibt die volle Schranke bestehen.
- **Bereits abgelehnte Prüfung.** Bei 0x9458/0x945a steht `ready` und bei 0x97d6/0x97d8 `valid` spätestens vor dem relativen Sprung auf null. `IN` und `CLI` lassen r24 unverändert. Damit sinkt F(4) am ersten Paar auf 47 und am zweiten auf 22 bzw. 23 Takte.
- **Ereignisse.** Das lokale Byte Y+21 erhält `Confirmed` nur bei 0x968e nach dem Test auf Phase 4. Um danach bei 0x978e `Started` zu ergänzen, müsste dieselbe, im Vordergrund verwaltete Phase bei 0x9286 bereits 3 sein. `Published` wird separat mit dem Wert 2 geschrieben. Es kann mit `Started` zusammenfallen. Beide schließen `Confirmed` aus. Bei 17 Fortsetzungen muss der Weg über 0x92a8 und damit über `Published` geführt haben. Auch nach 0x93d2 ist 0x9400 → 0x9402 erzwungen. Bei unmittelbarer Fortsetzung an 0x93aa bleibt ein eigenständiges `Confirmed` möglich.
- **Geänderter Offset.** Der Pfad über 0x9dc2 setzt in `revokeObservationLocked` beide unteren Bits von 0x0439. Die einzige direkte Schreibstelle außerhalb des Dienstes ist 0x1ebe4, unmittelbar nach `ORI 3`. Auch eine Unterbrechung nach 0x9ddc kann diese Bits bis zum Test 0x93b2 nicht löschen. Der folgende Zweig geht deshalb zu 0x93b4. Der Weg mit unverändertem Offset darf weiter zur langen Kontextprüfung führen. Das senkt F(3) ab 0x9d1e.

## Bedingte Vergleichsfälle

`running` betrachtet normalen Druck mit aktiver Kompensation und freigegebenen Befehlen ohne Pause, Stopp, Fehler, Kalibrierung oder Startlinie. Die Rechnung nutzt davon nur 0x0488 ungleich null, `commandsBlocked()` falsch, 0x0aa2 null, `heatingInhibited()` falsch und 0x0809 null an den jeweiligen Prüfungen. E bleibt zulässig. Keine Annahme erzwingt die thermische Bereitschaft, das Schichtminimum oder eine positive Geschwindigkeit. F(1) ab 0x90f0 sinkt von 155 auf 146 Takte.

`still` setzt ausschließlich bei direkter Fortsetzung auf einem der fünf angegebenen CLI voraus, dass `queuedMotionMoving()` im selben gesperrten Abschnitt falsch ist. Beispielsweise genügt ein fehlender aktiver Queue-Zeiger während dieser Prüfung. Der Kontext endet dann über 0x206b8 → 0x2065e innerhalb von 104 Takten. Bei 0x9d1e gilt nur 0x9d8e → 0x9ddc. Die Voraussetzung wird weder auf einen vorangehenden Befehl noch auf spätere Aufrufe übertragen.

`off` setzt voraus, dass `senseForegroundReady()` während des gesamten Dienstes falsch bleibt, etwa wegen ausgeschalteter Kompensation. Das erzwingt die negativen Prüfungen vor der Kontextabfrage, vor der Übernahme und beim Abschluss. Nach dem Widerruf bei 0x92c8 scheitert auch die Prüfung auf einen sauberen Dienst bei 0x9344. Der Prüfer behält selbst die späten Fortsetzungsadressen als konservative Vergleichsfälle. Diese Zusatzannahme folgt aus einer belegten Queue allein nicht.

Alle Werte sind obere Grenzen im jeweiligen Modell. Die Prüfung umfasst weder eine Hardwaremessung noch eine Freigabe.
