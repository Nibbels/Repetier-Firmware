# X44 · Zwei Sendefenster vor der Prüfung des Watchdogs

**Auf jedem vollständigen Weg von `0x2b740` zum Aufruf bei `0x2ba12`
wird mindestens ein wartendes Byte aus dem Sendering entnommen.**
Ist UDR schon vor dem ersten Fenster sichtbar frei und warten mindestens
zwei Bytes, sind es mindestens zwei. Eine Entnahme ist das Fortschreiben
von `tx_.tail` im TX-Dienst. Bis zur Ausgabe auf der Leitung können noch
zwei Zeichen in der UART liegen.

Die Zählung beginnt beim ersten `0x2b796`. Vorausgesetzt sind die
[Ring- und Interruptbedingungen](wait_activeblock.md) auf Arduino #2995,
das dortige gemischte Budget mit A/B/Überlauf = 231/740/85 jeweils ab
Fensterbeginn, I gesetzt bei `0x2b796` und beim zweiten Eintritt in
`0x1f166`. Nur TX entnimmt, bei Rückstand bleibt der Sender aktiviert.
Der Vordergrund darf hinter den gezählten Bytes nachfüllen. Die lokalen
Variablen, Zeiger und Register bleiben intakt, insbesondere gibt es
keinen indirekten Schreibzugriff auf den Kanalzähler durch einen Helfer.

## Zwei zwingende Folgen von je 98 offenen Befehlen

Der [Prüfer](wait_activegap_tx.py) übernimmt die
[Prüfung des Kanalzählers](../solo_qual_temperature.py) für das
vorliegende Bild. Die Initialisierung bei `0x2b7b0` schreibt null nach
Y+119. Der Vergleich mit eins bei `0x2b958` führt beim ersten Mal über
`0x2b914` zurück und setzt den Zähler auf eins. Beide Durchläufe müssen
`0x2b84e` mit Aufruf von `0x1f166` erreichen. Kein weiterer direkter
Y-Schreiber verändert den Zähler. Die Sensorwerte dürfen verschieden sein.

* Erstes Fenster ab `0x2b798`. 92 Befehle einschließlich CALL und
  sechs PUSH bis einschließlich `0x1f170`. Die erste Grenze bei
  `0x2b796` zählt nicht.
* Zweites Fenster ab `0x1f1a4` beim zweiten Kanal. Die CLI der
  Stackeinrichtung liegt davor. Nach der SREG-Wiederherstellung
  bleiben die Ausgabe des Stackzeigers und fünf weitere Befehle
  ungezählt. Zwei Schleifen mit je acht Durchläufen liefern zusammen
  56 Befehle. Bis einschließlich CALL bei `0x1f1c8` sind es 68.
  Für die nächsten 30 ab `0x5650` werden alle Zweige und der Rückweg
  zum Aufrufer geprüft. Kein Pfad sperrt bis dahin Interrupts.

Jeder Befehl kostet höchstens fünf eigene Takte. Für ein bereits freies
UDR können nach [wait_activeblock](wait_activeblock.md) höchstens 97
dieser Stellen verdeckt sein. Der TX schließt die Entnahme spätestens
56.695 Takte nach Beginn des jeweiligen Fensters ab.

## Abstand der Fenster

Für Untergrenzen berechnet der Prüfer kürzeste Wege mit der
[günstigeren Kante](wait_job_e.py) bei zusammenfallenden Sprungzielen.
Vom letzten Punkt des ersten Fensters bis zum zweiten Fenster ergeben
sich folgende eigene Takte, einschließlich einer Ebene von Aufrufen.

| Abschnitt | Mindestens |
|---|---:|
| Ab `0x1f170` bis einschließlich RET, zunächst je ein Schleifendurchlauf | 238 |
| Je sieben weitere Durchläufe zu fünf und sieben Takten | 84 |
| Ab `0x2b852` bis vor `0x2b914` | 142 |
| Kanalwechsel bis vor den zweiten CALL | 104 |
| CALL und zweiter Eintritt bis vor `0x1f1a4` | 4 + 50 |
| **Summe** | **622** |

Ein erster TX darf unmittelbar vor `0x1f170` auch verschachtelt laufen.
Nach dem UDR-Schreiben vergehen mindestens 74 − 42 = 32 weitere
Takte bis RETI. **622 + 32 = 654** übersteigt die 640 Takte bis zur
Übergabe in das Schieberegister. Ein späterer TX hätte das zweite
Byte schon entnommen. Andernfalls startet das zweite Fenster bei freiem
UDR. War UDR anfangs belegt und gab es noch keinen TX, beträgt der
Abstand seit `0x2b796` mindestens 157 + 622 = **779** Takte.

Auch ohne die zusätzlichen Schleifen und ohne Zeit in untergeordneten
Helfern liegen zwischen `0x1f170` und `0x2ba12` mindestens
212 + 52 + 104 + 4 + 222 + 79 = **673 eigene Takte**. Diese Untergrenze
gilt ab dem ersten Fenster. Für das zuletzt entnommene Byte des zweiten
Fensters folgt daraus keine Freigabe bis zur Erneuerung.

## Nachprüfung

Nach [wait_activeblock](wait_activeblock.md) mit denselben Eingaben.
Der Aufruf bei `0x2ba12` allein belegt weder eine erfolgreiche
Erneuerung noch die Wiederholungsfrist des gesamten Auftrags.
Keine bedingungslose Kürzung der Paarliste und keine Hardwarefreigabe.

```sh
python3 -B -m unittest joint.wait_activegap_tx_test joint.wait_activeblock_test
python3 -B joint/wait_activegap_tx.py "$SOURCE" "$W/2995.zip" | tail -1 | sha256sum
```

SHA-256 der letzten Zeile einschließlich LF
`faed4fa9d9e1f04a14a10f2c99b352ba24f31293423a807642be8d175a9bfae8`.
