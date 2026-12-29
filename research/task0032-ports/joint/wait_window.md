# X44 · Welche Rückkehrstellen bei echtem Z-Warten noch offen sind

**Bei fortgesetzter Fahrt sind alle 214 Adresspaare innerhalb der
unten angegebenen Betriebsbedingungen abgedeckt.** Das gilt auch
für ein späteres TX-Angebot und für den Warteweg über `0xecda`.
Breit bleiben beim tatsächlichen Warten fünf Übergänge in einen
Fehlerzustand. Die Bedingungen sind einzeln bei der jeweiligen
Rückkehrstelle zu prüfen. Aus den Zahlen folgt keine Verteilung der
Druckzeit und keine Freigabe der Firmware.

Ausgangspunkt ist der [Hauptlauf](progress.md) mit einem TX von
höchstens 84 Takten, erstem Byteende während TX, leerem Empfänger
bei Auswahl, mindestens 640 Takten je Byte, der autonomen E-Uhr mit
I = 36 und den 10.196 gemeinsamen Phasen auf Arduino #2995. Die
Aussage gilt bis zur ersten Empfangslücke. Die Buchstaben A und T
stehen für untere Zeitgrenzen ab TX bis zur ersten COMPA-Auswahl
und zur nächsten Timer1-Auswahl.

## Der Weg über die Heizfreigabe

Bei `0xec26 × 0xe438` mit [freier Timer3-Probe](wait_grant.md)
und einem [ausreichend späten Z-Termin](wait_deadline.md) darf der
alte Timer1 höchstens 618 eigene Takte bis RETI brauchen. Für den
Vordergrund gelten die ersten beiden Grenzen 392 und 394 aus der
[gemeinsamen Heizrechnung](../solo_tx_heat_shared.md). Das schließt
auch im breiten Modell die getrennte Behandlung des Fehlerausgangs
ein. Die direkte Gegenrechnung für A und T ab 1.179 ist kurz.

1. Ab TX bis zur ersten Auswahl vergehen höchstens
   `84 + 618 + 392 = 1.094` Takte. Das Lesen liegt bei höchstens
   1.127. Inklusive RX sind bis zu 1.176 Takte verbraucht.
2. Ist dann bereits ein weiteres Byte fertig, erfolgt die zweite
   Auswahl spätestens bei `84 + 618 + 394 + 82 = 1.178`. Andernfalls
   ist die Lücke schon erreicht. Der zweite Lesezugriff liegt bis
   1.211, die zweite Rückkehr bis 1.260. Bis zur frühesten dritten
   Byteankunft bleiben mindestens 20 Takte.
3. An beiden Öffnungen haben A und Timer1 noch keine Auswahl.
   COMPB und der Timer0-Überlauf werden frühestens bei 1.532 sichtbar.
   RX hat Vorrang vor den übrigen Diensten. Bei Gleichheit in der
   zweiten Auswahl wäre Timer1 bereits zulässig.

Bei einer echten Korrekturflanke im selben Aufruf reichen **TCNT1 bis
1.817 bei TX**, beide abschließenden Flagtests frei und die
[CTC-Bedingungen](wait_deadline.md). Allgemeiner genügt dazu statt
der Flanke eine gespeicherte Z-Zeitbasis plus TCNT1 bis 4.819. Für
die freie Probe reichen TOV3 frei und TCNT3 bis 65.531 bei TX unter
den Bedingungen aus [der Heizrechnung](wait_grant.md). Bei
A und T ab 1.179 reicht diese Herleitung auch für das IN vor CLI,
da beide Dienste bis zur zweiten Probe bei höchstens 971 ausgeschlossen
sind. Ein früherer Timer3-Dienst darf daraus nicht ausgeschlossen werden.

Für A reichen an dieser Stelle 19 [Timer0-Schritte](wait_counter.md)
oder ein entsprechend junger autonomer E-Dienst. Ein Beispiel aus dem
[Vorlauf](wait_prefix.md) mit tatsächlicher Flanke, TCNT1 und RX-Alter
am ersten NOP bis 201 und ohne B und O vor TX ergibt TCNT1 bis 1.640
und A ab 1.337, wenn der frühere E-Dienst ab `0xec14` gewonnen hat.
Ein beliebiger früherer E-Dienst ab dem NOP liefert hier nur 1.113.
Ohne früheren Timer3 reichen auch in diesem Fall 1.224.
Für `0xec24` genügt auf dem warmen Pfad schon ein beliebiger
autonomer E-Dienst seit dem ersten NOP, auch mit B und O.

## Gemeinsame Rechnung über alle Stellen

Der [Prüfer](wait_window.py) überprüft, welche Einzelkurve bei jeder
Rückkehr ausreicht. Als einfacher gemeinsamer Ausgangspunkt dient
A ab 1.409, zum Beispiel mit 22 Zählschritten unter den
[Registerbedingungen](wait_counter.md). Die Zahlen sind Paare und
die Summe der noch offenen Phasen. Zunächst wird für ein offenes
Paar immer dessen gesamte alte Maske weitergezählt.

| Schritt | Fahrt | Breit |
|---|---:|---:|
| Hauptlauf | 214 · 1.800.849 | 273 · 2.213.699 |
| A ab 1.409, keine zusätzliche T-Frist | 12 · 122.352 | 24 · 244.704 |
| Kurze Rückwege außer am Z-Test, Fehler zunächst weitergezählt | 4 · 40.784 | 16 · 163.136 |
| Dazu echter Z-Warteweg mit passender Frist | 0 | 12 · 122.352 |
| Dazu die sieben kurzen Fehlerrückwege | 0 | 5 · 50.980 |
| Nach erneuter Phasenprüfung der fünf Fälle mit 618 | 0 | 5 · 41.146 |

Für die zweite Zeile sind noch keine Pfadverkürzungen erforderlich.
Die folgenden Zusatzbedingungen beziehen sich auf die erreichten
Tests im selben alten Timer1 nach TX.

* Bei den [Rest- und Langaufträgen](wait_resume.md) `0xe7f6` und
  `0xe802` entfällt der Aufrufpfad über `0x31008`. An
  [`0x28454`](wait_level.md) entfällt der Aufwärmzweig. Für
  die beiden Heizstellen der Rest- und Langaufträge genügen
  alternativ freie Timer3-Proben oder die T-Werte aus der Tabelle
  für A ab 1.409. Beim Aufwärmen ersetzt T ab 1.340 die Verkürzung
  für reguläre Paare. Die getrennten Fehlerbedingungen bleiben dabei
  erforderlich.
* Bei `0xec26` gelten die Fristbedingungen des ersten Abschnitts
  für die 618 Takte. Nur an `0xe436` und `0xe438` muss zusätzlich
  die Timer3-Probe frei sein. Für den Abschluss der regulären Paare
  genügt alternativ T ab 1.387 bei Fahrt bzw. 1.408 breit mit den
  bisherigen 625 Takten. Die letzte Phasenzeile verlangt die 618.
* Die [sieben Fehlerbedingungen](wait_fault.md) betreffen außer
  den drei kurzen Rückwegen noch `0x2d216 × 0x27812`. Dort gelten
  die Slot- und Flagbedingungen sowie das tatsächliche Z-Alter
  ab −2.487. Keine der sieben Bedingungen wird auf eine der fünf
  übrigen Kombinationen übertragen.

Bei [direkter Übernahme an beiden Z-Stellen](zqueue_run.md) statt
Warten bleiben vor den sieben Fehlerbedingungen breit sieben,
danach null Paare offen. Die [Tests](wait_window_test.py) prüfen
unter anderem die 656 bzw. 664 Phasen, die nach einem Takt weniger
T bzw. A bei der Heizfreigabe im breiten Gegenlauf offenbleiben.
Am IN vor der Fehlerabschaltung sind es mit den vollen Wartebedingungen
noch 362 Phasen, bei TX bis 74 noch 322. Die vier übrigen
Fehleradressen behalten jeweils 10.196.

Die Rechnung ist für jeden konkret erreichten Zustand bedingt. Eine
Verallgemeinerung auf alle TX-Zeitpunkte, weitere Empfangsfolgen,
Neufreigaben, beliebige Timerphasen oder Hardware steht aus.
`releaseProof=False`. Die Einzeltests laufen mit
`python3 -B -m unittest joint.wait_window_test`.
