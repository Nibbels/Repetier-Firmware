# X44 · Welche Bewegung bei der Heizfreigabe nach ACK17 noch ansteht

**Trifft die reguläre Heizfreigabe nach ACK17 auf die ersten fünf
Byteenden von N21, ist N16 mindestens eingereiht und noch nicht
fertig. N17 kann noch nicht aktiv sein.** Die Bewegungsqueue ist in
diesem Ausschnitt belegt, auch bei einer noch offenen Z-Korrektur.
Damit scheidet der [vorbereitete Leerlauf](wait_powered.md) für
diesen Teil des Auftrags aus. Es ist möglich, dass sich die beiden
Zeitabschnitte gar nicht überlappen.

Der [gemeinsame Prüfer](wait_arrival.py) verknüpft zwei unabhängig
gewonnene Grenzen. Die erste erzwingt die **Veröffentlichung** von
N16 vor der nächsten regulären Heizfreigabe, die zweite verschiebt
den **Abschluss** von N16 hinter die betrachteten Byteenden. Beide
werden gebraucht. Der Zeitpunkt der Bestätigung allein genügt nicht.

## Was bis zur nächsten Temperaturregelung veröffentlicht sein muss

Es gilt der fehlerfreie [V2-Auftrag](wait_job.md) ab dem regulär
abgeschlossenen M400 mit abgeschlossener Referenzfahrt. N15 bis
N17 sind gültige, jeweils genau einmal angenommene und bei Ausführung
mit den erwarteten Schritten veröffentlichte Bewegungen. Eine Antwort
auf eine gesperrte oder abgewiesene Zeile reicht nicht. Keine
Unterbrechung durch Bedienung, Diagnose, Neustart, Pause, Rückzug,
Scan, Startline, Abschluss, Einstellungswechsel, eigene Heizwartung
oder weitere Produzenten. Die beiden regulären Leseorte sind der
Einstieg in die äußere Schleife und der zweite Besuch bei `NotBusy`
nach der Temperaturprüfung.

* Bei der Annahme von N17 darf im [Befehls-FIFO](wait_preheat.md)
  mit zwei Plätzen höchstens der unmittelbar vorherige Befehl N16
  stehen. Der erste Fall in der Tabelle bedeutet, dass N16 noch
  auf Ausführung wartet.
* Nach ACK15 stehen höchstens elf Softwarebytes an. Vor ACK16 und
  vor ACK17 kommen jeweils höchstens 18 sonstige Bytes dazu.
  [Beide Antworten passen](wait_replyspace.md) selbst ohne einen
  einzigen TX. Die reguläre Schleife kann deshalb nicht wegen eines
  ausstehenden ACK17 vor der Ausführung zur Heizprüfung abbiegen.
* Vor N16 stehen höchstens fünf, vor N17 höchstens sechs der
  [40 Bewegungsplätze](wait_occupancy.md) im Puffer. Der kurze
  Heizweg beim Warten auf einen freien Platz scheidet ebenfalls aus.

| Eingang von N17 | Älterer Befehl im FIFO | Bewegung mindestens veröffentlicht vor der nächsten regulären Heizfreigabe |
|---|---|---|
| Äußerer Besuch | N16 | N16 |
| Äußerer Besuch | keiner | N17 |
| Zweiter Besuch bei `NotBusy` | keiner | N16 |

Beim zweiten Besuch war die Temperaturprüfung schon vorbei. Die
leere Befehlsqueue setzt hier die Ausführung von N16 voraus.
Diese untere Grenze bleibt bestehen, auch wenn erst eine spätere
Antwort den Vordergrund aufhält. Direkt am Speichern von ACK17 im
ersten Tabellenfall darf die Bewegungsqueue noch leer sein.

## Wie lange N16 nicht fertig sein kann

Ab dem ersten X gelten die [Bedingungen der fortlaufenden
Paketrechnung](wait_wireprefix.md) für den Fünf-Paket-Host,
die X-Fenster, den UART und die geordneten Bewegungslinien.
Bei bis zu 18 Zusatzbytes vor ACK16 beginnt N21 spätestens
**5.908 Takte vor X31 von N16**. Der fünfte Byteabschluss liegt
mindestens 2.708 Takte davor. Die obere Grenze für den Abschluss
der ersten fünf Bytes wird auch bei unbekannter Wartezeit des
Hosts auf ACK16 eingehalten. Eine eigenständige Pause des Hosts
nach der Freigabe ist ausgeschlossen.

Vor dem letzten X von N16 kann N17 auch bei nahtlosem Anschluss
nicht aktiviert werden. In der direkten Variante stehen nach
Einreihung von N17 beide Bewegungen in der Queue. Die Differenzen
31 und 30 verhindern die Zusammenlegung. Steht N15 noch davor,
bleiben auch dessen Platz und gegebenenfalls Aufwärmeinträge erhalten.
Läuft schon eine Bewegung, überspringt der reguläre Timer1 den
Z-Wartetest für die nächste Übernahme.

### Was die UART bis X31 abgegeben haben muss

Diese Folgerung verlangt zusätzlich durchgehenden Empfang **ohne
früheren Verlust bis einschließlich des erkannten zehnten Starts**,
ohne Löschen oder fremde Entnahme. Sie ist keine Voraussetzung
für die Rechnung über die ersten fünf Byteenden.

Neun Bytes sind bis Takt 5.760 ab N21-Beginn fertig. Bei Erkennung
608 Takte vor Byteende folgt der zehnte Start bei 5.792. Dann darf
das Schieberegister kein fertiges Byte mehr enthalten. Höchstens
zwei fertige Bytes warten noch im FIFO. Also müssen bereits sieben
N21-Lesungen abgeschlossen sein. Ein älterer Rückstand kann den
Bedarf nicht verkleinern. Die Differenz bis zum frühestmöglichen
X31 beträgt noch 116 Takte.

Der Prüfer lässt die ersten sechs Entnahmen im [Empfängermodell](wait_overlap.md)
jeweils einen Takt vor dem letzten zulässigen Start enden. Bei der
siebten prüft er beide Gleichstandsregeln. Bei 5.791 bleibt alles
erhalten. Bei 5.792 muss die Entnahme gewinnen. Bei 5.793 oder
ausgelassener siebter Entnahme verwirft der Empfänger das neunte
Byte (Index 8). Die Rechnung sagt nichts über den späteren
Softwarepuffer oder die Annahme von N21 durch den Parser aus.

## Folge für das Adresspaar am Z-Test

Der [Vier-Bild-Vergleich](wait_live.md) setzt beim geschützten
Belegungstest einen vorhandenen Platz voraus. Diese Bedingung
ergibt sich im beschriebenen gemeinsamen Fenster. Im alten Timer1
kann vor dem Test kein anderer Timer1 den Platz entfernen. Für die
regulären G1 und Aufwärmeinträge gilt QueueTaskId null. Das
[Sperrbit 7](faultflags.md) bleibt unter den geprüften Bedingungen
für Objektbesitz, Register, Index und Stack frei.

Im Testgitter mit ausgeglichenem Start, konstantem nominalem Z = 256,
aktivem Ausgleich und den [SenseOffset-Bedingungen](wait_job.md)
beträgt der bewegliche negative Rückstand bis N17 null, der positive
höchstens 32 Schritte. Ein tatsächlicher Z-Wartegrund oberhalb von
320 liegt damit nicht vor. Eine Korrektur kann noch offen sein.

Wird bei `0xec26 × 0xe438` ein TX bis 84 Takte ausgewählt, gelten
zusätzlich die Voraussetzungen von [wait_live](wait_live.md).
Insbesondere ist bei TX kein Empfangsrückstand vorhanden, der erste
Byteabschluss fällt in den TX, die E-Uhr läuft autonom im geprüften
Intervall und die 10.196 gemeinsamen Phasen halten COMPB und Überlauf
zurück. Selbst ein E-Dienst mit 231 Takten vor RX lässt die zweite
Öffnung zu. Das erste RX endet nach höchstens **84 + 171 + 231 + 82
= 568 Takten**. Der Nachweis endet an dieser ersten Lücke.

## Übertragung auf spätere Antworten

Für die folgende Erweiterung wird der Zusatztext anders begrenzt.
**In jedem gleitenden Fenster von fünf Antwortabständen zusammen**
dürfen höchstens 18 Bytes hinzukommen, ebenso in den kürzeren
Anfangsabschnitten ab ACK15. Ab N20 hat das LF der fünftletzten
Antwort den Ring schon verlassen. Fünf Antworten von bis zu acht
Bytes und die Zusatztexte benötigen höchstens 58 der 63 Plätze.
Bis N19 reichen einschließlich des Anfangsbestands höchstens 57.
Die Grenze für die Häufigkeit der Zusatzausgabe wird vorausgesetzt.

Sei n die Nummer der betrachteten Bestätigung. Ihre Vorgängerbewegung
n − 1 gibt Paket n + 4 frei. Betrachtet wird wieder die Überschneidung
mit der regulären Heizfreigabe nach ACK n. Bei Wiederholungen im
Bewegungsplatz muss jede logische Bewegung in Reihenfolge alle
eigenen X-Flanken ausgeben.

* Für **ACK17 bis ACK50** scheidet Warten auf einen Bewegungsplatz
  durch die Belegungsrechnung aus. Vor der letzten X-Flanke des
  Vorgängers sind wenigstens sechs Bytes des Pakets n + 4 vollständig.
  Bis zum fünften Byteende bleiben mindestens 1.138 Takte Reserve.
* Für **ACK17 bis ACK269** ergeben sich 253 Zuordnungen. Bei freiem
  Bewegungsplatz sind mindestens die ersten vier Byteenden in allen
  253 und die ersten fünf in 165 Zuordnungen abgedeckt. Bei reiner
  ACK-Ausgabe sind alle zugehörigen Pakete vollständig auf der Leitung
  angekommen. Ab ACK51 bleibt der freie Bewegungsplatz eine eigene
  Bedingung. Die 253 Zuordnungen sind keine Adresspaare.

Die Erweiterung bezieht sich auf die Bewegungsbelegung während der
Byteenden. Für einen konkreten RX-Nachweis sind die zusätzlichen
Bedingungen am jeweiligen TX erneut zu prüfen.

## Nachprüfung

Mit aktiven Assertions, NumPy, NetworkX 3.4.2, [gebundenen Eingaben](../solo_auto.md#wiederholen)
und vollständiger geprüfter Fortschrittsdatei ab `research/task0032-ports`.
Quelle, Archive und Cache liegen außerhalb des Prüferverzeichnisses.

```sh
python3 -B joint/wait_arrival.py "$W/source" "$W/observer" "$W/progress.json" "$W/2995.zip" "$W/1431.zip" "$W/3000.zip" "$W/1436.zip" --cache "$W/bundle"
python3 -B -m unittest joint.wait_arrival_test joint.wait_wireprefix_test joint.wait_replyspace_test joint.wait_occupancy_test
```

Der Aufruf wiederholt die [Aktivierungsprüfung](wait_readyline.md)
mit den 16 gebundenen Berichten, dann die fünf weiteren Prüfungen.
Mit `--fresh` werden die 16 Berichte ebenfalls neu gerechnet.
Die [Tests](wait_arrival_test.py) prüfen unter anderem alle
verlustfreien FIFO-Belegungen zwischen den Ereignissen sowie die
beiden Befehlsplätze mit und ohne Aufschub. SHA-256 der sortierten
JSON-Zeile mit LF ist `b5896d65e07bb896d031fabac9f06a8a6f42e69530f34e1e1111319ec6d439d4`.

`conditional=True`, `prepared=True`, `firstGapOnly=True`,
`runHistory=False`, `physicalAcceptance=False`, `releaseProof=False`.
