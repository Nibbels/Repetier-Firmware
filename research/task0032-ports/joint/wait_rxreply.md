# X44 · Mindestzeit vom letzten V2-Byte bis zur neuen Sendefreigabe

**Vor der ersten Veröffentlichung von ACK15 oder der Ausführung von
N15 liegen mindestens 1.362 Takte nach dessen letztem Byteende.**
Das ergibt C + 25.442. Die [Empfangsfrist](wait_rxv2.md) endet
beim Lesen von UDR0. Die folgende Rechnung betrifft die Arbeit bis
zur Antwort, also einen anderen Zeitpunkt.

Für Arduino #2995 gilt der [normale V2-Parser](wait_activeparse.md)
mit gesundem Ring und in Reihenfolge bearbeiteter Eingabe. Druckphase
0 oder 1, freier Befehlsplatz und regulärer, alleiniger Vordergrund
ohne Abbruch, Neustart oder Ersatzausgabe. Für den Weitertransport
gelten die [Zuordnung der Antworten](wait_activecredit.md) und die
Schiebezeiten des Referenzhosts. Eine Antwort darf ausbleiben.

1. Ab dem letzten Byteende braucht der [erfolgreiche RX-Dienst](wait_rxenqueue.md)
   einschließlich Ablage und RETI mindestens 82 Takte. Erst danach
   kann der Vordergrund das neue Byte in den Parser geben.
2. Der [Prüfer](wait_rxreply.py) führt für alle 254 Pakete mit
   Folgefreigabe den Übergang ab `0xf670` bis `0xf512` aus. Zwei
   Schreibplätze, zwei mögliche Belegungen und beide Druckphasen
   ergeben 2.032 Ausführungen. Jede Kante stimmt mit den Taktkosten
   des verknüpften Programms überein. Das Minimum beträgt 1.280.
   Das vorgemerkte ACK kann erst nach Rückkehr aus dem Leser in den
   Sender gelangen. Auch der Dispatcher kann vorher nicht laufen.
3. Das vollständige ACK belegt sieben oder acht Zeichen auf der
   Leitung. Jedes braucht 640 Takte. Vor dem ersten Byteende des
   nachrückenden Pakets liegen nach dem LF noch zweimal 640 Takte.
   Die Rechnung lässt alle weiteren Kosten der Ausgabe, die
   Vordergrundrückkehr und jeglichen Rückstand weg.

| Auslöser | Veröffentlichung frühestens | LF ausgeschoben frühestens | Erstes Byteende fünf Nummern später frühestens |
|---|---:|---:|---:|
| N15 bis N99 | 1.362 | 5.842 | 7.122 |
| N100 bis N268 | 1.362 | 6.482 | 7.762 |

Alle Werte zählen ab dem letzten Byteende der auslösenden Zeile.
Bei ACK15 ergibt die Freigabe allein C + 31.202. Der bereits
eingeplante Block bis N19 hebt den frühesten Eingang von N20 auf
C + 81.040 an. Eine späteste Ankunft ergibt sich hieraus nicht.
Keine Freigabe für Server oder Hardware.

```sh
python3 -B -m unittest joint.wait_rxreply_test
python3 -B joint/wait_rxreply.py "$SOURCE" "$ZIP2995" | sha256sum
```

SHA-256 der Ergebniszeile samt LF
`3782a6bf3739ef1a31db048240506826da31e0a2a48f3c0dea7e683f2eb6df28`.
