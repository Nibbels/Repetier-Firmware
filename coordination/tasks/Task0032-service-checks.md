# Task0032 · Einzelne E-Schritte und Abschaltpfade

Stand 21. Dezember 2026. Die verknüpften Befunde beziehen sich auf die [gesicherten Bilder #2977 und #1413](Task0032-filter.md). Die in diesem Text verlinkten Versuchsprogramme liegen im Diagnosezweig. H1 und H3 bleiben offen.

## Welcher Schritt fehlt?

Für den offenen Saldo `p` und den Druckvorlauf `L` ist `q = p − L` die Differenz zwischen gebuchter Basis einschließlich ECMP und physischer Nettoausgabe. Bei `p = +1` fehlt genau dann ein positiver Basisschritt, wenn `L = 0`. Ein Vorlaufwechsel ändert `p` und `L` um denselben Betrag. Die positive Basisschuld kann durch einen Vorwärtspuls oder einen negativen Basisauftrag verschwinden. Die Unterscheidung ist für den [Fall mit 281,076 ms über 1.540 X-Flanken](Task0032-horizon.md) entscheidend. Im unveränderten RF1000-Simulator verrechnet der nächste negative Auftrag den positiven Schritt.

Die [Vorgabe zur Sendepause](Task0032-point5.md#h1--ein-e-mikroschritt-und-die-endsumme) bleibt erhalten. Bei einer offenen Einheit gegen die aktuelle oder unbekannte Richtung darf Advance auf die Fortsetzung warten. Ein expliziter Abschluss muss weiterhin ausgleichen. Eine Sperre kann einen Saldo verwerfen. Ein anschließend leerer Saldo allein belegt daher keinen erfolgreichen Abschluss.

## Ab wann gilt eine Zeitgrenze?

[5.376 Prüfungen am tatsächlichen C++-Treiber](https://github.com/Nibbels/Repetier-Firmware/blob/e57f750c927d2516759428635c5459ec48b45e11/tools/task0032-e-episodes.py) mit Registermodell decken beide Vorzeichen, unbekannte und entgegengesetzte Richtung, 64 Phasen und die Intervalle 36, 40 und 255 ab. Geprüft sind Gegenbuchung, gleichgerichteter Nachschub, expliziter Abschluss, kurzzeitige Freigabe, bereits gesetzte Richtung, Sperre und Betrieb ohne Advance. Bei 16 kurzen Überschreitungen auf zwei Schritte vor dem Vergleich bleibt jede Ausrichtung aus, wenn die nächste Buchung den Betrag gleich wieder auf eins senkt. Ist DIR bereits ausgerichtet, erhält auch die verbliebene Einheit einen Puls.

Beginnt der offene Saldo beim Vorzeichen `s` mit `p = s` und Vorlauf `L₀`, zählt `A` die seither gebuchte vorzeichenbehaftete Basis einschließlich ECMP. Bis zum ersten Puls oder Verlust dieses Vorzeichens gilt

`s·p = 1 + s·A + s·(L − L₀)`.

Für `0 ≤ L ≤ Lmax` genügt bei positivem Vorzeichen `A ≥ L₀ + 1`. Bei negativem Vorzeichen genügt `−A ≥ Lmax − L₀ + 1`. Solange diese Bedingung hält, bleibt der Betrag mindestens zwei. Bleibt der Vorlauf durchgehend null, genügt in beiden Richtungen eine weitere gleichgerichtete Einheit. 132.488 Grenzfälle prüfen beide Extremwerte des linearen Ausdrucks. Die Bedingung ist hinreichend. Gleichgerichtetes DIR oder ein Abschluss können eine frühere Ausgabe erlauben.

Unter den [bisherigen Dienstannahmen](Task0032-point5.md#e-dienst-bei-beliebig-langen-folgen-von-warteschlangensegmenten) beginnt die Rechnung bei wirksamer Timerfreigabe. Vorausgesetzt sind insbesondere ein fortlaufend berechtigter Saldo mit demselben Vorzeichen, ein intakter Timer, unveränderte Kalibrierung, ungestörte Zuständigkeit und die jeweiligen Obergrenzen für Auswahl und Bedienung von Compare A. `R` umfasst diese beiden Zeiten. `F` ist der Anlaufaufwand, `B` der Aufwand je Pulsblock. Bei den hier gewählten Intervallen ist `F + B = 3R + 5505`.

| Board | Intervall | R in Takten | Bis zum ersten Puls in Takten | Bei 16 MHz |
|---|---:|---:|---:|---:|
| RF1000 | 36 | 4.093 | 17.784 | 1,1115 ms |
| RF2000 | 36 | 4.670 | 19.515 | 1,2197 ms |
| RF2000v2 | 40 | 4.670 | 19.515 | 1,2197 ms |
| RF2000-X44 | 36 | 4.250 | 18.255 | 1,1409 ms |

Für die Zeit bis zur Freigabe fehlt eine allgemeine Grenze. Auch eine lange X-Fahrt kann ganz ohne weitere E-Buchung ablaufen. Die Tabelle gibt weder die gesamte Wartezeit einer einzelnen Filamenteinheit noch eine mechanische Toleranz an.

## Versuche zur früheren Ausgabe

[Die getrennte Basisbilanz](https://github.com/Nibbels/Repetier-Firmware/blob/e153b22f11367d634cf35cf3a0671b3bc8dd54e3/tools/task0032-e-base.py) durchläuft 348 Fälle pro Regel im idealisierten Timer-Modell. Ein positiver Puls bedient die älteste offene positive Einheit, eine negative Basisbuchung tilgt die jüngste. Diese Zuordnung dient der Zeitmessung. Alle 1.044 gemeinsamen Ergebniszeilen stimmen in den bisherigen Feldern mit den entsprechenden drei Regeln des [früheren Vergleichs](Task0032-horizon.md) überein. Alle Endpositionen und Bewegungszeiten bleiben erhalten.

| Versuch | Größte X-Distanz bis zur positiven Ausgabe | Positive Verrechnungen | E-Rückpulse | DIR-Ausrichtungen | Compare-A-Aufrufe |
|---|---:|---:|---:|---:|---:|
| Aktuelle Regel | 1.676 | 45 | 32.442 | 12.802 | 167.238 |
| Zusätzlich `q > 0` | 1 | 0 | 32.481 | 12.890 | 168.966 |
| Beide Vorzeichen sofort | 1 | 0 | 33.676 | 15.306 | 181.112 |

In der zweiten Zeile erzeugen elf Folgen mehr Rückpulse und eine Folge weniger. Insgesamt kommen 39 hinzu. Die 48 Wechsel aus Druck und Leerfahrt und die 40 Raster- und Geradenfolgen behalten ihre Pulszahlen. Im langen Beispiel kommt der positive Puls nach 2.704 idealisierten Takten an derselben X-Position. Ein späterer Rückpuls gleicht ihn aus. Die gemessenen Zeiten des idealen Timers eignen sich nicht als AVR-Grenze.

**Richtungskosten.** Dreimal −2 und +1 mit genügend Abstand erlauben sechs Ausrichtungen. Die bisherige Rechnung deckt dafür vier ab. [Eine alternative Abschätzung](https://github.com/Nibbels/Repetier-Firmware/blob/6da96be6fbf11ae5e1dbffd19934236792210467/tools/task0032-e-base-bound.py) verlangt für jede zusätzliche schwache positive Ausrichtung seit der letzten negativen mindestens eine positive Basisbuchung. Der Prüfer untersucht 58.821 Folgen mit 33 Startzuständen je Anfangsvorlauf. Je Board steigt die DIR-Obergrenze in fünf von 45 festen Fenstern. Die berechnete Zahl der Compare-A-Aufrufe steigt in diesen Fenstern nie. Für eine geänderte Firmware wären die neuen Ausführungskosten und Salden erneut nachzuweisen.

**Herkunft des Restsaldos.** Die breite Freigabe verletzt den bestehenden Test `advance-timer`. Ein [Merkmal für die letzte gewöhnliche Hostbuchung](https://github.com/Nibbels/Repetier-Firmware/blob/25e3e880d0b0264143284e429b0909dd63409e4e/tools/task0032-e-base-queue.py) besteht alle 18 ausgewählten Bestandstests und [688.128 Registerfälle](https://github.com/Nibbels/Repetier-Firmware/blob/25e3e880d0b0264143284e429b0909dd63409e4e/tools/task0032-e-base-clock.py). [Die Gegenprobe mit wechselnder Herkunft](https://github.com/Nibbels/Repetier-Firmware/blob/5a9db468889be5461407c982bb23a26b987d2757/tools/task0032-e-base-transitions.py) zeigt trotzdem eine Lücke. Während einer laufenden Abkühlzeit bleiben von zwei positiven internen Schritten nach einer negativen Hostbuchung noch +1 übrig. Allein der letzte Schreiber erteilt dafür eine Hostfreigabe. Das ist eine mögliche Folge am Treiber. Ihre Erreichbarkeit mit realen G1-Zeiten ist offen. Die Richtungspolitik bleibt unverändert.

## Serielle Abschaltung und Stack

[Die erweiterte Prüfung](https://github.com/Nibbels/Repetier-Firmware/blob/309b202ddbd7704150dce9e0407717a36c339807/tools/task0032-serial-reset.py) verfolgt auf #2977 den maskierten Aufruf aus `resetFromSerial` und dessen Zuordnung zu den beiden Aufrufkontexten. Sie prüft je Board 56.320 Kombinationen aus TX-Status, 256 Flagwerten, fünf Recovery-Phasen, elf Druckzuständen und zwei Watchdogzuständen sowie 44 Direkteintritte. Insgesamt bestehen 225.456 simulierte Eingaben und 32 Negativkontrollen. Darunter sind ein fehlender serieller Aufruf im Bericht und ein falscher Interruptzustand am Eintritt. Die Stichprobe enthält auch künstlich zusammengesetzte Zustände.

Die Zeiten für zugelassene Abschaltungen reichen vom jeweiligen Funktionseintritt bis zum letzten erforderlichen Low-Schreibzugriff an den Heizerausgängen. Der serielle Vorlauf beträgt hier 39 Takte. Leitungszeit, Parser, mögliche Interrupts vor CLI und elektrische Reaktionszeit sind ausgeklammert.

| Board | Takte ab seriellem Aufruf | Takte ab `emergencyStop` | Stack seriell direkt / über `serviceEmergencyInput` | Stack UI-Aufruf / UI-Sprung | Tiefster Tabellensprung |
|---|---:|---:|---:|---:|---:|
| RF1000 | 67 | 28 | 1.413 / 1.417 | 937 / 921 | 1.584 |
| RF2000 | 69 | 30 | 1.431 / 1.434 | 950 / 934 | 1.598 |
| RF2000v2 | 69 | 30 | 1.431 / 1.434 | 950 / 934 | 1.598 |
| RF2000-X44 | 62 | 23 | 1.426 / 1.430 | 950 / 934 | 1.596 |

[Die getrennte Stackrechnung](https://github.com/Nibbels/Repetier-Firmware/blob/ad66d1e666618305164627fd229c3ea0d111b8db/tools/task0032-stack-targets.py) enthält die drei Rücksprungbytes des EICALL und verfolgt die Stacktiefe über alle 13 Tabellen mit 269 Einträgen je Bild einschließlich Trampolinen. 32 Negativkontrollen schlagen wie erwartet an. Ausgehend von `manageTemperatures` braucht der tiefste Tabellensprung weitere zwölf Byte. Der globale Pfad über `checkAbsoluteCutoff` bis `failHeaterLease` braucht 100 Byte. Der Abstand von 88 Byte schafft keine neue Reserve. Mit der bisherigen bedingten IRQ-Annahme von 144 Byte bleiben im ungünstigsten Gesamtfall auf RF2000v2 weiterhin 620 Byte. ABI, unbeschädigte Rücksprungadressen, EIND, indirekte Registerzugriffe und IRQ-Voraussetzungen bleiben gesondert zu prüfen. P0 bleibt bei 20 von 48.
