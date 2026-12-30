# X44 · Wann der Referenzhost nach ASCII mit N15 beginnt

**Der simulierte Host wartet für N15 auf sieben Befehlsaufrufe und
einen Zeitabstand. Eine Bestätigung von N14 fordert er nicht.**
Vom Byteende des LF von N14 bis zum ersten Byteende von N15 liegen
mindestens **250.641 CPU-Takte**. Diese Aussage über den
[Referenzsender](../solo_endpoint_binary.py) für Arduino #2995 gilt
weder für einen realen Server noch für die Firmware allein.

## Senderegel

Der [Prüfer](wait_activeascii_host.py) verwendet die Methoden von
`Stream`, `Print` und [Route](../solo_route.py). Die beiden ASCII-Blöcke
enthalten 4 und 64 Bytes. Bei Freigabe zur Zeit A hat Byte i ab Index
null das Ende `A + 10.000 + 640i`. Das gilt auch über Zeilengrenzen
innerhalb eines Blocks. Im zweiten Block belegt `N14 M110*22` mit LF
die Indizes 52 bis 63, also A + 43.280 bis A + 50.320.
Zwischen den Blöcken gilt eine gesonderte Freigabe.

Am äußeren Schleifenkopf ohne `skip` müssen nach G28 ein Aufruf und
nach dem zweiten Block insgesamt sieben Aufrufe von
`Commands::executeGCode` gezählt sein. Außerdem müssen die Liste
geplanter Byteenden und das simulierte UART-FIFO leer sein.
Beim ersten passenden Besuch merkt sich der Host den Takt M.
Ein späterer passender Besuch C löst erst bei `C − M > 240.000`
die nächste Sendung aus. Ein Aufruf genau auf der Grenze reicht
nicht. Die Bedingung enthält keine Prüfung des Software-Empfangsrings,
der Zeilenzähler oder der Ausgabe.

Für N15 bis N19 vergibt der Host sofort fünf Plätze. Hier bezeichnet
C + 10.000 den Paketbeginn. Das erste Byte endet bei C + 10.640,
N15 endet bei C + 24.080. Schon mit M frühestens beim letzten ASCII-LF
folgt der Mindestabstand. Die [Gegenprobe](wait_activeascii_host_test.py)
verwendet leere Ausgabe und sieben synthetische Dispatch-Ereignisse.
Sie prüft nur die Hostentscheidung. Sie belegt keine ausführbare
Druckerhistorie mit genau diesem Abstand.

**Rückstand.** Wenn die sieben Aufrufe zu den ersten sieben regulär
aus dem Ring entnommenen ASCII-Zeilen bis einschließlich M114 gehören,
können noch höchstens zwölf Bytes von N14 vorliegen. Zusammen mit den
ersten fünf V2-Paketen sind das höchstens **122 Bytes**. Weitere
Freigaben setzen die [nummerierten Bestätigungen](wait_activecredit.md)
ab N15 voraus. Der gesunde [Parserzustand nach N14](wait_activeparse.md)
und das Ausbleiben fremder oder verspäteter nummerierter Antworten
bleiben gesonderte Voraussetzungen.

## Vier aufgezeichnete Simulationen

Der Prüfer gleicht die Byteenden, die UDR-Lesungen und die Zeitmarken
mit allen vier [geprüften Fahrten](wait_actual.py) ab. Die Pause wirkt
erst vor N238. Das Schiebeende der Ausgabe folgt aus den UDR-Schreibzeiten.

| Ereignis | Takt in allen vier Fahrten |
|---|---:|
| LF von N14 eingegangen | 114.679.215 |
| Hostmarke M | 120.232.375 |
| LF des unnummerierten `ok` vor `ok 15` ausgesendet | 120.241.440 |
| Freigabe C | 120.474.342 |
| Beginn N15 | 120.484.342 |
| Erstes Byteende N15 | 120.484.982 |

Die beobachteten 5.805.767 Takte zwischen den beiden Eingangsereignissen
sind keine allgemeine Zeitgrenze.

Ab `research/task0032-ports` mit aktiven Assertions, NetworkX 3.4.2
und den vier Paaren `pause-*.json` und `pause-*.obs` aus der Fahrtenprüfung.

```sh
python3 -B -m unittest joint.wait_activeascii_host_test
python3 -B joint/wait_activeascii_host.py "$W/traces" | tail -1 | sha256sum
```

SHA-256 der letzten Zeile samt Kennung und LF
`71c0c96995a9d76ed23ff2307471cfb2469f4d1a5048dc2df58b87f6b021388d`.
Keine Hardwarefreigabe.
