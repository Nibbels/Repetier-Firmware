# X44 · Der Weg von 0xe802 bis RETI nach der inneren X-Flanke

**Ohne Z-Probe genügen 352 eigene Takte.** An den beiden direkten
Sperren `0x1168a` und `0x27812` reicht dann für alle vier
Abschaltgründe ein nächster Timer1 ab Takt 1.232 nach TX-Auswahl.
Die Z-Zeitbasis ist in diesem Fall beliebig. Bei offener Korrektur
kann ein großer Z-Rest die Rückkehr um sieben Takte gegenüber
der [bisherigen Z-Frist](wait_activecut.md) verkürzen.

## Anwendungsbereich

Arduino #2995, RF2000-X44, [produktiver innerer X-Schritt](wait_activepath.md)
und TX an der CLI `0xe802`. Nach der X-Flanke bleibt dieselbe
Queue-Linie aktiv. Der wirksame Auftrag D in r12 bis r15 beträgt
mindestens 3.000. Die [CTC-Bedingungen](wait_resume.md) gelten
durchgehend mit einem Zählschritt je CPU-Takt, rechtzeitig wirksamem
TOP, freien Flagtests bei `0xe858` und `0xe862`, ohne verdeckten Treffer,
Überlauf, fremde Zugriffe oder erneute Freigabe. Stack, Register,
Objekte und Zeitbasis sind intakt. Zeiten ab TX-Auswahl enthalten
den TX. Eigene Takte beginnen dagegen erst an der CLI nach TX-RETI.

Für den Empfang gelten die [Betriebsbedingungen der beiden direkten
Einstiege](wait_activewire.md) bis zur ersten abgebauten Empfangslücke.
Kein älteres RX bei Auswahl, erstes Byteende während TX, mindestens
640 Takte Abstand, warme Dienste, gemeinsame 10.196 Phasen, COMPB
und Überlauf ab 1.532, keine Timer3-Störung. Bei voller Abschaltung
ist COMPA an der ersten Öffnung gesperrt. Der kurze Ausgang bleibt
mit höchstens einem COMPA bis zur zweiten RX-Rückkehr unter 1.179.
Die TX-Grenze 74 braucht ihren eigenen Beleg. Für die Maskenkosten
gelten die [Heizfristen und Zustände](wait_stop.md) an den erreichten
Tests. Das autonome E-Intervall bleibt 36.

## Preise und Zugänge

Der [Prüfer](wait_activereturn.py) findet nach den drei X-Kontexten
genau einen offenen Einstieg bei `0xe802`. Die 386 Zustände bis
einschließlich RETI enthalten keine weitere Öffnung. Die Preise
schließen fünf Takte für RETI ein. Die erste Spalte gilt auch bei
Aufteilung des Auftrags. Die zweite setzt D unter 65.280 voraus.

| Erreichte Bedingung | Alle D | Ungeteilt |
|---|---:|---:|
| Nur beide Abschlussflags frei | 499 | 495 |
| Korrektur bereits ausgeglichen | 217 | 213 |
| Z-Probe bei `0x31008` entfällt | 352 | 348 |
| Z-Frist wie unten | 487 | 483 |
| Zusätzlich Betrag des Z-Rests mindestens 16 | 480 | 476 |
| Statt der Betragsgrenze anderes Vorzeichen als im Stufenbyte | 484 | 480 |
| Z-Frist, Betrag mindestens 16 und anderes Vorzeichen | 477 | 473 |

Der unbeschränkte Graph liefert 501. Wenn zwischen den Flagtests
niemand OCF1A löscht, scheidet der Weg mit gesetztem ersten und
freiem zweiten Abschlussflag aus. Die Tabelle verwendet durchgehend zwei freie Tests. Beide positiven
Rückgaben der Fristrechnung führen über die Probe P bei `0x31008`.
Ohne P liefert `0x30f90` null in r22 bis r25. Der Test bei `0xe82c`
überspringt dann den Vergleich mit dem Korrekturwert.

P entfällt etwa bei ausgeglichener Korrektur, fehlender Z-Bereitschaft
bei `0x30fc4` oder einer aktiven Linie mit gesetztem Z-Bit. Im letzten
Fall muss der geladene Zeiger bei `0x30fb0` ungleich null sein und
auf dieselbe gültige Linie zeigen. Frühe Ablehnungen liefern null.
Andernfalls verknüpft `0x30f38` bis `0x30f42` Bit 6 von Byte 3 der
Linie mit eins durch XOR. Bei gesetztem Bit springt `0x30fbe`
zur Nullrückgabe. Eine X-Flanke allein belegt keines dieser Merkmale.

## Uhr und Z-Korrektur

C bezeichnet TCNT1 bei TX-Auswahl, B die vorzeichenbehaftete
Z-Zeitbasis ab SRAM `0x0208` im Bereich −65.535 bis 16.777.215.
P wird nach 145 bis 185 eigenen Takten erreicht, sofern abgefragt.
Die letzte Probe bei `0xe83c` liegt zwischen 100 und 386, der Beginn
des Schreibens des niedrigen TOP-Bytes bei `0xe854` zwischen 112 und 398
eigenen Takten. Diese Grenzen setzen keine verkürzte Z-Rechnung voraus.

Für die hier verwendete Frist T von 1.179 bis 1.532 genügen mit
3.000 ≤ N ≤ min(D, 32.768) die Bedingungen

* C ≤ N − T − 4,
* bei möglicher positiver Z-Rückgabe zusätzlich B + C ≤ Kmin − T − 4.

Der Auftrag vor Berücksichtigung der Z-Frist beträgt D oder bei D ab 65.280
genau 32.768. Beides erreicht N. Kmin ist eine Untergrenze der
[Z-Periode K](wait_deadline.md) im Aufruf ab `0x31060`. Es gilt
B + P ≤ Kmin − T + 84 + 185 < Kmin ≤ 51.017. Deshalb entfallen
die positive Sättigung, der Neustart durch Leerlauf ab 102.034 und
die Ausweichrechnung bei `0x31090`. Die positive Rückgabe K − B
erreicht mindestens C + T + 4. Das Minimum mit dem bisherigen
Auftrag bleibt damit groß genug. Die letzte Anhebung auf mindestens
Probe plus 128 kann den Abstand nur vergrößern.

Der Rest p ist der bei `0x30fe8` gebildete Wert Ziel minus Ist **nach**
der X-Flanke. Für p ungleich null ist 6.002 stets zulässig. Die Addition
von 15 modulo 2³² und der Vergleich mit 31 lassen nur −15 bis +15 in
die Bremsrechnung. Bei Betrag mindestens 16 entfällt der Block ab
`0x28430`. Die Stufe ist mindestens das untere Halbbyte des
Stufenbytes `0x020d`, bei Betrag bis 15 zudem mindestens 16 − |p|.
Stimmt das Vorzeichen von p mit Bit 7 nicht überein, erzwingt
`0x28404` sofort Stufe 15. Dann gilt Kmin = 51.017. Ein tatsächlich
ausgeführter Z-Richtungswechsel ist dafür nicht erforderlich.

## Welche Fristen reichen?

F1 ist die Zeit ab der direkten CLI bis einschließlich des ersten
Befehls nach der SREG-Wiederherstellung. D3 ist das früheste benötigte
dritte Byteende. Bei D3 = 1.280 ist keine zusätzliche Pause nötig.
Für alle Tabellenzeilen genügt N = 3.000 mit den jeweiligen Zählergrenzen.
Die ersten drei Zeilen erlauben alle Heizleistungen und auch aufgeteilte
Aufträge. Für die folgenden Zeilen gelten |p| ≥ 16 und D unter 65.280.

| Aufrufer und Bedingung | TX bis | F1 | Rest | T ab | C bis | B + C bis | D3 ab |
|---|---:|---:|---:|---:|---:|---:|---:|
| Einstellungen, keine Probe | 84 | 712 | 352 | 1.179 | 1.817 | frei | 1.280 |
| Transport oder Diagnose, keine Probe | 84 | 719 | 352 | 1.179 | 1.817 | frei | 1.280 |
| HeatWait, keine Probe | 84 | 795 | 352 | 1.232 | 1.764 | frei | 1.280 |
| Einstellungen, gültige Heizfristen | 84 | 685 | 476 | 1.330 | 1.666 | 4.668 | 1.280 |
| Transport oder Diagnose, gültige Heizfristen | 74 | 692 | 476 | 1.243 | 1.753 | 4.755 | 1.280 |
| HeatWait, beide Tastgrade und E-Richtung null | 74 | 695 | 476 | 1.246 | 1.750 | 4.752 | 1.280 |
| HeatWait, zusätzlich Messung in Ruhe und abweichendes Z-Vorzeichen | 84 | 689 | 473 | 1.247 | 1.749 | 49.766 | 1.280 |
| HeatWait, alle Maskenkosten | 84 | 795 | 476 | 1.439 | 1.557 | 4.559 | 1.389 |

Die [Dienstrechnung](wait_activewire.py) erhält M = TX + Rest + F1,
für kleinere M vorsorglich 1.150. Kann Timer1 nach RX1 die zweite
Auswahl bis ins COMPB-Fenster verzögern, muss auch RX2 vor Timer1
gewählt werden. Dann genügen M + 85 bzw. M + 84 als T. Sonst genügt
max(1.179, M + 1). Die terminalen Timer1-Wege kosten je nach Ursache
227 oder 149 Takte. Die vorletzte Zeile hat bis zur ersten UDR-Lesung
84 + 473 + 689 + 33 = **1.279** Takte. Ohne das abweichende Vorzeichen
sind D3 ab 1.283 und T ab 1.250 hinreichend. Die letzte Zeile bleibt
bei durchgehendem Empfang mit beliebiger Phase offen.

## Nachprüfung

Mit aktiven Assertions und NetworkX 3.4.2 verwendet der Prüfer
denselben Werkzeugstand `1b16d032` und dasselbe unveränderte
Archiv #2995 wie [wait_activecut](wait_activecut.md#nachprüfung).
Die Argumente sind zuerst der Quellstand und dann das Arduino-ZIP.
SHA-256 der letzten Standardausgabezeile einschließlich
`WAIT_ACTIVERETURN` und LF ist
`1030e8c43d27b3a4aff0a78dea70318d46551b63fb153bbe5fc98ebb0b3fd78c`.

Die fünf [Testgruppen](wait_activereturn_test.py) prüfen 28
Kombinationen mit getrennten Dienstfolgen, die benachbarten
Grenztakte, Filterpfade und die Stufenwahl. Der verknüpfte Lauf
verwirft neun einzeln veränderte Operanden. Kein Nachweis der
Vorgeschichte ab Druckbeginn, keine bedingungslose Kürzung der
Paarlisten und keine Hardwarefreigabe. `releaseProof=False`.
