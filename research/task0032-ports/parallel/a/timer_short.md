# X44 Solo · Timer0 bei E-Intervallen von 18 bis 254 Ticks

Unter den [Bedingungen für beide Bauwege](timer_pair.md) reicht die
Timer0-Rechnung auch bis **18 Ticks**. Erforderlich sind das reguläre
B-Raster, Intervalle und alle positiven autonomen Reststücke zwischen
18 und 254 sowie die unten genannten Timer3- und Speicherbedingungen.
Der Richtungswechsel mit 40 Ticks und erneute Freigaben sind enthalten.
Die frühere Rechnung ab 30 bleibt für beliebig kurze Schlussstücke
langer Wartezeiten maßgeblich.

[timer_short.py](timer_short.py) nimmt dieselben drei Eingaben wie
[timer_pair.py](timer_pair.py) und führt diesen Prüfer mit aus.
Einheit ist ein CPU-Takt bei 16 MHz. Die Ergebnisse beziehen sich auf
den ersten möglichen Fristfehler aus einer gültigen Vorgeschichte.

| Ereignis | Obergrenze | Strikte Frist |
|---|---:|---:|
| Sichtbares B-Flag bis OCR0B ohne laufenden B | 3.955 | 4.032 |
| Sichtbares B-Flag bis OCR0B mit laufendem B | 3.593 | 4.032 |
| Überlauf bis Quittung | 15.991 | 16.384 |

## Warum A, B, A nicht durch die erste Timer1-Öffnung passen

[Die drei A-Pfade mit Zeitprobe](../../advance/spacing.py) lesen TCNT0
frühestens 101, 175 und 119 Takte nach Beginn des Rumpfs. Vom Beginn
der Lesung bis einschließlich RETI sind es 47, 48 und 48. Bei 18 Ticks
wird das nächste autonome Flag frühestens 19 × 64 + 1 Takte nach der
Probe sichtbar. Zwei autonome Auswahlen liegen mindestens 1.318 Takte
auseinander. **Ab Ende des ersten A bleiben mindestens 1.169 Takte.**
Eine Unterbrechung der Abstandsfolge durch eine erneute Freigabe
kostet wie bisher eine zusätzliche Auswahl am Schreibzugriff. Auch
ab dieser Auswahl gilt der Mindestabstand zum nächsten autonomen A.

Die unbeschränkte B-Rechnung ergibt 1.557 Rumpftakte ohne
Verschachtelung, weniger als ein Umlauf des frei laufenden Timer3
selbst bei Teiler eins. Damit ist die unabhängige Voraussetzung für
höchstens einen neuen Timer3-Umlauf erfüllt. Erforderlich sind dessen
geprüfte Initialisierung und die privaten Zugriffe auf
`pwm_count_heater`, `heaterLeaseFailed`, `heaterLeaseReady` und
`watchdogActive`. Der Kontrollfluss mit befehlsgenauen Kosten an
Verzweigungen und Überspringbefehlen liefert bereits **vor** der
Einschränkung der Probenwerte höchstens 1.122 Rumpftakte. Die
Rechnung verwendet diesen Wert auf beiden Bildern. Zusammen mit dem
Eintritt und den zwei Fortsetzungsbefehlen sind es höchstens 1.134.

In den drei ersten offenen Stellen von Timer1 gibt es keine neue
A-Freigabe. Auch mit einem B dazwischen reichen 1.134 Takte nicht für
ein zweites A. Jeder vollständige Durchgang braucht daher mindestens
zwei verdrängende B. Die Gegenrechnung mit 17 Ticks liefert nur noch
1.105 Takte ab RETI. Sie genügt nicht für diesen Ausschluss und
belegt keine tatsächliche Überschreitung.

## Rechnung der drei Fenster

Die [Kurven bei Sperren](../../solo_timer_fences.md) und die
[Rasterlage des Überlaufs](../../solo_timer_chunks.md) gelten weiter.
Bei Horizont H sind einschließlich eines angefangenen Dienstes höchstens
`a = 1 + floor((H + 262) / 1318)` autonome A zu bezahlen. Die drei
Horizonte 4.032, 8.128 und 16.384 ergeben 4, 7 und 13. Die Zahl b
der neu ausgewählten verdrängenden B ist 0, 1 und 4. Höchstens
`m = floor(b / 2)` neue reguläre Timer1-Aufrufe passieren alle drei
offenen Stellen. Nach einer neuen Sperre reichen höchstens j gleich
2, 3 und 3 frühe Rückwege einschließlich einer etwaigen letzten
terminalen Rückkehr.

**Reichweite der Kurven.** Vor der ersten Sperre genügen im Vordergrund
`a + 6 + b − m` offene Befehle einschließlich beider vorsorglich
eingerechneten A-Freigaben. Hier bezeichnet m die bereits beendeten
Durchgänge. Das ergibt höchstens 23. Ein erster 24. offener Befehl
erfordert also einen früheren Wechsel in die Sperre. Enthalten die
ersten 23 den Wechsel, schließen die geprüften Pfadkosten darin sowohl
eine A-Freigabe als auch eine Rückzugsfreigabe im Vordergrund aus. Dann
können bis zum fraglichen Befehl nur die Rückkehren für
`a + 3 + b − m + j` offene Befehle vorliegen, wieder höchstens 23.
Im regulären Timer1 reichen auch mit beiden vorsorglichen Freigaben
`1 + a + 1 + m + 2 + b`, höchstens 23.

**B ohne Vorgänger.** Für einen alten, zurückkehrenden Timer1 reichen
vier offene Befehle. Bis zu einem dritten autonomen A wären mindestens
2 × 1.318 Takte nötig. Die ersten beiden und das Fragment bis dahin
kosten einschließlich einer möglichen erneuten Freigabe höchstens
2 × 236 + 1.814. Mit bis zu drei autonomen A ergibt sich wie bisher
die Grenze 3.946.

Die Auswahl des Ziel-B muss vor 4.032 − 112 = 3.920 erfolgen. Vier
autonome A vor dieser Auswahl erfordern ein schon beim Flag aktives A,
weil 3 × 1.318 größer als 3.920 ist. Für das erste A bleiben höchstens
3.920 − 1.169 − 2 × 1.318 = 115 Resttakte, sonst erreicht das vierte
A diesen Horizont nicht. Gleichzeitig kann kein niedriger priorisierter
Dienst laufen. Die Summe ist höchstens
`6 + 112 + 115 + 3 × 236 + 1384 + max(1223 + 404, 1018 + 2 × 306) = 3955`.
Die 112 bis zum Schreiben sind darin bereits enthalten.

**B mit Vorgänger und Überlauf.** Einschließlich eines laufenden B
genügen für B insgesamt 1.132 + b × 690 Takte. Wie bisher kann in
diesen Fenstern höchstens eine ADC-Veröffentlichung liegen. Für das
alte Endstück reichen 2.027 Takte, für jeden neuen Durchgang 400 +
2.027. Für Vordergrund und letzten Eintritt oder frühe Rückwege
genügt der größere Wert aus 1.455 + 404 und 1.041 + j × 306.
Hinzu kommen 111 + 6 Takte für den Anschnitt, a × 236 für A und
112 bis OCR0B bzw. 74 für Sichtbarkeit und Quittung des Überlaufs.
Beim B mit Vorgänger werden danach 4.096 Takte abgezogen. Der Prüfer
begrenzt auch die bereits bestehende Sperre und das durchgehend
aktive Timer1-Fragment.

Die Rechnung belegt keine Einstellung beliebiger EEPROM-Inhalte, keine
UART-Frist und keinen physischen E-Verlauf. `releaseProof=False`.
