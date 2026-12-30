# X44 · Früher Timer1, offene Z-Korrektur und erster Transportfehler

**Ein voller Transportstopp kann im geprüften V2-Fall am langen
inneren X-Schritt keinen ersten Fehler erklären.** Das gilt auch
bei sofort wieder fälligem Timer1 und verschiedenen Werten für
Z-Ziel und Z-Ist. Die Entscheidung für den Stopp liegt zeitlich
vor der untersuchten gemeinsamen Sperre. Ein Fehler, der erst in
dieser Sperre entsteht, kann sie nicht selbst ausgelöst haben.

## Welcher Fall ist damit abgedeckt?

Arduino #2995, TX bei `0xe802`, Rückkehr zur direkten CLI bei
`0x27812`. Der [Aufrufernachweis](wait_activedirect.md) lässt im
V2-Profil für die volle Abschaltung nur den Aufruf bei `0x711a` übrig.
Die Einstellungssperre bei `0x1168a` entfällt unabhängig davon.
Der Transportdienst ruft bei `0x7110` die Prüfung ab `0xf152` auf.
Zum Zeitpunkt dieser Prüfung muss einer der folgenden Gründe vorliegen.

| Grund | Was ihn als ersten Auslöser ausschließt |
|---|---|
| Blockierende Ausgabe gescheitert | Bei sichtbarer Sendebereitschaft erzwingen [98 offene Stellen](wait_activecharge.md) eine Entnahme. Beide [Warteschleifen](wait_activeblock.md) bieten mehr. |
| Untere sieben Verlustbits | Im [Referenzhost](wait_activecredit.md) erfordern 254 weitere Freigaben jeweils ein bereits entnommenes Paket. Fünf offene Pakete benötigen höchstens 110 Bytes, mit dem gesamten ASCII-Vorlauf 178 von 255. Sonst müsste [RX schon einen UART-Fehler gesehen haben](wait_activeloss.md). |
| Fatale Wiederholungsphase | [Vom gesunden Zustand aus](wait_activereplay.md) erfordert sie eine Wiederholungsanforderung, fehlenden Sendefortschritt oder ein zu altes ACK. Die folgenden Grenzen schließen diese drei Möglichkeiten aus. |

Der Beweis betrachtet jeweils das Präfix bis zur **ersten**
Abweichung. Bis dahin verbraucht der Parser die übertragenen Bytes
in Reihenfolge. Die [Parserübergänge](wait_activeparse.md) liefern
für jedes vorangehende Paket die Zuordnung zum ACK. Die Freigabe des
nächsten Pakets setzt diese Entnahme voraus. Deshalb steht der Platz
für das nächste Byte schon vor seinem Empfang fest. Weder muss das
letzte Paket jemals ankommen noch das letzte ACK versendet werden.

| Prüfung | Alter höchstens | Fehlergrenze | Warum |
|---|---:|---:|---|
| Teilpaket | 198 ms | 201 ms | [Letzte volle TX-Probe](wait_activering.md) und [Leerprobe nach Paketende](wait_activeend.md) |
| Unveränderter Fortschritt | 804 ms | 2.000 ms | Bei noch offener Korrektur entfallen die [zusätzlichen Erneuerungen](wait_activehome.md) |
| Vorgemerktes ACK | 1.803 ms | 2.000 ms | [Keine Zwischenveröffentlichung](wait_activeack.md) bei noch produktivem X-Schritt |

Die Zeitrechnung für die [erste Kopfprobe](wait_activehead.md)
verwendet bis zum ersten Byteende keinen RX-Dienst dieses Pakets.
Mit [konstanter Skala und positiver innerer Wurzel](wait_activeamort.md)
sowie den [tatsächlichen Segmentlängen](wait_activesize.md) reichen
188 ms. Die weitere 198-ms-Grenze erlaubt auch kürzere Segmente und
Nullwurzeln. Sie verwendet keine vorab garantierte Lesefrist von
1.279 Takten. Beide betreffen das Alter der Probe. Ein früherer
Hardwareüberlauf bleibt eine eigene Frage.

## Vom Vorlauf zur ersten Eingabe

Der [Referenzsender](wait_activeascii_host.md) setzt für N15 keine
Bestätigung von N14 auf der Leitung voraus. Bei sieben regulären
Befehlsaufrufen sind bis einschließlich M114 bereits alle Eingaben
aus dem Ring entnommen. Ein eventuell verbliebener Rest von zwölf
Bytes passt sogar zusammen mit allen fünf neuen Paketen in 122 Plätze.
Die [Prüfung der ASCII-Zeilen](wait_activeascii.md) bindet den
verfügbaren Leser zwischen den beiden Hostmarken an den N14-Abschluss.
Die 1.536 vorbereiteten Eingaben und die Prüfungen mit N15 bis N19
belegen die Übergänge unter den genannten Bedingungen. Den störungsfreien
Empfang ab G28 setzen sie voraus.

## Grenzen des Schlusses

* Die [direkten Fristen](wait_activeproof.md) und der Fall mit
  [bereits erreichtem Z-Ziel](wait_activesettled.md) bleiben
  eigenständig. Die vorliegende Aussage setzt die Betriebsbedingungen
  der verlinkten Teilnachweise voraus. Sie braucht keine Untergrenze
  für den Abstand zum nächsten Timer1. Die früheren lokalen Fristen
  von 52 ms oder 56.695 Takten werden hier nicht verwendet.
* Intakter Programmstart, gültige Objekte, Register und Stack,
  alleiniger Vordergrund, höchstens das eine G28, gesunder Parser
  nach N14 M110. Korrekte V2-Eingabe N15 bis N273, 640 Takte je Byte
  im Paket und mindestens 640 über Paketgrenzen. RX sichtbar und
  aktiviert, höchstens drei abgeschlossene ungelesene Bytes, keine
  fremden Schreiber. Kein Reset, vorheriger UART- oder anderer Fehler.
  Die Kreditregel gilt für Stream, der reale Repetier-Server bleibt offen.
* In den jeweils benutzten Fenstern reguläre Timer1-Wege, kein
  Terminalzustand, keine Pause, Bremsung, direkte Bewegung oder
  Heizabschaltung. Für die X-Summen nur X als nominale Raumachse,
  E und zusätzliche Z-Korrektur zulässig. Keine Umschreibung der
  Bewegungen oder Skalenänderung während des Lesens. Die
  [Anzahlen und Summenkosten](wait_activequota.md) mit I = 36,
  die [beiden Sendefenster](wait_activegap_tx.md) und die durchgehend
  [gültige Timer5-Frist](wait_activeclock.md) müssen im betrachteten
  Ablauf gelten. Die Zählung offener Stellen ersetzt in den
  Sendefenstern das alte gemischte Timer1-Budget.
* Die [vier Fahrten](wait_activesample.md) enthalten 326 früh
  fällige Vergleiche. An allen 25.720 geprüften Schritten war Z
  ausgeglichen. Die [beobachteten Kosten](wait_activebudget.md)
  widersprechen einer pauschalen Übertragung des alten Budgets.
  Keine dieser Beobachtungen wird als allgemeine Garantie benutzt.

Für andere Verläufe bleiben die Vorgeschichte ab Start, die
tatsächlichen Fristen im Empfang und weitere Aufrufer offen.
Keine allgemeine Paarreduktion, keine Hardware- oder Releasefreigabe.

## Gemeinsame Nachprüfung

Der [Prüfer](wait_activehistory.py) bindet das exakte Ergebnis der
[18 bisherigen Berichte](wait_activeproof.md) und prüft 15 weitere
Ergebniszeilen samt Kennung und LF. Er vergleicht zusätzlich die
gemeinsamen Größen und die Grenzen der Aussagen. Bei geänderten
Eingaben sind die betroffenen Teilprüfungen einschließlich der
Vorgänger neu auszuführen. Die [Tests](wait_activehistory_test.py)
verwerfen auch fehlende Berichte und geänderte Freigabeaussagen.

Ab `research/task0032-ports`, Python 3.12 mit aktiven Assertions,
NetworkX 3.4.2, Quellstand `1b16d032`, Arduino #2995. Unter RUN
liegen die vier [instrumentierten Läufe](wait_activesample.md)
einschließlich der unveränderten Fahrten und der Zeitdateien.
`proof.json` ist die vollständige Ausgabe des Vorgängerprüfers.
Bei getrenntem Sketch zusätzlich das Elternverzeichnis von
`Repetier` mit `--sketch` angeben.

```sh
python3 -B -m unittest joint.wait_activehistory_test
python3 -B joint/wait_activehistory.py "$SOURCE" "$W/2995.zip" "$RUN" "$W/proof.json" --jobs 3
```

SHA-256 der sortierten Ergebniszeile samt LF
`f4ce166f5825cc545ff3371a45bbc55c979df4ab31a9b54123c096999c5aa9b9`.
