# X44 · Welche Statusausgaben zwischen ACK15 und ACK269 passen

**Für den regulären V2-Druck genügen zwei Zeitbedingungen für die
[18 Zusatzbytes in fünf Antwortabständen](wait_backlog.md).** Die
Firmwareuhr darf von einer Paketannahme zur nächsten höchstens
1.000 ms und über fünf Abstände höchstens 1.999 ms fortschreiten.
Gemeint sind die unten definierten Lesezeitpunkte. Eine einzelne
`busy: processing`-Zeile bleibt möglich. **Eine reguläre ACK setzt
die Busy-Uhr nicht zurück.**

Der [Prüfer](wait_notices.py) bindet die 200 Referenzquellen,
prüft die G1-Pakete N15 bis N269 und spielt die Zweige mit
vorbereiteten Zuständen auf allen vier X44-Programmen durch.
Die Zeitbedingungen lassen sich auch mit Endzeiten auf der
Leitung prüfen. Ein bestimmter Druckverlauf folgt aus den
Zweigproben allein nicht.

## Zwei unabhängige Uhren

Die [Eingabe](../../../Repetier/GCodeInput.cpp) veröffentlicht eine
nummerierte Bestätigung als zusammenhängende Folge einschließlich
CR und LF. Ein Antwortabstand beginnt unmittelbar nach dieser
Veröffentlichung und endet mit der nächsten. Gezählt werden alle
dazwischen veröffentlichten Zusatzbytes. Der Abfluss über UDR und
die Leitungszeiten können davon abweichen.

* `readFrame` liest bei voller Befehlsqueue keine Daten. Es ruft
  `keepAlive(Processing)` auf. Sonst nimmt es nach der Prüfung
  von Queue und ausgeliehenem Text den Zeitwert `now`. Vor dem
  Lesen von Daten schreibt es diesen Wert in `timeOfLastDataPacket`.
  **Tᵢ** ist das Sample im letzten solchen Aufruf, der Paket i
  annimmt. Ein Besuch endet spätestens nach einem vollständigen
  Rahmen. Frühere Teilstücke können eigene Samples haben.
* Bei fehlendem RX-Byte, gesundem Transport und leerer Befehlsqueue
  schreibt die Pumpe nach **mehr als 1.000 ms** ohne Daten
  `wait` mit CR und LF (sechs Bytes) und erneuert diese Uhr.
  Ein offener Teilrahmen hat Vorrang. Bei mehr als 200 ms und
  leerem RX führt `requestResend()` mit seinem Vorgabewert
  `false` im normalen Betrieb zum endgültigen
  [Transportfehler](../../../Repetier/ResendPolicy.h).
  Die Steuerung kann auch zwischen zwei Verfügbarkeitstests im
  selben Aufruf ein Byte erhalten. Das Sample bleibt gleich.
* Nach einer gültigen G1-Annahme setzt `stageAck` das Merkmal
  `pending`. Der unmittelbar folgende Aufruf `keepAlive(NotBusy)`
  kehrt wegen dieses Merkmals vor dem Uhrzugriff zurück. Erst
  `serviceTransportTx` kann die vorgemerkte ACK veröffentlichen.
  Eine weiterhin ausstehende ACK sperrt sowohl neue normale
  Leseaufrufe als auch `keepAlive`-Text.
* `keepAlive(Processing)` gibt ab **2.000 ms** seit
  `lastBusySignal` eine Zeile aus. Danach speichert es den
  **vor** der Ausgabe gelesenen Wert. Weder `wait` noch
  Paketdaten erneuern diese Uhr. Ein direkter Aufruf mit
  `NotBusy` ohne ausstehende ACK würde sie erneuern. Der
  [periodische Dienst](../../../Repetier/Commands.cpp) überspringt
  jedoch bei `NotBusy` den Aufruf ganz. Er kann nach einem Tick
  erneut eine Eingabe bedienen.
* Der Vordergrund führt die Ausgaben nacheinander aus.
  [UsbSerial::write](../../../Repetier/UsbSerial.cpp) hat beim
  Warten auf Platz keine verschachtelte Befehlsausführung.
  Für den hier betrachteten gesunden Transport wird kein
  blockierender Schreibfehler angenommen.

So liegen alle für `wait` relevanten Samples eines Abstands
innerhalb von Tᵢ bis Tᵢ₊₁. Die Datenuhr beginnt dort mit Tᵢ
und kann durch weitere Lesezugriffe nur neuer werden. Für zwei
`busy`-Zeilen zwischen ACK i und ACK i+5 müssten ihre Samples
mindestens 2.000 ms auseinanderliegen. Beide liegen innerhalb
von Tᵢ bis Tᵢ₊₅. Beim letzten Leseaufruf fällt zwischen seinem
Sample und der ACK kein weiterer ausgabefähiger `Processing`-Aufruf
an. Ein unbekanntes Alter der Busy-Uhr zu Beginn ist zulässig.

Damit entfällt bei den beiden Zeitbedingungen `wait`, und es bleibt
höchstens eine Zeile pro Fenster. Die 254 Abstände ergeben 250
gleitende Fünferfenster mit Start i von 15 bis 264. Jedes kürzere
Stück in diesem Bereich ist in einem solchen Fenster enthalten.
Die Grenzen gelten für den fortgeschriebenen Zeitwert, auch über
einen 32-Bit-Überlauf hinweg. Eine einzelne hinreichende Bedingung
sind höchstens 399 ms je Abstand. Bei 400 ms erlaubt die Rechnung
schon zwei fällige Busy-Samples im selben Fenster.

## Sonstiger Text und Geltungsbereich

Im [Hostprogramm](../solo_endpoint_binary.py) sind alle untersuchten
Pakete 22 Byte lange binäre G1 mit X, E und F. Die
[reguläre Bewegung](../../../Repetier/GCodeMotion.cpp) ruft nach
erfolgreicher Prüfung die Bewegungsplanung auf. Auch das
[Warten auf einen freien Bewegungsplatz](../../../Repetier/Motion.cpp)
benutzt `Processing`. In der äußeren Schleife gilt das ebenfalls nach
Befehlsausführung. Bei leerer Befehlsqueue ohne Pause gilt `NotBusy`.

| Weitere mögliche Ausgabe | Auslöser außerhalb des betrachteten Weges |
|---|---|
| Temperaturwerte | M105 oder geregelter Tick bei `WaitHeater`, jeweils erst nach mehr als 1.000 ms seit der letzten Temperaturmeldung. Ein warmer Regeltick bei `Processing` genügt nicht. |
| Sollwerte, Position, Lüfter | M104, M114, geänderter Lüfterwert oder [Inaktivitätsabschaltung](../../../Repetier/RF.cpp). M104 und M114 im Vorlauf sind bei regulärem Start erledigt. Die späteren M114 und M104 sind N272 und N273. |
| Bewegungsfehler | Ungültige Einstellungen, fehlende Kalibrierung, fehlende Referenz, laufender Scan oder abgelehnter Zahlenwert im [G1-Pfad](../../../Repetier/Printer.cpp). |
| Warnung oder Pause | Etwa die [Druckwarnung](../../../Repetier/PressureFeatures.cpp) bei ausgelöster Druckpause, Bedienereingriff oder eine bereits aktive Pause. |
| Weitere Protokoll- und Diagnosetexte | Doppelte Zeile, Wiederholung, Notzustand, Diagnoseausgabe, Werkzeug- oder Einstellungswechsel, Scan, Abbruch oder Neustart. |

Vorausgesetzt sind der störungsfreie, geordnete Druck mit den genannten
Freigaben, gültigen Befehlen und ohne diese Nebenwege oder andere
Ausgabebesitzer. Die Quellanker und die vorbereiteten Proben ersetzen
keine Erreichbarkeitsprüfung sämtlicher Nebenwege. Insbesondere wäre
`busy: calibration` mit 19 Bytes schon allein zu lang.

Mit höchstens elf verbleibenden Softwarebytes nach ACK15 sind bis
ACK19 höchstens 11 + 4 × 7 + 18 = **57 Bytes** nötig. Ab ACK20
verlangt die [Hostregel](wait_replyspace.md) für Nᵢ die Entnahme
der Antwort bis einschließlich LF von i − 5. Für die fünf neueren
Bestätigungen samt Zusatztext reichen 5 × 8 + 18 = **58 der 63
Plätze**. Die zusätzlichen Zeitbedingungen sichern damit die
Textgrenze der Belegungsrechnung, sofern der Vorlauf gilt.

## Zeitprüfung mit Leitungsdaten

Sei Rᵢ der Takt des letzten eingetroffenen Eingabebytes und Lᵢ
der Takt des fertig gesendeten LF der Antwort. R₁₄ gehört zur
M110-Zeile. Im Hostmodell gehören beide Werte zur selben
fortlaufenden 16-MHz-Uhr.

| Zu prüfen | Taktspanne für die obere Grenze | Hinreichende Grenze in Takten |
|---|---|---:|
| Kein Teilrahmen-Timeout, optional stärker | Lᵢ₊₁ − Rᵢ₋₁ | 3.178.496 |
| Kein `wait` | Lᵢ₊₁ − Rᵢ₋₁ | 15.974.400 |
| Höchstens ein `busy` | Lᵢ₊₅ − Rᵢ | 31.965.184 |

Tᵢ kann vor dem letzten Byte von i liegen. Der vorige Rahmen muss
aber bereits vollständig eingetroffen sein. Für den ersten
Busy-Aufruf nach ACK i ist sogar Rᵢ eine sichere Untergrenze.
Eine späte Antwort vergrößert die obere Schranke. Verfehlt ein
Vergleich die Vorgabe, ist die Textmenge damit noch offen.

[Timer0](../../../Repetier/AvrClock.cpp) läuft im Normalmodus mit
Teiler 64 und 256 Zählständen. Bei d Takten zwischen zwei atomaren
Vordergrundsamples können höchstens 1 + ⌈d / 16.384⌉ Überläufe
bedient werden. Die Eins erlaubt ein bereits anstehendes Flag.
An einem Vordergrundsample ist kein Überlaufdienst gerade in Arbeit.
Ein Zusammenfallen mehrerer Überläufe kann die Zahl der Dienste
nur senken. Für k Dienste und Rest r von 0 bis 124 ist der Zuwachs
⌊(128k + r) / 125⌋ ms. Die drei Schwellen 201, 1.001 und 2.000 ms
erfordern selbst bei r = 124 mindestens 196, 977 und 1.953 Dienste.
Die Tabelle lässt jeweils einen Dienst weniger zu und zieht das
alte Flag vor der Umrechnung in volle Perioden ab. Die Rechnung
setzt den unveränderten Timer und seine alleinige Zeitführung voraus.

`wire_bounds` wertet die Endtakte vollständiger Modellläufe aus.
Es benötigt den letzten M110-Takt und die nach Zeilennummer
indizierten Endtakte der Pakete und ACKs. Es prüft die hier benötigte
Reihenfolge. Die Identität der Daten und die Vollständigkeit des
Laufs sind gesondert zu prüfen. Da Lᵢ eine erfolgte Antwort
voraussetzt, lässt sich damit allein keine fehlende Antwort
ausschließen.

Auch beim [Einstieg](wait_firstpump.md) lässt sich eine Zeitbedingung
ergänzen. An der äußeren Grenze nach M114 ist der ASCII-Stapel bereits
übertragen. Ein noch offenes M110 liegt vollständig oder mit seinem
Rest im RX-Ring und benötigt keinen Befehlsslot. Bis ACK15 entsteht
unter den regulären Leerlaufbedingungen kein `Processing`. Für die
Datenuhr nach Annahme von M110 genügt als Untergrenze das Ende von
M114, also R₁₄ − 12 × 640 Takte. Ist L₁₅ ab dort höchstens
15.974.400 Takte entfernt, entfällt auch hier `wait`. Die übrigen
Bedingungen für den Abfluss älterer Texte bleiben bestehen.

## Nachprüfung

Mit aktiven Python-Assertions erhält [wait_notices.py](wait_notices.py)
ab `research/task0032-ports` die [Referenzquelle und vier
Archive](../solo_auto.md#wiederholen) in der Reihenfolge 2995, 1431,
3000, 1436. Alle vier stimmen an 1.456 abgerufenen Befehlsadressen
überein. Je Bild wurden sämtliche 125 Timerreste über den
Millisekundenüberlauf geprüft. Der Dienst einschließlich Eintritt
braucht 80 oder 85 Takte. Die [acht Tests](wait_notices_test.py)
prüfen die Uhrrechnung, Grenzwerte und Fensterpositionen.

| Vorbereitete Maschinenprobe | Beobachtung auf jedem Bild |
|---|---|
| Gültiges N16, danach `Processing` bei 1.999 bzw. 2.000 ms Busy-Alter | ACK unverändert sieben Bytes, danach null bzw. 18 Zusatzbytes |
| Volle Befehlsqueue, RX leer | Dieselbe Busy-Schwelle, Datenuhr unverändert |
| RX und Befehlsqueue leer, Datenalter 1.000 bzw. 1.001 ms | Null bzw. sechs Bytes. Ein belegter Befehlsslot unterdrückt `wait`. |
| Auf den `wait`-Versuch folgt separat ein fälliger `Processing`-Aufruf | Zusammen 24 Bytes möglich. Der zweite sofortige `Processing`-Aufruf bleibt stumm. |
| Drei Bytes eines Teilrahmens, RX leer bei 200, 201 bzw. 1.001 ms | Rahmen bleibt erhalten bzw. Transportfehler in den beiden letzten Fällen. `dispatchDeferred` bleibt auch beim endgültigen Fehler falsch. |
| Direkte Aufrufe ohne vorgemerkte ACK | `NotBusy` 0, `Processing` 18, `Paused` 35, `WaitHeater` 15 und `Calibrating` 19 Bytes |

Die Einzelproben benutzen vorgegebene Uhrenstände mit und ohne
Überlauf. Sie belegen keine Häufigkeit im Lauf. SHA-256 der
sortierten JSON-Zeile mit LF ist
`fd89ef1e942a3635d301434d682b3413a0b68cc7d4fbf62b488670d20b3026c5`.

`conditional=True`, `prepared=True`, `runHistory=False`,
`physicalAcceptance=False`, `releaseProof=False`.
