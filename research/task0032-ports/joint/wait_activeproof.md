# X44 · Gemeinsame Prüfung der beiden direkten Sperren

**Bei TX an `0xe802` sind die beiden direkten Sperren bis zur ersten
abgebauten Empfangslücke im [V2-Profil](wait_activepair.md) unter den
dortigen Uhren und Betriebsbedingungen abgedeckt.** Die Einstellungen
bei `0x1168a` sind dann unerreichbar. Bei `0x27812` verbleibt für die
volle Abschaltung nur der Transportstopp. Für den nächsten Timer1
ab Takt 1.247 erfolgt die erste Lesung spätestens bei 1.279. Ohne
Aufteilung des Auftrags reichen 1.243 für eine Lesung bis 1.275.

Ist die [Z-Korrektur schon am Ziel](wait_activesettled.md), darf Timer1
auch sofort eintreten. Dieser zweite Weg gilt auf #2995 unter den
eigenen Bedingungen für alle vier Abschaltgründe. Bei noch offenem Z
und früherem Timer1 muss die Vorgeschichte den Fall ausschließen
oder eine engere Rechnung den Empfang belegen.

## Was gemeinsam geprüft wird

Der [Prüfer](wait_activeproof.py) vergleicht 18 vollständige Ergebniszeilen
einschließlich Kennung, soweit vorhanden, und LF mit den hinterlegten
SHA-256-Werten. Er prüft Archiv, Bildreihenfolge, Phasen, Bytezahl,
Sendefenster, Zeitprobe, Rückweg und Geltungsbereich zusätzlich auf Übereinstimmung.

| Teilfrage | Prüfungen |
|---|---|
| Welcher TX und welcher Rückweg? | [Erster TX](wait_activefirst.md), [COMPB](wait_activegrid.md), [ausgeglichenes Z](wait_activesettled.md) einschließlich [Timer1-Rückweg](wait_activereturn.md) |
| Welche Sperre kann wie lange wirken? | [Einstellungen](wait_activesettings.md), [Aufrufer](wait_activedirect.md), [Heizuhr](wait_activelease.md), [gemeinsame Fristen](wait_activepair.md), [Übertragung auf vier Bilder](wait_activeimages.md) |
| Welche vorausgehende Störung ist nötig? | [Verlustbits](wait_activeloss.md), [blockierende Ausgabe](wait_activeblock.md), [Wiederholung](wait_activereplay.md), [Teilpakete](wait_activepartial.md), [Zeitprobe mit wait](wait_activestamp.md) |
| Welche Senderfristen gelten? | [Abfragen](wait_activepoll.md), [Senderentnahmen](wait_activegap_tx.md), [Zeitgrenzen](wait_activeclock.md) |
| Wie weit reicht die Fortsetzung? | [Wiederholte Empfangsfenster](wait_activeafter.md), [Rückkehr zu den Aufrufern](wait_activebridge.md) |

Die Prüfung der Verlustbits liest vier gespeicherte Fahrten. Die Prüfung
der gemeinsamen Fristen verwendet direkt die beiden überprüften Ergebnisse
für Aufrufer und Heizuhr. Der Bildvergleich überträgt nur die dort
genannten lokalen Aussagen. Für die Vorgeschichte und Fortsetzung
bleibt Arduino #2995 maßgeblich. Eine vollständige Ausführung ab Start,
die allgemeinen Paarlisten und die Hardwarefreigabe bleiben offen.

## Nachprüfung

Ab `research/task0032-ports` mit aktiven Assertions, Python 3.12 und
NetworkX 3.4.2. SOURCE enthält die [Quellen](wait_activedirect.md)
zu `1b16d032`, TRACES die vier Paare `pause-{0,200,275,500}.json`
und `.obs` aus der [Fahrtenprüfung](wait_activevisits.md). Unter W
liegen die vier [unveränderten Archive](wait_activeimages.md) in der
Reihenfolge Arduino, Native für `1b16d032`, dann Arduino, Native für
`c48c392c`. Bei getrenntem Sketch zusätzlich `--sketch "$SKETCH"`
mit dem Elternverzeichnis von `Repetier` angeben. Ein bis vier parallele
Prozesse sind möglich. Die Bildprüfung des ersten TX läuft darin seriell.

```sh
python3 -B -m unittest joint.wait_activeproof_test
python3 -B joint/wait_activeproof.py "$SOURCE" "$TRACES" \
    "$W/2995.zip" "$W/1431.zip" "$W/3000.zip" "$W/1436.zip" \
    --jobs 3 > "$W/proof.json" && sha256sum "$W/proof.json"
```

SHA-256 der sortierten JSON-Zeile mit LF
`524cedde5bc2e5c4330c974169d44e119a8df06e195241803c3123a97183da11`.
Die [Gegenproben](wait_activeproof_test.py) prüfen auch unvollständige
Ausgaben, vertauschte Kennungen und unzulässige Freigabeaussagen.
