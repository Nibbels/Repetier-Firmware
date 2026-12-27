# Solo · Kurze XY-Fahrten und eine lange erste Bewegung

Nach den vollständigen Kontrollen des [V2-Stroms](solo_group_feed.md) und der [Primärachsen](solo_primary.md) die sechs ungekürzten Messungen in der Reihenfolge #2995, plain, prefix und je Bild 0, 275 ms an [solo_primary_phase.py](solo_primary_phase.py) übergeben. Die Zeitwerte in den Tabellen sind CPU-Takte.

## Zeitpunkt der E-Rückschritte

Als Bezug für eine Zeile dient die erste steigende X-Flanke. Die Zuordnung beschreibt das zeitliche Zusammentreffen der beiden Motoren. E hat einen eigenen Timer. Bei beiden Pausen entsteht gegenüber #2995 je ein neuer Rückschritt nahe dem Beginn von N45. Bei plain liegt er 162 Takte davor, bei prefix 333 danach. N57 teilt in allen drei Bildern mit N56 einen Eintrag. Der zusätzliche gemeinsame Eintrag für N140 und N141 kann den frühen Unterschied nicht erklären. N141 wird erst nach dem fraglichen E-Rückschritt aufgerufen. Bei 275 ms entfallen zugleich zwei Rückschritte zwischen dem ersten X-Anstieg von N238 und dem ersten von N239. Das erklärt die Gesamtsummen von 20 bzw. 19. Bei allen sechs Läufen folgen ab dem ersten X-Anstieg von N270 noch sieben Rückschritte.

## Versorgung aus dem Hauptablauf

Von der Veröffentlichung N37 bis N44 werden 213 neue X-Schritte geplant. Die sieben Intervalle liegen vollständig im langen Rückweg von N15. Die Belegung vor jeder Veröffentlichung steigt von 22 bis 29 ohne Rückgang. Zur Ermittlung der Zeit außerhalb aller Interrupts wird die gesamte Dauer der beteiligten Timer1-Aufrufe auf das Fenster zugeschnitten. Weitere Interrupts werden nur dann abgezogen, wenn sie außerhalb von Timer1 laufen.

| Programm | N30 bis N37 | N37 bis N44 | Davon außerhalb aller Interrupts |
|---|---:|---:|---:|
| #2995 | 569.413 | 1.997.238 | 310.337 |
| plain | 550.537 | 1.864.258 | 306.491 |
| prefix | 602.602 | 2.274.486 | 311.223 |

Die Zeit im Hauptablauf schwankt wesentlich weniger als die Gesamtdauer. Die Nachschubschätzung lernt aus der verstrichenen Zeit. Eine langsame Zulassung kann auch durch den Aufwand für die bereits laufende Bewegung entstehen. Dieser Vergleich beobachtet Veröffentlichungen. Er liest keinen internen Schätzwert aus.

Das häufigste Intervall vom X-Anstieg bis zum nächsten fälligen Vergleich beträgt bei #2995 erst 1.907 Takte (N38–42), dann 2.375 (N45–46) und wieder 2.115 (N48–69). Bei plain sind es 1.845, 2.295 und 2.043, bei prefix 1.807, 2.274 und 2.025. Pro Zeile entfallen der erste und die letzten beiden Anstiege. Der jeweilige Modalwert deckt mehr als die Hälfte des Abschnitts ab.

## Streuung

Für jede der 245 Geschwindigkeiten über acht Zeilen wird der Beitrag zum Quadrat des Variationskoeffizienten in Prozent berechnet. Für Geschwindigkeit v, Mittelwert m und Anzahl N beträgt er 10.000 × (v/m − 1)² / N. Die Beiträge jedes Bereichs sind additiv. Bei 0 ms ergeben sich für die Startzeilen N25 bis N64 Beiträge von 81,64, 93,71 und 113,65 zu Gesamtwerten von 143,01, 165,83 und 185,10 für #2995, plain und prefix. Für die Startzeilen N130 bis N149 sind es 10,41, 21,75 und 3,63. Der spätere Bereich reagiert in den beiden Versuchen unterschiedlich. Der frühe Bereich ist für die Abweichung beider Varianten relevant.
