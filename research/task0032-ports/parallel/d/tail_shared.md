# Letztes Byte ab 16 Ticks mit einem älteren wartenden Byte

**Bei I ≥ 16 und höchstens einer TOV3-Quittierung je COMPB sind
beide letzten Bytes spätestens 12.314 CPU-Takte nach Sichtbarkeit
des zweiten Bytes abgearbeitet.** Ab 18 Ticks reichen 12.206 auch
ohne diese Einschränkung unter den unten genannten Bedingungen.
Das ist die Rückkehr aus dem RX-Interrupt. Aufnahme des Befehls
und Planerentscheidung haben eigene Fristen.

## Geltungsbereich

[Arduino #3006 und Native #1442](x_pair.md#abschluss-auf-f37aed6b),
RF2000-X44 Solo, f37aed6b, 16 MHz. Der [Prüfer](tail_shared.py)
übernimmt den [Beginn u der zusammenhängenden Belegung und die
UART-Voraussetzungen](tail_rx.md#warum-der-anfang-u-vor-t-liegen-darf).
Zeitnull für die Anwendung ist die Sichtbarkeit t des **letzten**
Bytes. Der Nachweis ab u ≤ t schließt den Vorlauf mit ein. Nach
der ersten RX-Lücke darf das letzte Byte beliebig spät ankommen.
Der Abstand zwischen Lücke und t kommt bei einer Frist ab TX hinzu.

Erforderlich sind die [gebundenen Timerbedingungen](solo6.md),
durchgehend freigegebener und fehlerfreier Empfang, keine konkurrierende
Entnahme, gültige Rahmen in richtiger Reihenfolge, freie Plätze im
Ring für alle noch ausstehenden Veröffentlichungen und kein weiterer
Abschluss bis einschließlich der jeweiligen Frist. Die Spalte r
begrenzt ältere noch benötigte RX-Auswahlen. Ein bereits laufender
älterer RX zählt als Anschnitt. Bis zur Zielauswahl bleibt der
Bedarf bestehen. Für die Zeit nach der Zielauswahl genügt der
vollständige, durchgehend gesperrte RX-Preis 86.

Alle wirksamen E-Intervalle und positiven Reste liegen vom jeweiligen
Minimum bis 254 Timer0-Ticks. Das gilt auch bei Übernahme eines
alten Ziels und bei erneuter Freigabe. DIR verwendet 40. Für die
16er- und 29er-Zeilen gelten 992 bzw. 632 für B mit bzw. ohne
ADC-Veröffentlichung und der [Vorlauf für höchstens eine
TOV3-Quittierung](b_once.md). Die 18er-Zeilen verwenden den
vollständigen verfeinerten B-Preis von 1.132 und 632 unter den
[Timer3- und Speichervoraussetzungen](wrap18.md), einschließlich
des Falls mit zwei Quittierungen. In drei aufeinanderfolgenden B
gibt es höchstens eine ADC-Veröffentlichung. Ein freier A kostet
bis zu 236, eine zusätzliche Freigabe trägt 262, ein Überlauf 87.

| Minimum I | r | B mit Veröffentlichung | Horizont H | RX-Auswahl | Abstand bis H | RX-RETI |
|---:|---:|---:|---:|---:|---:|---:|
| 16 | 0 | 992 | 12.288 | 11.601 | 687 | 11.687 |
| 16 | 1 | 992 | 12.288 | 12.228 | 60 | 12.314 |
| 18 | 0 | 1.132 | 12.288 | 11.502 | 786 | 11.588 |
| 18 | 1 | 1.132 | 12.288 | 12.120 | 168 | 12.206 |
| 29 | 0 | 992 | 8.192 | 8.182 | 10 | 8.268 |

## Grenzen innerhalb eines Timer1-Aufrufs

A ist COMPA, B ist COMPB. Es gelten die [Grundrechnung](tail_rx.md),
die [Abstände der freien A](floor15.md#wann-ein-rest-den-kurzen-wartepfad-erlaubt)
und die [sechs Kurven](wrap_early.md). Sei v die Zahl der möglichen
Verdränger außer A, also ⌈H/4096⌉ B, ein Überlauf und r ältere RX.
R(l) addiert die l teuersten dieser Verdränger. Für i als
Mindestintervall müssen ab RETI eines freien A mindestens
D = 64(i+1) + 1 − 48 Takte bis zur nächsten freien Auswahl
vergehen. Bei einem Neustart wird die erste zugehörige Auswahl am
Freigabeschreibzugriff bezahlt. Ab dieser letzten bezahlten Auswahl
gilt erneut ein voller autonomer Abstand. Sie kann daher keine der
erforderlichen D-Lücken verkürzen.

In allen Zeilen ist der höchste B-Preis plus zwei strikt kleiner
als D. Die drei ersten offenen Stellen in einem neuen Timer1
enthalten keine erneute Freigabe. Jeder Durchgang durch alle
drei benötigt mindestens zwei der v Verdränger. Sei m die Zahl
solcher Durchgänge. Ein letzter unvollständiger Eintritt bis dahin
ist mit höchstens 404 berücksichtigt.

* Im alten Timer1 verbleiben l = v − 2m. Betrachte ab RETI des
  ersten freien A die Zeit bis zur Auswahl des (n+1)-ten freien
  A und streiche die Rümpfe aller dazwischenliegenden freien A.
  Bis zu dieser Auswahl sind weder Vordergrund noch ein frischer
  Timer1 gelaufen. Es bleiben mindestens nD und höchstens
  `6 + R(l) + Fragment[n+3+l]`. Das Fragment enthält vorsorglich
  eine erste Fortsetzung und zwei weitere A-Freigaben. Der Preis
  eines beim Schnitt laufenden niedrigeren Dienstes entfällt hier,
  weil dieser vor dem ersten freien A beendet sein muss. Ist die
  Obergrenze strikt kleiner als nD, genügen im alten bis RETI
  führenden Endstück n+2+l offene Stellen, einschließlich des
  Anschnitts und der dort höchstens einen Freigabe.
* In jedem neuen Präfix bleiben l = v − 2(m−1). Zum Ausführen
  der k-ten offenen Instruktion müssen bereits k eingeschobene
  Dienste möglich sein. Davon sind höchstens l Verdränger und
  höchstens einer durch eine Freigabe im Präfix bezahlt. Eine vor
  dem Präfix freigegebene Auswahl darf sofort erfolgen und zählt
  für diese lokale Rechnung als erste freie. Bis zur letzten der
  mindestens z = k−l−1 lokalen freien Auswahlen verbleiben nach
  Abzug ihrer früheren Rümpfe mindestens (z−1)D Takte. Ist selbst
  `6 + R(l) + Präfix[k−1]` kleiner, kann die k-te offene Stelle
  nicht ausgeführt werden. Eine schon vor dem Präfix bezahlte
  Auswahl wird dadurch in der Gesamtsumme nicht doppelt gezählt.

Bei i = 16, r = 1 und m = 2 beträgt D = 1.041. Für das alte
Endstück gilt 6 + 992 + 2.021 = 3.019 < 3 × 1.041. Es genügen
sechs offene Stellen. In jedem neuen Präfix gilt bei k = 9 und
l = 3 die Grenze 6 + 2.256 + 1.498 = 3.760 < 4 × 1.041.
Acht Stellen genügen. Die Tests bestätigen beides zusätzlich
über Abstände zwischen Auswahlen.

**Ein vor dem neuen Timer1 bezahltes A.** Eine vorherige Freigabe
kann beim Eintritt noch wirksam sein. Alle Freigaben verwenden dasselbe
OCIE0A, dasselbe Vergleichsregister und genau ein OCF0A. Weitere
Buchungen bei schon aktiver Maske starten keine zweite Uhr. Nach
einem Abbruch kann eine weitere Freigabe das alte Ziel bei Abstand
null oder eins beibehalten oder durch ein neues Ziel ersetzen. Es
bleibt ein einziger Vergleich.
Damit kann höchstens **eine** erste Auswahl aus der Vorgeschichte
eintreten. Sie darf bereits an der ersten offenen Stelle erfolgen.
Für die lokale Rechnung zählt sie als erstes der z A. Für die
gesamte Zeitsumme bleibt sie bei ihrer ursprünglichen Freigabe
bezahlt. Ihr eigener Rumpf vor RETI wird für die D-Lücken nicht
benötigt.

Zwischen zwei der z Auswahlen liegen entweder keine weiteren A oder
die im Präfix bezahlte Zusatzwahl. Im ersten Fall folgt der Abstand
D aus der Probe des früheren A. Im zweiten Fall müssen schon ab RETI der
Zusatzwahl mindestens D Takte bis zur folgenden autonomen Auswahl
vergehen. In beiden Fällen bleibt mindestens D nach Streichen der
lokal freien A-Rümpfe. Deshalb darf die erste aus der Vorgeschichte
übernommene Auswahl in z bleiben. Ein zweiter Abzug bei z würde
die erste Auswahl und den schon unbeschränkten Anfang vor ihrem RETI
doppelt berücksichtigen. Beim alten Endstück gehören Freigaben
vor u zur Vorgeschichte. Eine daraus noch ausstehende erste
Auswahl ab u ist ohnehin frei.
Beim Schnitt durch ein laufendes A würde u bis zur Auswahl zurückgehen.

Eine zusätzliche Gegenrechnung zählt dieses erste A auch lokal
überhaupt nicht zu den z Auswahlen, setzt also z = k−l−2.
Es liegt dann vor dem ersten betrachteten RETI. Alle fünf
Auswahlgrenzen bleiben gleich. Rechnet man auch seinen gesamten
Preis von 262 Takten noch einmal in die lokale Lückenzeit hinein,
ergeben sich für die Einzelzeilen ab 16 und 18 höchstens 11.618
und 11.520. Beide Paargrenzen und die 29er-Zeile bleiben gleich.

## Gemeinsame Zählung der Rückkehren

Seien a die freien A und N die insgesamt verfügbaren Rückkehren
aus A und den v Verdrängern. Im regulären Zweig ist
`N = a + 1 + m + 2 + v`. Die Zuschläge für neue A-Freigaben
betreffen das alte Endstück, m Präfixe und den Vordergrund.
Der Zweig mit erstmaliger mechanischer Sperre schließt nach
[Prüfung der Wechselkurve](wrap_early.md#erste-sperre-im-fenster-bei-18-bis-254)
beide Vordergrundfreigaben aus. Dann sinkt N um zwei.

Bei x offenen Befehlen des alten Endstücks und y offenen Befehlen
in den m neuen Präfixen sind bereits `p = max(0,x−1) + y`
Rückkehren in Timer1 nötig. Nur der alte Weg kann bereits mitten
in einer offenen Instruktion angeschnitten sein. Insbesondere
kann ein ungenutzter Anschnitt keinen weiteren offenen Befehl im
neuen Timer1 ermöglichen. Jede Rückkehr setzt genau eine Stelle
fort. Für den Vordergrund bleiben höchstens N−p solche Rückkehren.

* Regulär kommen eine Anfangsstelle, die Rückkehr des alten Timer1,
  die m weiteren Rückkehren und eine mögliche terminale hinzu.
  Folglich genügen `N−p+3+m` offene Vordergrundbefehle.
* Bei erstmaliger Sperre kommen statt der einzeln veranschlagten
  terminalen Rückkehr die j frühen Rückwege nach der [Abstandsprüfung](tail_rx.md)
  hinzu, einschließlich einer möglichen letzten terminalen Auswahl.
  Hier genügen `N−p+2+m+j`.

Bei i = 16 und r = 1 liegen a = 10, v = 5, m ≤ 2 und j ≤ 3 vor.
Sogar vor der Kürzung genügen 21 offene Timer1-Stellen, 21 reguläre
Vordergrundstellen und 23 beim Wechsel mit beiden vorsorglichen
Freigaben. Für die anderen Zeilen sind die vorläufigen Grenzen
höchstens ebenso groß. Der Prüfer kontrolliert die Kurvenlängen
vor der Aufteilung. Eine schon bestehende Sperre und ein
durchgängig aktiver alter Timer1 behalten ihre getrennten
Obergrenzen aus der Grundrechnung.

## Die beiden engsten Fälle

Bei 16 mit einem älteren Byte ist die Grundsumme
`6 + 111 + 992 + 2×632 + 87 + 86 + 10×236 = 4.906`.
Für m = 0, 1, 2 ergeben sich regulär 8.566, 10.974 und 12.228.
Mit erstem Sperrwechsel sind es 8.873, 11.177 und 12.210. Der
reguläre Höchstwert verwendet fünf alte, zweimal acht neue und
fünf offene Vordergrundbefehle. Er ergibt sich aus
`4.906 + 2×400 + 1.909 + 2×1.498 + 1.213 + 404 = 12.228`.
Sogar bei getrennten Maxima für Timer1 und Vordergrund reichen
nach der lokalen Kürzung 12.256 < 12.288.

Bei 29 ohne älteres Byte ergeben sich g = 2.022 und danach
mindestens 2.096 zwischen freien Auswahlen. Bis zur fünften wären
8.310 erforderlich. Mit vier freien A und m = 1 genügen fünf alte
und sechs neue offene Befehle als Einzelgrenzen. Das gemeinsame
Maximum tritt bei fünf alten, vier neuen und sieben offenen
Vordergrundbefehlen auf. Es beträgt
`2.772 + 400 + 1.909 + 1.480 + 1.217 + 404 = 8.182`.
Getrennte Maxima ergäben 8.196, also keine Schließung bei 8.192.
Die zehn Takte Reserve betreffen die Auswahl vor einem möglichen
dritten B. Der gesperrte RX darf danach zurückkehren.

## Wiederholung

Ab research/task0032-ports mit den Berichten aus [solo6](solo6.md)
und [x_pair](x_pair.md#abschluss-auf-f37aed6b) bei aktiven Assertions.
Die [Tests](tail_shared_test.py) verteilen die einzelnen Rückkehren
zusätzlich vom anderen Ende der Rechnung aus. Eine Preiserhöhung
des B um neun Takte lässt die 29er-Auswahl bei 8.191. Zehn Takte
mehr ergeben Gleichheit und werden verworfen. Auch 28 Ticks sind
für diesen kurzen Horizont offen. Die längeren Fristen bleiben
anwendbar. Die Rechnung belegt keine kontinuierliche 640er-Folge,
keine Aufnahme durch den Vordergrund und keine tatsächliche
Druckvorgeschichte.

```sh
python3 -B -m parallel.d.tail_shared "$OUT/solo6.json" "$OUT/3006.json"
python3 -B -m unittest parallel.d.tail_shared_test
```

SHA-256 der sortierten JSON-Zeile mit LF
`30f38f68a8834ac0bf836cf324628d4b05fc3361a04cf46e4f380aebbe35fbba`.
