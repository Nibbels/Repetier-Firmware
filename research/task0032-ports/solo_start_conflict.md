# RF2000 Solo · Grenze einer reinen Änderung der Startdauer

**Eine monotone Startregel allein kann in der untersuchten Klasse zusätzliche Leerläufe nicht verhindern.** Auf derselben ersten Strecke muss die Obergrenze für F600 mindestens 1.079 Schritte/s betragen, für F5880 höchstens 1.012. Beide Bedingungen folgen aus vollständigen Hostfahrten der Solo-Referenz #2995. Sie schließen auch Zwischenwerte zwischen den [bisher untersuchten Regeln](solo_reserve.md) aus.

## Welche Regeln ausscheiden

Seien t die angeforderte Dauer und T = 250.000 CPU-Takte. Die Änderung darf bei null oder einem belegten Platz eine beliebige Dauer P zwischen max(t,T) und max(t,3T) wählen. Sie kennt die künftigen Ankünfte nicht. Alle anderen Abläufe einschließlich Nachschubschätzung, Startwartezeit und der Planung ab zwei belegten Plätzen bleiben gleich. Die ganzzahlige Obergrenze soll bei gleichem Anfangszustand mit zunehmendem F nicht sinken. Auf beiden Folgen soll die Queue höchstens so oft vorzeitig leer sein wie in der Referenz.

Pro Fahrt werden 96 G1 mit je 38 X-Schritten, E-Weg = X-Weg / 16 und Advance 20 ab leerer Queue bei betriebsbereiten Motoren eingespielt. Alle enden bei 3.648 X-Schritten und netto 419 E-Schritten. Abstände zählen ab der letzten Veröffentlichung. Das erste G1 ist bis auf F gleich.

| Folge | Vorschub und Ankünfte | Erstes vMax der Referenz | Vorzeitige Leerläufe der Referenz |
|---|---|---:|---:|
| A | F600, alle 20 ms, nach je acht G1 zusätzlich 150 ms | 1.523 | 1 |
| A+ | Wie A, nur G1 Nummer 2, 3 und 10 mit F300 | 1.523 | 1 |
| B | F5880, zuerst 42 ms Abstand, anschließend 4 ms | 909 | 0 |

Der [Prüfer](solo_start_conflict.py) setzt in einer temporären Kopie nur das erste ganzzahlige vMax unmittelbar vor der Geschwindigkeitsprojektion. Im untersuchten Queue-Pfad wirkt die geänderte Dauer ab dieser Stelle nur noch über vMax. Die echten Aufrufe für Planung, Ausführung und Nachschub bleiben aktiv. Das Einsetzen des ursprünglichen Werts reproduziert alle erfassten Felder. Bei 38 Schritten ergibt die ganzzahlige Division von 16.000.000 durch die abgeschnittene Dauer je Schritt für 3T und T die Grenzen 810 und 2.432. Der Prüfer schließt auch ganzzahlige Zwischenwerte ein, die durch die Periodenquantisierung eventuell gar nicht auftreten.

- **A+.** Bei F600 ist die erste Anforderung bereits rund 399.002 Takte lang. Damit bleiben 810 bis 1.523 Schritte/s. Für jede der 269 Raten von 810 bis 1.078 läuft die Queue vor G1 9 und vor G1 17 leer. Bis einschließlich G1 16 wird nach dem ersten G1 nie bei null geplant. Bei einem Platz liegen alle weiteren Anforderungen bei rund 798.004 Takten, also oberhalb 3T. Dort ist P = t erzwungen. Die vier Anlaufplätze nach dem ersten Leerlauf zählen bei der Vorbereitung von G1 9 mit. Selbst eine spätere Änderung kann den zweiten Leerlauf nicht mehr verhindern. Bei 1.078 endet G1 1 nach 640.334 Takten, bei 1.079 bereits nach 639.870. Das dritte Angebot liegt bei 640.000.
- **A.** Der [vorhandene Anker](solo_pacing.md) ergibt dieselbe Grenze. Die weiteren Anforderungen bei einem Platz dauern hier rund 399.002 Takte. Für diese Folge gilt der Ausschluss bei einer Obergrenze max(t,1,5T) für P bei einem Platz. A+ erweitert ihn auf max(t,3T).
- **B.** Alle 1.420 Raten von 1.013 bis 2.432 leeren die Queue schon vor dem zweiten Angebot bei 672.000 Takten. Bei 1.012 endet G1 1 nach 672.366, bei 1.013 bereits nach 671.836 Takten. Hier ist keine Annahme über die Behandlung des zweiten G1 nötig.

Die geforderte Ordnung vMax(F600) ≤ vMax(F5880) ist mit 1.079 ≤ vMax(F600) und vMax(F5880) ≤ 1.012 unvereinbar. Das ist eine notwendige Bedingung für die genannten Folgen. Eine allgemein hinreichende Startgeschwindigkeit folgt daraus nicht.

## Warum die langsamere Fahrt die Queue öfter leert

Bei A und A+ sieht die Messung am dritten Angebot mit 1.078 noch zwei Plätze. Am achten Angebot ergeben sechs Intervalle mit 228 Schritten in 120 ms die Rate 1.900. Mit 1.079 ist am dritten Angebot nur noch ein Platz belegt. Der schnelle erste Messwert wird verworfen. Die 228 Schritte enthalten dadurch beim neunten Angebot bereits die Pause und benötigen 270 ms. Die Rate beträgt 844. Mit einem Achtel Reserve ergibt das bei G1 10 eine Grenze von 739 statt 1.663 vor der Verknüpfung mit der Anforderung.

In 538 Gegenläufen wird ausschließlich für die Erstmessung und deren Auswertung am dritten Angebot ein Platz statt zwei angesetzt. Die tatsächliche Belegung bleibt gleich. Die ersten acht Vorbereitungen, die neun ersten Aufnahmeprotokolle und der erste Leerlauf stimmen jeweils mit dem zugehörigen Versuch überein. Alle 538 Fahrten erreichen nun die spätere Schätzung 844 und enden mit einem statt fünf vorzeitigen Leerläufen. Diese gezielte Gegenprobe erklärt den Effekt. Eine allgemeine Änderung bei zwei Plätzen hat bereits [andere Fahrten verschlechtert](solo_recovery.md).

## Wiederholung und Geltung

Für [solo_start_conflict.py](solo_start_conflict.py) die beiden Positionsargumente aus [solo_pacing.py](solo_pacing.py) verwenden, den Quellbaum von 1b16d032 und das Arduino-Archiv #2995. Python ab 3.11 mit aktiven Assertions und GNU C++ werden benötigt. Der [Einwerkzeug-Hosttest](solo_space_host.py) prüft den Quellstand und das Archiv. Die drei Folgen umfassen 714 + 714 + 1.623 gesetzte Raten, sechs Referenz- und Identitätsläufe sowie 538 Gegenläufe, insgesamt 3.595 Fahrten. 13 gezielt veränderte Beobachtungen werden abgewiesen.

Der Test rechnet mit idealer Timerbedienung und ohne Ausführungszeit für den Vordergrund. Er belegt weder die exakten Übergangszeiten im AVR noch eine mechanische Abnahme. Für einen nächsten Entwurf muss sich mindestens eine Voraussetzung ändern. Der nachgewiesene Einfluss des Messbeginns spricht dafür, diesen gemeinsam mit der Startdauer zu prüfen. Keine Änderung der Firmware.
