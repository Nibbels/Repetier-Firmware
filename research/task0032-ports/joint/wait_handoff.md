# X44 · Timer1 unterbricht sechs eigene Takte vor der CLI

**Bei beiden geprüften Reihenfolgen am COMPB-Flag erreicht Timer1
bei +40 den Befehl `0xe408`.** Die Heizfunktion beginnt jetzt
bei +6. Bis zur CLI `0xe438` fehlen noch sechs eigene Takte.
Das Leerzeichen startet bei −480. Damit verschiebt sich auch
im durchlaufenden Versuch die bisherige Phase −486.

Der [Prüfer](wait_handoff.py) verwendet zwei ausdrückliche
Modellannahmen für einen einzigen Gleichstand. Die ursprüngliche
Ablehnung des Gleichstands in der [getrennten Prüfung](wait_phaselevel.md)
bleibt als eigene Gegenprobe erhalten. Eine Aussage zur Reihenfolge
auf dem AVR oder zur Gleichwertigkeit beliebiger Ausführungen
folgt daraus nicht.

## Gemeinsamer Anfang

Die Takte beziehen sich weiter auf den Eintritt der Heizfunktion
im [ursprünglichen Lauf](wait_prior.md). Ab −3.090 läuft eine
vorbereitete CPU durch. Der Prüfer übernimmt den früheren Regler,
die zehn Eingabebytes und das Senden von LF und ACK17 unverändert.
Ziel −400, angewandte Korrektur null, Schwelle 320 und zwei offene
E-Rückschritte bleiben erhalten. Nur vor dem Start setzt er die
negative Z-Folgestufe 128 + l mit l von 0 bis 14 und die gespeicherte
Zeitbasis B₁₆ − 3.001. Danach werden weder Prozessorzustand noch
Ringe, Zeitbasen oder Pulsaufträge neu vorbereitet.

Timer1 wird bei −2.932 gewählt und wartet 1.046 eigene Takte ohne
Z-Flanke. Er programmiert TOP 3.000. Das „o“ beginnt bei −1.760.
Der E-Dienst bei −1.727 setzt OCR0A auf 225. Der nächste TX
schreibt das „k“ bei −1.370 für den Zeichenstart −1.120.

## Zwei Annahmen bei −1.280

Vor dem Befehl `0x2c17a` steigt TCNT0 von 192 auf 193. OCR0B
steht auf 192. Das neue B-Flag ist das einzige gesetzte Timer0-Flag
und keine andere Quelle ist wählbar. Im unveränderten Modell würde
die Vektorauswahl genau am selben Takt auch die Quittung auslösen.
`NormalTimer.clear` lehnt diese Kollision ausdrücklich ab.

| Modellannahme | B-Auswahl | Rückkehradresse | Quittung |
|---|---:|---|---:|
| Erst an der nächsten Stelle sichtbar | −1.279 | `0x2c17c` | −1.279 |
| Sofort sichtbar, Quittung im Eintritt | −1.280 | `0x2c17a` | −1.279, in Kontrollen bis −1.275 |

Im ersten Fall bleibt das Flag unverändert stehen. Genau ein
Vordergrundbefehl wird ausgeführt. An der nächsten Stelle gewinnt B
über die normale Auswahl. Im zweiten Fall wird der Vektor sofort
angenommen. Die Quittung geschieht über denselben regulären
`clear`-Aufruf mit Grund `vector` innerhalb der fünf ohnehin
gesperrten Eintrittstakte. Dabei wird der Timer vom Treffer
vorwärts bis zum Quittungstakt fortgeschaltet. Kein zusätzlicher
Befehl wird gezählt und kein Flag von außen geschrieben.

Der Lauf kontrolliert, dass bis einschließlich −1.274 der Zähler
auf 193 bleibt. Bei noch unverändertem OCR0B läge der nächste
B-Treffer erst bei +15.104. A ist bei +832 und der Überlauf bei
+2.752 fällig. Timer1 trifft bei +40. Die nächste RX-Aktion liegt
frühestens bei −1.125 und UDR wird bei −1.120 frei. Während des
gesperrten Eintritts findet keine weitere Auswahl statt. Vor
der Quittung muss exakt das bei −1.280 gesetzte Flag anstehen.
Das Programm darf es nicht durch Schreiben einer Eins löschen.
Bis zum Ende des Laufs gibt es ein B-Flag und zwei A-Flags,
keine zusammengefallenen Timer0-Ereignisse und keinen Überlauf.

## Wo Timer1 unterbricht

B kostet in beiden Varianten 333 Takte, der ADC-Probenzähler
steigt von sechs auf sieben. Bis zum Heizaufruf werden in jedem
Lauf folgende Takte abgerechnet.

| Anteil | Takte |
|---|---:|
| Vordergrund | 706 |
| Erster Timer1 | 1.046 |
| E-Schritt | 231 |
| COMPB | 333 |
| Fünf RX zu 82 | 410 |
| Fünf TX zu 74 | 370 |
| Summe | 3.096 |

Ab −3.090 ergeben sich **+6**. Der Prüfer vergleicht bei diesem
Eintritt den Registerkontext, den aktiven Stack, den Speicher
unter `0x2000`, die nächsten Timer1- und Sendetermine sowie die
beiden Timer0-Vergleichswerte und Flags. Diese Werte stimmen in
den jeweils verglichenen Läufen überein. Auswahlen und
UDR-Zugriffe davor liegen teilweise auf verschiedenen Takten.

Bis zum zweiten Timer1 bleiben 34 eigene Takte. Bei +39 beginnt
`0xe406`, bei +40 gewinnt der Vektor vor `0xe408`. Nach RETI
kehrt Timer1 genau dorthin zurück. Die 40 eigenen Takte bis
`0xe438` aus dem ursprünglichen Versuch sind zu diesem Zeitpunkt
noch nicht abgelaufen. Der Versuch endet vor dieser CLI.

## Empfang bis zur nächsten Lücke

Der Abstand x bleibt auf den Eingang des Originalversuchs bezogen.
Byte zwei von N21 ist bei +794 + x fertig. Das Leerzeichen startet
bei −480, das nächste Zeichen bei +160. Die weitere UDR-Freigabe
liegt bei +800. Die erste späte Öffnung bei schon negativer PL1
liegt bei +793, die fünfte ohne dazwischenliegende Dienste bei
+797. Die RX-Auswahl kann also vor der UDR-Freigabe erfolgen.

| PL1 | x | Zweiter E-Dienst | Lesen von Byte zwei | Ende des zweiten Timer1 |
|---|---:|---:|---:|---:|
| Negativ | 1 | +878 | +828 | +1.795 |
| Negativ | 2 | +879 | +829 | +1.721 |
| Negativ | 3 | +1.492 | +830 | +1.490 |
| Negativ | 4–10 | +1.410 | +1.675 | +1.408 |
| Richtungswechsel | 1–10 | +888 | +838 | +1.807 |

Die umgekehrte PL1 ist eine zusätzliche vorbereitete Kontrolle.
In allen geprüften Läufen liegen die letzten fünf Bytes von N20
und die ersten drei Bytes von N21 in der erwarteten Reihenfolge
im Empfangsring. Der Lauf hält bei der ersten leeren Empfangseinheit
nach +1.800, noch vor dem Abschluss des vierten N21-Bytes. Bis
dahin verwirft der Empfänger kein Byte. Über den weiteren Druck
und die Erreichbarkeit des Ausgangszustands ist damit nicht
entschieden.

## Nachprüfung

Mit aktiven Assertions und den [Referenzeingaben](../solo_auto.md#wiederholen)
ab `research/task0032-ports` ausführen.

```sh
python3 -B -m unittest joint.wait_handoff_test
python3 -B joint/wait_handoff.py "$W/source" "$W/2995.zip" "$W/1431.zip" "$W/3000.zip" "$W/1436.zip"
```

Je Bild laufen für beide Annahmen alle 15 Stufen mit
B₁₆ = K − 3.001 und allen 80 ursprünglichen Kombinationen aus
x, PL1, OUT-Freigabe und Gleichstand am Empfänger. K ist
(l + 2) × 3.001. Bei x = 1, negativer PL1, sofortiger Freigabe
nach OUT und Vorrang der Lesung kommen auf jeder Stufe beide
Randwerte K − 3.447 und K − 3.000 hinzu. Somit sind es 1.230
Läufe je Annahme. Für die sofortige Auswahl kommen 60 Kontrollen
mit Quittung am zweiten bis fünften Eintrittstakt hinzu.

Damit wurden pro Bild **2.520 durchlaufende Varianten** sowie
die ursprüngliche Ablehnung geprüft. Die vier Berichte und
3.185 abgerufenen Befehlsadressen stimmen überein. Die
[Tests](wait_handoff_test.py) prüfen die Zeitfenster, die
unveränderten Eingabezeiten und die letzten fünf Öffnungen
getrennt. SHA-256 der sortierten JSON-Zeile mit LF ist
`b50cdb14cb7c43ef6a895feb12db889be999374a84fd2e1667cb56e0bc0439db`.

`conditional=True`, `prepared=True`, `continuousModifiedRun=True`,
`firstGapOnly=True`, `runHistory=False`, `physicalAcceptance=False`,
`releaseProof=False`.
