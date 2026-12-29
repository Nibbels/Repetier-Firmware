# X44 · Welche Zeichenfolge der vorangehende Timer1 erzwingt

**Nach −3.200 sind acht Ausgabezeichen nötig.** Darin stecken fünf
Zeichenstarts bis einschließlich s und drei nachfolgende Zeichen.
Hat LF von ACK16 spätestens bei −3.200 begonnen, bleiben bis zum Ende
von `ok 17` einschließlich CR und LF nur sieben. Der [Prüfer](wait_shifts.py)
benötigt weder das bei −3.090 vorbereitete CR noch eine bestimmte
Position in der Bestätigung. Er behandelt den normalen schreibenden
TX. Ein leerer TX, ein Resend-Marker oder weitere Ausgaben ändern die
Rechnung.

## Voraussetzungen

Es gelten die [beiden TX und der erste RX](wait_series.md) im Timer1
bei +40 relativ zur Heizfunktion. Zum zweiten TX an `0xec26` gehört
s = −486. Die Ankunftsprüfung umfasst auch s = −489 bis −487.
Das Zeichen ab s wird nach 640 Takten vom bereits wartenden Zeichen
abgelöst. Die zwei TX schreiben je ein weiteres Zeichen. UDR ist bei
freiem Platz und ausstehenden Zeichen durchgehend bedienbar.
Alle benötigten Zeichen sind vor −3.200 veröffentlicht. RX hat
Vorrang vor TX. Erfolgreicher RX kostet 82, TX 74 mit Schreiben
nach 42. Der Abstand der Zeichenstarts ist mindestens 640, bei
längerem Abstand beginnt ein Zeichen genau beim Schreiben.

Für x = 1 bis 32 endet das erste betrachtete Eingabebyte bei
r + 640 mit r = s + x. R1 bis R5 bezeichnen die fünf vorangehenden
Empfangsabschlüsse, rückwärts gezählt. R1 liegt spätestens bei r,
R5 spätestens bei r − 2.560. Frühere Abschlüsse sind zulässig.
Bis dahin kein Empfangsverlust und keine weiteren Eingaben.
Vorausgesetzt sind die [Pulsfolge](wait_prior.md) ohne Richtungswechsel
und folgende Grenzen im selben Modell.

* Der Timer1 bei −2.961 gewinnt bis −2.874. Er wartet ohne Flanke
  mit Stufe 15 und Gutschrift 48.016. Die [Öffnungen](wait_zbound.md)
  bleiben nach eingeschobenen Diensten erhalten.
* E ist freigegeben. Der vorangehende E-Puls beginnt zwischen
  −1.785 und −1.720 und kostet 231 Takte. Das setzt den geprüften
  Zählerwert 188 bei +184 voraus. Der frühere OCR0A-Wert ist frei,
  solange diese Zeitlage und die übrigen Grenzen eingehalten werden.
* B wird bei −1.280 fällig und braucht [mindestens 232](wait_ack.md) und höchstens 423 Takte. Von
  der Timer1-Auswahl bis null keine älteren oder weiteren Dienste
  außer RX und TX. Im Vordergrund ist die nächste Auswahl nach
  höchstens fünf Takten möglich. Ein Befehl folgt jeweils auf RETI.

## Wo der vorangehende Timer1 endet

Ein bei `0xe7b2` gesetztes E-Flag müsste spätestens an der zusätzlichen
Öffnung bei 176 gewinnen, zu früh für die Probe. Für die erste mögliche
E-Auswahl an einer regulären Öffnung liegen dazwischen höchstens
432 − 165 + 9 × 82 = 1.005 Takte. Höchstens drei schon fertige und
zwei neue RX passen hinein. Vier TX erforderten nach der ersten
Übergabe noch mindestens zwei ganze Zeichenzeiten. Die letzte
mögliche Öffnung liegt daher bis −2.874 + 432 + 5 × 82 + 3 × 74 =
**−1.810**. E kommt erst nach Timer1.

Bis −1.721 muss also RETI erreicht sein. Für Auswahllatenz und
Einschübe bleiben neben 1.040 eigenen Takten höchstens 200.
Die letzte Öffnung liegt zwischen −2.529 und −2.329, denn auf sie
folgen mindestens 608 eigene Takte. Bis einschließlich R5 ist zu
diesem Zeitpunkt alles gelesen. R5 war schon vor dem Vergleich
fertig und die ersten drei Öffnungen reichen für alle alten RX.

## Fünf Starts nach −3.200

1. R4 und R3 sind schon vor jedem möglichen E-Ende fällig. Beide
   sind bis −1.489 + 2 × 87 = −1.315 erledigt. B wird bis
   −1.280 + 82 + 5 gewählt. Wäre UDR spätestens bei s − 640 für
   einen direkten Start bei s frei, käme der TX selbst mit zwei
   weiteren RX bis −1.193 + 423 + 2 × 87 + 5 = **−591** zum Zug.
   Das ist zu früh für s − 42. Der Vorgänger startet also bei s − 640.
2. Dessen direkter TX bei s − 640 − 42 fiele in die Zeit zwischen
   Fälligkeit und frühestem B-Ende. Daher steht auch der zweite
   Vorgänger **v = s − 1.280** fest.
3. Begänne das Zeichen vor v schon bis −2.560, müsste der TX für v
   bei v − 42, also zwischen −1.811 und −1.808, gewinnen. Das wäre
   nach der letzten Timer1-Öffnung, somit nach RETI. Bis dahin
   passen höchstens 112 zusätzliche Takte, also höchstens ein RX.
   Aber schon die beiden letzten Öffnungen liegen ab −2.530.
   UDR wäre frei und TX hätte früher gewonnen.
4. Der Start p vor v liegt folglich über −2.560 und spätestens bei
   v − 640. Hätte der Vorgänger von p bis −3.200 begonnen, müsste
   p direkt vom TX kommen, mit Auswahl nach −2.602 und spätestens
   bei −2.448. Das liegt innerhalb von Timer1. UDR wäre schon vor
   dem Vergleich frei. Neben dem TX passt nur ein RX ins Budget
   von 200 Takten. Spätestens an der zweiten Öffnung bei
   −2.874 + 166 + 82 = **−2.626** hätte TX gewonnen.

Damit liegen zwei Starts vor v sowie v, s − 640 und s nach −3.200.
Die Argumente gelten auch, falls ein noch früherer Vorgänger fehlt,
weil UDR dann schon frei ist.

## Wenn ACK16 den Host freigibt

Startet N21 genau 640 Takte nach vollständigem ACK16, beginnt
dessen LF bei r − (j + 2) × 640 für [Position j](wait_origin.md).

| j | Widerspruch | Fälle |
|---|---|---:|
| 0, 1 | Abstand zu einem erzwungenen Start zwischen 1 und 639 | 256 |
| 2 | Nur p passt noch vor v, aber das LF läge bei höchstens −2.560 | 128 |
| 3 bis 21 | LF schon bis −3.200, danach fehlen Zeichen | 2.432 |

Die [Tests](wait_shifts_test.py) prüfen auch die Zeitgrenzen
und einen zu teuren B. SHA-256 der sortierten JSON-Zeile mit LF
von `python3 -B joint/wait_shifts.py` ab `research/task0032-ports`
ist `c81fa5d67149b06d5a5339f3e130e3aa5fe825f2076f5ca0e5e3cecae4804a52`.
Es handelt sich um bedingte Ankunftsgrenzen. Weder die 2.816
Zuordnungen noch die früheren NOP sind simulierte Drucke.

`conditional=True`, `runHistory=False`, `physicalAcceptance=False`,
`releaseProof=False`.
