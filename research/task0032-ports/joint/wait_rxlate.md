# X44 · ADC-Veröffentlichung bei C + 99.034

**Wenn der erste Warteeintrag bis C + 98.080 entnommen und sein
Timer1 zurückgekehrt ist, halten die Empfangsfolgen bei B26912
die UDR0-Frist ein.** Ab dem ersten Byteende reichen 1.228, 1.834
und 1.918 CPU-Takte für die ersten drei Lesungen. Der [Prüfer](wait_rxlate.py)
setzt diese Entnahme voraus. Ihre tatsächliche Frist bleibt gesondert
zu belegen. Ohne die Einschränkung ergeben sich für die erste Lesung
rechnerisch bis zu 1.485 Takte.

Es gelten die [Bedingungen für den ersten V2-Block](wait_rxnext.md)
auf Arduino #2995, einschließlich der vier Warteeinträge vor N15,
ausgeglichener Z-Korrektur, regulärer Zeitgeber, ruhender Tasten und
höchstens 74 Takten TX. Alle betrachteten Byteenden liegen mindestens
640 Takte auseinander. C ist die Freigabe bei 120.474.342. Der
betrachtete Zeitraum reicht bis C + 109.839. Damit sind Fristen
für Byteenden bis C + 108.560 erfasst, bei ununterbrochener Eingabe
also bis einschließlich N21. Ein späterer Kredit kann die letzten
Bytes nach hinten schieben.

## Timer0 ohne Annahme eines pünktlichen RX

Seit C werden höchstens 27 COMPB-Flags fällig, der Temperaturzähler
bleibt selbst nach der [weiteren Anzahlgrenze](wait_activequota.md)
bei höchstens 327 von 391. Keine Timer3-Synchronisierung, kein
Heizungsrahmen, kein Ausgleich des 125er-Zählers. Nach der letzten
[Veröffentlichung B26880](wait_rxv2.md) ist B26912 die einzige
neue. Der Überlauf davor liegt bei +98.970.

* Im vollständigen Graphen mit 17.013 Zuständen kosten die Wege
  zur Veröffentlichung zunächst 517 Takte. Beide
  [Vordergrundzähler](wait_rxpublish.md) verfehlen ihre Auslöser.
  Damit bleiben 501. Vor der Umschaltung ist der ADC-Index wieder
  null. Der Wechsel von 0 auf 1 schließt die Befehle bei `0xe10a`
  und `0xe122` aus. Es bleiben **495 Takte**. Beim alten PWM-Wert
  62 gilt die Sonderregel für 254 nicht.
* COMPB hat Vorrang vor den UART-Diensten. Ein angeschnittener
  Fremddienst benötigt höchstens 82 Takte. Das gilt auch für einen
  laufenden Überlauf. Nach der [Auswahlrechnung](wait_rxnext.py)
  ergeben sich bis RETI höchstens 82 + 799 + 495 = **1.376**.
  Beim Überlauf darf zusätzlich ein COMPB gewinnen. Es genügen
  82 + 800 + 495 + 80 = **1.457**. Schon beim ersten möglichen
  Verstoß gegen das Raster reicht daher die Zeit für die
  Rückschreibung vor +4.032 und für die nächste warme ADC-Probe.
  Bis zum nächsten COMPB bleiben mindestens 2.720 Takte.
* Mit 1.457 Takten Rückblick und 1.919 Takten bis zum Ende einer
  Wartefolge ist höchstens je ein COMPB und ein Überlauf relevant.
  Bei gemeinsamem Auftreten liegt das B-Flag 64 Takte nach dem
  Überlauf. Außer bei B26912 ist es dann stets ein gewöhnlicher
  Dienst ohne Tastenabfrage. Dort gelten weiterhin die
  [Grenzen der fünf Pakete](wait_rxnext.md).

## Von der Entnahme zur letzten Fortsetzung

Der Prüfer zählt auch nur möglicherweise offene Befehlsgrenzen.
Die SREG-Ausgaben in `millis` und der Motorfreigabe stellen ein
bereits gesperrtes I-Bit wieder her. Für Fortsetzung, Leerlauf,
Wiederholung und Entnahme ergeben sich höchstens 10, 10, 36 und
17 Auswahlen. Die größte eigene Zeit beträgt 987 Takte. In den
ersten 6.144 Takten können höchstens drei COMPB eingreifen. Damit
reicht für jeden Timer1 von der Auswahl bis RETI die Grenze

`987 + 36 × 82 + 3 × (495 − 82) = 5.178`.

Ein Flag während eines alten Timer1 darf diesen ganzen Aufruf
abwarten. Bis zur Auswahl kommen höchstens 284 + 6 Takte Vordergrund
hinzu. Timer1 hat die höchste zugelassene Priorität. Vom Flag bis
zur Auswahl genügen also 5.468, bis zur Rückkehr 10.646 Takte.

Die Entnahme wird frühestens bei +24.080 ausgewählt. Ihr zugrunde
liegendes Flag liegt daher frühestens bei +18.612. Das
[Wartebudget](wait_rxascii.md) von 100.001 Takten reicht mindestens
bis +118.613. Selbst ohne eine enge Lage der ersten Entnahme
erlaubt die gröbere Rechnung nur drei von vier Entnahmen bis zur
hier untersuchten Frist. Die gültigen Timer1-Klassen hängen also
nicht vom Ergebnis der engeren Rechnung ab.

| Rest einschließlich letztem Takt | TOP | Rest bei freiem Abschlussflag |
|---:|---:|---:|
| 100.001 | 32.768 | 67.232 |
| 67.232 | 32.768 | 34.463 |
| 34.463 | 34.462 | 0 |

Die Probe plus 128 bleibt unter jedem dieser Werte. Bei der ersten
Entnahme kann noch ein altes Flag die gesamte Gutschrift verhindern.
Dann bleibt der Rest unverändert und die nächste Fortsetzung darf
sofort beginnen. **In der Fortsetzung selbst** ist bereits der
vorige TOP mindestens 32.768, der vorläufige beträgt 61.000.
Seit dem auslösenden Flag kann bis RETI keiner dieser Vergleiche
neu fällig werden. Selbst vom Ende des Aufrufs bis zum nächsten Flag
bleiben mindestens 32.769 − 10.646 Takte. Es gelten die CTC-,
Masken- und Schreiberbedingungen der [Timer1-Folge](wait_rxnext.md).

## Welche Lesung die Entnahmebedingung benötigt

Vor B26912 kann höchstens der Überlauf stören. Bis zur ersten
Auswahl genügen ohne dieses B höchstens 74 + 800 + 80 = 954 Takte.
Erst ab +99.034 − 954 = **+98.080** kann also B26912 die erste
Lesung verschieben. Bei schon abgeschlossener Entnahme kann dort
nur eine Fortsetzung laufen. Entweder ist kein alter Timer1 aktiv
und ein neuer zulässig, oder die alte Fortsetzung schließt einen
weiteren Aufruf vor RX aus. Das ergibt bis UDR0 höchstens 1.200
bzw. 1.228 Takte.

Für die zweite und dritte Lesung darf es auch beide Aufrufe geben.
Die [Verteilung der Verdrängungen](wait_rxnext.md) liefert 1.070
bzw. 1.072 eigene Takte. Hinzu kommen 74 für den UART-Rest, 495
und 80 für Timer0, 82 je früherem RX und 33 bis UDR0. Die dritte
Lesung bei spätestens 1.918 liegt vor dem frühesten vierten Ende
bei 1.920. Zwei Takte mehr bei COMPB ließen diese Rechnung offen.
Keine Hardwarefreigabe.

```sh
python3 -B -m unittest joint.wait_rxlate_test joint.wait_rxnext_test joint.wait_rxv2_test
python3 -B joint/wait_rxlate.py "$W/source" "$W/2995.zip" "$W/Csrc" "$W/observe4" "$W/joined8" | sha256sum
```

SHA-256 der Ergebniszeile samt LF
`f088fa8daabd47728e904f6c14c7fb96d49915e05ca1b76b8039eb7d39e14bbe`.
