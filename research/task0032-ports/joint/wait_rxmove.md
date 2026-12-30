# X44 · Leerlauf vor C und erste Queue-Veröffentlichung von N15

**Bei der Hostfreigabe C ist `relaxTicks_` bereits null.** Für den
ersten optimierten G1 stehen damit vier Warteeinträge vor der Bewegung.
Mit den zusätzlichen Planerdaten unten ist der erste Eintrag frühestens
bei C + 38.308 möglich. Für eine erste verspätete Lesung bis einschließlich
Byte 46 der ersten fünf V2-Pakete bleibt die Queue bis zur jeweiligen
Lesefrist leer. Diese Zeitschranke ist für die Aussage über die vier
Warteeinträge entbehrlich.

## Leerlauf vor C

Arduino #2995, die vier [Vorgeschichten](wait_rxv2.md) bis C und die
Bedingungen der [Übergabe](wait_rxhandoff.md). Ab M bleibt der aktive
Zeiger null, die Queue leer und die Korrektur am Ort (1.432, 0, 256)
ausgeglichen. Der [Prüfer](wait_rxmove.py) verwendet keine nach C
aufgezeichneten Dienste.

* Zwischen M bei 120.232.375 und C bei 120.474.342 liegen 81 vollständige
  Timer1-Dienste. Das erste Flag bei 120.233.388 liegt 3.001 Takte
  nach seinem Vorgänger. Alle weiteren Abstände bis 120.473.468
  betragen ebenfalls 3.001. Jeder Dienst endet weniger als 1.000
  Takte nach seinem Flag. Das vorherige TOP 3.000, das vorläufige
  TOP 61.000 und das endgültige TOP 3.000 lassen kein weiteres
  anhängiges Flag während eines solchen Dienstes zu.
* Ein alter `stepperWait` könnte zunächst noch den regulären Leerlauf
  ersetzen. Die ausgeglichene Korrektur setzt `correctionDeadline()`
  auf null. Bei einem Nennwert ab 65.280 würde `firstTop` mindestens
  32.768 liefern. Ein kleinerer Nennwert kann beim Schreiben nur
  angehoben werden. Das aus dem nächsten Abstand bekannte TOP 3.000
  deckt daher jeden hier möglichen Auftrag vollständig. Ohne anhängiges
  Flag ist danach `remaining` null. Jeder weitere reguläre Leerlauf
  fordert wiederum TOP 3.000 an.
* Selbst ohne die ersten zwei und den letzten Dienst bleiben 78
  reguläre Aufrufe. Im eingeschränkten Timer1-Graphen mit 599 Knoten
  führt jeder Pfad über `0xebf8`. Ein positiver Zähler wird bei
  `0xec08` um eins verringert. Nur `0x23114` kann ihn wieder auf
  70 setzen. Dafür müsste der Vordergrund eine Bewegung vorbereiten.
  Zwischen M und C verarbeitet er nur noch N14 mit M110. Auch nach C
  liegt diese Zuweisung erst hinter dem Warte-Test des ersten G1.

Bei leerer Queue führt der optimierte Aufruf mit `r20=1` ab
`0x22664` daher zum Reservieren von vier Plätzen. Die
[Prüfung der Warteeinträge](wait_rxascii.md) deckt den Ringumlauf,
die Veröffentlichung bei `0x22ed6` und die Reihenfolge gegenüber
dem echten Segment ab. Weiter gelten die dortigen Voraussetzungen
zu exklusiven Schreibern, gültigen Objekten und fehlerfreier Queue.

## Zusätzliche Bedingungen für die Zeitgrenze

Es gelten der reguläre [V2-Leser](wait_rxreply.md), intakter Empfang
des früheren Präfixes und einmalige G1-Ausführung in Reihenfolge
ohne andere Erzeuger. Die folgende Rechnung betrifft die erste
Veröffentlichung **durch N15**. Ein verworfener Auftrag mit späterem
Ersatz durch einen anderen Befehl liegt außerhalb dieser Rechnung.

Die [Bewegungsdaten](wait_activesize.md) sind hier enger gebunden.
Die Tabelle `ADDRS` im Prüfer enthält die gelesenen globalen Bytes.
136 davon werden im Wiederholungsmodus am [gesicherten Schnitt nach
G28](wait_rxenqueue.md) geprüft. Der [gesonderte Speichervergleich](wait_rxstate.md)
bestätigt alle 149 Werte bei C und beim Eintritt in den Planer für
den Modelllauf mit Platz 16 und Druckphase 1. Für andere Vorläufe
bleiben die folgenden Eingangswerte Bedingungen für den Planerteil.

* Unveränderte Kalibrierung, Geschwindigkeits- und Beschleunigungsgrenzen,
  Vorschubmultiplikator 100, feste Flussfaktoren, Wobble aus, keine
  Bedienaktion, gültige Rückkehr zum äußeren Schleifenkopf. Null
  Arbeitsoffsets, keine Jog-Referenz, keine Koordinatenreste.
* Die beiden ASCII-G1 hinterlassen X mit 1.432, Y mit null und Z mit
  256 Schritten. E bleibt logisch null, ohne Rest. Das Nachschubfeld
  bei `0x4c4` bleibt null. Die beiden Primärlängen 256 und 1.432
  liegen außerhalb des Lernbereichs 2 bis 64. `recordSupply` setzt
  hier den Stichprobenzähler zurück, ohne eine Rate zu ermitteln.
* Der Planer übernimmt X = 0,2 und F = 5.880 aus N15. Der binäre
  Vorschub nach Skalierung ist 98. Y bleibt null und Z bei 0,2.
  Bei freigegebenem E kommt 0,0125 hinzu, sonst bleibt E null.
  Der Zustand bei `0xa9d` kann in den regulären Druckphasen variieren.
  Beim Test ab `0x1e68e` nehmen alle Werte unter sieben dieselbe Kante.
  Der Terminalzustand ist null.

## Mindestarbeit und frühere Zeugen

Die [letzte Byteverarbeitung](wait_rxreply.md) ab dem Byteende
C + 24.080 benötigt 82 Takte für den Empfang und mindestens 1.280
für den Parser. Ab `0x34604` prüft der Simulator die Aufrufargumente
des G1, den Weg durch `0x22586`, drei Achsen, Segmentgeometrie und
Planung bis vor `0x229dc`. Er verwirft Lesezugriffe auf unbelegte
Register oder Speicherstellen und vergleicht die Kosten jeder
ausgeführten Kante mit dem gelinkten Programm. Es gibt während der
Vorbereitung keinen weiteren Vordergrundaufruf zur Queue-Befüllung.

| Berechnung für alle 40 Schreibindizes | Eigene Takte |
|---|---:|
| E bleibt null | 12.866 bis 12.869 |
| E freigegeben | 14.893 bis 14.896 |

Mit dem kleineren Minimum folgen 24.080 + 82 + 1.280 + 12.866 =
38.308 Takte bis mindestens zum ersten Warteeintrag. Der Dispatcher
vor `0x34604`, die Bestätigung, die restliche Arbeit bis zur
Veröffentlichung und sämtliche Timer1-Dienste kosten in dieser
Untergrenze null.

Für jede mögliche erste verspätete Lesung werden nur **frühere**
RX ab dem ersten Byte von N16 mit Byteende + 1.279 + 49 strikt
unter der bisherigen Schranke gezählt. Sie enden vor der Veröffentlichung.
Das erste Byteende strikt nach einem COMPB-Flag bezeugt bei
[fortgeschriebenem Raster](wait_rxpoll.md) auch den bereits
abgeschlossenen höher priorisierten COMPB. Gezählt werden nur Flags
nach dem letzten Byteende von N15. Die kürzesten Dienste kosten
[232 und 82 Takte](wait_rxenqueue.md). Jede Zeile beginnt wieder
bei 38.308.

| Bisherige Grenze | COMPB | RX | Neue Grenze |
|---:|---:|---:|---:|
| 38.308 | 3 | 20 | 40.644 |
| 40.644 | 4 | 23 | 41.122 |
| 41.122 | 4 | 24 | 41.204 |

Bei Byte 46 genügt die zweite Zeile bereits für die Frist +40.719.
Bei Byte 47 liegt die Frist +41.359 hinter der dritten Grenze.
Damit endet hier der Ausschluss einer Veröffentlichung für die
ganze Lesefrist. Die Empfangszeit selbst ist eine separate Frage.

## Wiederholung

Mit den Pfaden der [Referenzprüfung](wait_rxphase.md), aktiven
Assertions und dem Quellordner mit `Repetier` als `$FIRMWARE`.

```sh
python3 -B joint/wait_rxmove.py replay "$FW2992" "$ZIP2992" "$BOOT" "$OBJDUMP" "$APP2995" "$ZIP2995" | tail -1 | sha256sum
python3 -B -m unittest joint.wait_rxmove_test
python3 -B joint/wait_rxmove.py "$SOURCE" "$ZIP2995" "$FIRMWARE" "$RUN" | sha256sum
```

SHA-256 der Ergebniszeilen mit LF

* Vorlauf bei den gespeicherten Eingabebytes
  `020b0bf9d5f5be8947a0ddce30016d549f80e13ef9ad48eb5481aeed472bb7fc`
* Rechnung
  `92b070cdf3330b0b47ddf5945bc498bcc780d506a6cdd052ee79751c1903594f`

Die [Tests](wait_rxmove_test.py) prüfen die Grenzen für frühere
Dienste, die Eingabebytes und das Leerlaufraster. Keine
Hardwarefreigabe.
