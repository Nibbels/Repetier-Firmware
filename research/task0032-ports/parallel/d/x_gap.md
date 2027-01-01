# Erste Empfangslücke im produktiven X-Schritt bei endlichem Nachschub

**Bis zur ersten Lücke reichen 3.085 CPU-Takte ab TX für alle 16.384
Timer0-Phasen**, wenn noch höchstens zwei Byteenden möglich sind und
die folgenden Bedingungen gelten. Der Nachweis nutzt die endliche
Anzahl und den zweistufigen Empfang. Er setzt für die erste Lesung
keine Frist von 1.280 Takten durch. Die [frühere Rechnung](phase.md)
für eine fortlaufende Bytefolge bleibt dafür maßgebend.

## Gemeinsame Voraussetzungen

* RF2000-X44 auf [1f6acee1](arm_current.md), wacher Eintritt mit
  acht Takten einschließlich Vektorsprung. Zeitnull ist TX vor der
  CLI 0xe802 im Timer1, der zur Heiz-CLI 0xe438 zurückkehrt.
  Keine älteren RX-, B- oder Überlaufflags. Die zwei Plätze der
  Empfangshardware sind frei. Kein Fehlerzustand. Maximal 253
  ungelesene Ringbytes oder gesonderter Platznachweis.
* Das erste Byte endet während TX, frühestens bei +1. Weitere
  Abstände mindestens 640. Aus der [vorherigen Arbeit](x_wire.md)
  oder der tatsächlichen Fahrt folgen höchstens zwei verbleibende
  Enden. Bis einschließlich +3.085 kommt kein Abschluss aus einer
  weiteren Freigabe hinzu. Bei 640 Takten je Rahmen genügt dafür
  ein erstes neues Startbit frühestens bei +2.446. Als Bezug gilt
  die tatsächliche Bitlage am AVR.
* [Warmes PWM-Profil und Heizweg](irq_current.md), intakte Uhren,
  Dienstreihenfolge und Eigentümer. Unverändertes Timer0-Raster
  mit Vorteiler 64. COMPA ab Auswahl höchstens 262. Intervall 36
  und Anfangsrest 0, 36 oder 40. Folgeziel nach Warten, Schritt
  oder Richtungswechsel mit **mindestens** 36 Ticks, alternativ
  Sperre bis nach dem betrachteten Abschnitt. Keine andere
  Freigabe. Nur Timer1 lässt Verschachtelung zu und sperrt sich
  selbst. Keine Timer3-Störung und keine weitere Unterbrechung.
* Falls ein neuer Timer1 vor der Lücke eintritt, führt sein Weg
  zur X-Flanke bei 0x2d5f8 mit Rückkehr 0xe8d0. Sein Ergebnis ist
  Teil der Pfadbedingung. Die alte X-Flanke reicht als Beleg für
  die nächste nicht aus. Eine andere Fortsetzung benötigt
  mindestens den entsprechenden Nachweis über ihre ersten fünf
  Öffnungen ohne neue E-Buchung und ohne erneute Aktivierung.
  [Für eine reguläre aktive E-Linie](x_stores.md) liegt dieser
  Nachweis unabhängig von der nächsten X-Flanke vor, sofern die
  nominale Z-Prüfung und die E-Aufnahme den Schritt zulassen.

## Zwei verschiedene Zeitnullen

Bis zum Ende des alten Timer1 können ab TX höchstens 84 + 501 Takte
vergehen. Der [alte Rückweg](irq_current.md) öffnet nach TX nicht.
Selbst ein bereits anstehendes neues A kann daher erst **ab dem
alten RETI** gewählt werden. Ab dort sind für die nächste Auswahl
im Vordergrund bis zu G = 537 eigene Takte, danach je höchstens
zwei bis zur nächsten der [sieben Öffnungen](../../joint/grant_clock.md)
zulässig. Auf den alten RETI folgt die Heiz-CLI.

Der [Vektorprüfer](x_work.py) nimmt alle Vorgänger der folgenden
X-Flanke und verfolgt ab Eintritt jede Verzweigung bis zur fünften
Öffnung. Keine darf vorher am Pfadende oder an der E-Buchung
0x2d450, TCNT0-Probe 0x2edac oder Freigabe 0x2ee0c enden. Die
optionale Stelle 0xe7ba wird ausgelassen. Die engere Zeile setzt die
im Prüfer angegebenen regulären Zweigziele einschließlich aktiver
Linie und Eingang in den produktiven Schritt voraus.

| Folge-Timer1 ab Auswahl | 1 | 2 | 3 | 4 | 5 |
|---|---:|---:|---:|---:|---:|
| X-Flanke, alle Vorgänger | 374 | 375 | 376 | 589 | 724 |
| Reguläre Zweige | 202 | 203 | 204 | 381 | 516 |

Sind vor der benötigten Auswahl k Dienste erschienen, genügt mit
diesen Grenzen f die größte Zahl aus 2k und allen
`2h + f[k − h + 1]` für 0 ≤ h ≤ k mit Spaltennummer ab eins.
h Dienste liefen vor Eintritt von Timer1. Danach bleibt dieser
aktiv und alle weiteren Dienste verwenden seine Öffnungen. Somit
werden weder eine feste Eintrittsreihenfolge noch ein Abstand
bis zum nächsten Timer1 vorausgesetzt. Auch beim Zusammenfallen
gewinnt der verdrängende Dienst in der Rechnung.

## Gemeinsamer Horizont

Betrachte zunächst 2.470 Takte ab dem alten RETI. Bis dahin und
durch den jeweils letzten RX-Dienst bleiben wir unter 4.096 ab TX.
Die [Rasterprüfung](x_gap.py) zählt jede Lage. Ein B allein kostet
bis 837, ein Überlauf bis 85. Sind beide möglich, liegt B genau
64 nach dem Überlauf und gehört in Klasse 0. Dann kosten beide
zusammen höchstens 728 + 85 = 813.

Vor RX2 passen damit höchstens ein RX, ein B, ein Überlauf und ein A.
Ein zweites autonomes A erfordert ab der ersten Auswahl mindestens
2.470 Takte. Das erste A kann frühestens am Beginn des Horizonts
erscheinen. Für den Fall mit beiden Timer0-Konkurrenten folgt

`537 + 262 + 82 + 813 + 724 = 2418 < 2470`.

Beim einzelnen B reichen trotz 837 Takten bereits 2.307. Also wird
RX2 vor Ablauf des Horizonts gewählt, sofern beide Bytes ohne Lücke
anstehen. Bis RX2-RETI bleibt I gelöscht. Ein zwischenzeitlich
fälliges A ändert den Endzeitpunkt nicht. Bei einer früheren Lücke
endet die Rechnung bereits bei RX1-RETI. Ein gleichzeitig fälliges
zweites Byte darf in die zweite Auswahl eingehen.

| Folgezweig | G | Alter Rückweg | RX1 lesen | RX1-RETI | RX2 lesen | RX2-RETI |
|---|---:|---:|---:|---:|---:|---:|
| Alle X-Vorgänger | 537 | 501 | 2.819 | 2.868 | 3.036 | 3.085 |
| Alle X-Vorgänger | 392 | 487 | 2.660 | 2.709 | 2.877 | 2.926 |
| Regulär | 537 | 501 | 2.611 | 2.660 | 2.828 | 2.877 |
| Regulär | 392 | 487 | 2.452 | 2.501 | 2.669 | 2.718 |

Die Tabelle zählt wieder **ab TX**. Für 392 und 487 müssen die
[besonderen Heiz- und Z-Bedingungen](cut.md) gelten. Ein erst
nach RX1-RETI eintreffendes zweites Byte liegt außerhalb dieses
Rückstands. Die Tabelle enthält weder seine Lesefrist noch die
Freigabe der nächsten Bewegung. Keine Aussage über beliebig lange
Bursts oder eine tatsächlich beobachtete Fahrt.

Die [Tests](x_gap_test.py) setzen Timer1 an jede Stelle jeder
Dienstreihenfolge, prüfen die unabhängige Timergeometrie und den
ersten Takt ohne Abstand zum nächsten A. Wiederholung nach
[Graphprüfung](x_wire.md#wiederholung) mit aktiven Assertions.

```sh
python3 -B -m parallel.d.x_gap
python3 -B -m unittest parallel.d.x_gap_test
```
