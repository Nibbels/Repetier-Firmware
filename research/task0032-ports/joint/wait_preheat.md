# X44 · Von der Bestätigung für N17 zur Temperaturregelung

**Wenn der geprüfte G1 vor dem Heizdienst durch den Planer läuft,
ist der Sendeinterrupt unter dem [gemischten Zeitbudget](wait_column.md)
bei bis zu 25 veröffentlichten Softwarebytes schon am Ende der
Planerrechnung aus.** Bei zwei gewöhnlichen Bestätigungen genügt im
unmittelbaren N20/N21-Fenster eine zweite Rechnung ohne dieses
Zeitbudget. Die nach der Planung mögliche Statusmeldung kann den
Sender erneut einschalten. Eine volle Bewegungsqueue und eine
verspätete ACK-Veröffentlichung haben eigene, kürzere Wege.

## Was die Firmware tatsächlich plant

Der [Prüfer](wait_preheat.py) stellt die beiden letzten Befehlsplätze,
den Empfangsring, die Bewegungswerte, die Heizwerte und die fällige
Temperaturprüfung im Modell bereit. Der verknüpfte Parser liest das
vollständige binäre N17. Im regulären Zweig schreibt er den TX-Kopf
für `ok 17` mit CR und LF bei `0x2a02a`. Die erste folgende
Befehlsgrenze ist `0x2a02e`. Die Ausführung erreicht danach
`Commands::executeGCode` bei `0x341e8` und bei freiem Platz die
Rückkehr aus `MotionPlanner::prepareCheckedMove` bei `0x22e3e`.

* Bei `ahead` hat derselbe Parser vorher N16 angenommen. Nach ACK17
  führt die Firmware zuerst N16 mit 31 X- und drei E-Schritten aus.
* Bei `direct` ist ACK16 vorbereitet. N17 plant 30 X- und vier
  E-Schritte. Die Pakete stammen aus der [V2-Fahrt](../solo_endpoint_print.md).
* Bei `single` wird stattdessen ein 22-Byte-G1 mit je einem X- und
  E-Schritt eingelesen. Bei einem alten Bewegungsplatz bestätigt
  der Planer E als Primärachse und die [Höchstrate 42](wait_singleline.md).

Je Weg gibt es 40 Anfangsbelegungen von null bis 39 Bewegungsplätzen
sowie die zunächst leere Queue mit vier zusätzlichen Aufwärmeinträgen.
Bei belegter Queue endet der Versuch vor der weiteren Verknüpfung
mit den alten Plätzen. Der Prüfer schließt Zugriffe zum Lesen alter
Platzinhalte bis dahin aus. Die Rechnung verlangt den gemessenen
Befehlsweg, die Auswahlstellen und die Kosten auch unter Einschüben.
Eine abweichende Belegung während der Planung muss diese Bedingungen
erneut erfüllen. Bei leerer Queue läuft der Versuch bis zum Eintritt in
`Extruder::manageTemperatures` bei `0x2b740`.

| Weg | Ab ACK17 bis Regler bei leerer Queue | Dasselbe mit Aufwärmen | Planer ab G1 mindestens | Auswahlstellen im Planer mindestens |
|---|---:|---:|---:|---:|
| ahead | 22.661 | 23.110 | 17.407 | 11.673 |
| direct | 22.538 | 23.036 | 17.378 | 11.686 |
| single | 23.950 | 24.381 | 19.693 | 13.391 |

Das sind eigene CPU-Takte und Stellen aus isolierten Ausführungen
bei angehaltenem TX. Alle 123 Fälle prüfen auch, dass der
Vordergrund im Planerabschnitt weder die Senderposition noch die
Sendefreigabe liest oder ändert. Der Abstand ab ACK17 vor G1 geht
in keine der folgenden Untergrenzen ein.

## Warum der Sender Platz bekommt

Die [Intervallrechnung](wait_column.md) beginnt erst am G1-Eintritt.
Bei aktivem TX, intaktem Registerbesitz, ohne weitere Veröffentlichung
und ohne Marker lässt sie zuerst 640 Takte frei. Für jedes normal
geschriebene Byte dürfen anschließend bis zu 608 eigene Takte des
Vordergrunds verdeckt werden. Bei der engeren Schieberegel sind es
566. Jede übrige offene Stelle benötigt bei weiterhin aktivem TX
eine andere direkte Interruptauswahl. Der Prüfer ermittelt das
Minimum mit frei gelegten geschlossenen Intervallen für jeden
Planerweg und jede getestete Belegung.

| Weg | Nötige andere Auswahlen bei 14 Bytes, 608 | Bei 21 Bytes, 608 | TX aus bis zu so vielen Bytes bei 608 / 566 |
|---|---:|---:|---:|
| ahead | 4.989 | 2.249 | 25 / 26 |
| direct | 4.969 | 2.228 | 25 / 26 |
| single | 6.443 | 3.648 | 28 / 30 |

Für die letzte Spalte gelten alle Bedingungen von `mixed` für die
Dauer **ab G1**. Sie erlaubt beispielsweise bei 17.378 eigenen
Takten und 25 normalen TX höchstens 734 andere Dienste. An dem Weg
mit der kleinsten Grenze müssen mindestens 765 andere Dienste
dazwischenliegen. Für ein weiteres Byte reicht diese Rechnung nicht.
Die Tabellen setzen einen wachen AVR, gültige Objekte, unveränderte
Einstellungen und fehlerfreien Betrieb voraus. Nur der Vordergrund
kann UDRIE0 neu setzen. Ohne weitere Ausgabe gilt die Abschaltung
deshalb auch für die nachfolgende Heizfreigabe.

## Zweiter Ausschluss für den Fünf-Paket-Host

Bei höchstens 14 Bytes und weiterhin aktivem TX dauert allein der
Planerabschnitt mindestens 17.378 + 4.969 × 66 = **345.332 Takte**.
Dabei zählt sogar der billigste fremde Dienst mit 66, alle TX
selbst mit null. Es sind nur Timer1, COMPA, COMPB, Überlauf, RX
und TX zugelassen. Die Untergrenze für die fünf höheren Vektoren
stammt aus der [Befehlsrechnung](wait_ack.md).

Beim [Referenzsender](wait_job_e.md) bilden N15 bis N19 den ersten
Block. N17 muss bis zur Veröffentlichung von ACK17 bereits vollständig
sein. Ist LF von ACK15 bis dahin mindestens in UDR, endet es spätestens
1.280 Takte danach. Bis dessen Freigabe für N20 vergehen maximal
weitere 640 Takte. N18 und N19 benötigen ab N17 zusammen 28.160 Takte.
N20 ist folglich spätestens 42.240 Takte nach der Veröffentlichung
vollständig. Das unmittelbar anschließende N21 endet spätestens
nach **56.320** Takten. Die unterstellte anhaltende TX-Freigabe
kann daher zur späteren Heizunterbrechung in diesem Empfangsfenster
nicht passen. Diese Aussage erfordert keine Obergrenze für die
Zahl früherer Timer1-Aufrufe. Andere Paketpausen, ältere Antworten
und nachträgliche Ausgaben bleiben getrennt.

## Wo das Argument endet

* Bei 40 alten Bewegungsplätzen ruft `waitForFreeLine` vor der
  eigentlichen Planung den periodischen Dienst auf. Der geprüfte
  Weg erreicht den Regler nach 2.732 eigenen Takten und 1.507
  Auswahlstellen ab ACK17.
* Bei 63 besetzten TX-Plätzen kann der Parser die Antwort zunächst
  nur vormerken. In einem vorbereiteten Kontrolllauf gewinnen sieben
  echte TX, bis der letzte Transportdienst vor der Temperaturprüfung
  die Antwort veröffentlicht. Die sieben Zeichen liegen über dem
  Ringende auf Platz 63 und 0 bis 5. Der neue Kopf ist 6, das Ende 7.
  Das Kommando bleibt eingereiht. Zum Regler fehlen nach der
  Veröffentlichung nur 180 eigene Takte und 94 Auswahlstellen.
* Solange die Antwort vorgemerkt ist, kehrt `keepAlive(NotBusy)`
  vor dem Aktualisieren der Statuszeit zurück. Bei 2.000 ms seit der
  letzten Meldung kann `keepAlive(Processing)` nach dem Planer 18
  neue Bytes für `busy: processing` mit CR und LF veröffentlichen.

Zwölf zusätzliche Ausführungen verfolgen N17 mit anfangs leerer
Bewegungsqueue und sieben vorbereiteten ACK16-Bytes vom äußeren
Befehlseinstieg bis zur ersten Heiz-CLI. Nur der echte TX unterbricht.
Die erste UDR-Freigabe liegt bei 1, 320 oder 640 Takten. Getestet
sind die [Hotendvorbereitung](wait_credit.md) und die
[beiden Heizanforderungen](wait_ack.md). Die Modellzeit für
`keepAlive` bleibt während des Ausschnitts fest. In allen zwölf
Fällen endet die alte Sendefreigabe noch vor der Planerrückkehr.

| Statusalter | Softwarebytes am Reglereintritt | Rest an der ersten CLI | Nächstes freies UDR ab CLI |
|---|---:|---:|---|
| 1.999 ms | 0 | 0 | TX aus |
| 2.000 ms, nur Hotend | 13 | 3 | 425 Takte |
| 2.000 ms, Hotend und Bett | 13 | 2 | 484 Takte |

Die erneute Freigabe ist damit im Modell ausgeführt. Die letzte
Zeile hat eine andere Sendelage als der [vorbereitete Leerlauf](wait_powered.md).
Es fehlt der gemeinsame Vorlauf mit den übrigen Interrupts. Aus
diesen Ausschnitten ergibt sich kein Verlust in einer Druckfahrt.

## Wiederholung

Mit [gebundenen Eingaben](../solo_auto.md#wiederholen) und aktiven
Assertions ab `research/task0032-ports`.

```sh
python3 -B -m unittest joint.wait_preheat_test
python3 -B joint/wait_preheat.py "$W/source" "$W/2995.zip" "$W/1431.zip" "$W/3000.zip" "$W/1436.zip"
```

Die vier Programme stimmen an 8.743 abgerufenen Befehlsadressen
überein. SHA-256 der sortierten JSON-Zeile mit LF
`9c60c548039368534ebf9a59f16795ee13f29519e769702fc6007b41a7cd879b`.

`conditional=True`, `prepared=True`, `runHistory=False`,
`physicalAcceptance=False`, `releaseProof=False`.
