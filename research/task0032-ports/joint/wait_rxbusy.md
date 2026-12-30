# X44 · Welche anhaltenden RX-Rückstände bis zur ersten späten Lesung reichen

**Eine erste verspätete Lesung im zweiten ASCII-Block kann unter den
unten genannten Voraussetzungen nur am ersten oder zweiten Byte einer
ununterbrochenen Folge wartender Bytes liegen.** Das gilt auch bei
sofort erneut fälligem Timer1. Im engeren Profil muss bei Beginn der
Folge bereits ein Timer1 laufen. Sonst reichen höchstens 1.278 Takte
bis UDR0. Diese Aussagen betreffen ganze Klassen von Ausführungen
bei fester Timer0-Phase und lassen die Reihenfolge der Interrupts offen.

## Eingaben und Voraussetzungen

Die [Rechnung](wait_rxbusy.py) gilt für Arduino #2995 vom ersten Byteende
nach erfolgreichem G28 bis LF von N14 plus 1.279 Takte. Durchgehend
640 Takte Abstand, korrekte Zeichen, wache CPU und prioritätsgerechte
Auswahl am sichtbaren Flag. Vor dem betrachteten Byte hat jedes
frühere seine UDR-Frist eingehalten. Die frühere FIFO ist beim ersten
Byte leer. Für die eigenen Zeiten gelten acht Takte einschließlich
Vektorsprung, RETI fünf, RX insgesamt 82 und Entnahme bei +33.

* Es gelten die [Bedingungen für den Bewegungsring](wait_rxascii.md)
  und die [Timer1-Klasse origin](wait_rxwarm.md). Z bleibt bereit,
  Kompensation aktiv, das Ziel am Ursprung beträgt 13 und die ausstehende
  Korrektur liegt zwischen 0 und 13. Kein Motorstopp, Timeout oder
  fremder Schreiber. Keine nominale Bewegung, E-Buchung oder COMPA.
* [Vordergrund](wait_rxfront.md) und [Timer0 mit warmem ADC](wait_rxpoll.md)
  einschließlich ihrer Zustände vor dem ersten Byte. Keine weiteren
  Interruptquellen, Störung, Sperr- oder Abschaltpfade. Auch schon
  laufende Aufrufe müssen die jeweiligen Annahmen erfüllen.
* Die breite Rechnung verwendet die allgemeinen Vordergrund- und
  Timer0-Zeilen und höchstens 84 Takte TX. Das engere Profil verwendet
  Bettanforderung null, E-Saldo und Vorhalt null, ruhende Tasten und
  die X24- und Bremsbedingungen von `quiet`. Dazu bleibt die
  [Resend-Markierung](../solo_tx_marker.md) aus, TX kostet höchstens
  74 Takte. Diese Bedingungen sind vor ihrer Verwendung für einen
  abweichenden realen Verlauf nachzuweisen.

## Durchgehende Anforderung

Das erste Byte der Folge endet bei s. Das vorige muss strikt davor
gelesen worden sein. Bei Gleichstand wird die Folge fortgesetzt.
Bis zur gesuchten Auswahl gibt es keine freie Stelle für einen neuen
TX. Eine bereits laufende Ausgabe kostet noch höchstens den ganzen
TX-Preis. Ein vorheriger RX nach der Entnahme braucht höchstens
82 − 33 = 49 Takte. Beides passt in denselben einmaligen Zuschlag.
Bei einer solchen Restzeit muss ein vor s − 84 fälliger Timer0-Dienst
bereits vor Auswahl des UART-Dienstes abgeschlossen gewesen sein.
Für den Rückblick zählt die volle Dauer des RX, auch wenn nur 49 Takte
verbleiben. Ohne Restzeit reicht der Rückblick bis s − 640. Früher
fällige Dienste mussten vor dem vorigen RX gewinnen. Für das erste
Byte gilt der separat geprüfte Vorzustand.

Für das n-te Byte endet die Rechnung am früheren von dessen Frist
und s + 3.199. Inklusive Rückblick sind das weniger als 4.096 Takte.
Damit können höchstens je ein COMPB und ein Überlauf eingreifen.
Zusammen mit n − 1 früheren RX sind das bei höchstens fünf Bytes
maximal sechs verdrängte Stellen. Der Prüfer nimmt eine spätere
Timer0-Fälligkeit nur hinzu, wenn die bisherige Rechnung ihre
Auswahl noch nicht ausschließt. Gleichstand belastet die Rechnung.
Während der 33 Takte ab eigener RX-Auswahl kommt kein Dienst hinzu.

## Aufteilung der CPU-Zeit

Ein alter Timer1 kann die gesuchte Auswahl noch selbst einlassen.
Sonst kehrt er nach h belegten Stellen zurück. Nach j weiteren
Belegungen im Vordergrund darf ein frischer Timer1 sofort eingreifen.
Von insgesamt m Belegungen bleiben diesem höchstens m − h − j.
Vor seinem RETI liegen mindestens zehn garantierte Stellen, sodass
kein weiterer Timer1 einbezogen werden muss. Die Rechnung maximiert
über alle Aufteilungen. Jeder fremde Dienst wird einmal voll berechnet.

Beim Anschnitt im Vordergrund werden zusätzlich sechs Takte angesetzt.
Nach einem laufenden UART-Dienst beginnt der Vordergrund, soweit er
überhaupt erreicht wird, an einem wiederaufgenommenen offenen Befehl.
Dies umfasst auch die Rückkehr über einen älteren Timer1. Hier reicht
F(j + 1) ohne weiteren Anschnitt. Die zwei Takte Abstand im engsten
Fall setzen das exakte Eintrittsmodell voraus.

| Position innerhalb der Folge | Breit | Enger | Enger ohne laufenden Timer1 zu Beginn |
|---|---:|---:|---:|
| Erstes Byte | 64 offen | 30 offen | ≤ 1.278 |
| Zweites Byte | 17 offen | 9 offen | ≤ 747 |
| Drittes Byte | ≤ 1.219 | ≤ 1.092 | ≤ 191 |
| Viertes Byte | ≤ 753 | ≤ 626 | ausgeschlossen |
| Fünftes Byte | ≤ 197 | ausgeschlossen | ausgeschlossen |

Alle Zeiten zählen ab dem jeweiligen Byteende. Eine Obergrenze unter
33 macht die angenommene Folge unmöglich. Beim fünften Byte ist die
strengere Grenze 639 maßgeblich. Selbst in der breiten Rechnung muss
das fünfte vor dem sechsten gelesen sein. Damit genügen alle Starts
und Längen bis fünf. Ein Wert über dem geprüften Abschnitt bedeutet
offen und ist keine spätere Zeitgarantie.

Im engeren Profil bleiben für das zweite Byte die Positionen **6–8,
31–33 und 57–59** im Block ab eins. Für das erste Byte werden alle
Positionen ohne störenden Timer0-Dienst abgedeckt. Selbst mit laufendem
TX, altem RETI und frischem Timer1 reichen 74 + 601 + 368 + 202 + 33 =
1.278 Takte. Ohne alten Timer1 kostet auch die Veröffentlichung bei
Zeichen 57 höchstens 74 + 372 + 202 + 517 + 80 + 33 = 1.278.
TX bis 84 allein erhöht diese Rechnung auf 1.288. Ein offener Fall
liefert keinen Nachweis für das Auftreten eines Fehlers.

## Wiederholung

Ab `research/task0032-ports` mit aktiven Assertions. Zuvor die
verknüpften Prüfungen für Vordergrund und Timer0 ausführen. Die
gemeinsame Rechnung prüft die Timer1-Kurven erneut und bindet alle
vier Eingabespuren vor dem ersten Byte. Die [Tests](wait_rxbusy_test.py)
prüfen unter anderem die Verteilung der Belegungen, die Zeitgrenze
des fünften Bytes und den Rückblick bei einem schon gelesenen Zeichen.

```sh
python3 -B -m unittest joint.wait_rxbusy_test
python3 -B joint/wait_rxbusy.py "$SOURCE" "$ZIP2995" "$FIRMWARE" "$RUN" | sha256sum
```

SHA-256 der Ergebniszeile samt LF
`225af784660fc8f20b7154be7e3319f7a1f2386db1738164ae0edbc79f29fc01`.
Keine Freigabe für einen Hardwareversuch.
