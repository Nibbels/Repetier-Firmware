# X44 · Letzter X-Schritt und Aktivierung von N16

**X1402 benötigt bis RETI höchstens 4.212 eigene Takte.** Im
geprüften Profil übernimmt N16 die Rate 987. Es entsteht kein
weiterer E-Grundschritt von N15. Die Aktivierung von N16 erhöht
aber den Vorhalt von null auf zwei und gibt COMPA noch im
selben Timer1-Dienst frei.

Der [Prüfer](wait_rxjoin.py) setzt [X1401](wait_rxbrakelate.md)
auf Arduino #2995 unter den dortigen Bedingungen fort. Er benötigt
zusätzlich die folgenden Eingaben.

* N15 steht in Ringplatz 20, vEnd und erreichte Rate sind 987.
  Die E-Folge von X1052 ist abgeschlossen. Saldo, Vorhalt und
  Rest sind null, die Richtung positiv und TIMSK0 ist 5.
* Die Queue enthält drei bis 40 veröffentlichte Einträge. Platz 21
  und 22 enthalten die geprüften 65-Byte-Einträge N16 und N17.
  Beide verlangen X und E0, beide sind ausführbar. Das Werkzeug
  bleibt E0, die Treiber sind bereit, das Feld für die Intervallskala
  ist null und die Z-Korrektur ist ausgeglichen.
* Der optionale Abgleich übernimmt den [Schnitt nach X986](wait_rxlatercuts.md)
  bei C + 3.195.133. Er prüft die beiden Einträge am Schnitt.
  Ihr Fortbestand bis X1402 ist Voraussetzung dieser Rechnung.
  Die Routine benutzt keine später beobachteten Termine.

## Übergang

Die E-Phase sinkt von vier auf null. X erreicht 30, der Puls endet
bei `0x2d960`, der Restzähler steht auf null. Bei aktivem Advance
meldet die geschützte Abfrage bei `0x30ede` keine nominale Wartepflicht.
Die reservierte Energie beträgt 974.169. N15 hat weder Wiederholung
noch Rasteranschluss. Die erreichte Rate stimmt mit der geplanten
überein, daher wählt `0x2d14e` den Eintrittswert von N16 direkt.

`0x28454` entfernt N15. Beim folgenden Aktivieren steht der Zeiger auf
Platz 21. N16 hat 31 Schritte in positiver X-Richtung und drei
E-Grundschritte. Die Richtungsänderung erfolgt bei niedrigem X-Ausgang.
Die Bresenham-Zähler starten mit 15 für XYZ und null für E.
Alle 31 X-Schritte von N16 stehen noch aus.

Die in N16 gespeicherte Rastergrenze beträgt 3.037². N17 ist als
Nachfolger bereit und 31 Schritte reichen über den Bremshorizont
von 21 hinaus. Ohne Bremsanforderung bleibt diese Grenze reserviert.
Die erste Energie von N16 ist 987² + 457.140 = 1.431.309, die
vorbereitete Rate damit 1.196. Die aufgerundete Division von
32.000.000 durch 987 + 1.196 ergibt **14.659 Takte ab Anker**.
Nur der lange Rückweg ist möglich. Der Ankerwert samt Abstand
muss unter 65.280 bleiben und der endgültige Vergleich muss vor
Ablauf des vorläufigen TOP 61.000 geschrieben sein. Die Anhebung
an der Schlussprobe bleibt zulässig.

## Neuer Vorhalt

Der Verstärkungsfaktor von N16 ist 147. Das Produkt 987 × 147
ergibt 145.089, also zwei ganze Schritte mit Rest 14.017. Bei
vorigem Vorhalt null greift keine Aufrundung beim Abbau. Mit
Saldo +2 und bekannter positiver Richtung genügt die Freigabe
bei `0x2ee72`. Ein OCR0A-Abstand von null oder eins bleibt erhalten,
sonst gilt der neue Abstand zwei. Das [Flagraster](wait_rxfirste.md)
zählt vom Ende der TCNT0-Lesung. **Die erste Öffnung liegt bereits
acht eigene Takte nach der Freigabe** bei `0x3131c`.

Ab dort liest die weitere Aktivierung weder Saldo noch Vorhalt
erneut. Die zweite Treiberprüfung berührt im E-Objekt nur die
Sperrmaske. Bei gültigen Queue-Zeigern und ohne Störung sind
deshalb auch eingeschobene COMPA-Dienste mit dem Timer1-Graphen
vereinbar. Ohne weitere Buchung folgen zwei Pulse zu je 231 Takten
und der Sperrdienst mit 145. Die tatsächliche Lage dieser drei
Dienste sowie die Antwortzeit des ersten Schritts von N16 bleiben
gesondert nachzuweisen.

## Messpunkte ab Auswahl

| Eigene Takte | Ziel erhalten | Neues Ziel |
|---|---:|---:|
| Vorläufiger TOP fertig | 163 | 163 |
| X-Pulsbefehl | 546–596 | 546–596 |
| Ankerlesung beginnt | 575–625 | 575–625 |
| TCNT0 gelesen | 1.730–1.880 | 1.730–1.880 |
| TIMSK0 geschrieben | 1.738–1.888 | 1.756–1.906 |
| Letzte Öffnung spätestens | 3.979 | 3.997 |
| TCNT1-Probe spätestens | 4.079 | 4.097 |
| OCR1A fertig spätestens | 4.093 | 4.111 |
| RETI fertig spätestens | 4.194 | 4.212 |

Die verknüpften Graphen verwenden die Schleifengrenzen für
Horizontdivision, Wurzel und Intervallsuche mit 32, 14 und vier
Rücksprüngen. Die vier Stellen zur Wiederherstellung des
Interruptstatus werden mit den zugehörigen Sicherungen geprüft.
Die 256 Ausführungsproben variieren die OCR0A-Differenz, Belegung,
Z-Alter, Beobachtungszustand und TCNT1-Verschiebung. Getrennte
COMPA-Aufrufe prüfen die Folge bis zum Sperren.

## Wiederholung

```sh
python3 -B -m unittest joint.wait_rxjoin_test joint.wait_rxbrakelate_test
python3 -B joint/wait_rxjoin.py "$W/source" "$W/2995.zip" "$W/Csrc" | sha256sum
```

Der optionale Abgleich erhält als viertes und fünftes Argument
Speicher und Register aus dem Schnitt nach X986. Beide Aufrufe
liefern mit LF den SHA-256
`d11f63bc84b5bb84bc97a8cea7c46929dbeb53053d02fc37d1b7e417fedd7d20`.
Die [Tests](wait_rxjoin_test.py) prüfen auch Abweichungen beider
Einträge und unvollständige Graphen. Keine Hardwarefreigabe.
