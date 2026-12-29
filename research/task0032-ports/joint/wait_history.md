# X44 · Heizfreigabe und Vorgeschichte gemeinsam prüfen

**Der Verlust im vorbereiteten Modell bleibt reproduzierbar.**
Ohne vorherigen Timer1 kann die dafür angesetzte normale Sendephase
unter den folgenden Bedingungen nicht entstehen. Mit einem
[früheren Z-Aufruf](wait_prior.md) kann sie dagegen bei vorbereitetem
Sender entstehen. Für diesen konkreten Einstieg scheidet wiederum
die [vorbereitete Antwort auf N16](wait_chain.md) unter den geprüften
Bedingungen für den älteren Reglerweg aus. Der [Gesamtlauf](wait_history.py)
verlangt alle vier Ergebnisse. Eine spätere Änderung, die einen Versuch
oder eine Voraussetzung entfallen lässt, braucht eine neue Bewertung.

Der Ausschluss ohne älteren Timer1 gilt für ein Fenster von fünf lückenlosen Bytes
mit vorhergehendem E-Puls. Bei OCR0A = 185 muss der Vordergrund
ab 2.000 Takten vor Eintritt in die Heizfunktion ohne älteren
Timer1 erreichbar sein. Bei [2.100 Takten ohne altes Flag](wait_phase.md)
kann der vorherige Vergleichswert offenbleiben. Die nächste Auswahl ist jeweils nach höchstens
fünf eigenen Takten möglich. Bei warmem COMPB mit OCR0B = 192
und freier Timer3-Probe genügen 651 Takte. Für den Fünf-Paket-Sender
mit 640 Takten Reaktion und regulärer Ausgabe sind dann die nötigen
Zeichenstarts von −489 bis −486 ausgeschlossen. Die Rechnung prüft
x = 1 bis 32 und enthält alle Verluste und Gleichstände der drei
positiven Erneuerungen beim normalen 74-Takt-TX. Am engen Rand
bleibt ein Takt. Einzelheiten und Gegenproben stehen in der
[Zeitrechnung](wait_series.md) und der [Positionsprüfung](wait_origin.md).

## Was der gemeinsame Lauf wiederholt

| Baustein | Geprüfte Aussage |
|---|---|
| [Grundlauf](wait_replay.md) | Verlust bei normalem TX und Markertreffer, gepufferte und verspätete Bytes getrennt |
| [E-Richtung](wait_reverse.md) | Der Rückschritt kostet ebenso viel wie der Vorwärtsschritt. Ein Richtungswechsel allein reicht nicht aus. |
| [Bewegung](wait_forward.md) | Bei den geprüften stehenden X-Enden ist der Vorwärtspuls ausgeschlossen. Ein Rückpuls bleibt möglich. |
| [V2-Anfang](wait_inflight.md) | Die ersten fünf Bytes von N21 einschließlich des vorangehenden RX-Dienstes |
| [Belegter Ring](wait_packet.md) | Die drei vorigen G1 bleiben erhalten. Auch beim Hotend allein gibt es im vorbereiteten Modell sechs eindeutige Verlustlagen. |
| [Voriger Timer1](wait_prior.md) | 80 zusammenhängende Abläufe ab dem vorbereiteten Reglerzustand, mit und ohne Umschalten der Z-Richtung |
| [Antwort auf N16](wait_chain.md) | Früher und später Beginn des Reglers vor dem vorbereiteten Start von CR, unter den angegebenen Interruptgrenzen |
| [Regler](wait_ack.md) | Die vorbereitete Antwort auf N17 braucht unter den dortigen Zeitbedingungen mindestens 14, 15 oder 17 Softwarebytes bei der Hotend-Erneuerung. |
| [Kredit](wait_credit.md) und [Zeitvergleich](wait_series.md) | Beide möglichen Gründe für den Paketbeginn und alle normalen Zeichenpositionen bei den geprüften Rückwegen |
| [Startposition](wait_origin.md) | 22 mögliche Startbytes im G1 einschließlich der zusätzlichen Fälle am Paketanfang |

Der Prüfer vergleicht neun Berichte mit ihren Einzelprüfsummen.
Die Kreditprüfung ist im Zeitvergleich enthalten. Die Positionsprüfung
nutzt dessen Grenzen. Der PWM-Graph für Arduino #2995 und die
Bewegungsrechnung mit den Referenzbildern können gleichzeitig laufen.
Danach teilen die Interpreterläufe je Bild ein geladenes Programm.
Die geprüften Adressmengen werden pro Baustein getrennt erhoben und
danach vereinigt. Die 4.388 Adressen zählen nur diesen gemeinsamen
Teil. Das gesonderte Bewegungsmodell führt zusätzlich 18 Übergänge
je Programm aus.

## Wiederholen

Ab `research/task0032-ports` mit [den gebundenen Eingaben](../solo_auto.md#wiederholen),
aktiven Assertions, NumPy und NetworkX 3.4.2 ausführen. Die Ausgabe
auf stdout ist eine JSON-Zeile. Die Einzelrechnungen melden ihren
Fortschritt auf stderr. Die [Tests](wait_history_test.py) prüfen auch
fehlende Berichte, geänderte Daten und die Trennung der Adressmengen.

```sh
python3 -B joint/wait_history.py "$W/source" "$W/observer" "$W/2995.zip" "$W/1431.zip" "$W/3000.zip" "$W/1436.zip" --jobs 4
python3 -B -m unittest discover -s joint -p 'wait*_test.py'
```

Der Vierprozesslauf hat einschließlich Zeilenumbruch SHA-256
`1570940e539e8f289f8d754e64a38a15b216519bac22993e5c9f20b1ed08246a`.
Die Tests umfassen 194 Fälle.

## Abgrenzung

Eine Rückkehr aus dem vorigen E-Dienst in einen älteren Timer1,
eine erneute E-Freigabe oder eine weitere Sperre
kann die zeitliche Rechnung verändern. Offen bleiben auch der
Markertreffer, andere Hostzeiten, abweichende Paketfolgen, längere
Heizwege und die weiteren Empfangsfolgen. Die Teilprüfungen bilden
keinen durchgehenden Druck ab. Keine Firmwareänderung, kein
Druckertest und keine Freigabe.

`modelLossReproduced=True`, `conditional=True`, `prepared=True`,
`runHistory=False`, `physicalAcceptance=False`, `releaseProof=False`.
