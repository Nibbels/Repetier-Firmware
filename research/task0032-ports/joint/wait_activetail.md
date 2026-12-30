# X44 · Die letzten Öffnungen vor einem wiederholten TX bei 0xe802

**Sechs aufeinanderfolgende Öffnungen genügen, um den letzten Platz
ohne vorrangigen Dienst zu finden.** Ohne COMPA danach genügen vier.
Für die Heizfreigabe lässt sich die frühere Bedingung an COMPA
lockern. Kommt nach diesem Platz kein COMPB mehr, reicht eine
COMPA-Auswahl irgendwo seit dem unmittelbar vorherigen TX.

## Gültigkeit

Wie bei der [aktiven X-Flanke](wait_activepath.md) endet das Zielbyte
während des TX bei `0xe802`. T bezeichnet dessen Auswahl, P die
unmittelbar vorherige TX-Auswahl im selben Timer1. Es gelten die
[Betriebsbedingungen](later.md#betriebsbedingungen) einschließlich
der **zusätzlichen** Angebotsfrist. P schreibt UDR0 bis Takt 42.
Das nächste Angebot ist spätestens bei P + 682 sichtbar und bleibt
bis T bestehen. Beide TX gewinnen ohne früheren RX-Rückstand.
Die Byteenden liegen in jeder Richtung mindestens 640 Takte
auseinander. Bis T wird die autonome E-Uhr mit I = 36 weder neu
freigegeben noch zurückgesetzt. Die gemeinsamen Timerphasen, die
warmen Dienste und die geprüften Vektorprioritäten bleiben erforderlich.

Die [Vorgängerrechnung](wait_activegap.md) liefert vor Anwendung der
dortigen 24er-Bedingung höchstens 2.129 Takte von P bis T und für die
letzten sieben durchgehend offenen Befehle 2 bis 8 eigene Takte.
Diese beiden Aussagen gehen als Voraussetzungen in die Rechnung ein.
Für Timer3 bleiben vorsorglich 111 Takte wie in [later.py](later.py)
reserviert. Wo die Anwendungsbedingungen einen Timer3-Fehlerdienst
ausschließen, wird dadurch kein solcher Dienst zugelassen.

## Welcher Platz die Suche beendet

A ist COMPA, B ist COMPB, O der Timer0-Überlauf und R ein RX-Dienst.
S ist die letzte Öffnung ab einschließlich P und vor T, an der keiner
dieser vier Dienste gewinnt. S existiert, weil P selbst infrage kommt.
Bei S ist kein älteres RX anhängig. Neben P kommen eine freie Öffnung
und ein niedriger priorisierter Timer3 infrage. In beiden letzteren
Fällen gilt S ≤ P + 681, da andernfalls TX bereits dort gewinnen müsste.

Seit P passen ein A, ein B, ein O und drei R in die bisherige Schranke.
Daher findet man S spätestens beim siebten Vorgänger. Für r frühere
RX-Dienste **nach S** muss das erste zugehörige Byte frühestens bei
S + 1 und das Zielbyte spätestens bei T + 84 enden. Es gilt damit

`1 + 640r ≤ T − S + 84 ≤ 8 + 111 + 233 + 850 + 82r + 84`.

Damit entfallen drei R, ohne A sogar zwei. Ohne B reicht selbst mit
87 Takten für O die Zeit für kein R. Ein O nach S erzwingt ohnehin
ein B nach S. Sein B-Flag folgt nach 64 Takten, der O-Dienst braucht
schon vor RETI mindestens 67 Takte. Bei gemeinsamem Auftreten
kosten B und O zusammen höchstens 739 + 87 statt 850.

Der [Prüfer](wait_activetail.py) zählt die noch möglichen Dienste
getrennt und setzt die passende Zahl von eigenen Takten ein. Bei n
Diensten zwischen S und T sind es n + 2. Die Tabelle gibt Obergrenzen
für den Abstand **T − P** an, die Bedingungen der ersten Spalte gelten
jeweils nur **zwischen S und T**.

| Bedingung | S unter den letzten Öffnungen | R nach S bis | S = P | S frei | S mit Timer3 |
|---|---:|---:|---:|---:|---:|
| Alle | 6 | 2 | 1.337 | 1.934 | 2.045 |
| Kein A | 4 | 1 | 1.020 | 1.617 | 1.728 |
| Kein B | 2 | 0 | 320 | 917 | 1.028 |
| Weder A noch B | 1 | 0 | 86 | 683 | 794 |

Ohne A bleiben die leere Folge oder ein Block aus B, BO oder OB
mit höchstens einem R davor oder danach. Zwischen B und O kann
kein R gewinnen. Beim zweiten Dienst ist das Flag bereits gesetzt
und beide haben Vorrang vor RX. Damit bleiben höchstens zehn Folgen.
Bei freiem S entfallen BO und BOR. Wenn nach S noch ein Dienst
gewinnt, startet er bei S + 1. Ein B an diesem Platz mit noch
wartendem O hätte ein bereits bei S anhängiges O erfordert.

Bei freiem S und leerer Folge ist S der Sprung bei `0xe8f6`. Das
UDRE-Angebot wird dann genau bei T − 1 oder T sichtbar. Weder diese
Zeitbedingung noch die Tabelle belegen einen tatsächlichen Treffer.

## COMPA darf früher liegen

Für den folgenden Schluss gelten zusätzlich die Bedingungen für die
[Fortsetzung auf demselben Queue-Platz](wait_activegap.md) bis zur
ersten abgebauten Empfangslücke. A hat seit P stattgefunden, B seit
S nicht. Ein B **vor** S ist erlaubt.

* Liegt A nach S, folgt nach A-RETI lediglich der Sprung mit zwei
  Takten. Die nächste A-Auswahl liegt frühestens bei T + 2.319.
* Liegt A vor S, ist die Folge nach S leer. Vom frühesten A-RETI bei
  P + 75 + 121 bis T sind höchstens 794 − 196 = 598 Takte vergangen.
  Die [autonome E-Uhr](../advance/spacing.md) lässt das nächste A
  frühestens bei T + 2.321 − 598 = **T + 1.723** zu.

Damit sind bei sofortigem regulärem Folge-Timer1 fünf der sechs
Sensor- und Heizstellen abgedeckt. Bei `0xe438` genügt wie zuvor
eine Timer1-Frist von **1.102** Takten bei fortgesetzter Fahrt
oder **1.123** im breiten Modell, mit TX bis 74 entsprechend
1.092 oder 1.113. Ein Takt weniger reicht in der jeweiligen
Worst-Case-Rechnung nicht. Bei separat gesichertem Öffnungsprofil
392, 394, 396, 398 darf Timer1 auch hier sofort eintreten.

Die [acht beobachteten TX-Auswahlen](wait_activevisits.md) an
`0xe802` hatten kein Zielbyte im TX und kein A seit P. Sie belegen
diese neue Bedingung nicht. Die allgemeine Paarliste bleibt erhalten.

## Nachprüfung

Ab `research/task0032-ports` mit aktiven Assertions und NetworkX 3.4.2
ausführen. Die [Tests](wait_activetail_test.py) prüfen unter anderem
getrennte Ereigniszeiten für B, O und RX sowie die Grenztakte.

```sh
python3 -B -m unittest joint.wait_activetail_test joint.wait_activegap_test
python3 -B joint/wait_activetail.py
```

Der arithmetische Lauf übernimmt die veröffentlichten Vorgängerwerte.
Seine sortierte JSON-Zeile mit LF hat SHA-256
`6d75156974d0b5ea0f149b76020f0fc68b817ab76d3164fb4512c3a2ae552dbb`.
Mit `--gap "$W/gap.json"` prüft der Lauf zusätzlich SHA-256 und
Vorgängerwerte der unverändert gespeicherten Standardausgabe von
[wait_activegap.py](wait_activegap.md#reichweite-und-nachprüfung).
Nur dann gilt `checkedInput=True`. In beiden Fällen bleiben
`conditional=True`, `firstGapOnly=True`, `runHistory=False`,
`physicalAcceptance=False` und `releaseProof=False`.
