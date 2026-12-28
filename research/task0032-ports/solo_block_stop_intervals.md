# RF2000 Solo · Vorhalt über einen inneren Halt hinweg

**Bei der Fahrt join1 stehen am ersten Eintritt in `drain()` noch drei Rückschritte aus.** Der [vollständige AVR-Lauf](solo_block_finish.md) auf #2995 liefert damit einen konkreten Fall außerhalb der früheren Restspanne von −2 bis 0. Vor dem letzten Vorhaltaufruf wartet ein einzelner Gegenschritt bereits 48.094 Takte. Der Vorhalt sinkt von zwei auf null. 2.930 Takte später ist die Richtung schon umgeschaltet. Der erste Schritt ist jetzt 51.024 Takte alt. Die drei steigenden Flanken folgen 176, 2.778 und 5.341 Takte nach Eintritt. Die bedingte Obergrenze für drei Restschritte ist 18.530 + 2 × 6.666 = **31.862 Takte** bis zur letzten Flanke.

## Wie lange darf der Halt bei X 4.937 dauern?

In vier der 44 Fahrten fällt die Rate bei X 4.937 auf null. In join1 und joinA0 ist die Queue noch belegt. Bei den beiden 400-ms-Kontrollen läuft sie leer. Zwischen dem letzten Vorhaltaufruf von N175 und dem ersten von N176 vergehen 1.796 oder 1.769.925 Takte. Beide Aufrufe haben Rate null. Der Faktor wechselt von 147 auf 150.

Für diese vier Fahrten erlaubt die [Intervallrechnung](solo_block_intervals.md) alle Zwischenwerte bei Ratenquadraten und Dauern. Am Ende von N175 bleibt vor der Nullbuchung nur der Zustand Vorhalt 2, Saldo 0, Richtung rückwärts. Die Buchung fordert zwei Rückschritte. Die zweite Nullbuchung lässt das Ziel und eine laufende Frist unverändert. Bis zur nächsten Grundbuchung verbleiben danach mindestens 46.659 Takte. Unter den [Dienstannahmen](solo_block_jitter.md#voraussetzungen) sind beide Pulse spätestens **26.251 Takte nach der ersten Nullbuchung** ausgegeben. Das gilt für jeden positiven ganzzahligen Abstand zwischen den beiden Aufrufen, solange die Zuständigkeit durchgehend erhalten bleibt und keine weitere Buchung dazwischenkommt. Eine beliebige Änderung der Hostpause kann bereits die vorhergehende Bewegung ändern.

Der [Prüfer](solo_block_stop_intervals.py) überprüft die Zusammenfassung zu einem einzigen Intervall. Bei halboffenen Intervallen kann zum Takt 26.251 der letzte Puls gerade noch ausstehen. Bei 26.252 bleibt nur Saldo null. Bei jeder längeren Pause ändern sich bis zum nächsten Aufruf weder Richtung noch Saldo oder Alter einer offenen Anforderung. Die Gegenproben verwerfen einen gehaltenen Einzelschritt, einen verbleibenden Vorhalt und eine fehlende Frist.

## Ganze G1-Profile verbinden

Die [Rekonstruktion der Vorschau](solo_block_visibility.md) liefert vor dem Wurzelziehen für jeden X-Schritt das Quadrat der Rate. Der [Vergleich](solo_block_splice.py) ordnet jeder der 256 Zeilen ihre Folge aus diesen Quadraten, Verstärkungen und Grundbuchungen sowie das erreichte Quadrat am Ende zu. Gleiche Folgen mit gleichem Ende zählen einmal. Die nächste Zeile muss mit genau diesem Wert beginnen. Bei einem Halt gehört der auslaufende Nullaufruf zur alten, der anlaufende zur neuen Zeile. Damit lassen sich beide Verläufe in derselben Rechnung behandeln.

Die Rechnung übernimmt am Übergang alle möglichen Vorhalte, Salden, Richtungen, Fristen und Alter. Für gleiche Zustände gelten wieder die ungünstigsten Werte. Die Anzahl der Folgen ergibt sich je Endwert aus der Summe der bis zum jeweiligen Anfang möglichen Folgen. Sie zählt rechnerisch passende Ratenprofile. Die reale Warteschlange muss diese Kombinationen nicht sämtlich herstellen können.

| Eingaben | Durchgehende Profile | Profile mit Halt | Offene E-Schritte | Größtes Alter in Takten |
|---|---:|---:|---:|---:|
| 23 Fahrten F5880 auf #2995, Zeiten des jeweiligen Profils | 165 | 86 | −3 bis +4 | 213.734 |
| Dieselben, Zeiten aller Profile der jeweiligen Zeile | 165 | 86 | −5 bis +4 | 404.922 |
| 44 Fahrten einschließlich halbem Zuschlag, Zeiten des jeweiligen Profils | 2.448 | 856 | −3 bis +4 | 215.224 |
| Dieselben, Zeiten aller Profile der jeweiligen Zeile | 2.448 | 856 | −5 bis +4 | 405.383 |

Jedes Intervall zwischen Buchungen darf unabhängig jede ganzzahlige Dauer zwischen Minimum und Maximum aus der angegebenen Gruppe an der gleichen Stelle der Zeile annehmen. Die Zeit zwischen den beiden Nullaufrufen bleibt nach oben offen. Bei den weiter gefassten Zeiten kann vor dem ersten Nullaufruf noch Arbeit übrig sein. Direkt danach sind zwei bis fünf Schritte rückwärts fällig. Solange keine neue Arbeit eintrifft, ergibt die größte Restfrist zuzüglich 6.666 je Folgepuls 34.742 Takte für F5880 beziehungsweise 35.212 über alle Profile. Für kürzere Abstände gibt die Rechnung die verbleibende Frist und die offenen Schritte an die nächste Zeile weiter.

## Wenn auch innerhalb einer Zeile die Rate frei variiert

Die frühere [Rechnung über einzelne Schritte](solo_block_intervals.md) bleibt zum Vergleich erhalten. Mit einer maximalen Änderung des Ratenquadrats um 457.140 pro X-Schritt ergibt sie folgende äußere Grenzen. Je Ereignis dürfen sich Zeit und Rate unabhängig ändern.

| Gruppe | Offene E-Schritte | Größtes Alter in Takten |
|---|---:|---:|
| 20 Fahrten F5880 auf #2995 ohne inneren Halt | −5 bis +11 | 1.507.857 |
| 40 Fahrten ohne inneren Halt | −6 bis +12 | 1.654.204 |
| Drei Fahrten F5880 auf #2995 mit Halt | −3 bis +5 | 171.599 |
| Alle vier Fahrten mit Halt | −3 bis +5 | 171.599 |

Die größte Gruppe ohne Halt erlaubt ohne Beschleunigungsgrenze −11 bis +14 bei höchstens 1.732.560 Takten. Alle Alterswerte laufen bis zum Puls oder zur Rücknahme. Die Ergebnisse setzen die angegebene Geometrie, die zeitlichen Bereiche und kontinuierlichen E-Dienst bei I = 36 voraus. Der gemeinsame Nachweis dieser Voraussetzungen über andere Aufträge und die mechanische Bewertung bleiben offen.

## Wiederholung

Die [28 früheren Fahrten](solo_block_intervals.md#gegenproben-und-wiederholung) und [16 vollständigen Fahrten an den acht Wechseln](solo_block_finish.md#wiederholung) vorbereiten. Die Prüfung umfasst 313.592 Ereignisse, darunter je Fahrt 734 Grundbuchungen. Sie vergleicht alle Einzelfolgen mit der Rechnung bei festen Zeiten, überprüft die beobachteten Zustände vor jeder Buchung sowie beim Entleeren und gleicht sie mit den jeweiligen gemeinsamen Grenzen ab.

```sh
python3 -B "$R/solo_block_stop_intervals.py" "$OBJDUMP" "$g/reference" "$g/half" "$BLOCK_ROOT" "$GAP_ROOT" "$SUPPLY_ROOT" "$out/booking.json" "$p"
```
