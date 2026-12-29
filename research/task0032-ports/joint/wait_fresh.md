# X44 · Die erste Aktivierung von N17 bei zusätzlicher Statusmeldung

**Im untersuchten N17-Abschnitt sind alle 41 Kombinationen des
[Vordergrundvergleichs](wait_dispatch.md) bis zur ersten Empfangslücke
abgedeckt.** Das gilt für die direkte Übernahme des neuen Platzes
ohne vorangehende Restzeit, mit der geprüften Z-Uhr, den gemessenen
Vordergrundwegen und freier Timer3-Probe. Ein früher E-Dienst ist
erlaubt. Ohne diese Bedingungen bleibt die allgemeine Tabelle offen.

## Der neue Platz

Der [Prüfer](wait_fresh.py) bindet beide vollständigen Eingabeberichte.
Alle 65 Bytes des tatsächlich veröffentlichten Platzes werden in einen
vorbereiteten Timer1 übernommen. Beim Einreihen stehen außerdem
das Minimum bei null, seine Grenze bei 1.280 und das nominelle
Z-Ziel bei 256. Die Aktivierung setzt das Minimum auf 256. Allein
der Platz mit den alten Startwerten für SenseOffset ergäbe eine
um 117 Takte zu kurze Rechnung. Der aktive Zeiger und die Restzeit
sind null. Die Queue enthält nur diesen G1 ohne Aufwärmeintrag.
Die benötigten Motoren sind bereit. Das ist eine getrennte Ausführung
mit übergebenem Platz, ohne laufende Peripherie zwischen den Versuchen.

Jedes der vier Programme führt 641 vorzeichenbehaftete Z-Abstände
von −320 bis +320 mit den drei Wegen des zusätzlichen COMPA-Tests aus.
Bei abgeschaltetem A ist der Saldo null, bei eingeschaltetem A sind
zwei Rückschritte vorbereitet, das Flag ist frei oder gesetzt.
Der Test gibt den Interrupt selbst in diesen Einzelläufen nicht aus.
Die Verschachtelung ist in der nachfolgenden Rechnung enthalten.

* In allen 1.923 Fällen übernimmt Timer1 den Platz und lässt die 30
  X-Schritte sowie den E-Saldo unverändert. TOP ist 47.338, die
  Restzeit bleibt null. Die eigenen Kosten liegen zwischen 2.889
  und 3.307 Takten einschließlich Eintritt, Sprung und RETI.
* Sechs Kontrollen bei −321 und +321 führen tatsächlich zum Warten
  mit TOP 3.000. Die folgende Rechnung gilt dort nicht.
* Von den 14 Timer1-Stellen der Ausgangstabelle werden sieben
  als offene Stellen besucht. Für `0x31478` gibt es keine offene
  Kombination mit den fünf hier betrachteten Vordergrundstellen.

## Warum der nächste Timer1 noch nicht eingreifen kann

Die Rechnung beginnt nach dem Speichern des Queue-Zählers im
Vordergrund. UDRIE0 ist dort aus und der Ring leer, wie im
[Planerweg](wait_preheat.md) unter dessen Bedingungen. Nur die 18
Bytes der einen Statuszeile dürfen folgen. Auch jedes einzelne
Byte darf einen eigenen Leer-TX auslösen. Kein weiterer Druckbefehl,
Abbruch oder Besitzerwechsel folgt bis zur betrachteten Stelle.
Bei der ersten Auswahl nach Veröffentlichung darf kein alter
Zwischenaufruf mehr ausstehen. Der reguläre Timer1 aktiviert
den Platz, sofern er bis dahin überhaupt läuft.

Ab Veröffentlichung bis zur untersuchten CLI oder einer früheren
zweiten Timer1-Auswahl wird genau eine Aktivierung mit 3.400
Takten zugelassen. Zur eigenen Vordergrundzeit kommen höchstens
18 × (84 + 61) Takte für TX. Für die übrigen Dienste gelten in
jedem Präfix von t Takten folgende obere Grenzen einschließlich
anfänglicher Flags.

| Dienst | Zahl | Takte je Aufruf |
|---|---:|---:|
| A | 2 + ⌊t / 2.470⌋ | 231 |
| B | 2 + ⌊t / 4.096⌋ | 850 |
| Überlauf | 2 + ⌊t / 16.384⌋ | 87 |
| RX | 4 + ⌊t / 640⌋ | 82 |

Vorausgesetzt sind die [warmen Dienste](wait_xdrain.md), intakte
Objekte, Register und Stack, die überprüften Vektoren und keine
weitere Quelle. Die eigenen Ausführungswege, Öffnungen und Kosten
müssen auch bei Einschüben gelten. Die Zeitschranke ist der erste
Fixpunkt der Arbeit einschließlich aller Dienstkosten. Bis zur
ersten CLI bei beiden Anforderungen ergibt das 28.639 Takte.
Selbst mit allen 15.270 Vordergrundtakten bis zur zweiten CLI
sind es höchstens **40.630**.

Ab dem ersten Vergleich bis zur Auswahl werden höchstens 3.000
weitere Takte zugelassen, dazu vier Takte Zählerunsicherheit.
Der vorläufige TOP 61.000 muss noch vor einem weiteren Treffer
des alten TOP wirksam werden. Es gelten die [CTC-Bedingungen](wait_resume.md)
mit freien abschließenden Flagtests, ohne verdeckten Treffer, fremdes
Schreiben oder Überlauf. Bei der geprüften Gutschrift B = 3.001
und Stufe 15 ist selbst 3.001 + 40.630 + 3.000 + 4 kleiner als
51.017. Es erfolgt keine Z-Flanke. Bei offener Korrektur liegt
die nächste Frist bei 51.017 − 3.001 = 48.016 oder die Z-Frist
entfällt. Ohne offene Korrektur entfällt sie ebenfalls.

Schon TOP 40.630 + 3.000 + 4 + 1.532 = **45.166** reicht also
für die ganze betrachtete Zeit einschließlich des folgenden
RX-Nachlaufs. TOP 47.338 lässt weitere 2.172 Takte. Das schließt
einen früheren zweiten Timer1 aus. Die ausgegebenen Altersgrenzen
für andere Stufen betreffen nur die letzte TOP-Rechnung. Andere
Aktivierungswege müssen gesondert geprüft werden.

## Die erste Empfangslücke

Ab TX gelten die [gemeinsamen 10.196 Timer0-Phasen](progress.md).
B und Überlauf werden frühestens ab Takt 1.532 fällig. Kein
älteres RX wartet, das erste Byte wird während TX fertig, weitere
frühestens alle 640 Takte. UART und RX bleiben frei, der Empfangsring
hat Platz. Höchstens ein autonomer A mit bis zu 231 Takten kann
vor der Lücke gewinnen. Es gibt keinen Neustart seiner Uhr.
Nach RETI muss mindestens ein Befehl ausgeführt werden.

| Alte Timer1-Stellen | Paare bis 84 | Paare bis 74 | Nachweis |
|---|---:|---:|---|
| `0xe7a8`, `0xec24`, `0xec26`, `0xe8f4` | 13 | 12 | Zweite weitere Öffnung nach höchstens 167 eigenen Takten |
| `0xe8f6`, `0xe802` | 8 | 8 | Rückkehr und vier Öffnungen im Vordergrund |
| Übrige | 20 | 20 | Diese Kombinationen werden bei der Aktivierung nicht erreicht |

In der ersten Zeile endet RX1 spätestens nach 84 + 167 + 231 + 82
= **564 Takten**. In der zweiten wird auch die noch mögliche
Öffnung bei `0xe802` für die Empfangszeit nicht benötigt. Der
Rest bis RETI kostet höchstens 485 eigene Takte. Die ersten
vier Öffnungen nach dem unterbrochenen Vordergrundbefehl liegen
spätestens bei 392, 394, 396 und 398 eigenen Takten. Darin sind
beide Sensorzugriffe und die tatsächlich ausgeführten positiven
Heizwege mit freier Timer3-Probe enthalten. Für die letzte
Freigabe sind die drei folgenden POP zusätzlich geprüft.

Bei durchgehendem Rückstand kann A die erste Öffnung belegen.
Deshalb zählt für RX1 die zweite und für RX3 die vierte Öffnung.
Die drei Lesungen liegen spätestens bei **1.227, 1.311, 1.395**.
RX3 endet spätestens bei **1.444**, bevor B oder Überlauf
eingreifen und vor dem vierten Byte. Eine frühere Lücke beendet
die Rechnung. Die Bedingung für die erste Lesung ist strikt
kleiner als 1.280. Die erste Freigabe und beide Sensorzugriffe
sind damit im betrachteten Fall abgedeckt. Die zusätzliche
Stelle `0xe434` gehört nur zur zweiten Freigabe, für die der
[separate Sendebeweis](wait_dispatch.md) gilt.

## Wiederholen

Ab `research/task0032-ports` mit aktiven Assertions. Die erste
JSON-Zeile kommt aus [accept](accept.py), die zweite aus
[wait_dispatch](wait_dispatch.md).

```sh
python3 -B -m unittest joint.wait_fresh_test
python3 -B joint/wait_fresh.py "$W/source" "$W/progress.json" "$W/dispatch.json" "$W/2995.zip" "$W/1431.zip" "$W/3000.zip" "$W/1436.zip"
```

Die vier Programme stimmen an 9.136 abgerufenen Adressen überein.
SHA-256 der sortierten JSON-Zeile mit LF
`ab52c7518b09f14e6971b2bb2459fc4a3ca9986a95beef66b91e047b9f757797`.

`conditional=True`, `prepared=True`, `firstGapOnly=True`,
`runHistory=False`, `physicalAcceptance=False`, `releaseProof=False`.
