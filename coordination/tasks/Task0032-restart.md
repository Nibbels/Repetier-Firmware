# Task0032 · Nachschub während der G1-Verarbeitung

Stand 21. Dezember 2026. Vergleich der [beiden nativen RF1000-Bilder #1412 und #1413](Task0032-filter.md). Die vier Profile `late`, `recovery`, `burst` und `gap` decken die sechs zuvor auffälligen Fälle und die größte zusätzliche X-Lücke im idealen Hostmodell ab. Die bisherige Begrenzung des Anstiegs bleibt bestehen.

## Wann liefert der Host nach?

Der [AVR-Vergleich](https://github.com/Nibbels/Repetier-Firmware/blob/2bcb254bd31a3b9ca283e26a6b27daa2f6776087/tools/task0032-rise-avr.py) führt 256 vollständige Binary-V2-Frames pro Lauf aus. Der Parser prüft die Befehle und erzeugt die geordneten ACKs. Das Modell setzt einen ganzen Frame in den RX-Puffer und räumt den TX-Puffer nach der Prüfung. Die Laufzeiten von Parser, Planung, Timer1 und Timer0 fließen ein. USB, Leitungsübertragung, tatsächliche TX-Entleerung, Heizung, DMS und Anzeige sind ausgeklammert. Der [getrennte Versuch mit Leitungs- und Heizlast](Task0032-filter.md#leitungsbetrieb-mit-heizlast-auf-vier-boards) bleibt erforderlich.

- **Ab Veröffentlichung.** Erst ab der Veröffentlichung einer Bewegung beginnt die Wartezeit bis zum nächsten Angebot. Die vier Profile laufen mit und ohne Advance auf beiden Bildern ohne vorzeitigen Leerlauf und ohne weitere Nullziele nach den beiden geschützten Anfahrten und vor dem regulären Ende.
- **Ab Angebot.** Mit `--overlap` läuft der Abstand ab der Übergabe des letzten Frames an den Parser. Der nächste Frame liegt frühestens nach dem vorgegebenen Abstand und bei freiem Vordergrund vor. Versäumte Termine werden nicht nachgeholt. Bei `burst` fällt eine Folge von drei Nullzielen auf. Die anderen drei Profile bleiben frei von vorzeitigen Leerläufen und inneren Nullzielen. Die Änderung der Zeitbasis ist eine andere Annahme über den Host.

## Was bei 150 ms passiert

Nach 10 mm Anfahrt folgen je 0,05 mm bei F6000. Die ersten 16 Abstände betragen je 10 ms, die folgenden 950 µs. Vor N40, N104, N168 und N232 kommen je 150 ms hinzu. Die folgenden Werte gelten für den Abstand ab Angebot. N231 endet mit X-Schritt 3.276. Angebot und Veröffentlichung können vor oder nach dieser Flanke liegen.

| Advance | Stand | Vorzeitige Leerläufe | Innere Nullziele | Größter der nächsten 24 X-Abstände | Summe der 24 Abstände |
|---|---|---:|---:|---:|---:|
| 0 | #1412 | 1 | 1 | 49,621 ms | 77,991 ms |
| 0 | #1413 | 1 | 3 | 13,664 ms | 109,980 ms |
| 20 | #1412 | 1 | 1 | 43,443 ms | 71,813 ms |
| 20 | #1413 | 0 | 3 | 5,894 ms | 69,609 ms |

Bei L20 und #1413 wird N232 bereits 19.957 Takte vor X3.276 veröffentlicht. Bei der Vorbereitung von N232, N233 und N234 sind nur ein, zwei und zwei Plätze belegt. Der Planer schützt die aktive Fahrt und den möglicherweise schon reservierten Nachfolger. Beim Erreichen der betreffenden X-Flanken liegen bereits zwei, 14 und 20 Einträge in der Queue. Die früheren Endziele bleiben null. Die drei folgenden X-Abstände betragen 94.309, 73.102 und 63.992 Takte. Ein Nullziel allein belegt weder eine leere Queue noch die Dauer eines mechanischen Stillstands.

Auf #1412 wird N232 erst 245.936 Takte nach X3.276 veröffentlicht. Dort sind bei der Vorbereitung vier Warteplätze vorgesehen. Die Entscheidung für den Wiederanlauf fällt in [Motion.cpp](../../Repetier/Motion.cpp) vor der Planung. Eine leere Queue allein löst die vier Warteeinträge noch nicht aus. Auch die Ruhezeit muss verstrichen sein.

Die beiden Gegenproben `simulateFull` auf #1412 und `simulateRaw` auf #1413 tauschen nur den gespeicherten Schätzwert nach der Annahme. Der jeweilige Verlauf von Leerstand und Nullzielen kehrt sich bei L20 mit der Regel um. Das sind Projektionen ohne die Rechenkosten eines anderen Programms.

## Empfindlichkeit gegenüber der letzten Pause

[Der Pausenversuch](https://github.com/Nibbels/Repetier-Firmware/blob/3b4ab4bc99bf3766fdc34897c00278a40f922062/tools/task0032-rise-resume.py) hält die ersten drei Unterbrechungen bei 150 ms und variiert die vierte in Schritten von 1 ms zwischen 108 und 168 ms. Dazu kommen 0, 75, 100, 175 und 190 ms als Kontrollen. Vier unabhängige Durchläufe bei 150 ms reproduzieren das Ergebnis aus dem geteilten Simulationszustand vor N232 vollständig. Die 264 Kombinationen halten die Frame- und Geometrieprüfsummen sowie die Endstände von 3.466 X- und 398 Netto-E-Schritten ein.

| Advance | Erstes inneres Nullziel #1412 → #1413 | Erster vorzeitiger Leerlauf #1412 → #1413 | Erstmals vier Warteplätze bei N232 #1412 → #1413 |
|---|---:|---:|---:|
| 0 | 117 → 136 ms | 129 → 149 ms | 143 → 163 ms |
| 20 | 123 → 139 ms | 136 → 152 ms | 150 → 166 ms |

Das sind die ersten Treffer im untersuchten Millisekundenraster. Die größte der 24 Perioden ab X3.276 sinkt bei beiden Advance-Werten an allen 61 Rasterpunkten. Die **Summe** der 24 Perioden steigt bei L0 von 148 bis 162 ms um bis zu 32,00 ms, bei L20 von 151 bis 165 ms um bis zu 35,38 ms. Beide Größen gehören deshalb in die Bewertung. Ein verkürzter einzelner Abstand kann mit einer längeren langsamen Phase einhergehen. Eine allgemeine Pausengarantie lässt sich daraus nicht ableiten.

## Zusätzlicher E-Rückpuls bei 10,5 ms Anfangsabstand

Hier gilt wieder der Abstand **ab Veröffentlichung** bei L20. Der [passive Beobachter](https://github.com/Nibbels/Repetier-Firmware/blob/543c64951ca36a8d5bc311aecaf790819888352a/tools/task0032-rise-tail.py) reproduziert beide früheren Fenster vollständig und kontrolliert Vorlauf, Basis, physische E-Flanken und DIR. Bei N233 liegen bei der Vorbereitung acht beziehungsweise zehn Einträge vor, bei der anschließenden Nachschubmessung acht beziehungsweise neun. Die zuvor vier Schritte Vorlauf entwickeln sich auseinander.

- Auf #1412 reichen 1.269 Schritte/s mit Verstärkung 150 bei der Freigabe eines Bruchteils für drei Schritte Vorlauf. Der Saldo −1 bei X3.284 wird 12.035 Takte später durch die nächste Basisbuchung ausgeglichen.
- Auf #1413 bleiben vier Schritte Vorlauf erhalten. Die nächste Basisbuchung führt 125 Takte vor X3.285 zu einer zusätzlichen positiven E-Flanke. Die Grenze zum Halten von vier Schritten liegt hier bei 1.311 Schritten/s. Ein erneuter Aufbau von drei auf vier erfordert mindestens 1.748 Schritte/s.
- Am Ende folgen auf #1412 drei Rückpulse nach X3.466. Auf #1413 folgen zwei nach X3.465 und zwei nach X3.466. Beide Verläufe haben im Schlussabschnitt genau einen DIR-Wechsel, 398 Netto-E-Schritte und keinen Rest vor dem expliziten Abschluss.

Die zusätzliche Rückbewegung gleicht damit einen vorherigen Vorwärtspuls aus. Die räumliche Verteilung ändert sich. Die reale Materialverteilung bleibt offen. [Weitere E- und Stackprüfungen](Task0032-service-checks.md).
