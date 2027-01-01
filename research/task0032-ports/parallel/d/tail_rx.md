# Letztes sichtbares Byte nach einer Empfangslücke auf f37aed6b

**Bei I = 36 reichen 11.571 CPU-Takte ab dem sichtbaren Ende des
einzelnen letzten Bytes bis RX-RETI.** Die breite Rechnung erfasst
alle Timer0-Phasen, den gesamten B-Preis von 1.402 und die frühen
Timer1-Rückwege. Bei einem älteren wartenden Byte reichen 11.967.
Die engere Rechnung ergibt 8.271 für ein einzelnes Byte unter den
unten angegebenen Zusatzbedingungen.

## Anwendung nach dem produktiven X-Schritt

[Arduino #3006 und Native #1442](x_pair.md#abschluss-auf-f37aed6b),
RF2000-X44 Solo, 16 MHz, `f37aed6bc53913fe7100cc0869e352e302e53b6a`.
Nach einer ersten RX-Rückkehr ohne Rückstand darf der nächste Rahmen
beliebig spät kommen. Ist er der letzte, zählt die Einzelzeile ab
seinem eigenen sichtbaren Byteende t. Die Wartezeit auf dieses Byte
kommt bei einer Rechnung ab TX hinzu. Bei durchgehendem Rückstand
gilt weiterhin die kürzere Frist ab TX aus der Paarprüfung.

| Mindestabstand in Timer0-Ticks | Ältere RX-Auswahlen bis zu | B-Preise | Horizont H | Bis Auswahl | Bis RETI |
|---:|---:|---|---:|---:|---:|
| 36 | 0 | breit | 12.288 | 11.485 | 11.571 |
| 36 | 1 | breit | 12.288 | 11.881 | 11.967 |
| 30 | 0 | breit | 12.288 | 11.726 | 11.812 |
| 30 | 1 | breit | 12.288 | 12.123 | 12.209 |
| 30 | 0 | einmal, wach | 8.192 | 8.189 | 8.271 |
| 24 | 0 | einmal | 12.288 | 11.440 | 11.526 |
| 24 | 1 | einmal | 12.288 | 11.957 | 12.043 |
| 16 | 0 | einmal | 14.831 | 14.107 | 14.193 |

Für die ganze betrachtete Folge gelten die [Timerbedingungen](solo6.md),
einschließlich der Register-, Stapel- und Zugriffsvoraussetzungen.
Die Heizüberwachung lässt jeden betrachteten A-Dienst zu.
Für jeden autonomen Abstand und jeden positiven E-Rest auch bei
erneuter Freigabe gilt das angegebene Minimum bis einschließlich
254 Ticks, DIR bei 40. Ein kurzer letzter
Teil eines längeren Auftrags ist hier nur bei passendem Minimum
enthalten. Für breite Preise genügen 1.402 und 690 je B mit und
ohne ADC-Veröffentlichung. Für die Zeilen mit „einmal“ gelten 992
und 632 unter der zusätzlichen Voraussetzung höchstens einer
TOV3-Quittung pro B einschließlich gültigem Vorlauf. Innerhalb von
vier B liegt höchstens eine ADC-Veröffentlichung.

Es gelten die [Empfangsbedingungen](rx_last.md) bis zur angegebenen
Frist. Die bereits empfangenen Rahmen liegen gültig und in richtiger
Reihenfolge vor. Der UART bleibt aktiv, RX ist durchgehend freigegeben,
es gibt keinen fremden Leser und genug freie Ringplätze für alle
ausstehenden Veröffentlichungen. C muss bis einschließlich der
Frist weitere Enden ausschließen, auch aus einer neuen Freigabe.
Die ältere RX-Auswahl zählt nur für einen zusätzlichen noch lesbaren
Rahmen vor dem Ziel. Ein bereits laufender älterer RX ist durch den
Anschnitt abgedeckt. Es folgen weder eine Garantie für einen
durchgehenden Strom noch eine Frist für die Übergabe an den Planer.
Der Prüfer führt keine Fahrt ab Start aus.

## Warum der Anfang u vor t liegen darf

Zu jeder sichtbaren und freigegebenen B- oder Überlaufanforderung
gehört das Intervall vom Flag bis zum zugehörigen RETI. A zählt
hier ausschließlich von der Auswahl bis RETI. Betrachte rückwärts
ab t den maximalen lückenlos von diesen Intervallen überdeckten
Abschnitt. Sein Anfang sei u, bei leerem Abschnitt u = t. Der
Vorlauf muss bis u gesichert sein, etwa ab der Initialisierung mit
intaktem Raster und ohne Altauftrag. Bei einem Einstieg aus einer
Spur muss der Anfang der Überdeckung oder eine frühere Lücke
erkennbar sein.

* Bei u gibt es keinen früheren angeschnittenen A, B oder Überlauf.
  Sonst ließe sich der Abschnitt bis zum Anfang des älteren Intervalls
  verlängern. Jeder beteiligte B und Überlauf wird deshalb über
  das Raster ab u gezählt. Ein gleichzeitig mit u beginnender A
  zählt als erste freie Auswahl. Für einen schon laufenden anderen
  Dienst bleiben 111 und zusätzlich sechs Takte für einen
  angeschnittenen Befehl.
* Vor t läuft an jeder Stelle entweder einer der drei nicht
  verschachtelbaren Dienste oder B bzw. Überlauf wartet noch auf
  Auswahl. Auch ein innerhalb von Timer1 eingeschobener A öffnet
  keine eigene Unterbrechung. TX, Timer3 und RX können an keinem
  offenen Auswahlpunkt einen wartenden B oder Überlauf überholen.
  Die Freigaben für B und Überlauf bleiben gesetzt. Ihre Flags
  werden bis zur Bedienung weder verworfen noch fremd gelöscht.
  Global gesperrte Abschnitte und die nach RETI erzwungene
  Fortsetzung sind in den offenen und gesperrten Pfaden von
  Timer1 und Vordergrund enthalten.
* Ein wartendes oder zurückgenommenes A-Flag überbrückt für sich
  keine Lücke. Kann beispielsweise TX vor einem späteren A starten,
  liegt der TX-Start vor u. Beginnt das A ohne begleitende B- oder
  Überlaufanforderung, kann seine Auswahl selbst u sein. Dann ist
  die erste A-Auswahl bereits eingerechnet. Nach t hält RX den
  Bedarf bis zur Zielauswahl aufrecht. Ein älterer RX kann den
  vordersten Rahmen lesen, ohne die Reihenfolge zu ändern.

Für eine verspätete Auswahl müsste dieser zusammenhängende Bedarf
das ganze halboffene Fenster von u bis u + H füllen. Bei t ≥ u + H
genügt dafür schon der lückenlose Vorlauf ohne die Zielanforderung.
Dienste, die den Rand überschreiten könnten, sind
voll bezahlt. Eine Kostensumme strikt kleiner H schließt den Fall
aus. Die Grenze ab u gilt dann auch ab t. Bis RETI kommen nur noch
die Kosten des Zielvektors hinzu.

## Zeitrechnung für alle Zeilen

Der [Prüfer](tail_rx.py) übernimmt die sechs Kurven aus [solo6](solo6.py).
Die [ersten und späteren freien A-Abstände](floor15.md#wann-ein-rest-den-kurzen-wartepfad-erlaubt)
heißen g und d. Für weitere A-Freigaben wird wie bisher jeder
Schreibzugriff mit 262 bezahlt. Die Anzahl freier A bis vor H ist
höchstens `a = 1 + max(0, 1 + ⌊(H−1−g)/d⌋)`. Die v möglichen
Verdränger neben A umfassen ⌈H/4096⌉ B, höchstens einen Überlauf
und gegebenenfalls einen älteren RX. H bleibt unter 16.384 − 64.
Für die breiten Zeilen und die Zeilen ab 16 und 24 kostet ein
freier A höchstens 236, der Überlauf 87 und RX 86. Die übrigen
Preise und die [Aufteilung in alte und neue Timer1-Wege](rx_early.md)
bleiben gleich. Der frühere B-Anschnitt entfällt.

Ein neuer Timer1 kann die ersten drei offenen Stellen nur mit
drei dort eingeschobenen Diensten passieren. Zwei A sind wegen
des Abstands ab A-RETI und des jeweils geprüften B-Preises selbst
mit einem dazwischenliegenden B ausgeschlossen. Damit sind bei
m solchen Durchgängen mindestens 2m der v Verdränger für diese
Stellen gebunden. Dem alten Timer1 bleiben höchstens v − 2m.
Bei bereits aktiver mechanischer Sperre sind alle drei Stellen
durch Verdränger ohne A zu belegen. Für die m + 1 Abschnitte mit
kurzen Rückwegen stehen dann insgesamt höchstens v − 3m zur
Verfügung. Jeder Abschnitt bekommt vorsorglich alle verbleibenden
teuersten Dienste. Die [Abstandsrechnung](wrap_early.md) prüft
jeweils die Zeit bis zur dritten oder vierten Auswahl.

Für das alte zurückkehrende Timer1-Endstück schließt der Prüfer
die nächste freie A-Auswahl nach n freien A aus, falls

`6 + 111 + Summe der v−2m teuersten Verdränger + n × A-Preis + Fragment[n+3+v−2m] < g + (n−1)d`.

Das Fragment enthält eine mögliche erste Fortsetzung und sogar
zwei zusätzliche A-Freigaben. Bis zu dieser Auswahl sind weder
Vordergrund noch ein neuer Timer1 gelaufen. Für das bis RETI
führende Endstück mit höchstens einer Freigabe genügen anschließend
`n+2+v−2m` offene Befehle. Bei Gleichheit ist die Verkürzung
unzulässig. Ohne eine frühere Grenze bleibt n = a.

## Die knappe Auswahl und die Rückfallrechnung

Die Zeile „einmal, wach“ verlangt zusätzlich das wache
Acht-Takt-Eintrittsmodell einschließlich Vektorsprung und die gültigen positiven
Schrittintervalle der [Paarmessung](x_services.py). Auf beiden
Bildern kosten A höchstens 231, Überlauf 85 und RX 82. Bei 30
sind g = 2.086 und d = 2.160. Bis vor 8.192 genügen vier freie A.
Im einzigen neuen Durchgang bleibt dem alten Timer1 höchstens ein
Verdränger. Vor dem dritten freien A reichen
`6 + 111 + 992 + 2 × 231 + 1.910 = 3.481 < 4.246`. Das alte
Endstück hat daher höchstens fünf offene Befehle.

| Fall | Bis zur Auswahl |
|---|---:|
| Alter Timer1 bleibt aktiv | 4.776 |
| Mechanische Sperre besteht schon | 7.732 |
| Ohne neuen Durchgang, regulär oder neuer Wechsel | 6.406 oder 6.713 |
| Mit einem Durchgang, regulär oder neuer Wechsel | 8.189 oder 8.188 |

Die reguläre Summe ist
`6 + 111 + 992 + 632 + 85 + 4 × 231 + 400 + 3.406 + 1.229 + 404 = 8.189`.
Die drei Takte Abstand betreffen die RX-Auswahl vor dem möglichen
dritten B. Das anschließende RETI darf hinter 8.192 liegen.
Die [Gegenproben](tail_rx_test.py) verwerfen einen drei Takte
höheren B-Preis sowie einen zusätzlichen Takt je freiem A.

**Separater Rückfall ohne diese Verkürzungen.** Der Prüfer ruft
zusätzlich die frühere [Rechnung mit B-Anschnitt](rx_early.md)
auf den neuen Kurven auf. Sie verwendet B bis 1.402 bzw. 690,
Auswahl bis 3.946 − 112 = 3.834, die ungekürzte Aufteilung und
getrennte Fälle mit laufendem A. Für ein einzelnes Byte ergibt
sich ab 30 die Auswahl bis 12.203 und RETI bis 12.289, ab 36
die Auswahl bis 11.962 und RETI bis 12.048. Diese Rechnung braucht
weder die neue Rückverschiebung noch die Einmalannahme für TOV3.

## Wiederholung

Ab research/task0032-ports mit den gebundenen Berichten von
[solo6](solo6.md) und [x_pair](x_pair.md#abschluss-auf-f37aed6b).
Beide SHA-256-Prüfungen laufen vor der Rechnung.

```sh
python3 -B -m parallel.d.tail_rx "$OUT/solo6.json" "$OUT/3006.json"
python3 -B -m unittest parallel.d.tail_rx_test
```

SHA-256 der sortierten JSON-Zeile mit LF
`6e8e3528e14d3790a63acf30cfcd2194b642ce0978c434ae98e5e2ddfdf7bed0`.
