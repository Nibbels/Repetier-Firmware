# X44 · Welche Vorgeschichte die Ausgabe von „ok 17“ ausschließt

**Bei der geprüften Rückkehr in den Vordergrund ist die vorbereitete
Lage des „o“ für keinen der 74 Zeitversätze möglich.** Das betrifft
sowohl den [vollen RX-Ringabschnitt](wait_packet.md) als auch den
[ursprünglichen N21-Test](wait_inflight.md) ohne Marker. Die
Widersprüche betreffen die angenommenen Zeiten vor der Heizfunktion.
Die künstlich gesetzten Register im späteren Test reproduzieren den
Verlust weiterhin.

## Voraussetzungen

* Zeit null ist der Eintritt in die Heizfunktion. Timer1 wird bei
  +40 ausgewählt. Die erste UDR-Freigabe in diesem Timer1 liegt bei
  +154, der zweite TX bei +794. Die Antwort auf N17 ist schon vor
  der betrachteten Rückkehr im Softwarepuffer veröffentlicht. „o“
  läuft gerade im Schieberegister, „k“ wartet in UDR. Keine andere
  Ausgabe zwischen ACK16 und ACK17, durchgehender Sendebetrieb.
* Der [Fünf-Paket-Sender](../solo_endpoint_binary.py) startet N21
  genau beim späteren von zwei Zeitpunkten. Das sind das Ende von
  N20 und das Ende des LF von ACK16 zuzüglich 640 Takten. Die letzten
  beiden Bytes von N20 folgen lückenlos aufeinander. Auf der Leitung
  sind mindestens 640 Takte je Byte nötig. Der Empfänger erkennt den
  Start 608 Takte vor Abschluss. Bis zum betrachteten Fall gab es
  keinen Verlust und kein Leeren oder Abschalten des Empfängers.
* Bei einem Rückkehrzeitpunkt R zwischen −1.659 und −1.460 kann
  der Vordergrund nach höchstens fünf Takten wieder unterbrochen
  werden. Dasselbe gilt nach den nächsten beiden RX-Diensten. Nur
  RX kann bis **vor** −1.280 einen bereiten TX verdrängen. Insbesondere
  ist kein älterer Timer1 mehr aktiv oder fällig. Der reguläre
  COMPB mit OCR0B = 192 wird erst bei −1.280 fällig, ein altes Flag
  ist ausgeschlossen. RX dauert je höchstens 82 Takte.

## Warum der Sender früher zum Zug kommen muss

x ist der Abschluss des zweiten N21-Bytes relativ zu +794, von 1
bis 74. Das erste Byte endet bei +154 + x. Sein Leitungsbeginn liegt
bei S = −486 + x. Der spätestmögliche Abschluss von ACK16 ist
D = S − 640. Die Ausgabe des „o“ müsste bei −486 beginnen. Die
Leitung wäre davor mindestens 566 Takte leer. Daher müsste UDR
das „o“ genau bei −486 erhalten und der 74-Takt-Dienst dafür
bei −528 ausgewählt werden. UDR ist aber spätestens beim Beginn
des LF von ACK16 frei, also bei D − 640 ≤ −1.692.

Damit müssen ab R drei RX-Dienste nacheinander vor TX gewinnen.
Die dritte Entscheidung fällt spätestens bei
−1.460 + 3 × 5 + 2 × 82 = **−1.281**. Das älteste dieser drei
bis R ungelesenen Bytes war spätestens bei **−2.561** fertig.

1. **ACK16 bestimmt den Paketbeginn.** Das LF endet genau bei D.
   Vor seinem Start kann es höchstens eine Zeichendauer in UDR
   warten. Mit 42 Takten bis zum Schreiben muss der zugehörige
   TX zwischen D − 1.280 − 42 und D − 640 − 42 gewählt werden.
   Über sämtliche x ist das **−2.447 bis −1.734**. Zu jedem
   dieser Zeitpunkte ist bereits das älteste der drei Bytes
   ungelesen. Es hat Vorrang vor TX.
2. **N20 bestimmt den Paketbeginn.** N20 endet bei S. Sein
   vorletztes Byte endet frühestens bei −1.125. Nach dem dritten
   der drei fälligen RX-Bytes müssen also noch mindestens zwei
   Bytes bis einschließlich Ende N20 folgen. Den Start des
   vierten erkennt das Modell spätestens bei S − 640 − 608,
   somit **bei −1.660 oder früher**. Vor R ist noch kein Platz
   frei. Die beiden FIFO-Plätze sind belegt und das dritte Byte
   geht beim vierten Start verloren. Das widerspricht dem
   fehlerfreien Vorlauf. Die Aussage gilt auch, wenn zwischen
   den früheren Paketen eine Pause lag.

Ein Gleichstand der beiden Startbedingungen erfüllt beide
Widersprüche. [Der Prüfer](wait_credit.py) prüft 74 × 200 Kombinationen.
Beim zweiten Fall spielt er zusätzlich die letzten fünf Bytes von
N20 auf dem gemeinsamen Empfängermodell bis zur frühesten Rückkehr
durch. Beide Reihenfolgen gleichzeitiger Ereignisse liefern denselben
früheren Verlust. Das ist eine Gegenprobe zur geforderten Verzögerung.

## Wo die Bedingungen geprüft sind

Der [vorige E-Schritt](wait_eprev.md) mit P = ±2, gleicher Richtung,
I = 36 und neuem OCR0A = 225 führt auf allen vier Programmen zu
P = ±1. Ab Auswahl bei −1.727 endet er bei −1.496. Allgemeiner
liegt die Probe von TCNT0 = 188 bei der vorgegebenen Phase im
Intervall −1.600 bis −1.537. Zwischen Probe und RETI liegen
231 − 184 Takte. Selbst mit je einem zusätzlichen Takt am Rand
ergibt das **−1.554 bis −1.489**. Für diesen engeren Bereich
genügen bis zu 14 Vordergrundtakte je Öffnung.

Die neun verknüpften Vordergrundabschnitte je Programm umfassen
die [beiden aktiven Heizungen](wait_ack.md) sowie separat drei
Hotend-Erneuerungen mit 210 °C Soll, ADC13 = 107 und ausgeschaltetem
Bett. Im letzten Abschnitt bis zur CLI der jeweiligen Freigabe
sind alle Befehlsgrenzen offen und die größte Befehlsdauer beträgt
fünf Takte. Der Prüfer untersucht die letzten 1.659 eigenen Takte
vor Funktionseintritt und weitere 40 bis zur CLI. Während der
Interrupts vergeht keine dieser eigenen Takte.

**Offen** bleiben insbesondere die Rückkehr aus COMPA in einen
älteren Timer1, weitere fällige Quellen, ein später veröffentlichtes
ACK, eine andere Zeichenposition im Sender, andere Hostpausen oder
Pakettiefen sowie der Markertreffer. Die Einzelläufe belegen keine
gemeinsame Druckfahrt und reduzieren die allgemeinen Paarzahlen nicht.

## Wiederholung

Mit [den Referenzeingaben](../solo_auto.md#wiederholen) und aktiven
Assertions ab `research/task0032-ports`. Je Bild werden 2.610
verschiedene Befehlsadressen abgerufen. Der Bericht mit Zeilenumbruch
hat SHA-256 `2b6ea68272356a4d4040a8e03415743ce62ddc088d74b0bb856e51ee3de83969`.

```sh
python3 -B joint/wait_credit.py "$W/source" "$W/2995.zip" "$W/1431.zip" "$W/3000.zip" "$W/1436.zip" --jobs 4
python3 -B -m unittest joint.wait_credit_test joint.wait_eprev_test joint.wait_ack_test
```

`prepared=True`, `conditional=True`, `runHistory=False`,
`physicalAcceptance=False`, `releaseProof=False`.
