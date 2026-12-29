# X44 · Die Bewegungsqueue beim Eintreffen der nächsten Pakete

**Unter den geprüften Bedingungen kann die Queue bei der regulären
Heizfreigabe nach ACK n während der ersten fünf Byteenden von Paket
n + 4 nicht leer sein.** Das gilt für alle 253 Zuordnungen von
ACK17 mit N21 bis ACK269 mit N273. Die Aussage gilt nur dort,
wo sich die Zeitabschnitte tatsächlich überschneiden.

Der [Prüfer](wait_backlog.py) setzt die [gemeinsame
Nachprüfung](wait_arrival.md) fort. Es gelten deren regulärer
Befehlsweg, die V2-Referenzfahrt ab M400, die geordnete Bewegung,
die [X-Fenster](wait_xdrain.md) und die [Hostregel](wait_wireprefix.md).
Nach ACK15 stehen höchstens elf Softwarebytes an. In fünf
aufeinanderfolgenden Antwortabständen zusammen, auch in kürzeren
Anfangsstücken, kommen höchstens 18 zusätzliche Bytes dazu. Damit
passen die Bestätigungen in den Sendering. Der Abstand von zwei
Sekunden zwischen Statusmeldungen garantiert diese Vorgabe allein
noch nicht.

Die frühere Rechnung ließ ab ACK51 eine volle Bewegungsqueue
aus und erreichte mit der Zusatzmeldung für 165 Zuordnungen das
fünfte Byte. Zwei getrennte Schlüsse erweitern die Abdeckung.

## Wenn der Befehl ausgeführt wird

Bis zur nächsten regulären Heizfreigabe ist mindestens die Bewegung
n − 1 eingereiht. Ihr LF gibt das Paket n + 4 frei. Bei freier
Planung muss diese Bewegung noch ausstehen, wenn das fünfte Byte
vor ihrer letzten X-Flanke fertig ist. Für diesen Vergleich wird
die erste X-Flanke der Bewegung als Ausgangspunkt genommen.

Sei i = n − 1 und d die Zahl der zu sendenden Bytes nach dem
vorigen LF bis einschließlich LF i. Die eigene Antwort braucht
sieben oder acht Bytes. Mit Zusatztext genügen 25 oder 26.
Das erste X-Fenster braucht keinen weiteren Platz für ein älteres
Byte in UDR.

1. Bereits die [schwächere Rechnung](wait_wireprefix.md) zeigt
   in jeder Zeile, dass das vom vorigen LF freigegebene Paket
   vor der letzten X-Flanke der vorigen Bewegung angefangen hat.
   Selbst das kleinste Startpolster beträgt 2.768 Takte. Das vorige
   LF hat daher UDR schon verlassen.
2. Ist UDR am ersten X von i frei, können höchstens d Softwarebytes
   bis einschließlich LF i warten. Ist UDR belegt und LF i noch
   im Ring, zählt das UDR-Byte bereits zu d. In diesem Fall stehen
   höchstens d − 1 Softwarebytes bis LF i an. Ein späteres Byte
   in UDR setzt die Entnahme des LF ohnehin voraus.
3. Daher reichen **d vollständige Fenster** für die Übergabe von
   LF i an UDR. Für den älteren Leitungsrest verwendet der Prüfer
   weiterhin die schwächere Grenze. Er setzt keinen günstigeren
   Abstand am Übergang zweier Bewegungen voraus.

Die letzte Spalte verlangt zusätzlich die verlustfreie Empfangsfolge
bis zum erkannten Start des jeweils nächsten Bytes. Es gilt das
[Modell mit zwei FIFO-Plätzen](wait_arrival.md) und dem um 608 Takte
vor dem Byteende erkannten Start. Eine Aussage zum Parser folgt
daraus nicht.

| Fall | X-Schritte | Fenster bis LF | Paketbeginn mindestens so viele Takte vor der letzten X-Flanke | Übertragene Bytes mindestens | UDR-Lesungen mindestens |
|---|---:|---:|---:|---:|---:|
| N16 gibt N21 frei | 31 | 25 | 7.478 | 11 | 9 |
| N17 gibt N22 frei | 30 | 25 | 5.908 | 9 | 7 |
| Engster Fall ab dreistelliger Zeile | 30 | 26 | 4.338 | 6 | 4 |

Für die engste Zeile ergeben vier Innenabstände zu je 1.570 Takten
abzüglich 22 eigener Takte und drei Zeichenzeiten genau 4.338.
Nach fünf vollständigen Bytes bleiben 1.138 Takte, nach sechs
noch 498. N21 hat nach dem fünften Byte mindestens 4.278 Takte
Reserve. Die [neun Byteenden und sieben Lesungen](wait_arrival.md)
der früheren N21-Rechnung bleiben als schwächere Gegenprobe bestehen.

## Wenn der Planer wegen voller Queue wartet

Am Belegungstest in `waitForFreeLine` nach der abgeschlossenen
Freigabe von ACK n stehen alle 40 Plätze in der Bewegungsqueue.
In diesem Zweig kann die Temperaturregelung schon **vor** der
Einreihung von n − 1 aufgerufen werden. Der Beweis verwendet
ausschließlich die zuvor eingereihten Plätze.

* Die Eingabe n ist bereits vollständig. Bis einschließlich LF n
  stehen höchstens 63 Softwarebytes an. Alle früheren Antworten
  liegen davor oder sind schon entnommen. Auch mit einem älteren
  UDR genügt das 64. vollständige X-Fenster nach dem Schnitt für
  die Übergabe von LF n. Spätere Ausgaben überholen es nicht.
* Nach zwei weiteren Zeichenzeiten für die UART und einer für den
  Host liegen spätestens alle Freigaben bis n + 5 vor. Vom Ende
  von n an sind höchstens fünf Pakete mit jeweils höchstens
  22 Zeichen zu bezahlen. Bereits vor dem Schnitt gesendete
  Teile werden vorsorglich mitgerechnet. Der Host fügt nach dem
  späteren von vorherigem Paketende und Freigabe keine Pause ein.
* Der [Timer1-Graph](wait_job_e.md) erlaubt pro Aufruf nur eine
  X-Flanke. Zwischen zwei Flanken liegen mindestens 666 eigene
  Takte, auch über eine Bewegungsgrenze. Nach Abzug von 22 bis
  zur letzten Auswahl im 64. Fenster bleibt folgende Reserve.

| Freigegebener Rest | Höchstens benötigte Takte | Sicher vor X-Flanke | Reserve in Takten |
|---|---:|---:|---:|
| Vier weitere volle Pakete bis n + 4 | 58.240 | 152 | 346 |
| Fünf weitere volle Pakete bis n + 5 | 72.320 | 173 | 252 |
| Ab ACK269 die letzten vier Pakete bis N273 | 37.760 | 121 | 180 |

Diese Flanken zählen ab dem Belegungstest. Die 666 Takte und
die Fenster gelten auch dann, wenn das nächste Segment nahtlos
aktiviert wird. Die Rechnung verlangt keinen stehenden Ausgang.
Eine Verzögerung von X kann die Zahl der schon entfernten
Bewegungsplätze nicht vergrößern.

Unter den [Voraussetzungen der Belegungsrechnung](wait_occupancy.md)
dürfen bis zu vier Aufwärmplätze und vorsichtshalber ein bereits
begonnener Bewegungsplatz ohne weitere X-Flanke verschwinden.
Jeder weitere Platz kostet mindestens 30 X-Flanken. Vor der
173. Flanke können daher höchstens 4 + 1 + ⌊172 / 30⌋ = 10
Plätze frei geworden sein. **Mindestens 30 der 40 bleiben belegt.**
Diese Rechnung gilt ab dem Belegungstest. Sie sagt nichts über
früher eingetroffene Bytes aus.

## Reichweite und Wiederholung

Der Nachweis schließt den leeren Zweig im beschriebenen Fenster aus.
Ein gerade aktiver Platz und eine belegte Queue ohne aktiven Platz
sind verschiedene Zustände. Für den zweiten Fall gelten am Paar
`0xec26 × 0xe438` mit [regulärem Slot, Referenzgitter und den
geprüften Interruptbedingungen](wait_live.md) die 568 Takte bis
zur ersten RX-Rückkehr. Die Voraussetzungen für diese Zeitgrenze
sind bei jeder Anwendung zusätzlich einzuhalten. Die 253 Zuordnungen
sind keine Aussage zur Anzahl der Adresspaare, zur Häufigkeit von
Überlappungen oder zur vollständigen Empfangsfolge.

Ab `research/task0032-ports` mit [gebundenen Eingaben](../solo_auto.md#wiederholen),
vollständigem Fortschrittsbericht, NumPy, NetworkX 3.4.2 und aktiven
Assertions. Die vorangehenden Berichte sind über Prüfsummen gebunden.
Mit `--fresh` wird auch der Zwischenspeicher neu geprüft und nachgerechnet.

```sh
python3 -B joint/wait_backlog.py "$W/source" "$W/observer" "$W/progress.json" "$W/2995.zip" "$W/1431.zip" "$W/3000.zip" "$W/1436.zip" --cache "$W/bundle"
python3 -B -m unittest joint.wait_backlog_test joint.wait_arrival_test
```

Die [Tests](wait_backlog_test.py) prüfen alle Restpaketlängen,
Empfangsgrenzen und die Zuordnung des ersten UDR-Bytes. SHA-256
der sortierten JSON-Zeile mit LF ist
`4ac8ca5104f6ed7da8b4278306610ec69f0033f8a00df853f11d5eed31659fd8`.

`conditional=True`, `prepared=True`, `firstGapOnly=True`,
`runHistory=False`, `physicalAcceptance=False`, `releaseProof=False`.
