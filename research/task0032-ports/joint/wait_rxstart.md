# X44 · Die vier ersten Zeichen ab Hostfreigabe

Der [Prüfer](wait_rxstart.py) begrenzt die erste UDR-Lesung auf
**1.210 Takte nach dem Byteende**. Bis zur Grenze von 1.280 bleiben
mindestens **70 Takte**, auch mit einer ADC-Veröffentlichung im
gleichzeitig anstehenden COMPB. Für die drei Folgezeichen bleibt mehr
Zeit. Die vier gebundenen [Referenzläufe](wait_actual.py) von Arduino
#2995 stimmen hier überein.

| Zeichen | Byteende | Laufender Dienst beim Byteende | Auswahl RX | UDR nach Takten | Obergrenze |
|---|---:|---|---:|---:|---:|
| G | 11.267.800 | COMPB | 11.267.998 | 231 | 1.210 |
| 2 | 11.268.440 | Timer1 | 11.268.490 | 83 | 1.047 |
| 8 | 11.269.080 | Vordergrund | 11.269.081 | 34 | 1.047 |
| LF | 11.269.720 | Vordergrund | 11.269.720 | 33 | 577 |

## Ursprung und Geltung

Der [Referenzsender](wait_activeascii_host.md) gibt die Zeile am
äußeren Schleifenkopf bei S = 11.257.800 frei. Das erste Byte endet bei
S + 10.000, die weiteren folgen alle 640 Takte. Für die Schranken gelten
folgende Voraussetzungen bis zum letzten RX-RETI. Für die letzte
ADC-Abstandsaussage bleiben Timer0 und die ADC-Bedingungen bis zur
Probe des folgenden COMPB bei oder nach S + 13.816 erhalten.

* Am Anfang kein übernommener Dienst, kein altes Empfangsbyte. CPU wach,
  gültige Objekte, Register, Stapel, Rückkehradressen und exklusive
  Schreiber. Normaler FIFO, RX freigegeben, Auswahl und RETI nach dem
  [verknüpften Modell](wait_activequota.md).
* Die Flagphasen in Takten ab S sind für Timer1 940 + 3.001 k, für
  COMPB 1.528 + 4.096 k und für den Überlauf 1.464 + 16.384 k. Der
  Nachweis setzt diesen Rasterbeginn und seine Fortsetzung voraus.
  Keine COMPA, keine Heizstörung, keine zusätzliche Ausgabe oder
  andere Unterbrechung. Timer3 läuft ohne altes Überlaufbit bis zum
  ersten Umlauf bei 27.108.608.
* [Leerlauf](../solo_adc_idle.md) mit leerer Queue, aktivem Zeiger,
  E-Vorhalt und `stepperWait` jeweils null. Keine Pause, direkter Auftrag,
  Stopp, Bedienung oder Scan. Z ist weder referenziert noch zum Schritt
  freigegeben, Soll- und Istkorrektur stimmen überein. Für den
  [Vordergrund](../solo_adc_wrap.py) gelten die dortigen Schnitte
  einschließlich Verzicht auf E-Freigabe, Fehler- und Abschaltpfade.
  Der Probenzähler darf beliebig stehen. Die ADC-Abstandsrechnung
  gilt für warme, zuvor gestartete Umsetzungen.

Die Spuren belegen Anfangsphase, leere Belegung und die Ereignisse. Ihr
Feld `active` ist die Bewegungsfreigabe. Der Nullzeiger und die internen
Leerlaufbedingungen bleiben eigene Voraussetzungen. Der rekonstruierte
Sender hat alle 103 Startbytes bei 10.347.478 ausgeschoben. Der Host
veröffentlicht keine weiteren Eingabebytes zwischen LF und dem ersten
Aufruf. Die Firmware veröffentlicht ihr nächstes TX-Byte bei 11.277.663.
Die Aussage bezieht sich auf diesen Anlauf vor der [zweiten
ASCII-Gruppe](wait_rxascii.md). Server, Hardware und Freigabe bleiben offen.

## Gemeinsame Zeitrechnung

Der gefilterte Timer1-Graph hat 379 Zustände. Die ersten drei
Öffnungen liegen spätestens 172, 173 und 174 eigene Takte nach Auswahl,
die erste frühestens nach 126. Der längste Weg bis einschließlich RETI
kostet 596. Der Prüfer rechnet am Eintritt unten mit acht und oben mit
zehn Takten. Für COMPB gelten 232 bis 822 Takte einschließlich möglicher
ADC-Veröffentlichung, für den Überlauf höchstens 85, für RX höchstens
82 und bis zur UDR-Lesung 33.

Bis zwei offene Vordergrundbefehle kosten zusammen mit den dazwischen
liegenden Sperren höchstens 456 Takte. Mit sechs Takten für den
Anschnitt sind es 462. Darin ist bei durchgehender Anforderung der
letzte begonnene offene Befehl vor dem Flag enthalten, auch bei
anschließender Sperre, sowie der nach RETI fortgesetzte Befehl. Die
Rechnung setzt für jeden frühen Dienst die vollen 462 an. Bei einer
ununterbrochen beschäftigten Gruppe addieren sich die Preise unabhängig
von der Auswahlreihenfolge. Eine spätere Gruppe beginnt frühestens am
nächsten unbedienten Flag. Die ersten drei Dienste sind damit bis
S + 3.829 beendet, die nächsten drei bis S + 8.000.

Für den Rest ist das Ende von G der Nullpunkt.

1. COMPB wird bei −280 fällig, Timer1 bei −57. Selbst ein sofort
   gewählter COMPB dauert länger als die 223 Takte Abstand. Bei
   später Auswahl kann Timer1 zuerst laufen und COMPB an seiner
   ersten Öffnung einlassen. G liegt vor jeder ersten Öffnung vor.
   Bis zur RX-Auswahl genügen −280 + 462 + 822 + 173 = 1.177.
   Im beobachteten Lauf endet COMPB bei +53. Nach der
   Stapelzeigeraktualisierung beginnt Timer1 bei +57, nimmt RX bei
   +198 auf und endet mit 550 eigenen Takten bei +689.
2. Wartet das zweite Byte schon bei der ersten RX-Auswahl, kommt es
   spätestens einen NOP nach deren RETI an die Reihe. Sonst bleiben
   höchstens 596 − 126 Takte Timer1, ein früherer RX, zwei offene
   Vordergrundbefehle und die Lesung. Das ergibt 470 + 82 + 462 + 33.
   Für das dritte Byte gilt dieselbe Summe. Der erste RX endet
   spätestens bei +1.259, vor dem dritten Byte.
3. Der zweite RX endet vor LF. Timer1 muss selbst mit drei
   verschachtelten RX bis −280 + 462 + 822 + 596 + 3 × 82 = 1.846
   zurückkehren. Bei LF bleibt höchstens ein RX vor dem eigenen
   Dienst. Der letzte RETI liegt spätestens bei +2.546 und damit
   vor dem nächsten Timer1 bei +2.944.

Für die drei COMPB ab S bleiben vom Neustart bis zur folgenden
ADC-Abfrage mindestens 2.020, 3.037 und 2.865 Takte. Enthalten
sind jeweils 72 Takte nach dem Neustart und 153 vor der nächsten
Abfrage. Der kürzeste Abstand übertrifft 14 × 128 um 228 Takte.

## Wiederholung

```sh
export PYTHONPATH=$PWD/research/task0032-ports
python3 -B -m unittest joint.wait_rxstart_test joint.wait_activeascii_host_test
python3 -B research/task0032-ports/joint/wait_rxstart.py SOURCE 2995.zip observe4 | sha256sum
```

SHA-256 der Ergebniszeile einschließlich LF
`3126837ff38d1c3b059afe94c56042011670533a97e3ce9b9a40fb1c0344504c`.
