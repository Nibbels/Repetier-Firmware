# Letztes Byte nach einer Lücke oder mit einem älteren Rahmen

**Beim X44-Vorgabewert I = 36 reichen 12.246 CPU-Takte ab sichtbarem
RX bis RETI für ein einzelnes letztes Byte.** Darf noch ein älteres
Byte davor bedient werden, reichen 12.337. Damit erhält A eine
Abschlussfrist auch bei späterem zweitem Byte oder unbekannter
Timer1-Folge. Diese Schranken sind für einen anhaltenden 640er-Strom
zu groß. Ein fehlender Folgeauftrag im Planer bleibt möglich.

## Bedingungen und Anwendung

RF2000-X44 auf [1f6acee1](wrap_current.md), gültige Vorgeschichte
und die dortigen regulären Eintritts-, Stack-, Eigentümer- und
Uhrenbedingungen einschließlich freigegebener B- und Überlaufdienste.
Nur Timer1 lässt Verschachtelung zu und sperrt sich selbst. Jeder
neue Timer1 erreicht die erste Öffnung. Ein späterer Rückweg wegen
fehlender Z- oder E-Zulassung ist erlaubt. Die frühen Rückwege vor
dieser Öffnung sind hier ausgeschlossen. Alle positiven autonomen
Abstände einschließlich Resten liegen im Tabellenbereich.

Die Zeit beginnt mit dem sichtbaren Empfang des **letzten** Bytes.
Das Byte bleibt in der Hardware lesbar. Empfang und RX-Interrupt sind
durchgehend freigegeben, Status und Zeiger intakt, Platz für die
Aufnahme im Software-Ring gesichert, kein anderer Leser von UDR0.
Ein hinreichender Fall für die Zeile mit Vorgänger sind anfangs zwei
freie Empfangsplätze, zwei letzte Byteenden mit mindestens 640 Takten
Abstand, mindestens zwei freie Ringplätze und keine weiteren Byteenden
bis einschließlich der Frist ab dem zweiten Ende. Für das erste Byte
muss der RX-Vektor bei seiner Auswahl den ältesten Rahmen erhalten.
Bei einem alten laufenden RX genügt die gleiche Platzbedingung für
alle noch unveröffentlichten Zeichen. Keine Abschaltung und kein Reset.

| E-Abstände in Timer0-Ticks | Ältere RX höchstens | Horizont H | B nach Schnitt | Bis Auswahl | Bis RETI |
|---|---:|---:|---:|---:|---:|
| 36 bei I = 36, DIR 40 | 0 | 12.288 | 3 | 12.160 | 12.246 |
| 36 bei I = 36, DIR 40 | 1 | 12.288 | 3 | 12.251 | 12.337 |
| 30 bis 254 | 0 | 14.000 | 4 | 13.666 | 13.752 |
| 18 bis 254, [Timer3-Zusatzbedingungen](wrap18.md) | 0 | 15.500 | 4 | 15.000 | 15.086 |

Die [engere Grenze am Heizweg](x_gap.md) misst ab TX und gilt für
den ersten ununterbrochenen Rückstand. Hier darf das letzte Byte
auch nach dieser ersten Lücke eintreffen. C muss das letzte Byte
und das Fehlen früherer neuer Hostabschlüsse bestätigen. Der
[Prüfer](rx_last.py) verlangt keine bestimmte Phase der Bewegung,
kein leeres TX-Register und keine Vorhersage des folgenden X-Schritts.

## Warum der Schnitt verschoben werden darf

Sei t der Sichtbarkeitszeitpunkt des betrachteten Bytes. Warten bei
t bereits B oder Überlauf, beginnt die Rechnung bei u, dem frühesten
noch nicht ausgewählten dieser Flags. Sonst ist u = t. Von u bis t
verlangt ein höher priorisierter Dienst durchgehend die Auswahl.
Ab t verlangt sie RX bis zur Auswahl des Zielbytes, bei Bedarf
zunächst für den älteren Rahmen. Ein laufender Dienst kann enden.
Ein neuer TX oder Timer3 kann in dieser Folge nicht beginnen.

* Bei Beginn an einem B kann kein älterer B mehr warten. Seine
  Auswahlfrist ist kürzer als 4.096. Ein noch älterer Überlauf
  könnte das wartende B nicht überholen. Er hätte bei t immer noch
  gewartet und u läge bei diesem Überlauf.
* Beim Beginn am Überlauf ist der vorige B bereits ausgewählt.
  Sein Flag liegt mindestens 4.032 Takte vor dem Überlauf und
  selbst die [breitere Frist](wrap18.md) ergibt bis Auswahl
  höchstens 3.952 − 112 = 3.840. Die vorangehende Überlaufquittung
  ist ebenfalls erledigt.
* Bei u = t ohne solche Flags zählen nur spätere Fälligkeiten.
  Ein schon ausgewählter Dienst wird in allen Fällen als Anschnitt
  erfasst. Eine gleichzeitige Fälligkeit darf verdrängen.

Im halboffenen Fenster ab u reichen daher b = ⌈H / 4096⌉ neue
B-Auswahlen und ein Überlauf, weil H < 16.384 − 64. Auch ohne
Vorwissen über t − u trägt die Rechnung. Liegt t erst hinter
dem Horizont, müsste bereits die durchgehende höher priorisierte
Anforderung alle Öffnungen bis dahin verdrängen. Die resultierende
Obergrenze kleiner H schließt das aus. Der Endzeitpunkt ab u ist
somit auch eine Obergrenze ab t.

## Gemeinsame Zeitrechnung

Der [Graphlauf](rx_last.py) übernimmt die
[Aufteilung der offenen Befehle](wrap18.md) mit zehn Takten
Eintritt einschließlich Sprung. RX kostet höchstens 86, Überlauf
87. Die beiden Dienste erhöhen die Zahl der möglichen Verdränger
an den ersten drei offenen Stellen. Setze r auf 0 oder 1 ältere
RX und v = b + 1 + r. Kein einzelner dieser Dienste reicht zwischen
zwei A. Auch mit dem teuersten B gilt die Abstandsprüfung ab RETI.
Somit verbraucht jeder abgeschlossene neue Timer1 mindestens zwei
der v Dienste. Es gilt m ≤ ⌊v / 2⌋ ≤ 2.

Bei g als Mindestabstand der freien A-Auswahlen und c = 1 für
einen bereits laufenden A genügen a = 1 + ⌊(H + 262c) / g⌋.
Eine mögliche Zusatzwahl ist an jeder neuen Freigabe mit 262
eingepreist. In höchstens fünf B gibt es höchstens eine
ADC-Veröffentlichung. Ein schon laufender A schließt den
gleichzeitigen Anschnitt eines B oder eines niedrigeren Dienstes
aus. Sonst deckt der Preis 690 eines zusätzlichen B auch einen
alternativen Anschnitt von höchstens 111. Bei B-Höchstpreis P
ergibt das einschließlich sechs Takten für ein laufendes Kommando

`W = 6 + 87 + 86r + 236a + P + (b − c) × 690`.

P ist 1.402 oder in der letzten Zeile 1.132. Für altes Endstück,
gemeinsame Timer1-Teile und Vordergrund genügen 2 + a + v,
4 + a + m + v und a + 6 + v − m Öffnungen. Die Grenze 23 bleibt
erhalten. Für m vollständige neue Durchgänge wird das größte
zulässige Ergebnis der Aufteilung auf Endstück und m Präfixe
gebildet. Dazu kommen 400m und 404 für den letzten möglichen
Eintritt sowie die Vordergrundkurve. Ein durchgehend aktiver
alter Timer1 erhält separat die Fragmentkurve für 3 + a + v.

| I = 36 | a | m = 0 | m = 1 | m = 2 |
|---|---:|---:|---:|---:|
| Ohne laufenden A | 5 | 8.411 | 10.289 | 12.160 |
| A läuft | 6 | 7.959 | 10.265 | 11.711 |
| Ein RX davor, ohne laufenden A | 5 | 8.499 | 10.805 | 12.251 |
| Ein RX davor, A läuft | 6 | 8.046 | 10.354 | 11.799 |

Im engsten Fall bleiben 37 Takte bis H. Die Frist gilt für die
Auswahl. Danach läuft der Zielvektor ohne erneute Auswahl bis RETI.
Die [Tests](rx_last_test.py) prüfen alle zulässigen Aufteilungen,
die Rasterlagen, den Sonderfall mit einem Vorgänger und die erste
nicht mehr strenge Frist.

## Wiederholung

Wie bei [wrap18](wrap18.md#wiederholung). SHA-256 der sortierten
JSON-Zeile mit LF
`59af035fd2dfbb8b9f99be763458a87a8d63c51eb9f9fa004094dd8634623692`.

```sh
python3 -B -m parallel.d.rx_last "$SOURCE" 3002.zip 1438.zip
python3 -B -m unittest parallel.d.rx_last_test
```
