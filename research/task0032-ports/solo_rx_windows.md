# RF2000-X44 · Empfang bis zum nächsten freien Byte

Untersucht wird das [Solo-Programm aus Arduino #2995](solo_m400_timing.md) mit X44 Auto, kalibriertem Heizmodell, G28, Mesh und 256 binären G1 bei F5880. Der Host darf fünf Pakete offen halten. Verwendet werden 16 MHz, 250.000 Baud und die [vier Referenzläufe](solo_endpoint_print.md#sendepause-vor-n238). Die Wartezeit beginnt am Ende des empfangenen Bytes und endet beim Lesen von UDR0. Die Vergleichsgrenze ist strikt kleiner als 1.280 CPU-Takte.

**Für das erste Byte von N238 sind alle 8.000.001 ganzzahligen Verschiebungen von null bis 500 ms abgedeckt.** Das höchste Alter von 1.054 Takten tritt schon bei einer zusätzlichen Sendepause von 3.690.019 Takten auf. Zwei neue vollständige Läufe prüfen die tatsächlichen Ausgänge. Die Rechnung über alle Verschiebungen gilt jeweils für den unverändert empfangenen Anfang bis N237 und das erste geänderte Byte. Sie sagt nicht voraus, welche spätere Bewegungsschlange bei jeder einzelnen Verschiebung entsteht.

## Eine Änderung pro Verlauf

[solo_rx_admission.py](solo_rx_admission.py) beobachtet jede Befehlsgrenze zwischen der ersten freien Empfangsmöglichkeit nach Eintritt in die Hauptschleife und der letzten vor dem Modellende. Jeder unveränderte Lauf muss die ursprüngliche vollständige JSON-Datei bytegenau reproduzieren. Im Druckteil darf der Host seine freiwillige Verzögerung ändern. Die bisher empfangenen Bytes mit ihren Zeiten, der Zustand der Anwendung und die Kreditregel bleiben fest.

An einer Empfangsmöglichkeit ist I gesetzt, kein Verzögerungsbefehl nach Freigabe steht aus, und keiner der höher priorisierten Vektoren 17, 21, 22 oder 23 hat den Vorrang. Ein wartendes Byte geht einem TX vor. Der Beobachter prüft durchgehend die Freigabe und überwacht UCSR0A und UDR0. Erst der maskierte RX-Dienst sieht den Empfangsstatus und liest das Byte. Deshalb kann eine geänderte Ankunft vor ihrer ersten Auswahl keine früheren Firmwareentscheidungen ändern. Der Verlauf wird nur bis zu dieser Auswahl benutzt.

Seien p und t aufeinanderfolgende Gelegenheiten. Für ein Byteende d im ganzzahligen Intervall (p, t] folgt das Registerlesen bei t + 33. Die früheste erlaubte Zeit ist das Maximum aus p + 1, vorherigem Byteende + 640, vorheriger Lesung + 1 und der Hostfreigabe. Die ersten fünf Pakete starten frühestens zur vorgegebenen Startzeit des Binärlaufs mit 640 Takten je Byte. Ab dem sechsten Paket gilt für Byte j ab null im Paket N frühestens das Ende des ACK für N−5 plus 1.280 + 640·j. Das schließt die Antwortpause des Senders und die Übertragungsdauer ein.

Ein Sonderfall sind zwei gleichzeitig belegte Empfangsplätze. In allen solchen Referenzfällen folgt das zweite Byte bereits im frühestmöglichen Abstand 640. Verschiebt man es bis einschließlich der ersten Lesung, bleibt die erste fehlerfreie Lesung unverändert und das zweite Byte steht bei der nächsten Auswahl bereit. Der Prüfer zählt diese Zeitlagen separat. Er prüft höchstens 362 Takte für das zweite G1-Byte in diesen Überlappungen. Über alle Gelegenheiten einschließlich der Zeiten ohne Senderecht ergibt selbst die reine Lückenrechnung höchstens 1.160 + 32 = 1.192 Takte. Das Maximum liegt nach dem ASCII-Teil vor dem ersten zulässigen V2-Paket.

| Pause im Ausgangslauf | G1-Zeitlagen ab freiem Empfang | Zusätzlich bei belegtem Empfang | Maximales Alter mit Kredit | Takte bis 1.280 |
|---|---:|---:|---:|---:|
| 0 ms | 259.501 | 1.126 | 918 | 362 |
| 200 ms | 3.455.455 | 1.075 | 983 | 297 |
| 275 ms | 4.644.084 | 1.015 | 1.054 | 226 |
| 500 ms | 8.244.602 | 1.015 | 1.054 | 226 |

[Der Gegenprüfer](solo_rx_audit.py) rekonstruiert die Anzahl aus den Intervallen zwischen den wirklichen Lesungen und Auswahlen, unabhängig von der Befehlszählung. Vor dem ersten Byte von N238 sind 223.917 Zeitlagen gemeinsam. Für dessen erstes Byte enthält das längste Intervall alle kürzeren. Ab dem zweiten Byte sind die vier Vorgeschichten verschieden. Damit bleiben 8.336.116 verschiedene Paare aus bisherigem Eingang und nächstem Bytezeitpunkt. Das sind weder ebenso viele vollständige Druckversuche noch alle denkbaren Abfolgen freiwilliger Pausen.

## Übernahme des Folgebytes

Wenn t − d kleiner als 558 ist, endet der längste verknüpfte Empfangsdienst mit 82 Takten bereits vor d + 640. Für größere Abstände einschließlich Gleichheit setzt [solo_rx_follow.py](solo_rx_follow.py) vor der Auswahl ein. Es ersetzt nur den noch ungelesenen Teil, einschließlich beider möglicherweise bereits belegter Plätze. Der gleiche Datenstrom läuft versuchsweise alle 640 Takte weiter, bis der Empfang beim Verlassen des Handlers leer und der nächste Abschluss echt später ist. Das erste Byte muss zur berechneten Zeit gelesen werden. Für alle folgenden werden Inhalt, Zeit, Reihenfolge, Empfangsring und Fehlerindikator geprüft. Der Prüfer schließt in allen betroffenen Fällen einen Wechsel zum nächsten Paket aus. Für das Folgebyte liegt damit dieselbe Sendeberechtigung vor.

Nach Abzug der gemeinsamen Anfänge bleiben **22.628 Zeitlagen**, davon 20.419 beim ersten Byte von N238. In allen Fällen wird das zweite Byte nach höchstens 498 Takten gelesen. Der zweite Dienst endet nach höchstens 547 Takten und damit mindestens 93 Takte vor dem nächsten möglichen Byte. Die ursprünglichen vier Läufe liefern einschließlich ihrer gemeinsamen Anfänge 2.051, 10.162, 13.238 bzw. 22.207 solcher Zeitlagen.

Auch wenn das zweite Byte erst zwischen dem frühesten Abschluss und der Rückkehr des ersten Dienstes fertig wird, bleibt die Auswahl gleich. Der erste Dienst hat I gesperrt. Sein UDR-Zugriff liest das erste Byte und die zwei vorhandenen Plätze genügen. Beim Austritt liegt das zweite Byte vor. Der früheste Abschluss ist damit für das Alter des zweiten Bytes maßgeblich. Die 1.908.766 so berechneten Zeitpaare umfassen 1.746.410 am Anfang von N238. Der Simulator spielt pro erster Ankunft die früheste zweite Ankunft. Eine beliebige Verschiebung bis nach dieser Rückkehr verändert den folgenden Zustand und ist von dieser Rechnung ausgenommen.

## Zwei vollständige Gegenproben an N238

[solo_rx_peaks.py](solo_rx_peaks.py) verzweigt den 500-ms-Lauf, nachdem alle Bestätigungen bis N237 übertragen sind. Der Sender verschiebt die fünf bereits freigegebenen Pakete gemeinsam und wartet anschließend wieder auf die tatsächlichen Bestätigungen. Die Bezeichnungen 200 und 275 in den Dateinamen nennen die Ausgangsläufe, in denen die jeweilige Lücke identifiziert wurde. Die tatsächlichen zusätzlichen Pausen sind kürzer.

| Zusatzpause in Takten | In ms | Ende erstes Byte | Lesen | Alter | Getestete Paketlagen | Letztes Z vor M114 | Letztes E vor M114 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1.986.084 | 124,13025 | 145.608.063 | 145.609.046 | 983 | 951 | 749.452 | 20.683 |
| 3.690.019 | 230,6261875 | 147.311.998 | 147.313.052 | 1.054 | 1.022 | 863.556 | 20.148 |

Beide Fahrten enden nach 5.734 empfangenen Bytes, 259 Bestätigungen und 266 Befehlen mit X 7.802, Y 0, Z 254 und E netto 896. Alle Kontrollpunkte werden mit den simulierten STEP- und DIR-Pins verglichen. Bei M114 ist auch die letzte fallende E-Flanke vorbei. Die Überlaufquittung dauert höchstens 1.013 Takte. Die [Timer1-Eintrittsprüfung](solo_timer_entries.md) erfasst hier weitere 18.909 und 18.907 Aufrufe mit mindestens 550 Takten Eigenzeit. Die zusätzliche Verschiebung innerhalb der beiden Lücken läuft für jede Lage bis zum Ende von N238, insgesamt 43.406 Bytes. Die erste Lage stimmt jeweils mit dem vollständigen Lauf überein.

## Senden innerhalb von Timer1

[solo_rx_nested.py](solo_rx_nested.py) verzweigt nach Auswahl eines TX innerhalb von Timer1. Die Verschiebungen beginnen einen Takt nach Auswahl oder frühestens 640 Takte nach dem letzten Byte. Ein bereits bei TX-Auswahl fertiges Byte hätte Vorrang. Das letzte geprüfte Ende liegt auf der TX-Rückkehr. Jede Probe beginnt am unveränderten Schnitt. Bei gleichem Zeitstempel müssen die zusammengeführten Stellen und Antworten übereinstimmen. Zum Gegenvergleich läuft die jeweils früheste Lage auch mit der vollständigen Diagnosehistorie, bei Kredit zusätzlich die letzte Paketlage.

| Gruppe der [Phasenprüfung](solo_tx_phase.md) | TX-Auswahlen | Sensitivitätsproben | Davon mit G1-Kredit |
|---|---:|---:|---:|
| Vor erstem COMPB | 2 | 148 | 0 |
| Allgemeine Eintrittsprüfung | 631 | 45.382 | 651 |
| Alle Phasen nach Verfeinerung | 110 | 7.815 | 148 |
| Innerhalb der hinreichenden Phasen | 284 | 20.109 | 209 |
| Außerhalb dieser Phasen | 65 | 4.532 | 0 |
| Sechs zusätzlich von COMPA abhängige Adressen | 36 | 2.464 | 0 |
| Gesamt | 1.128 | 80.450 | 1.008 |

Die Lastprobe schließt Start, ASCII, Senden ohne Kredit und das Ende ein. Nach dem letzten Nutzbyte werden bei Bedarf Bytes aus M105 verwendet. 80.033 Proben enden nach einer Lesung, 417 nach zwei. Die 80.867 Lesungen erreichen höchstens 681 Takte. In den 14 TX-Fenstern mit G1-Kredit gibt es 862 Verschiebungen am Beginn von N238 und je 73 innerhalb von N240. Jede endet zusätzlich mit der letzten Lesung des betroffenen Pakets. Bei diesen 20.789 Lesungen werden höchstens 608 Takte erreicht. Die beiden Startstellen werden wegen des ersten abweichenden COMPB-Ziels gesondert behandelt. Die Zuordnung zu Phasen gilt nur unter den jeweiligen Annahmen der statischen Rechnung. Aus null Treffern mit Kredit folgt keine Unerreichbarkeit anderer Zustände.

## Wiederholung

Die [M400-Eingaben](solo_endpoint.md#eingaben-und-wiederholung) und die [Druck- und Pausenspuren](solo_endpoint_print.md) weiterverwenden. Der Prüfer vergleicht den Firmwarestand mit dem offiziellen Archiv. Die Eingaben FW und NEW gehören zur Referenz #2992. CURRENT und ARDUINO bezeichnen den Stand `1b16d032` und das Archiv #2995. Verwendet wurden PyPy 3.11 für die Simulation, CPython 3.12 mit NetworkX 3.4.2 für die Graphen und aktive Assertions. Ausgaben in einem neuen Verzeichnis erzeugen.

```sh
set -eu
rx="$out/windows"
mkdir "$rx"
cp "$out/binary.json" "$rx/"
for ms in 0 200 275 500
do
    cp "$out/pause-$ms.json" "$rx/stop$ms.json"
done
for test in admission nested peaks follow
do
    pypy3 -B "$R/solo_rx_$test.py" "$FW" "$NEW" "$BOOT" "$OBJDUMP" "$out/app" "$ARDUINO" "$rx" "$rx/$test" > "$rx/$test.log"
done
python3 -B "$R/solo_rx_audit.py" "$CURRENT" "$ARDUINO" "$rx" "$rx/admission" "$rx/nested/nested.json" "$rx/follow" "$rx/peaks"
```

Die 15 Gegenproben verändern einzeln die Zahl der Statuslesungen, die Zeitwahl, das Histogramm, den Folgedienst, die Sendepause, den Endstand, die Rückkehradresse oder die Paketantwort. Alle müssen scheitern. Für andere Eingangshistorien, Übertragungsfehler, eine durchlaufende Quelle während eines Resets und beliebige Folgezustände bleiben eigene Nachweise erforderlich. Keine physische Abnahme. `releaseProof=False`.
