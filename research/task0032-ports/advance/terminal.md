# H1 · Entleerung nach regulärem X-Stillstand bei wechselndem Fluss

**Ab Eintritt in `drain()` genügen unter den folgenden Bedingungen
60.062 CPU-Takte bis zur letzten steigenden E-Flanke.** Das sind
3,754 ms bei 16 MHz. Die [Buchungsrechnung](bookings.md) ohne
Annahmen über das Abbremsen bleibt bei bis zu 779.950 Takten.
Die Differenz ist eine engere Obergrenze für einen kleineren
Geltungsbereich. An der Firmware hat sich nichts geändert.

| F5880-Profil | Größter Q16-Faktor | Saldo bei Entleerung | Takte bei I = 36 | Takte bei I = 40 |
|---|---:|---:|---:|---:|
| Kurze Linien | 458 | −6 bis +1 | 51.860 | 53.140 |
| Gemischt | 491 | −7 bis +1 | 58.526 | 60.062 |
| 80 mm | 289 | −4 bis +1 | 38.528 | 39.296 |

Der [Prüfer](terminal.py) übernimmt für Arduino #2995 die
[Profile und Restüberträge](bookings.md) mit 20 ms Advance,
33 bis 300 % M221, 30 bis 100 % DigitFlow, ECMP bis 419.431 / 2²³
und einer festen E-Periode I von 36 bis 40. Für Kombinationen
zählt der größte verwendete Faktor. Vorausgesetzt bleiben
ausgeglichener Start, durchgehender [E-Dienst](interval.md),
M220 bis 100 %, höchstens 14.939 Schritte/s, reguläre planare
X-Bewegung und der [intakte Zeitanker](../solo_booking_scope.md).

Zusätzlich gelten bei den letzten bis zu 513 X-Schritten die
[gekoppelten Raten](../solo_block_service.md) mit Änderung der
Energie um höchstens 480.000 pro X einschließlich jeder Übergabe.
Diese Kopplung ist bei geänderten Fahrten gesondert nachzuweisen.
Am Ende sinkt die Energie im letzten Schritt um höchstens 457.140
auf null. Es gelten die [Last- und Pfadgrenzen für die letzte
innere Vorhaltänderung](../solo_block_terminal.md). Nach der
abschließenden Freigabe auf null folgen nur noch E-Dienst und
Entleerung. Ausgeschlossen sind neue Aufträge, fremde Übernahme,
Bedienpause, Abbruch und Störung. Eine Hostpause kann einen
solchen Stillstand bewirken. Ein fließender Übergang genügt nicht.

## Vorwärts

Sei q die gebuchte Grundmenge einschließlich ECMP minus Nettoflanken
und h der Vorhalt. Der offene Auftrag ist q + h. Solange q ≥ 2
bleibt, kann COMPA vorwärts bedienen. In t Takten zählt die Rechnung
mindestens max(0, ⌈(t − 19.585) / B⌉) Pulse mit B = 4.234 + 64 (I + 2).
Ein Puls genau an der rechten Grenze zählt noch nicht.

* Jede letzte Linie hat N ≥ 7 X-Schritte und höchstens e ≤ 3 N / 7
  Grundbuchungen. Die [Phase](../joint/wait_lastbook.md) liefert
  für die letzten m Slots genau ⌊m e / N⌋. Ab der siebtletzten
  X-Flanke bleiben daher höchstens zwei Buchungen und ein Übertrag.
  Dort ist q bereits nach der zugehörigen Buchung höchstens elf.
* Für den letzten Abstand zählen mindestens 47.338 Takte. Für jeden
  weiteren inneren Abstand j ab Ende zählen mindestens
  ⌈16.000.000 / min(14.939, ⌊√(480.000 j)⌋)⌉. Bei sechs Abständen
  ergeben sich 108.328 Takte und selbst bei I = 40 mindestens
  13 Pulse. Damit widerspricht 11 + 3 − 13 = 1 der Annahme,
  q sei durchgehend mindestens zwei geblieben.
* Eine später begonnene solche Folge erfordert eine neue Buchung.
  Die letzten beiden Slots buchen nichts. Es bleiben somit mindestens
  zwei volle Abstände mit 63.682 Takten für höchstens 1 + 3 Schritte.
  Auch das schließt q ≥ 2 am Ende aus. Ein einzelner Gegenschritt
  kann bis zum Aufruf der Entleerung stehen bleiben.

## Rückwärts

Die [Rückwärtsrechnung](../joint/wait_end.md) beginnt bei der letzten
ununterbrochenen Folge mit mindestens zwei offenen Rückschritten.
Vor Beginn ist höchstens einer offen. Die Änderungen des Vorhalts
heben sich bis auf den alten Wert h auf. Positive Grundbuchungen
verkleinern den Rückstand und erhalten keine Gutschrift. Damit bleiben
höchstens 1 + h abzüglich der sicher bedienten Pulse.

Bei d noch ausstehenden X-Flanken ist die frühere Rate höchstens
min(14.939, ⌊√(480.000 (d + 1))⌋). Für d = 0 gilt die engere
Grenze 676. Der Vorhalt ist höchstens das aufgerundete Produkt aus
Rate und Faktor geteilt durch 65.536, zusätzlich begrenzt durch
den bisherigen Höchstwert des Profils aus der Buchungsrechnung.

* Bei d = 0 ergeben sich für Faktor 491 höchstens sechs Schritte
  Vorhalt. Bei d = 1 sind es acht. Ab der letzten inneren Änderung
  bleiben mindestens 47.338 − 19.551 = 27.787 Takte. Zwei Pulse
  sind damit sicher. Beide Fälle ergeben höchstens sieben offene
  Rückschritte.
* Bei d von 2 bis 512 zählen die d − 1 vollständigen Abstände.
  Der j-te Linienwechsel vom Ende kostet frühestens bei Abstand
  7 j die Zeitgutschrift. Da die Gutschriften abnehmen, genügt es,
  jeden siebten Abstand wegzulassen. Es bleiben höchstens fünf
  Rückschritte. Für längere Folgen decken bereits 899.538 Takte
  in den letzten 511 Abständen mindestens 128 Pulse ab. Das reicht
  auch für den gesamten früheren Vorhalt von höchstens 111.
* Bei h = 0 an der Freigabe sinkt der Betrag bis zur Entleerung
  nur noch oder bleibt gleich. Ab Eintritt kostet der erste Puls
  höchstens 18.530 Takte, jeder weitere B. Damit gilt die Tabelle.

## Nachprüfung

Nach der Buchungsprüfung mit denselben Eingaben liest
`advance/terminal.py` zuerst den sauberen Quellstand `1b16d032`
und dann das unveränderte Arduino-Archiv #2995. Ohne Argumente
läuft allein die Rechnung. Die verknüpfte Prüfung bestätigt die
1.284 eigenen und 19.551 gesamten Takte bis zur Veröffentlichung.
Sie prüft die Freigabe und Entleerung in 1.080 vorbereiteten Folgen
mit 3.480 Pulsen. Die Aufrufe simulieren keine verstrichene
Peripheriezeit zwischen den Diensten. SHA-256 der sortierten
JSON-Zeile mit LF im verknüpften Lauf
`a28144e80f12ec53ce73af1ba6c601d52b6142e413a3014aa499bea44396a331`.

Die fünf [Tests](terminal_test.py) prüfen unter anderem alle
Linienwechsel mit einer unabhängigen Rekursion, die letzten sechs
Slots und die Gleichheit an der zweiten Pulsfrist. Die Zeit bis
zum Eintritt in `drain()`, die tatsächliche Lastgeschichte und
die mechanische Wirkung bleiben offen. Keine Hardwarefreigabe.
