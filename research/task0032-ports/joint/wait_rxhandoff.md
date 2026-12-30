# X44 · Vom LF von N14 bis zum ersten Byteende von N15

**Unter den folgenden Bedingungen sind bei N15 der Sender leer und
UDRIE0 aus.** Der [Prüfer](wait_rxhandoff.py) lässt schon im Leerlauf
einen sofort erneut fälligen Timer1 und eine offene Z-Korrektur zu.
Im knappen Fall endet der letzte leere TX spätestens 31 CPU-Takte
vor dem ersten Byteende. Die Aussage gilt für Arduino #2995 und
den [Referenzhost](wait_activeascii_host.md).

## Was vom ASCII-Block abhängt

Bei UDR0-Lesung spätestens 1.279 Takte nach jedem Byteende bleiben
[82 − 33 Takte bis RETI](wait_rxbusy.md). Mit fehlerfreier Ablage
vor RETI stehen die letzten Bytes von G28 und N14 spätestens 13.248
bzw. 51.648 Takte nach der jeweiligen Freigabe zur Verfügung.
Die [Altersrechnung für offene ASCII-Zeilen](wait_activeascii.md)
liefert dann 3 bzw. 6 ms bei gültiger Uhr. Die 201-ms-Schwelle ist
damit auch ohne eine Dienstannahme über weitere 47.523 Takte gedeckt.

Am Schleifenkopf M müssen die sieben gezählten Aufrufe regulär bis
einschließlich M114 erfolgt sein. Der [Leser](wait_activeascii.md)
muss verfügbar sein und normal zurückkehren. Bei gesundem Parser,
freiem Befehlsslot, Terminal null und ohne vorgemerktes ACK, geliehenen
Text oder fehlgeschlagene Ausgabe ist N14 vor dem nächsten geeigneten
Schleifenkopf C verarbeitet. Das unnummerierte `ok` mit CR und LF
darf bei M noch ganz fehlen. Der Host wartet auf C mit C − M > 240.000,
unabhängig von der Antwort. Das erste V2-Byte endet bei C + 10.640.

## Bedingungen für die Senderechnung

* Ab M leere Bewegungsqueue, aktiver Zeiger null, keine direkte
  Bewegung, E-Saldo und Vorhalt null, COMPA aus. Regulärer
  [Timer1](wait_rxwarm.md) im Leerlauf oder mit Rest, keine
  Stornierung, Bremsung, Abschaltung oder neue Bewegung. Die breite
  Variante `BASE` lässt beide Endschalterwerte und DIR-Wechsel zu.
* Beide Fenster beginnen im Vordergrund ohne laufende ISR. Es gelten
  die [COMPB- und Überlaufbudgets](wait_activequota.md), deren
  Betriebsbedingungen und die Auswahl bei sichtbaren Flags. Bis zum
  ersten V2-Byteende gibt es keinen RX. Nur Timer1 lässt andere Dienste
  ein und sperrt sich selbst.
* Regulärer [Sender und Schiebemodell](wait_column.md) ohne Marker,
  ununterbrochen freigegeben bis zur Entnahme des Rückstands.
  Nach M kommt höchstens der Rest der vier M110-Bytes hinzu, bis
  C vollständig veröffentlicht. Bis zum ersten Byteende auch keine
  Ausgabe wie `wait` oder `busy`. Der Mindestabstand des Hosts allein
  verbürgt das nicht.
* Ab M für jede Lücke zur nächsten Auswahl höchstens 703 eigene
  Vordergrundtakte, einschließlich Anschnitt und Pflichtbefehl nach
  RETI. Das Budget entspricht [697 Takten](../solo_adc_wrap.md)
  zuzüglich sechs. Ab C gelten die engeren
  [Vordergrundbedingungen](wait_rxfront.md) der Zeile `zeroE` für
  die leere Queue, auch bei angeschnittener Sperre. Dazu gehört
  ausbleibende Timer3-Synchronisierung, etwa bei der geprüften
  Quittierung und C + 10.640 vor Takt 127.771.904. Die Übertragung
  beider Budgets auf eine andere Vorgeschichte bleibt Voraussetzung.

## Zeit bei freiem UDR

Solange TX zur Auswahl steht, muss jede passierte garantierte Öffnung
einen eigenen anderen Dienst aufgenommen haben. Im Timer1-Graphen
zieht der Prüfer erst **nach** jeder solchen Grenze 163 Takte ab.
Ein frischer Aufruf beginnt mit acht Takten. Für einen Anschnitt darf
der Wert direkt vor jedem Befehl auf null steigen, auch wenn dadurch
dessen Öffnung entfällt. RETI kostet fünf. So ergeben sich die Maxima
der eigenen Zeiten nach Abzug, mit zehn garantierten Stellen je Pfad.

| Weg | Zustände | Anschnitt bis Auswahl oder RETI | Frisch bis Auswahl | Frisch bis RETI |
|---|---:|---:|---:|---:|
| Leerlauf | 1.185 | 671 | 170 | −100 |
| Rest | 1.054 | 671 | 202 | −249 |

Diese Schranken gelten auch für abgebrochene Präfixe. Fremde Dienste
kosten zusätzlich ihre eigene Zeit. Für ein altes Byte ab M genügen
640 Takte bis zur Bereitschaft, 671 für einen angeschnittenen Timer1,
703 für die letzte Vordergrundlücke, 202 für einen letzten frischen
Timer1 und 74 für TX. Eine weitere Vordergrundlücke endet entweder
direkt an COMPB oder Überlauf oder an einem frischen Timer1, der vor
TX zurückkehrt. Im zweiten Fall bezahlen zehn andere Dienste auch die
Lücke, denn 10 × 163 + 703 ≤ 10 × 703. Damit genügen pro COMPB oder
Überlauf zusätzlich zur Eigenzeit je 703 Takte, auch für verschachtelte
Verdrängungen. Kein Mindestabstand zwischen Timer1-Aufrufen ist nötig.

Für 240.000 Takte ab M stehen 60 COMPB und 16 Überläufe mit zusammen
36.972 eigenen Takten zur Verfügung. Selbst mit 63 alten Bytes sind
höchstens 63 × 2.290 + 76 × 703 + 36.972 = **234.670 Takte** bis
zum letzten zugehörigen RETI gedeckt. Bliebe bis zur Fenstergrenze
noch Arbeit, müsste das ganze Fenster in diese Summe passen. Nach
weiteren 1.280 Takten sind auch die alten Hardwarebytes ausgesendet.

## Vom letzten `ok` bis zur leeren TX-Auswahl

Ab C bleiben höchstens vier COMPB und zwei Überläufe mit insgesamt
3.000 eigenen Takten. Seien n Softwarebytes übrig. Bei n ≤ 2 dürfen
beide Hardwareplätze belegt sein. Bei n = 3 ist UDR frei, bei n = 4
ist auch das Schieberegister leer. Dann bleibt UDR beim ersten Schreiben
frei. Die ersten zwei Auswahlen liegen im selben Bereitschaftsintervall.
Die erste zählt wie eine weitere Verdrängung, ihre Eigenzeit zählt einmal.

Bei höchstens sieben Verdrängungen kann kein frischer Timer1 vollständig
zurückkehren. Pro Bereitschaftsintervall genügt daher eine zusammenhängende
Vordergrundrechnung. Bei j Verdrängungen darin reichen 398 + 163j Takte.
Für j = 7 lassen sich die acht offenen Befehle in zweimal vier teilen.
Nach jedem anderen Schreiben darf UDR bis 640 Takte ab TX-Auswahl
belegt bleiben. Nach dem RETI verbleiben davon höchstens 566. Der Prüfer
kontrolliert alle 641 möglichen alten Schiebereste. Am Ende zählt er
sowohl die restliche Übertragung bis zu 640 Takte ab freiem UDR als
auch getrennt die Auswahl des leeren TX mit 61 Takten bis RETI.

| n bei C | Leitung frei bis spätestens C plus | UDRIE0 aus und TX zurück bis spätestens C plus |
|---:|---:|---:|
| 0 | 5.929 | 5.950 |
| 1 | 7.840 | 7.861 |
| 2 | 9.751 | 9.772 |
| 3 | 10.351 | 10.372 |
| 4 | 10.588 | 10.609 |

Damit entfällt bei erfüllten Bedingungen auch für die
[erste Pumpe](wait_firstpump.md) der alte Senderückstand. Das erste
Byteende kann aber einen bereits laufenden Timer1, COMPB, Überlauf
oder eine Vordergrundsperre treffen. **Offen bleibt der Ausschluss
eines früheren UART-Fehlers ab N15 bis zum langen inneren X-Schritt.**
Die [Transportrechnung](wait_activehistory.md) behandelt die Ursachen
im Programm unter ihren Voraussetzungen. Die
[beobachteten Lesefristen](wait_rxreview.md) liefern keine allgemeine
Schranke für diese V2-Vorgeschichte. Keine Hardwarefreigabe.

```sh
python3 -B -m unittest joint.wait_rxhandoff_test
python3 -B joint/wait_rxhandoff.py "$W/source" "$W/2995.zip" | sha256sum
```

SHA-256 der Ergebniszeile samt LF
`b0b4f92e1bc1b4e61d37c0b9becb8b174de1293a8d5c3204f7e03fc41a5722bc`.
