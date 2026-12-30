# X44 · Leere Kopfprobe nach Ende des letzten Bytes

**Die Altersprüfung eines V2-Teilpakets benötigt keine vorausgesetzte
UDR-Lesefrist von 1.279 Takten.** Unter den unten genannten Bedingungen
beträgt das Alter höchstens **188 ms**. Dies schließt eine erste
Wiederholungsanforderung wegen der 201-ms-Frist aus. Eine Garantie
gegen Empfangsüberlauf oder eine allgemeine Frist für die Veröffentlichung
folgt daraus nicht.

## Schnitt im Empfang

Arduino #2995, reguläres [V2-Profil](wait_activeparse.md), intakte
Objekte, RX-Ring und Stapel. Kein älterer Fehler. Bis zur betrachteten
Probe gehen keine Bytes verloren und jedes gelesene Byte wird in
Reihenfolge vor RETI eingetragen. UART0 mit RXCIE0, 8N1, kein Reset,
mindestens 640 Takte zwischen allen Byteenden, innerhalb eines Pakets
genau 640. Ein ungelesenes Byte macht RX spätestens eine Taktgrenze
nach Ende sichtbar. Bei Rückstand bleibt RX an jedem zulässigen
Auswahlpunkt sichtbar, auch nach Rückkehr vom Lesen des Vorgängers.
Höchstens drei fertig empfangene Bytes gleichzeitig. Kein zweiter Leser.

Die [Zeitprobe](wait_activehead.md) zum ersten entnommenen Paketbyte
darf alt sein. Relevant ist die spätere Leerprobe bei unvollständigem
Paket. Die zugehörige Uhrprobe liegt vor dem Laden des Kopfes.
War das letzte Byte schon eingetragen, kann der Ring dabei nicht leer
erscheinen. Wäre es auch entnommen, wäre das Paket abgeschlossen.
Bleibt die Probe nach dem letzten Byteende dennoch leer, ist das
letzte Byte noch ausstehend. Bis zu dieser Probe können höchstens
zwei ältere Bytes davor gelesen werden. Spätere Pakete dürfen den
Rückstand nicht überholen. Endet das letzte Byte erst nach der
Uhrprobe, benötigt das Alter keinen zusätzlichen Zuschlag.

## Bis zum ersten offenen Vordergrundbefehl

Der [Prüfer](wait_activeend.py) übernimmt die
[Dienstgrenzen](wait_activequota.md) schon ab der ursprünglichen
Auswahl des äußeren Dienstes. Das kann vor dem Paketende liegen.
Ein mit dem Byteende konkurrierender Dienst zählt noch zum Vorlauf.
Die [Timer1-Grenze](wait_activeamort.md) kostet 13.628 einschließlich
der drei möglichen zusätzlichen A. Während Timer1 veröffentlicht
der Vordergrund nichts. Höchstens 63 schreibende TX und ein leerer
Dienst sind möglich. Dazu kommen die regulären Quoten für A, B,
Überlauf und RX. Die gesamte Dauer ist höchstens 33.456 Takte.
Ein anderer alleiniger Vektor passt ebenfalls in diese Grenze.

Bis zur ersten zulässigen Vordergrundauswahl mit sichtbarem RX
reichen damit 1 + 33.456 + 1.000 Takte. Das enthält den laufenden
oder wieder aufgenommenen Vordergrundbefehl, die anschließende
Sperre und die EEPROM-Zuschläge. Eine schon davor liegende Probe
ist damit ebenfalls abgedeckt.

## Alle weiteren Auswahlen bis zur leeren Probe

Vorausgesetzt sind die regulären Timer1-Wege der
[Öffnungsrechnung](wait_activecharge.md), auch bei offener Korrektur.
Gezählt wird bis zur Uhrprobe im Vordergrund ohne laufende ISR.
Solange das letzte Byte fehlt, kann TX keine offene Stelle gewinnen.
Das gilt auch in Timer1. Ein eingeschobener RX-Dienst muss ein
älteres Byte gelesen haben.

Die geprüfte Vordergrundanalyse enthält 107.545 Zustände und 122.785
Kanten. Der Prüfer berechnet die gesperrten Aufrufe von innen nach
außen neu. Jede relevante EEPROM-Stelle kostet vier zusätzliche
Takte, jede A-Freigabe bei `0x2ee72` im Vordergrund weitere
631 = 231 + 400. Für 32 offene Befehle reichen so 2.707 Takte.
Für jede Restgruppe mit n von 0 bis 31 genügen 1.940 + 400n.
Teile den Pfad jeweils vor der nächsten offenen Stelle. Mit N
offenen Befehlen, i Freigaben und der tatsächlichen Eigenzeit F gilt
daher **F + 631i ≤ 1.940 + 400N**. Gesperrte Aufrufe bleiben bei
ihrem Aufrufer. Eine Höchstzahl für i ist entbehrlich.

Seien H und Q die Anzahl und der Summenpreis der regulären A, B und
Überläufe. Sei s die Zahl der Timer1-Öffnungen nach Abzug der dortigen
A-Freigaben. Wie in der Öffnungsrechnung ist
`N ≤ H + 2 + i − 3s/4`. Die 226s Takte für Timer1 passen in die
eingesparten 300s. Die 231i zusätzlichen A-Takte und die 400i
zusätzlichen Vordergrundtakte sind bereits erfasst. Damit folgt

`t ≤ 1.940 + 400(H + 2) + Q + 2 × 82`.

Für n B-Plätze sind 593n + 510 Takte eine lineare Obergrenze.
Mit den ungerundeten Quotienten folgen zunächst 14.816 Takte.
Wiederholtes Einsetzen der genauen ganzzahligen Quoten **von oben**
ergibt 13.066. Der [Gegentest](wait_activeend_test.py) durchsucht
alle ganzzahligen Schnitte bis zum Doppelten der Anfangsgrenze,
auch für den Vorlauf.

## Gemeinsames Alter

Verwendet wird aus der [ersten Probe](wait_activehead.md) nur die
Schranke bis zum ersten Byteende, die selbst von keinen späteren
RX-Diensten abhängt. Bei Ausgabe von `wait` gilt die
[Summengrenze für reguläre X-Segmente](wait_activeamort.md) mit
mindestens 30 Schritten, fester Skala und positiver innerer Wurzel.
Bis zur Leerprobe sind nach dem ersten Ende höchstens
21 × 640 + **47.523** Takte zu ergänzen.

| Erste positive Probe | Erstes Byteende ab Zeitprobe bis | Alter in Takten bis | Alter in ms bis |
|---|---:|---:|---:|
| Erste Abfrage | 80.663 | 141.626 | 11 |
| Zweite Abfrage ohne Ausgabe | 1.107.979 | 1.168.942 | 75 |
| Zweite Abfrage nach `wait` | 2.911.386 | 2.972.349 | 188 |

```sh
python3 -B -m unittest joint.wait_activeend_test
python3 -B joint/wait_activeend.py "$SOURCE" "$W/2995.zip" | tail -1 | sha256sum
```

SHA-256 der letzten Zeile samt LF
`c9ce9ad675647e856758eef19c0d9284918b09ee2ae44a20364b5b6b78216380`.
Die Schranke ist an das benannte Bild und die Voraussetzungen gebunden.
Keine Hardwarefreigabe.
