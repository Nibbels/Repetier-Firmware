# X44 · Nachprüfung des Heizpaars

**Beim ersten wartenden TX in fortgesetzter Fahrt ist das Paar
`0x2d216 × 0xe438` auf allen 10.196 gemeinsamen Phasen abgedeckt,
wenn kein gleichzeitig fälliger nominaler Z-Schritt an der E-Aufnahme
warten muss.** Die [E-Rechnung](step_capacity_flow.md) schließt diesen
Aufschub mit Advance unter anderem für die beiden 256-G1-Muster als
periodische Schrittfolgen aus. Im ungünstigsten verbleibenden Fall
ohne diese Bedingung genügt stattdessen eine erste COMPA-Auswahl
ab Takt **1.040**. Die vorige Obergrenze war 1.320.

Die Aussagen gelten für das verknüpfte RF2000-X44 aus Arduino #2995.
Sie setzen die [Rückstandsgrenzen](ready_age.md) und die dort
aufgeführten Bedingungen ab der ersten Öffnung im laufenden Timer1,
das gemeinsame Taktraster, reguläre Vergleiche und die normale
Vorgeschichte an den letzten Vordergrundbefehlen voraus. Die Rechnung
endet an der ersten Empfangslücke. Die unabhängige breite Rechnung
und der Fall eines erst später angebotenen TX bleiben getrennt.

| Fall bei TX bis 84 | Ergebnis für das Heizpaar |
|---|---|
| COMPA zwischen erstem NOP und TX | [Alle Phasen](booking.md) |
| COMPA unmittelbar vor IN, danach keines bis TX | [Alle Phasen](step_grant.md) |
| Übrige Fälle, Z-Aufschub oder markierter E-Aufschub | [Alle Phasen](step_wire.md) |
| Rest null, E-Aufschub ohne gleichzeitig fälliges Z | [Alle Phasen](step_wire.md) |
| Rest null, E-Aufschub bei gleichzeitig fälligem Z | [Drei getrennte Fristen](step_wire.md) nach Advance und Richtung |

Ein drittes Byteende frühestens 1.305 Takte nach TX genügt auch in der
letzten Zeile. Mit dem primären Rückstand von 691 Takten für RX
und 1.523 für B/O bleiben ohne weitere Frist höchstens 3.579 Phasen
beim Rückwärtsaufschub. Der zusätzliche Abstand zur frühesten Rechnung
liegt dort zwischen 10 und 25 Takten. Bei TX bis 74 sind es höchstens
15 Takte. Das ist eine hinreichende Zeitbedingung im Modell und keine
Anforderung an die Hostsoftware.

## Wiederholung und Geltung

Der [gemeinsame Lauf](step_run.py) setzt auf den
[bestätigten Phasenmasken](progress.md) auf. Er verbindet die
[alte Timer1-Uhr](step_clock.md), den [Eintritt](step_grant_entry.md),
[alle Aufschübe](step_retry.md), die [neun E-Wege](step_capacity.md)
und die [Timer3-Flanke](step_grant.md). Er prüft erst die vier
Modelle ohne zusätzliche A-Vorgabe, jeweils regulär und unter Z15.
Für spätere TX ohne die Annahme eines ersten Angebots sinkt bei
fortgesetzter Fahrt die hinreichende alleinige A-Frist von 1.320
auf 1.315. Im breiten Modell sinkt sie von 1.341 auf 1.336.
Das Paar bleibt in beiden allgemeinen Zählungen enthalten.

Bei Ausschluss des gleichzeitigen Aufschubs bleiben von den 20 Paaren
des ersten Angebots in der Zeile 691 / 1.523 noch 19. Diese zählen
130.543 Paar-Phasen. Für sie genügen höchstens 473 Takte A-Frist.
Die Zeile 968 / 1.206 enthält dann 15 Paare mit 112.269 Paar-Phasen.
Die [weitere Prüfung](step_gate.md) verwendet die exakten Timerphasen.
Es gelten die [Eingaben der gemeinsamen Prüfung](../solo_auto.md#wiederholen)
einschließlich der unveränderten Dateien für die beiden Bewegungsmuster
im Quellstand. Ab `research/task0032-ports` ausführen.

```sh
python3 -B joint/step_run.py "$W/source" "$W/observer" "$W/2995.zip" "$W/1431.zip" \
    "$W/cache" "$W/pruefung.json" --jobs 5 --report "$W/heizpaar.json"
python3 -B -m unittest discover -s joint -p 'step*_test.py'
```

Der Befund beruht auf einer bedingten Softwareprüfung. Er belegt weder
eine bestimmte Ankunftsgeschichte noch eine physische Abnahme.
`releaseProof=False`.

## Bestätigtes Ergebnis wiederverwenden

Ein und fünf Prozesse lieferten für beide geprüften Eingabeberichte
denselben SHA-256-Wert
`777046311079b01f44ffcf43cc81aa84bd89a00ddfe9a8a6a5450bd3d5ac439a`.
Die [schnelle Wiederholung](step_accept.py) berechnet beim ersten
Aufruf das Ergebnis, verifiziert es und speichert es lokal. Beim
nächsten Aufruf prüft sie wieder alle Eingaben des Hauptberichts, die
Profilquellen, die hier verwendeten Prüfer, die Modellmenge und den
genauen Ergebniswert. Die [Tests](step_accept_test.py) verändern
Prüfprogramme, Berichte und Geltungsbereich einzeln.

```sh
python3 -B joint/step_accept.py "$W/source" "$W/observer" "$W/2995.zip" "$W/1431.zip" \
    "$W/cache" "$W/pruefung.json" --jobs 5 --report "$W/heizpaar.json"
```

Lokal dauerte der erste Aufruf über dem vorhandenen Hauptbericht
74 Sekunden, die Wiederholung etwa drei Sekunden. Eine Wiederholung
mit `--refresh` berechnet die Projektion über den beiden bestätigten
RX-Basisberichten neu. Bei einem anderen Firmwarebild muss die
Gültigkeit erneut geprüft werden.
Weder Archive noch generierte Berichte gehören ins Repository.
