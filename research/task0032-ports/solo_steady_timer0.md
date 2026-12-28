# Solo X44 · Timer0 auf der 80-mm-Geraden

**Bei exakt 10.190 X-Abständen zu 1.072 Takten beansprucht Timer0 unter den folgenden Bedingungen mindestens 1.146.528 Takte.** Damit bleiben 9.777.152 Takte für Timer1, selbst wenn UART und Hauptprogramm kostenlos sind. Die [frühere Rechnung](solo_due.md) ließ 10.015.329 Takte zu. Die neue Rechnung verwendet die E-Phase der Geraden und die Lage der X-Flanken relativ zu den PWM-Diensten.

## Geltungsbereich

Wie in der [Langfahrt](solo_group_long.md) liegen die Schnitte bei X[1000] und X[11190], nullbasiert. Die 12.191 positiven X-Schritte und 896 positiven Grundbuchungen gehören zu einem G1 mit F5880. Jeder X-Abstand im Fenster beträgt mindestens 1.072 CPU-Takte. Ein X-Schritt gehört zum normalen Timer1-Pfad des Einzelschrittprogramms. Vorausgesetzt sind stabiler Vorhalt 21, kein ECMP-Zusatz, kein Eigentümerwechsel, durchgehend betriebsbereite Achsen, kein Richtungswechsel, keine Störung, kein Neustart und keine konkurrierende Buchung. Am linken Schnitt ist die E-Ausgabe positiv ausgerichtet, ohne offene Schritte oder Restwartezeit und mit gesperrtem OCIE0A. Das E-Intervall bleibt 36 Timer0-Ticks.

Es gelten die [Bedingungen für den Interruptzugang](solo_signed_service.md), gültige Objekt-, Register- und Stackzugriffe, dieselben Vektoren und Prioritäten und ein laufender Timer0 mit Vorteiler 64. Insbesondere bleiben COMPB und Überlauf freigegeben. OCR0B wird vor der nächsten Gleichheit fortgeschaltet und der Überlauf vor dem nächsten quittiert. Diese [Rasterbedingungen](solo_timer_chunks.md) sind für die geänderten Programme Voraussetzungen. Der ADC läuft nach dem Warmstart mit Vorteiler 128 und ohne fremde Zugriffe. Ein erfolgreicher Zugriff startet den nächsten Einzelwert. Vom Neustart bis zur Bereitschaft genügen für alle Phasen höchstens 14 × 128 Takte. Bei genau gleichzeitigem Lesen wird vorsichtshalber ein ausgebliebener Messwert zugelassen.

## E-Puls und Abschalten

Der [Prüfer](solo_steady_timer0.py) bindet ELF-Text und Maschinenlisting. Die verknüpften Bytes von COMPA, Überlauf und `ExtrusionOutput::startTimer` stimmen in allen fünf Bildern überein. Für COMPA zählt er den ausgerichteten positiven Pfad einschließlich der acht Schleifendurchläufe bei STEP und den Rückweg bei leerem Saldo. Beide Wege kosten einschließlich Eintritt, JMP und RETI jeweils 231 und 145 Takte. Nach dem Puls bleibt der Vergleich bis zum Ende der Wartezeit aktiv. Bleibt der Saldo leer, schaltet erst der nächste Aufruf ab.

Der Prüfer wiederholt je Bild die gesonderte Prüfung der Timer1-Öffnung, der COMPA-Vergleichsstellen und der Vordergrundsperren einschließlich vier zusätzlicher Takte pro EECR-Schreibzugriff. Bis zur Auswahl eines sichtbaren, freigegebenen A-Flags gilt die Grenze R aus der Tabelle. Für die Wiederfreigabe werden auch die neun Takte bei Übernahme eines alten Ziels angesetzt. Ab Grundbuchung reichen bis zum Ende des ersten A höchstens S = Sperre + 3 × 64 + R + 262 + 9. Bis zum Abschalten reichen S + 38 × 64 + R + 262 + 9.

| Bild | Timer1-Sperre | R | S | Bis Abschaltung |
|---|---:|---:|---:|---:|
| #2995 | 1.378 | 3.963 | 5.804 | 12.470 |
| level | 1.411 | 3.963 | 5.837 | 12.503 |
| directcheck | 1.397 | 3.937 | 5.797 | 12.437 |
| levelreuse | 1.412 | 3.967 | 5.842 | 12.512 |
| levelinline | 1.397 | 3.937 | 5.797 | 12.437 |

Die Grundbuchung k erfolgt zwischen der vorigen X-Flanke und X[⌊k × 12.191 / 896⌋]. Im Ausschnitt liegen 749 Buchungen zu X[1006] bis X[11184]. 294 Abstände umfassen 13 X-Schritte, 454 umfassen 14. Es bleiben also mindestens 12 × 1.072 = 12.864 Takte von Buchung zu Buchung. Aus dem leeren Anfangszustand folgt induktiv, dass vor jeder weiteren Buchung auch der Abschaltaufruf abgeschlossen ist. Am rechten Rand bleiben noch mindestens 6 × 1.072 = 6.432 Takte. Sie decken S. Es zählen **749 Pulse und 748 Abschaltungen**, zusammen 281.479 Takte.

## PWM und Überlauf

Bei Dauer t passen mindestens b = ⌊t / 4.096⌋ − 1 vollständige B-Dienste und o = ⌊t / 16.384⌋ − 1 vollständige Überläufe zwischen die X-Schnitte. Pro Quelle wird der letzte im halboffenen Fenster fällige Termin ausgelassen. Alle früheren haben ihre Rasterfrist innerhalb des Fensters. Ein bereits angetretener Timer0-Dienst kann wegen seiner durchgehenden Interruptsperre keine X-Flanke umschließen. Das gilt auch bei Überhang eines früheren Dienstes am zugehörigen Flag.

Im Graph von B werden die Mindestkosten für jede der 144 Kombinationen von acht Maschinenstellen berechnet. Die Aufschläge addieren sich auch bei Zusammentreffen. Die Grundkosten sind 235, ein Tastenscan kostet zusätzlich 69, eine erfolgreiche ADC-Probe 29 und jede 32. erfolgreiche Probe weitere 170. Ein Heizrahmen kostet zusätzlich 28 je 128 Aufrufe, der Kompensationstakt 29 nach abwechselnd 62 und 63 Aufrufen, der Scan-Takt 6 je 39. Beim 391er-Zähler spart der Aufruf bei 196 drei Takte, der Rücksetzaufruf bei 391 kostet zehn zusätzliche. Für den Abzug gilt die aufgerundete Anzahl, für positive Aufschläge die jeweils kleinste mögliche Zahl bei unbekannter Phase. Der Heizungszähler steigt um zwei, also entfallen zwei Tastenscans auf je vier Aufrufe. Die Überläufe kosten je 80 zuzüglich fünf je Übertrag bei Addition von drei modulo 125.

## Wie eine ausgelassene ADC-Probe den X-Takt einschränkt

Vom B-Flag bis zum Ende des zugehörigen Dienstes kann **höchstens eine X-Flanke** liegen.

1. Im vollständigen Timer1-Graphen prüft das Skript für beide X-STEP-Stellen, dass kein Weg vom Eintritt ohne die erste Öffnung zu einer dieser Stellen führt. Ab jedem direkten Nachfolger einer solchen Stelle ist keine der beiden Stellen mehr erreichbar. Die Timer1-Selbstsperre gilt auch bei erneutem Timer1-Flag. Nur ein schon laufender Timer1 kann nach Ankunft des B-Flags noch eine Flanke vor B ausgeben.
2. Jeder neue normale Timer1 erreicht vor X drei offene Befehlsgrenzen nach SEI und dem ersten NOP. Der verknüpfte Graph bestätigt diese Grenzen und die Selbstsperre. Solange B wartet, kann hier nur COMPA vor B gewinnen. Im betrachteten E-Zustand gibt A entweder einen Puls aus oder schaltet bei leerem Auftrag ab. Nach dem Puls liegt das neue Ziel 37 Timer0-Ticks weiter. Während eines A und eines fortgesetzten NOP kann dieses Ziel noch nicht wieder fällig sein. Nach Abschaltung gibt es zwischen den Öffnungen keine neue Freigabe. Ein zweites A kann die nächste Grenze daher nicht belegen. Die Pflicht zur Ausführung eines Befehls nach RETI ist mit dem nächsten NOP erfüllt.
3. Trifft B erst während oder nach dieser Öffnung ein, gilt der Timer1 bereits als laufend. Ein niedriger priorisierter, schon ausgewählter Dienst kann die Auswahl von B verzögern, selbst aber keine X-Flanke ausgeben. B selbst ist nicht verschachtelbar. Vorausgesetzt bleiben die geprüften E-Zustände, der freigegebene, unverlierbare B-Auftrag und X ausschließlich an den beiden STEP-Stellen. Die direkten TIMSK0- und TIFR0-Schreiborte werden geprüft. Die Initialisierung und der terminale Reset liegen außerhalb des Fensters.

Für zwei aufeinanderfolgende B-Flags im Abstand 4.096 kann der zweite Zugriff erst 153 Takte nach seinem Flag lesen. Nach dem Neustart der Wandlung im ersten B bleiben noch mindestens 72 Takte bis RETI, mit Tastenscan 141. Fehlt bei der zweiten Abfrage ein Ergebnis, muss daher das Intervall vom ersten Flag bis zum Ende des ersten B mindestens 4.096 + 153 − 1.792 + 72 = 2.529 Takte lang sein. Bei höchstens einer X-Flanke schneidet dieses Intervall höchstens zwei X-Abstände positiver Länge. Es verbraucht mindestens **385 Takte über zweimal 1.072**, mit Tastenscan 454.

Zwei unmittelbar aufeinanderfolgende Fehlproben sind ausgeschlossen. Vom Flag eines erfolgreichen B bis zur Bereitschaft seiner nächsten Wandlung genügen sogar bei später Fortschaltung von OCR0B höchstens 4.032 + 1.567 + 1.792 < 8.192 Takte. Die zum Nachweis verwendeten Intervalle sind damit disjunkt. Auch wenn sie denselben X-Abstand schneiden, überschreitet die Summe ihrer positiven Mehrzeiten je Teilstück gegenüber 1.072 nie die Mehrzeit des gesamten Abstandes.

Die erste Probe im Ausschnitt bleibt frei. Für m weitere Fehlproben gilt mit T = 10.190 × 1.072 daher

```text
385 m + 69 max(0, m − ⌈b/4⌉) ≤ t − T
```

Die Vorgänger ohne Tastenscan bilden benachbarte Paare, in denen höchstens einer einen Ausfall verursachen kann. Unter b−1 Vorgängern werden höchstens ⌈b/4⌉ solche Paare angeschnitten. Bei genau T bleiben mindestens 2.664 erfolgreiche Proben in 2.665 Diensten. Ohne das Argument über X bleiben nur ⌊b/2⌋ erfolgreiche Proben und damit 1.100.760 Takte Mindestbedarf bei T. Ohne Annahme laufender ADC-Umsetzungen bleiben 1.055.162.

## Ergebnis für die unveränderte Timer1-Arbeit

Bei genau T ergeben sich für B mindestens 811.774 und für die 665 Überläufe mindestens 53.275 Takte. Die folgende Rechnung hält die je Bild gemessene Timer1-Eigenzeit fest. Für längere Dauer wächst die Zahl periodischer Dienste, zugleich können mehr ADC-Proben ausfallen. Deshalb prüft das Skript die ganzzahligen Abschnitte zwischen allen Änderungen beider Größen. Ein einfacher monotoner Fixpunkt wäre hier unbegründet.

| Bild | Timer1 eigen | Fehlende Takte bei T | Mindestdauer in Takten | Obergrenze in mm/s |
|---|---:|---:|---:|---:|
| #2995 | 12.627.262 | 2.850.110 | 13.955.955 | 76,667 |
| level | 10.361.372 | 584.220 | 11.506.682 | 92,986 |
| directcheck | 10.166.426 | 389.274 | 11.311.004 | 94,594 |
| levelreuse | 10.096.432 | 319.280 | 11.240.756 | 95,185 |
| levelinline | 9.811.112 | **33.960** | **10.957.424** | **97,647** |

Geschwindigkeiten sind gerundet. Bei `levelinline` liegen die 9.811.112 Takte unter der alten Obergrenze. Auch die Rechnung mit lediglich jeder zweiten erfolgreichen Probe würde diese Variante noch zulassen. Der zusätzliche Ausschluss folgt aus der gemeinsamen Betrachtung von X-Flanken und ADC-Zeit.

Alle fünf vollständigen Spuren haben je 749 Pulse und 749 Abschaltungen im Ausschnitt, jeweils zusammen 281.624 Takte. Von den 4.153 vollständig im Ausschnitt gelegenen B-Intervallen bei `levelinline` enthalten elf eine X-Flanke und die übrigen keine. Das längste dauert 800 Takte. Das sind Beobachtungen. Die Rechnung verwendet die verknüpften Pfade und die genannten Bedingungen. Bei unveränderter Timer1-Arbeit kann sich der Ablauf gegenüber der beobachteten Fahrt verschieben. Andere Grundbuchungen, Vorhaltwechsel, Ausgabe mehrerer X pro Aufruf oder veränderte Timer1-Arbeit benötigen eine neue Rechnung. Die [Ablehnungen der Timer1-Inventur](solo_due_masks.md) bleiben bestehen. Keine Hardwareprüfung. `releaseProof=False`.

## Wiederholung

Python ab 3.11 mit aktiven Assertions und NetworkX 3.4.2 verwenden. CHECKER ist der Checkout mit den Prüfern aus `22defc36`. Die Eingaben sind die [unveränderte Langfahrt 1a](solo_group_long.md), die [Variante level](solo_due.md), [directcheck](solo_dispatch.md) sowie die zwei daraufhin untersuchten Bilder ab level. ARDUINO ist das vollständige Archiv #2995. Das letzte Argument kann für die reine Graphprüfung entfallen.

```sh
python3 -B "$R/solo_steady_timer0.py" "$CHECKER" "$ARDUINO" "$g/1a-long/wet.json"
for name in level directcheck levelreuse levelinline
do
    python3 -B "$R/solo_steady_timer0.py" "$CHECKER" "$g/$name" "$g/$name-run/wet.json"
done
```

Drei kleine Gegenproben verwerfen eine umgangene erste Öffnung, einen wiederholten X-Schritt und eine fehlende offene Befehlsgrenze. Die Phasenzahlen für Tastenscan und Kompensation werden einzeln kontrolliert. Für fünf Testwerte der Timer1-Arbeit wird die Suche nach der Mindestdauer mit einer vollständigen Ganzzahlsuche abgeglichen.
