# X44 · Beliebiges normales Sendezeichen beim Übergang von N20 zu N21

**Für den untersuchten Vorlauf scheiden auch andere Positionen in
der Antwort aus.** Das betrifft den negativen Z-Schritt mit vorigem
RX, zwei normalen TX und dem vorigen E-Puls bei OCR0A = 185. Die
Zeitlagen x = 1 bis 32 enthalten alle [eindeutigen Verluste und
Gleichstände](wait_packet.md) der drei geprüften positiven
Heizerneuerungen. Der [Prüfer](wait_series.py) schließt die dazu
nötige Sendephase aus. Der Ausschluss gilt nur unter den folgenden
Bedingungen. Die allgemeinen Paarzahlen bleiben bestehen.

## Gemeinsame Zeitachse

Null ist der Eintritt in die Heizfunktion. Im [N21-Ablauf](wait_inflight.md)
beginnt der zweite TX bei +794 an `0xec26`. Unmittelbar davor
liegen offene NOP im Abstand eines Takts. Nach dem ersten TX steht
das nächste Zeichen längst in UDR. Bei freier Auswahl am vorigen NOP
muss UDR deshalb genau an der betrachteten Grenze frei werden. Der
vorausgehende Wechsel vom Sendepuffer ins Schieberegister liegt
640 Takte davor. Da im anfangs gesperrten Timer1 vor diesem Wechsel
niemand UDR nachlädt, muss das dabei endende Zeichen nochmals 640
Takte früher begonnen haben.

| Auswahl des zweiten TX | Benötigter Zeichenstart s | Untersuchte Paketlage |
|---|---:|---|
| +794 an `0xec26` | −486 | x = 1–32 |
| +793 an `0xec24` | −487 | x = 1–32 |

Der Prüfer kontrolliert im ausgeführten Präfix auch die beiden
früheren NOP. Der Ausschluss für s = −489 bis −486 betrifft die
Ankunftsbedingung. Die späteren Interrupts bei einer veränderten
Auswahl werden hier nicht simuliert. x zählt vom zweiten TX bis zum
Ende des zweiten N21-Bytes. Der Anfang des ersten Bytes liegt bei s + x.

### Voraussetzungen für den Vorlauf

* Es gelten die [Host- und Empfangsbedingungen](wait_credit.md) mit
  genau fünf Plätzen und 640 Takten Reaktion. Bei direktem Anschluss
  an N20 folgen auch dessen letzte drei Bytes lückenlos aufeinander.
  Die vorherigen Antworten sind regulär, fehlerfrei und in Reihenfolge.
  Vor dem betrachteten Abschnitt liegen die noch benötigten Zeichen
  bereits vor. Bei freiem UDR bleibt ein schreibender TX zugelassen.
  TX braucht 74 Takte, davon 42 bis zum Schreiben. Ein Zeichen
  beginnt beim späteren von Schreibabschluss und Ende des Vorgängers.
* Bei −2.000 läuft der Vordergrund. Nach höchstens fünf Takten ist
  die nächste Auswahl möglich. Im Abschnitt bis zum Heizaufruf
  gelten dieselben kurzen offenen Rückwege. Außer den genannten
  Diensten kommt kein weiterer Interrupt zuvor. Insbesondere gibt
  es keinen Überhang eines früheren Timer1, kein altes Timerflag
  und keine erneute Freigabe von COMPA. Der [E-Vorläufer](wait_eprev.md)
  setzt mit I = 36 das nächste OCR0A auf 225. Der Prüfer führt beide
  Pulsrichtungen aus.
* Das [PWM-Raster](../solo_tx_grid.md) ist eingeschwungen. COMPB
  bei OCR0B = 192 gehört zu Dienstnummer 3 modulo 4. Die
  [Voraussetzungen der PWM-Schranke](pwmprice.md) einschließlich
  freier Tasten, passender Lüfterbedingungen und ausgeschlossener
  Timer3-Synchronisierung müssen vorliegen. Daraus folgen
  653 − 2 = 651 Takte bis einschließlich RETI.

## Zwei Auslöser des Paketstarts

**ACK16 gibt N21 frei.** Das LF von ACK16 endet bei s + x − 640,
also vor s. Frühestens bei s + x kann das zweite nachfolgende
Zeichen beginnen. Damit bleibt bei s nur das erste Zeichen der
folgenden Antwort. Der [Widerspruch für das „o“](wait_credit.md)
gilt für alle vier s. Die drei möglichen früheren RX-Auswahlen
würden bereits das Senden des LF verhindern.

**N20 endet unmittelbar vor N21.** Das drittletzte N20-Byte endet
bei s + x − 1.280, zwischen −1.768 und −1.734. Sein Start wurde
spätestens bei −2.342 erkannt. Bei verlustfreiem Empfang können bei
−2.000 somit noch höchstens zwei ältere Bytes warten. Die beiden
RX sind wegen ihres Vorrangs bis −2.000 + 2 × (5 + 82) = −1.826
erledigt.

1. Ohne einen laufenden TX würde der RX für das drittletzte Byte
   spätestens bei −1.729 gewählt. COMPA wird bei −1.728 fällig.
   Der RX würde mit seinen 82 Takten die benötigte COMPA-Auswahl
   bis einschließlich −1.720 verhindern. Jede spätere Auswahl
   verfehlt die Zählerprobe 188 bei +184 relativ zum Vektor.
2. Also muss ein TX bis unmittelbar vor COMPA laufen. Mit einem
   fortgesetzten Befehl von einem bis fünf Takten liegt seine
   Auswahl T zwischen **−1.807 und −1.795**. Das von ihm geladene
   Zeichen beginnt frühestens bei T + 42 und spätestens bei T + 640.
   Bei T ist UDR frei. Ein älteres Zeichen im Schieberegister
   muss dort spätestens seit T liegen. Der Start U liegt deshalb
   zwischen **−1.765 und −1.155**.
3. COMPA und der aufgeschobene RX enden bis −1.402. Falls der
   nächste TX noch vor COMPB bei −1.280 beginnt, ist sein Schreiben
   spätestens bei −1.239 fertig. Andernfalls läuft COMPB spätestens
   ab −1.275. Nach dessen Rückkehr kann noch das vorletzte N20-Byte
   mit RX vorziehen. Der TX beginnt spätestens bei
   max(−1.275 + 651, −1.155) + 5 + 82 + 5 = **−532**.
   Das letzte N20-Byte endet erst danach.
4. Der folgende Zeichenstart ist das Maximum aus U + 640 und
   dem zweiten Schreibabschluss. Er liegt zwischen **−1.125 und
   −490**. Das Zeichen endet frühestens bei **−485**. Es belegt
   die Leitung somit bei jedem benötigten Start von −489 bis −486.

## Gegenproben und Geltung

Die [Tests](wait_series_test.py) prüfen 26.955 Kombinationen aus
neun COMPA-Auswahlen, fünf Befehlszeiten und jeweils 599
Schiebeanfängen. Bei s = −486 bleibt am engen Ende genau ein
Takt. Bei sechs statt fünf Vordergrundtakten kann die früheste
Endzeit auf −486 fallen. Bei 655 statt 651 Takten für COMPB kann
der späteste Start auf −486 fallen. Für x = 33 genügt der
RX-Vorrang vor COMPA bei s = −486 nicht mehr. Die Gegenproben
zeigen die Grenze der Rechnung. Sie belegen keinen Verlust.

Auf #2995 wird der Graph mit 17.013 COMPB-Zuständen neu ausgewertet.
Der Prüfer vergleicht seine 809 Befehlsadressen und die verwendeten
Maschinenbytes auf den vier X44-Abbildern. Er wiederholt die
vorherige Kreditprüfung und erweitert alle neun geprüften
Reglerabschnitte auf 2.000 eigene Takte vor Eintritt. Insgesamt
werden je Programm 4.127 verschiedene Adressen geprüft. Die
PWM-Rechnung bleibt an die Initialisierung und Voraussetzungen
von #2995 gebunden. Andere E-Vorgänger, ein späterer
Vordergrundeintritt, ein älterer Timer1, abweichende Phasen, ein
Resend-Marker und der Empfang mitten im Paket bleiben offen.

Mit [den Referenzeingaben](../solo_auto.md#wiederholen) und aktiven
Assertions ab `research/task0032-ports`. Die Ausgabe auf stdout mit
Zeilenumbruch hat SHA-256
`45c6e7668a0889b629699bda0d30acfd27dba6907616b4ebe708751e90c6a115`.

```sh
python3 -B joint/wait_series.py "$W/source" "$W/observer" "$W/2995.zip" "$W/1431.zip" "$W/3000.zip" "$W/1436.zip" --jobs 4
python3 -B -m unittest joint.wait_series_test joint.wait_credit_test
```

`prepared=True`, `conditional=True`, `runHistory=False`,
`physicalAcceptance=False`, `releaseProof=False`.
