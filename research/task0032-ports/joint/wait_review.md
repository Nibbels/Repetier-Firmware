# X44 · Gemeinsame Nachprüfung von Status, Bewegungsqueue und Timer1

[Ein Aufruf](wait_review.py) wiederholt zehn Prüfungen und verbindet
sie über identische Quellen, Eingaben, Berichte und Ergebnisse. Die
vier vollständigen Beobachtungen laufen auf Arduino #2995. Die
Bedingungen für weitere Verläufe stammen aus getrennten Prüfungen
für Arduino #2995 und #3000 sowie Native #1431 und #1436.

Ab `research/task0032-ports` mit aktiven Assertions, NumPy und
NetworkX 3.4.2. Die [Quellen, Beobachter und vier Archive](../solo_auto.md#wiederholen)
sowie die vollständige Fortschrittsdatei liegen unter `W`.
`out` enthält die [gebundene Binärspur und die vier Aufzeichnungen
mit den zusätzlichen Besuchen](wait_visits.md#wiederholen).
Alle Ausgabeverzeichnisse liegen außerhalb des Repositorys.

```sh
python3 -B joint/wait_review.py "$W/source" "$W/observer" "$W/progress.json" "$W/2995.zip" "$W/1431.zip" "$W/3000.zip" "$W/1436.zip" --cache "$W/bundle" --traces "$out"
python3 -B -m unittest discover -s joint -p '*_test.py'
```

Der Aufruf verifiziert den [bisherigen Berichtssatz](wait_bundle.md)
und erzeugt fehlende Einträge. `--fresh` erzwingt die erneute Berechnung
dieser 16 Einträge. Er ersetzt keine der langen Binärfahrten. Jede
Änderung einer gebundenen Spur oder einer Ergebniszeile bricht die
Prüfung ab. Die fünf Auswertungen der Fahrten können gleichzeitig
mit der [Prüfung der vollen Queue](wait_backlog.md) laufen. Die beiden
Timer1-Prüfungen benutzen deren geprüften Zwischenspeicher.

## Vollständige Fahrten

| Pause vor N238 | Höchstes Datenalter bei leerem RX in ms | Bytes nach dem zugehörigen letzten X | Bytes bei leerer Queue | Offene Paare an interruptfähigen Stellen, Besuche |
|---:|---:|---:|---:|---:|
| 0 ms | keine solche Abfrage | 0 | 0 | 3 |
| 200 ms | 176 | 0 | 0 | 6 |
| 275 ms | 250 | 44 | 0 | 7 |
| 500 ms | 475 | 110 | 89 | 10 |

* Die [Ausgaben](wait_actual.md) und die [tatsächlichen Uhren](wait_clocks.md)
  müssen für dieselbe Busy-Zeile dieselben beiden Grenztakte liefern.
* [Bytepositionen](wait_margins.md), [Heizfreigaben](wait_grants.md)
  und [Timer1-Besuche](wait_visits.md) verwenden dieselben Pausen.
  Zwischen keinem Freigabefenster und einem Paket liegen weniger
  als 5.447 Takte. An den acht verschiedenen offenen Paaren ist
  TX bei jeder beobachteten Gelegenheit ausgeschaltet.

## Bedingte Aussagen für weitere Zeitlagen

* Für den [Statuspfad](wait_notices.md) und den [Nachschub ohne
  zusätzliche Pause](wait_latebytes.md) werden 253 vollständige
  Paketenden erfasst. Der gemeinsame Prüfer wendet diese
  Nachschubannahme nur auf die Fahrt ohne Pause an.
* [Aktive innere X-Schritte](wait_activepath.md) erlauben die
  getrennte Prüfung kurzer und langer Aufträge. Bei wiederholtem TX
  kann der [vorherige Extruderdienst](wait_activegap.md) unter den
  dort geprüften Zusatzbedingungen eine Frist für den nächsten
  COMPA-Aufruf belegen. Die Prüfung kontrolliert die Zahl der
  Paarungen pro Modell und hält den Schluss bis zum ersten Abbau
  des Rückstands getrennt von den ganzen Fahrten.

SHA-256 der sortierten JSON-Zeile mit LF
`c877a08af7033c7b26307a06861e2a6b7ca9ab1a7d4aae4ceaad0625aea15188`.
Keine der Prüfungen entfernt bedingungslos ein allgemeines Adresspaar.
Ein Druckertest oder eine Freigabe lässt sich daraus nicht ableiten.
