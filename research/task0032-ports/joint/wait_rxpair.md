# X44 · Die Zweierfolge beim Empfang nach G28

**Beim zweiten wartenden Byte ist die letzte offene Position 58
abgedeckt.** Beim ersten bleiben die Positionen **56, 57, 58, 63 und
64**. Gezählt wird ab dem M von M104 als Zeichen 1. Diese Aussage
gilt im engeren Zeitmodell des zweiten ASCII-Blocks auf Arduino #2995.
Ein früherer Verlust außerhalb dieses Modells bleibt offen.

## Reichweite

Der [Prüfer](wait_rxpair.py) führt die [bisherige Rechnung](wait_rxseal.md)
und vier Ergänzungen gemeinsam aus. Er übernimmt die dortigen
Voraussetzungen, insbesondere die feste Eingangsphase, 640 Takte
Byteabstand, die Timer- und Z-Zustände ab dem gebundenen Präfix,
intakte vorherige Lesungen, die ruhigen Eingänge, E und Bettanforderung
null und TX ohne Resend-Markierung. Die beiden Zeilen zu Position 58
haben verschiedene Anfänge. Beim zweiten wartenden Byte wartet am
Ende von 58 noch Zeichen 57 auf seine Lesung.

Für die folgenden Grenzen gelten zusätzlich die dokumentierten
Besitzverhältnisse für Sendering und UDRIE0. Nur der Vordergrund
kann eine neue Ausgabe freigeben, jeder schreibende TX hat Platz
in UDR, die Leitung benötigt 640 Takte pro Byte. Keine Neuinitialisierung
oder fremden UDR-Zugriffe. Der [Kaltstart bis zur Blockfreigabe](wait_rxstop.md)
liefert den Anfangswert von `featureTick`. Für die Rechenläufe muss
dieses Speicherbild gebunden bleiben.

## Die neun früheren Positionen beim ersten wartenden Byte

Die [neuen Vordergrundzeiten](wait_rxfeed.md) betragen 208, 210 und
212 für eine bis drei Öffnungen. Die [COMPB-Zeiten](wait_rxpublish.md)
sind nach der jeweiligen Nummer getrennt. Falls bei Byteende kein
Timer1 läuft, gilt schon die [Rückstaurechnung](wait_rxbusy.md).
Sonst entscheidet der Weg des laufenden Aufrufs.

| Laufender Timer1 | Obergrenze bis UDR0 |
|---|---:|
| Leerlauf | 1.271 |
| Warteeintrag bleibt | 1.168 |
| Warteeintrag scheidet aus | 1.226 |

Alle neun Fristen enden vor der [ersten möglichen Fortsetzung](wait_rxorigin.md).
Bei Leerlauf sind auch alle vorigen Entscheidungen Leerlauf. Damit
ist die [Rechnung ab dem zugehörigen Flag](wait_rxtimeline.md)
anwendbar. Bei 31, 32, 37, 38, 43, 44, 45, 50 und 51 ergeben sich
der Reihe nach 1.271, 797, 717, 717, 786, 1.257, 1.163, 1.248 und
786 Takte. Für die beiden anderen Wege sind bis zu zwei Timer0-Dienste
möglich. Der UART-Überhang kostet höchstens 73 Takte. Im alten Timer1
reichen bis zur Auswahl 455 eigene Takte, sonst bis RETI 296 oder
558. Nur im ersten dieser beiden Rückkehrfälle kann ein neuer Timer1
bis zu 204 weitere Takte brauchen. Ein ausgeschiedener Warteeintrag
kann bis zur betreffenden Frist noch keine Fortsetzung auslösen.

## Position 58 als zweites wartendes Byte

Zeit null ist das erste Byteende. Zeichen 57 endet bei s = 35.840,
Zeichen 58 bei 36.480. Die Lesung muss spätestens bei **37.759**
erfolgen. Die [ADC-Rechnung](wait_rxadc.md) deckt bereits alle
Fälle außer drei belegten Stellen in einer laufenden Fortsetzung
mit fälligem Z-Schritt ab. Die drei Dienste sind Überlauf, B25472
und der erste RX. Mit der Lesung des zweiten RX kosten sie zusammen
80 + 493 + 82 + 33 = **688** Takte. Ein TX kann nach s bis zur
Auswahl des zweiten RX nicht mehr beginnen.

| Ursprung der Fortsetzung mit drei belegten Stellen | Späteste Lesung | Alter ab Zeichen 58 | Abstand zu 37.759 |
|---|---:|---:|---:|
| Warteeintrag scheidet aus | 37.734 | 1.254 | 25 |
| Leerlauf, regulärer Z-Termin | 37.715 | 1.235 | 44 |
| Leerlauf, angehobener TOP | 37.722 | 1.242 | 37 |

**Langer Auftrag.** Bei ausgegebenem Schritt wie bei sperrendem
Endschalter liegt der nächste Z-Termin nach der Frist. Die volle
Wartezeit kann vorher ebenfalls nicht enden. Damit reichen ab s
73 + 925 + 208 + 688 Takte. Für die Rückkehr ohne Flanke allein
würden bereits 818 eigene Takte genügen.

**Leerlauf.** Hier kann nach der Fortsetzung ein frischer Timer1
eingreifen. Die Rechnung beginnt früher, beim Flag der Fortsetzung
oder beim Flag ihres Vorgängers. Vor und nach der Fortsetzung liegt
dieselbe Folge von Vordergrundbefehlen. Vor Eintritt gewinnt Timer1
die nächste Auswahl, danach läuft ein Pflichtbefehl. Zusammen genügen
6 + F(2) = 216 Takte inklusive Anschnitt. Alle drei Verdrängungen
nach s liegen in der alten Fortsetzung. Daher kostet der frische
Aufruf bis zur ersten Auswahl höchstens 202. Mit 1.153 eigenen Takten
für die ganze Fortsetzung und den 688 Takten der vier UART- und
Timer0-Anteile sind das **2.259** Takte vor älteren UART-Diensten.

* Der reguläre Termin liegt spätestens bei 34.866. Ab frühestens
  34.835 zählen die Byteenden 33.920, 34.560 und 35.200 für frühere
  RX. Ein älterer RX kann höchstens bis Byteende + 1.279 + 49 laufen.
* Bei angehobenem TOP beginnt die Rechnung bei 32.999. Zusätzlich
  zählen die Byteenden 32.000, 32.640 und 33.280. Bis zur letzten
  Zählerprobe des Vorgängers genügen 937 eigene Takte. Für die
  Anhebung zählen 128 + 1 und vier weitere Takte für die Abgrenzung
  der Probe. Der erste Vordergrundanschnitt kostet höchstens 214.
  Ab Probe liegen bis RETI höchstens 115 Takte ohne Öffnung.
  Sie liegen innerhalb der Anhebung.

Bei beiden Rechnungen beginnen alle früheren TX nach oder höchstens
74 Takte vor dem jeweiligen Anfang und spätestens bei s − 1. UDR
wird immer bei Auswahl + 42 beschrieben. Schieberegister und UDR
haben zusammen zwei Plätze. In einem Intervall der Länge L sind
deshalb höchstens 2 + ⌊L / 640⌋ Schreibvorgänge möglich. Die Länge
beträgt hier 1.078 bzw. 2.914. Ein leerer TX sperrt UDRIE0 bis zur
erneuten Freigabe. Für jeden der ein oder zwei Timer1-Aufrufe
zählen wir vorsorglich einen solchen Überhang beim Flag und einen
weiteren leeren TX innerhalb des Timer1. Bis zum Eintritt kann nach
dem Flag kein neuer TX vor Timer1 gewinnen. Beim angehobenen TOP
sind zwischen Probe und dem neuen Flag begonnene und abgeschlossene
Dienste bereits durch die Anhebung bezahlt. Ein dort begonnener
Überhang wird vorsorglich voll gezählt.

Somit gilt für den regulären Termin
34.866 + 2.259 + 3 × 82 + 3 × 74 + 2 × 61 = 37.715.
Mit Anhebung gilt
32.999 + 937 + 133 + 214 + 2.259 + 6 × 82 + 6 × 74 + 4 × 61 = 37.722.

## Weshalb vor 32.999 kein älterer COMPB übrig bleibt

Beim Vorgängerflag 29.998 ist B bei 28.049 bereits seit mehr als
1.919 Takten fällig und daher erledigt. Die letzte der zehn Öffnungen
liegt spätestens bei 29.998 + 517 + 214 + 11 × 82 = 31.631. Damit
kann B bei 32.145 nicht mehr in diesen Timer1 eintreten. Bis RETI
genügen 32.232, bis zum Ende von B selbst bei vollem UART-Überhang
32.232 + 214 + 82 + 339 = 32.867. Beim nächsten Flag 32.999 liegen
vor der ersten Z-Probe höchstens fünf Einschübe. Schon die großzügige
Grenze 32.999 + 451 + 214 + 6 × 82 = 34.156 liegt vor 34.834.
Der zugehörige Leerlauf kann daher noch keinen Schritt ausgeben.

## Wiederholung

Wie bei [wait_rxseal](wait_rxseal.md) mit aktiven Assertions. Für
das Anfangsbit zuvor den Modus `replay` von [wait_rxstop](wait_rxstop.md)
prüfen. Die gemeinsame Rechnung bindet dessen Speicherkennung und
wiederholt die statischen Prüfungen. Die [Tests](wait_rxpair_test.py)
verwerfen auch alte Zeitwerte und fehlende Ergebniszeilen.

```sh
python3 -B -m unittest joint.wait_rxpair_test
python3 -B joint/wait_rxpair.py "$SOURCE" "$ZIP2995" "$FIRMWARE" "$RUN" "$EXTRA" --jobs 5 | sha256sum
```

SHA-256 der Ergebniszeile samt LF
`c7f1401d20ff469bb2a66486f48bc21da698cce215b85969b286d2165e1594bc`.
Für die fünf offenen ersten Bytes bleiben der einzelne laufende
Timer1 und ein möglicher Nachfolger gemeinsam zu prüfen. Keine
allgemeine Transport-, Server- oder Hardwarefreigabe.
