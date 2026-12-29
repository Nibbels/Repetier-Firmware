# X44 · Timer1 bei einer inneren X-Flanke der V2-Fahrt

**Bei einem kurzen Auftrag sind alle 46 Paare mit den sechs Sensor-
und Heizstellen bis zur ersten Empfangslücke abgedeckt.** Das gilt
auch dann, wenn der nächste reguläre Timer1 schon bei der ersten
Gelegenheit eintritt. Bei langen Aufträgen kann eine offene
Z-Korrektur die nächste Auswahl stark vorziehen. Der nominelle
Bewegungsauftrag allein genügt dort nicht als Frist.

## Wann die Rechnung gilt

Der [Prüfer](wait_activepath.py) verwendet die regulären Tabellen des
[Fortschrittsberichts](progress.md) ohne zusätzliche COMPA-Frist.
Das erste Byte endet während eines TX im alten Timer1 ohne früheren
Empfangsrückstand. Für die 10.196 gemeinsamen Phasen dürfen COMPB
und Überlauf erst ab Takt 1.532 nach TX-Auswahl eingreifen.
Es gelten der [warme Betrieb](../solo_tx_print.md), intakte Objekte,
Stack und Register, die überprüften Vektoren und die autonome E-Uhr
mit I = 36. COMPA (A) darf im Fenster einmal bis zu 231 Takte kosten.
Keine erneute Aktivierung der E-Uhr zwischen der betrachteten Auswahl
und der beanspruchten Lücke. Frühere Buchungen bleiben zulässig.
Die erste RX-Lesung muss vor Takt 1.280 erfolgen, die nächste vor
1.920. Der [Nachweis](rx_tail.md) endet mit dem ersten abgebauten
Rückstand.

Im alten Timer1 ist die Restzeit beim Test null. Derselbe aktive
Queue-Zeiger ist bei beiden Abfragen gesetzt. Der normale Fahrweg
gibt bei `0x2d65e` tatsächlich eine steigende X-Flanke aus. Bei den
[Tests des inneren Schritts](step_prior_top.md) bleibt die Linie
in Bewegung, es stehen weitere Schritte aus, die Bremse greift nicht
und die nächste Periode ist positiv. Fehler, Direktfahrt, Stoppen,
Aufschub ohne X, reine Zwischenaufrufe und das Linienende liegen
außerhalb dieser Klasse. Bei der [V2-Schicht](wait_job.md) sind
8.918 von 9.174 nominellen X-Schritten innere Schritte, wenn alle
256 Linien regulär ausgeführt werden. Die [Queue-Belegung](wait_backlog.md)
allein beweist keine aktive Linie und keine Flanke.

Die sechs Stellen sind die beiden Sensorstellen und die vier
Freigabestellen im [Vordergrund nach dem Einreihen](wait_dispatch.md).
Die Rechnung erlaubt TX an jeder dieser Stellen einschließlich der
zweiten Heizanforderung, mit den [Preisen bei Synchronisierung](wait_slowgrant.md).
Die vorbereitete einzelne N17-Linie und die aktive Bewegung werden
hier getrennt geprüft. Dass beides im Druck gleichzeitig auftritt,
ist keine Voraussetzung für die Tabellenrechnung.

## Die fünf verbleibenden Adressen

Jedes der vier Bilder liefert im Timer1-Graphen drei Kontexte für das
X-SBI. Der Prüfer schneidet die Vorgänger und Nachfolger mit den
unterbrechbaren Stellen. Ohne die Bedingungen für einen inneren
Schritt kommen nach X die beiden Rückgabestellen `0x2ca4e` und
`0x28454` wieder hinzu.

| Modell und TX-Grenze | Paare insgesamt | Außerhalb des Weges | Vor X | Vergleich nach X | Nur langer Zweig |
|---|---:|---:|---:|---:|---:|
| Breit, 84 | 273 | 187 | 29 | 5 | 52 |
| Fortgesetzt, 84 | 214 | 148 | 21 | 3 | 42 |
| Breit, 74 | 266 | 181 | 28 | 5 | 52 |
| Fortgesetzt, 74 | 209 | 143 | 21 | 3 | 42 |
| Nur Sensor und Freigabe, 84 | 46 | 29 | 7 | 1 | 9 |
| Nur Sensor und Freigabe, 74 | 45 | 28 | 7 | 1 | 9 |

* Bei `0xe7a8` liegen die nächsten drei Auswahlen innerhalb von
  175, 310 und 312 eigenen Takten. Die erste Lesung ist mit TX 84
  spätestens bei 658, die zweite RX-Rückkehr spätestens bei 791.
  Bei `0x2d216` genügen 135, 137 und 139 eigene Takte. Schon RX1
  endet spätestens bei 534. Bis zu diesen Öffnungen können nur
  die X-Fehlerbytes geschrieben werden. Eine neue E-Buchung oder
  Freigabe kommt hier nicht dazwischen. Die Grenzen gelten unabhängig
  vom unterbrochenen Vordergrund.
* Bei `0xe8f4` entscheidet der Vergleich mit 3.000. Im langen Fall
  folgen zwei Öffnungen nach einem und drei eigenen Takten. Selbst
  mit A endet RX1 spätestens bei 400. Im kurzen Fall folgt nur
  eine Öffnung nach zwei Takten. Dort gewinnt RX1 oder A. Im zweiten
  Fall verbraucht A sein Budget noch im alten Timer1, der ab dem
  Vergleich höchstens 109 eigene Takte einschließlich RETI kostet.
* Bei `0xe8f6` folgt ebenfalls genau eine Öffnung nach zwei Takten.
  Bei `0xe802` beginnt sofort die Sperre. Nur der lange Zweig kann
  diese beiden Stellen nach X erreichen.

## Der nächste Timer1 darf sofort eintreten

Für den kurzen Vergleich bleibt unter den sechs Vordergrundstellen
allein `0xe438`. Der Prüfer erlaubt nach dem alten RETI bei jeder
Vordergrundöffnung einen neuen Timer1 mit dem regulären Eintritt
`FRESH` und ohne Terminal- oder Fehlerzweig. Bis zur dritten Auswahl
braucht dieser höchstens 204, 205 und 206 Takte einschließlich
Eintritt. Bei positiver Restzeit ist auch die vierte Auswahl bis
224 abgedeckt. Die zusätzliche A-Öffnung wird dafür entbehrlich
gemacht. Eine andere vierte Auswahl oder ein vorzeitiges RETI werden
nicht gutgeschrieben.

Im breiten Modell mit TX bis 84 ergibt sich für die erste Lesung
84 + 109 + 231 + 537 + 204 + 33 = **1.198**. Die dritte RX-Auswahl
liegt spätestens bei 1.332 und ihre Rückkehr bei 1.414. Dies
berücksichtigt auch einen späteren Eintritt zwischen den RX-Diensten.
Die [Gegenrechnung](wait_activepath_test.py) ordnet A, einen weiteren
Timer1 und bis zu drei RX unabhängig als Permutationen an.

Für den **langen Zweig ohne Frist für Timer1** bleiben bei vollem
A-Budget für einen Folgeaufruf mit positiver Restzeit zunächst alle
neun späten Paare offen. Darf A erst ab 1.532 eingreifen, bleibt
auch bei beliebig frühem regulärem Folgetimer nur
`0xe802 × 0xe438`. Die erste Lesung kann in der Abschätzung bis
1.338 bei fortgesetzter Fahrt bzw. 1.359 im breiten Modell dauern.

Genügt an dieser einen CLI das kürzere Öffnungsprofil
392, 394, 396, 398, reichen folgende A-Fristen für alle Paare der
beiden letzten Tabellenzeilen. Die Rechnung verwendet die vollen
alten Restwege und fordert weder einen Z-Ausgleich noch einen
ungeteilten Auftrag.

| Modell | TX bis | A frühestens ab | Erste Lesung bis | Letzte benötigte Auswahl bis |
|---|---:|---:|---:|---:|
| Breit | 84 | 1.494 | 1.214 | 1.493 |
| Fortgesetzt | 84 | 1.472 | 1.214 | 1.471 |
| Breit | 74 | 1.483 | 1.204 | 1.482 |
| Fortgesetzt | 74 | 1.462 | 1.204 | 1.461 |

Die 392 setzen die [reguläre Heizfreigabe](grant_clock.md) mit
gültigem Vergleich und ohne Timer3-Synchronisierung voraus, auch
wenn die übrigen Preise breit bleiben. Aus einer inneren X-Flanke
folgen weder dieser Timer3-Zustand noch die A-Frist. Für eine
autonome A-Folge mit 2.470 Takten Abstand reicht beispielsweise
eine letzte A-Auswahl höchstens 976 Takte vor TX für die erste
Zeile, falls bis zur Lücke keine neue Freigabe eingreift.

## Langer Zweig mit abgesichertem Zeitabstand

Bleibt der nächste Timer1 bis Takt 1.532 fern, sind mit A bis 231
unabhängig vom Z-Ausgleich **43 von 46** bzw. **42 von 45** Paaren
abgedeckt. Offen bleiben `0xe802` mit `0xe436` oder `0xe438`
und `0xe8f6` mit `0xe438`. Beim Paar `0xe8f6 × 0xe436` ist A
schon verbraucht, wenn RX1 bis in den Vordergrund warten muss.
Vor der CLI folgt dann noch die Öffnung nach dem IN.

Bis RETI ergeben sich ab `0xe8f6` und `0xe802` höchstens 503
und 501 eigene Takte im ungefilterten Restweg. Unter den
[Uhrbedingungen](wait_resume.md) mit beiden Abschlussflags frei,
Auftrag unter 65.280 und ohne Ausweichweg über `0x31090` genügen
490 und 488. Für diese engere Klasse deckt A bis 156 bei
fortgesetzter Fahrt mit TX bis 84 auch die letzten drei Paare ab.
Im breiten Modell mit TX bis 74 genügen 145. In beiden Fällen
erreicht die erste Lesung höchstens 1.279. Ein zusätzlicher
Takt lässt die strikte Grenze in der Gegenrechnung scheitern.
Die Dauer und die Frist für A sind verschiedene Voraussetzungen.

## Gegenprobe mit dem veröffentlichten N17-Platz

Aus dem geprüften 65-Byte-Platz werden je Bild 47 getrennte
Versuche mit anfänglichem Z-Ziel von −8 bis +38 und angewandtem
Betrag null aufgebaut. X beginnt bei 61 mit vorbereiteter Obergrenze
38.000. Auf die erste Übernahme folgen Timer1-Aufrufe bis zum
30. X-SBI. Zwischen den Aufrufen verstreicht keine Peripheriezeit,
es gibt keine fremden Dienste und keine neue Zielveröffentlichung.
Die Rechnung kontrolliert den tatsächlichen X-Motorstand nach jedem
Aufruf. Die 47 Werte prüfen die Breite der Schichtgrenze unabhängig
von der tatsächlichen Erreichbarkeit an N17.

* Je Programm ergeben sich 2.031 Folgeaufrufe mit 1.363 inneren
  Flanken, 47 letzten Flanken und 621 reinen Zwischenaufrufen.
  Alle inneren Flanken besuchen genau die fünf betrachteten Stellen.
  Die letzten Flanken besuchen zusätzlich die Rückgabestellen.
* Bei anfänglichem Z-Ziel +8 fordert der dritte innere Schritt
  23.513 Takte an. Bei `0xe802` ist der Zähler im Modell bei 1.294,
  TOP wird 1.793 und die Restzeit 21.720. Es bleiben **499 Takte**
  Differenz. Im Ausgangsfall mit Ziel null beträgt diese Differenz
  beim dritten Schritt 22.339.
* Bei 103 der 1.363 inneren Schritte liegt TOP minus Eintrittszeit
  an `0xe802` unter 1.536, der gewünschten Frist zuzüglich vier
  Takten Reserve. Der kleinste Wert beträgt 492. Die Zahlen gelten
  für die vorbereiteten Wege ohne TX. Ein eingeschobener TX kann
  auch die Zählerproben und die TOP-Anhebung verändern.

## Nachprüfung

Ab `research/task0032-ports` mit den [gebundenen Eingaben](../solo_auto.md#wiederholen),
aktiven Assertions, NetworkX 3.4.2 und den geprüften Berichten
`dispatch.json` und `slowgrant.json` aus dem [Berichtssatz](wait_bundle.md).
Die Belegungsrechnung und die vier Graph- und Vektorprüfungen laufen neu.

```sh
python3 -B joint/wait_activepath.py "$W/source" "$W/progress.json" "$W/2995.zip" "$W/1431.zip" "$W/3000.zip" "$W/1436.zip" --cache "$W/bundle"
python3 -B -m unittest joint.wait_activepath_test
```

SHA-256 der sortierten JSON-Zeile mit LF ist
`b842d0065e4fbf64d5df5888ee69648a3a67f1519b679e5fa0d40be2d1b12ad0`.
Die allgemeinen 214 bzw. 273 offenen Paare bleiben unverändert.

`conditional=True`, `prepared=True`, `firstGapOnly=True`,
`runHistory=False`, `physicalAcceptance=False`, `releaseProof=False`.
