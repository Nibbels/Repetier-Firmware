# H1 · X44 mit festem E-Intervall von 36 bis 40 Ticks

**Bei I = 40 sind unter den folgenden Bedingungen spätestens nach
26.507 CPU-Takten alle bis auf einen Schritt der gebuchten Grundmenge
einschließlich ECMP gedeckt.** Bei passender Richtung oder mindestens
zwei fehlenden Schritten reichen 33.429 Takte für die vollständige
Deckung. Beide Fristen erfordern eine fortbestehende Schwelle. Ein
einzelner Gegenschritt ohne weiteren Bedarf und ohne Entleerung hat
weiterhin keine allgemeine Frist.

Der [Prüfer](interval.py) verwendet die unveränderten verknüpften
Programme Arduino #2995 und Native #1431 von `1b16d032`.
Die Tabelle setzt mindestens sieben primäre X-Schritte je ganzzahliger
E-Grundbuchung auf jeder produktiven Linie voraus. Die drei rechten
Spalten zählen CPU-Takte ab Buchung bzw. ab Eintritt in `drain()`.
Nur die letzte Spalte setzt zusätzlich einen Vorhalt L ≤ 34 und
ausbleibende weitere Buchungen nach dem Eintritt voraus.

| I in Timer0-Ticks | Folgedienst B | Bis auf einen Schritt | Vollständig bei DIR oder Abstand ≥ 2 | Letzter Puls ab drain |
|---:|---:|---:|---:|---:|
| 36 | 6.666 | 26.251 | 32.917 | 271.838 |
| 37 | 6.730 | 26.315 | 33.045 | 274.270 |
| 38 | 6.794 | 26.379 | 33.173 | 276.702 |
| 39 | 6.858 | 26.443 | 33.301 | 279.134 |
| 40 | 6.922 | 26.507 | 33.429 | 281.566 |

## Kalibrierung und Betriebsbedingungen

I ist das tatsächlich veröffentlichte Intervall. Auf beiden Bildern
führt der Prüfer den Weg von `0xa938` bis `0xa99e` mit vorbereitetem RAM
aus. Er umfasst das Laden der Werkzeugfelder, den Aufruf von
`PhysicalEClock::prepareInterval` bei `0xa950`, die gesperrte
Veröffentlichung und `resetClock`. Bei 280 Schritten/mm ergeben die
Testwerte 25, 24,5, 24, 23, 22,5 und 22 mm/s der Reihe nach I = 36
bis 41. Für jeden Wert prüft das Programm auch die Lage des exakten
Quotienten 250.000 / (Schritte je mm × mm je Sekunde) zwischen den
benachbarten ganzen Zahlen. Die sechs Beispiele belegen mögliche
Rechenergebnisse. Die tatsächlichen Einstellungen des Druckers,
die Annahme der Werte durch ein Menü und die Geometrie nach geänderter
Kalibrierung bleiben separat zu prüfen.

Die Rechnung beginnt nach einem vollständigen Zurücksetzen oder mit
einem bereits gültigen Zustand desselben I. Bei unverändertem I kann
die Firmware das Zurücksetzen überspringen. Während der untersuchten
Folge bleibt I fest. Für I unter 40 setzt `resetClock` bei bekannter
Richtung und aktivem Timer oder positivem Rest die Wartezeit auf 40,
sonst auf I. Bei I = 40 verbleiben nach beliebig vielen Diensten
nur 0 oder 40. Ansonsten liegen alle Restwerte in {0, I, 40}. Ein
positiver Rest wird in einem Stück vollständig abgezogen. Beim
Beibehalten eines unmittelbar fälligen Vergleichs bleibt er erhalten.
Der Prüfer wiederholt die [Prüfung der Schreibstellen](../solo_auto_cooldown.md)
und berechnet die Mindestabstände autonomer COMPA-Auswahlen für die
fünf Intervalle neu. Es sind 2.470, 2.534, 2.598, 2.662 und 2.726
CPU-Takte. Für erneutes Einschalten gilt diese Untergrenze nicht.

Es gelten die [Geometrie- und Betriebsbedingungen](../solo_e_density.md)
mit Advance, ununterbrochenem Besitzer, anfangs ausgeglichener Bilanz,
gültigen Objekten und intakten Uhren. Kein Abbruch, keine Direktfahrt,
Pause, Sperre oder Stoppbremsung. Vorzeichenwechsel und E-freie
Zwischenlinien sind erlaubt. Maßgeblich sind die ausgeführten
Schrittzahlen einschließlich der Planerrundung. Die ECMP-Verhältnisse
liegen in 0 bis 419.431 Einheiten von 2⁻²³ mit fortlaufend normalisiertem
Rest. Die Voraussetzungen der automatischen Ausblendung, die Dichte
nach einer DigitFlow-Änderung und der aktuelle Vorhalt sind für jede
Übertragung auf ein Profil gesondert nachzuweisen. Die Zeiten hängen
nicht von den beobachteten Sendepausen oder der nominalen Sollperiode ab.

## Dienstkosten auf beiden Bildern

Die [Buchungsprüfung](../solo_booking.md) liefert die Arduino-Preise.
Der Vergleich nach [dem Verfahren für Native](../solo_e_age_native.md)
prüft 8.670 identische IRQ-Befehlsadressen und die aufgelösten
Vordergrundkanten. IRQ-Graph, Timer1-Zulassung und Vordergrundmasken
werden aus dem Native-Archiv mit den 200 abgeglichenen Quellen neu
berechnet. Das ältere Arduino-Archiv enthält noch keine eigene
EEPROM-Zeile. Die neue Rechnung kontrolliert sie für die fünf
EECR-Schreibstellen getrennt und vergleicht alle übrigen Felder.
1.000 Takte Vordergrund einschließlich EEPROM und zweimal sechs
Takte Wiederaufnahme ergeben denselben Gesamtpreis wie die früheren
1.002 und zweimal fünf.

Vorausgesetzt sind die geprüften IRQ-Quellen, Timer1 als einziger
höher priorisierter, gegen Wiedereintritt geschützter Dienst, reguläre
Timer1-Eintritte, sonst nicht verschachtelte Dienste und bis zur Auswahl
sichtbares OCF0A bei gesetztem OCIE0A. Keine Abschaltung oder Rücknahme
der Freigabe. Unter diesen Voraussetzungen genügen 3.963 Takte zur
Auswahl. Einschließlich 262 Takten für COMPA und neun für die Freigabe
eines alten Ziels ist R = 4.234. Die Preisrechnung übernimmt nur diese
intervallunabhängigen Posten. Sie berechnet B = (I + 2) × 64 + R neu.
Für die erste Flanke decken zwei Blöcke von je 42 × 64 + R alten Rest
und möglichen DIR-Wechsel ab. Mit 1.378 Takten zur Aktivierung, einem
übernommenen Ziel und der Randreserve folgen
F = 1.378 + 2 × 64 + R + 2 × (42 × 64 + R) + 1 = 19.585.
Ab Entleerung ersetzen 323 die 1.378 Takte, damit D = 18.530.

## Der fünfte Fall hängt von der Rundung ab

Die [bisherige Zeitrechnung](../solo_e_age.md) trennt den ersten
und letzten Timer1-Aufruf am Store der Grundbuchung. Vom ersten Store
bis vor RETI, über sechs ganze Zwischenaufrufe und bis zum nächsten
Store ergeben sich mindestens T = 649 + 986 + 5 × 1.040 + 437 = 7.272
Takte. Das gilt auch bei Linienwechsel. Mindestens sieben Schritte
liegen im Buchungsabstand und davon höchstens ein notwendiges Linienende.
Weitere E-freie Bewegungen zählen mit null.

Für k ≥ 1 Buchungen und ρ = 419.431 / 2²³ gilt in jeder Orientierung
A ≤ k + ⌈kρ⌉ für die signierte Summe einschließlich ECMP. Das folgt
aus der Differenz des Anfangs- und Endrests über das ganze Fenster.
Bei t ≥ (k − 1)T genügt daher (A − 1)B ≤ t + H mit

    H = max über k ≥ 1 von (k + ⌈kρ⌉ − 1)B − (k − 1)T.

Der Ausdruck ist höchstens T − k × (T − (1 + ρ)B). Sobald diese
fallende Obergrenze das bisherige Maximum erreicht oder unterschreitet,
sind auch alle längeren Fenster erfasst. Eine zweite Rechnung zählt
jeweils 100.000 Fensterlängen mit ganzzahlig fortgeschriebenem ECMP-Rest.

Für I = 40 lässt 20 × 419.431 = 8.388.620 bereits zwei Überträge zu.
Bei T = 7.272 erreicht H deshalb in Fenster 20 den Wert
21 × 6.922 − 19 × 7.272 = **7.194**. Ab Fenster 21 ist der Rest
abgedeckt. Das kostet gegenüber H = B zusätzliche 272 Takte. Ohne
weitere Zeitgutschrift sind die beiden Fristen 26.779 und 33.701.

Die Schnittrechnung endet vor jedem RETI. Der [Selbstsperrnachweis](../solo_irq_mask.md)
wird auf beiden Bildern wiederholt. Jeder der sieben benötigten
Timer1-Aufrufe muss vor dem nächsten zurückkehren. Die sieben RETI
bei `0xe6a2` kosten im ATmega2560-Modell je fünf Takte. Damit gilt
T = 7.307. Eintritt, Vektorsprung und fremde Interruptarbeit bleiben
unberechnet. H ist nun für alle fünf Intervalle gleich B, bei I = 40
genügen zehn geprüfte Fensterlängen. **Bei I = 41 trägt auch diese
Rechnung die Dichte sieben nicht mehr**, weil T < (1 + ρ)B.
Daraus folgt keine gemessene Überlast.

## Vom Buchungsfenster zur Flanke

Seien b die vorzeichenbehaftete Grundmenge, M die Nettoflanken und
G = b + Vorhalt. In Richtung s = +1 wähle Z = b, bei s = −1
Z = −b − L. Dann ist Z ≤ sG. Solange x = Z − sM mindestens zwei
beträgt, besteht bedienbarer Bedarf. Die Folge beginnt mit einer
Buchung aus x ≤ 1. Bis unmittelbar vor Zeit t ab ihrem Beginn werden
mindestens max(0, ⌈(t − F)/B⌉) Pulse bedient. Zusammen mit der
Fenstergrenze gilt x ≤ 2 + ⌊(F + H)/B⌋ = 5. Damit liegt
q = b − M zwischen −L − 5 und 5. Beide nächsten Schritte passen
selbst bei L = 16.383 in die Aufnahmegrenzen. Bei L ≤ 34 folgen
höchstens 39 offene Schritte und ab Entleerung D + 38 B Takte.

Bleibt Z ab der betrachteten Buchung auf mindestens seinem damaligen
Wert, wird diese Schwelle bis auf einen Schritt spätestens nach F + H
erreicht. Denn ab Beginn der ununterbrochenen Folge reichen A Pulse
bis dorthin, mit Kosten F + (A − 1)B. Die schon verstrichene Zeit
bis zur betrachteten Buchung wird dabei abgezogen. Der [letzte
Puls](../solo_e_age_pulse.md) braucht höchstens ein weiteres B, sofern
DIR schon passt oder zunächst mindestens zwei Schritte zur Schwelle
fehlen. Eine Rücknahme der Schwelle ändert die Aussage.

## Wiederholung

Aus dem Ordner `research/task0032-ports` mit Python 3.12,
NetworkX 3.4.2, aktiven Assertions und sauberem Quellstand
`1b16d0320fe91624862b47eaf07987b5c74c0f00`.

```sh
python3 -B advance/interval.py "$W/source" "$W/2995.zip" "$W/1431.zip"
```

Je Bild laufen 144 Kalibrierungsfälle, 3.276 COMPA-Übergänge mit
63.336 Schwellenprüfungen, 224 gehaltene Einzelschritte mit Entleerung
und zehn Buchungsfolgen mit Überträgen an Position 1 und 20.
Die Funktionsproben prüfen auch die Pulsbreite von 31 Takten.
Zwischen Aufrufen läuft keine simulierte Uhr. Die Untersuchung
bestimmt weder die mechanische Toleranz noch den tatsächlichen
Durchsatz oder die Zeit vom Host bis zum Eintritt in die Entleerung.
Es gilt `releaseProof=False`.
