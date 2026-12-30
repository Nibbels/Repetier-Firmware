# X44 · Die beiden Sendefristen mit laufender Temperaturüberwachung

**Bei durchgehend gültiger Timer5-Frist und den geprüften Sendefenstern
bleibt das Alter des unveränderten Fortschrittszählers im regulären
Fall unter 805 ms.** Selbst fünf zusätzliche Erneuerungen in der
Warteschleife für Z lassen die Frist von 2.000 ms bestehen.
Eine ausstehende Bestätigung braucht zusätzlich eine eigene Mengen-
oder Zeitgrenze.

## Voraussetzungen

* Arduino #2995, [V2-Profil](wait_activedirect.md), gesundes Protokoll
  ab erstem äußeren Schleifenkopf bis zur fraglichen ersten Änderung,
  Terminal null und keine andere Transportstörung. Die
  [zweifache Abfrage des Ringendes](wait_activereplay.md) bleibt
  berücksichtigt. Alle betrachteten Zeiten beginnen nach der
  Initialisierung der Uhren. Kein Neustart.
* Timer5 durchgehend im Normalmodus mit Teiler 256, ungestörten
  Vergleichs- und Registerzugriffen und ohne ausgelassene Treffer.
  Die Freigabe zur Watchdog-Bedienung bleibt bis zum betrachteten
  Zeitpunkt gültig. Diese Voraussetzung muss im Gesamtlauf belegt
  werden. Der Ablauf einer Frist oder ein Reset wird hier nie zur
  Begründung eines erfolgreichen Empfangs verwendet.
* Es gelten die [Bedingungen für den Sender](wait_activeblock.md),
  insbesondere die beiden [Fenster in der Temperaturverwaltung](wait_activegap_tx.md)
  mit aktiven Interrupts, korrekter Kanalzählung und den dortigen
  Präfixgrenzen für Timer1, COMPA, COMPB, Überlauf und RX.
  Bei Rückstand enthält jeder vollständig eingeschlossene Aufruf bis
  zur Erneuerung mindestens eine Entnahme, auch bei anfangs belegtem
  UART-Datenregister. Eine angefangene Veröffentlichung muss vor
  dem Fenster abgeschlossen sein.
* Timer0 mit mindestens 16.384 Takten zwischen Überläufen, höchstens
  einem ausstehenden Flag an einer Vordergrundprobe und unveränderter
  Zeitrechnung. Ein RX- oder TX-Intervall auf der Leitung dauert
  mindestens 640 Takte. Für die Sendebereitschaft gilt außerdem die
  dortige Obergrenze von 640 Takten.

## Von Timer5 zur Millisekundenuhr

Die erste Vorgabe an OCR5A ist 12.500. Die geschützte erneute Prüfung
bei `0xefa4` verlangt 5 bis 12.500 Restschritte und ein freies Flag.
Der Schreiber bei `0xefce` setzt den zuvor gelesenen Zähler plus 12.500
modulo 65.536. Damit passen in jedes Intervall ohne Erneuerung höchstens
**D = (12.500 + 2) × 256 = 3.200.512** CPU-Takte einschließlich je eines
zusätzlichen Schritts für Phasenlage und Sichtbarkeit des Vergleichs.
Die beiden zusätzlichen Schritte erlauben keine abgelaufene Freigabe.

Für t Takte zwischen Vordergrundproben rechnet der
[Prüfer](wait_activeclock.py) mit höchstens `1 + ceil(t / 16384)`
Überlaufdiensten. Bei n Diensten wächst der Zähler um höchstens
`ceil(128n / 125)` ms. Der verknüpfte Lauf schließt alle 125
Anfangsreste beim 32-Bit-Überlauf ein. Bei durchgehend belegtem
Ring ohne Entnahme kann höchstens **eine** Erneuerung im Intervall
liegen. Eine zweite müsste nach der ersten einen vollständigen Durchlauf
durch beide Kanalproben enthalten. Damit genügen für die Dauer ohne
Entnahme selbst mit 640 Takten Zuschlag **402 ms**.

## Fortschritt trotz versetzter Proben

Sei k die Anzahl der [zusätzlichen Erneuerungen beim Rücknehmen der
Z-Korrektur](wait_activepoll.md) zwischen zwei aktiven Prüfungen ohne
Rücksetzung. Vom Zeitstempel einer Prüfung bis einschließlich der
zweiten Tail-Probe der nächsten reichen `(2 + k) × D` Takte. Innerhalb
des Dienstes ab `0xd3c2` kann keine Erneuerung stattfinden. Diese
Grenze H schließt den zweiten Lesezugriff ein und ist damit stärker
als eine reine Schranke für den Abstand der Zeitstempel.

Die Zahl der Entnahmen im Intervall bleibt unter 65.536. Neben
`floor(t / 640)` sind vier weitere Bytes für die zwei Hardwareregister
und beide Intervallränder berücksichtigt. Gleiche aufeinanderfolgende
16-Bit-Stände bedeuten daher, dass dazwischen keine Entnahme stattfand.

Die Probe beim Start der Frist kann trotz positivem Belegungstest schon
einen leeren Ring erfassen. Bei unverändertem Zähler ist der Ring spätestens
bei der nächsten weiterhin aktiven Probe belegt. Zwischen deren beiden
Tail-Lesungen gab es dann keine Entnahme. Von dort bis zur letzten
Prüfung mit demselben Zähler bleibt er belegt. Deshalb reichen H plus
402 ms. Bei nur zwei Prüfungen genügt schon H. Die Tabelle verwendet
jeweils die größte erlaubte Zahl k pro benachbartem Prüfintervall.

| k | H bis in ms | Entnahmen bis | Alter bis in ms | Unter 2.000 ms |
|---:|---:|---:|---:|---|
| 0 | 402 | 10.005 | 804 | ja |
| 1 | 603 | 15.006 | 1.005 | ja |
| 2 | 802 | 20.007 | 1.204 | ja |
| 3 | 1.002 | 25.008 | 1.404 | ja |
| 4 | 1.203 | 30.008 | 1.605 | ja |
| 5 | 1.402 | 35.009 | 1.804 | ja |
| 6 | 1.602 | 40.010 | 2.004 | offen |

## Vorgemerktes ACK

Sei s die ACK-Länge bis acht Byte und b die Zahl der **anderen**
seit dem Vormerken veröffentlichten Bytes. Bei `s + b ≤ 8` darf
der Ring zu Beginn voll sein. Ein abgelehnter Versuch verlangt noch
mindestens `64 − s` belegte Plätze. Eine zwischenzeitliche Leerung
scheidet aus. Höchstens `63 + b − (64 − s) ≤ 7` Entnahmen sind möglich.
Abgesehen vom anfangs schon laufenden Durchlauf benötigt jede Erneuerung
mindestens eine eigene Entnahme. Damit bleiben höchstens neun Intervalle
der Länge D und mit 640 Takten Zuschlag **1.803 ms** bis zu einem noch
abgelehnten Versuch. Ein erfolgreicher Versuch beendet die Frist
vor der Altersprüfung.

Alternativ gilt weiterhin die [Platzrechnung](wait_activereplay.md)
für höchstens 40 ACK-Bytes und 23 sonstige belegte Plätze im V2-Teil.
Bei fehlender Deckung durch eine dieser Bedingungen bleibt die
ACK-Frist offen. Eine Fehlermeldung im laufenden Druck folgt daraus
nicht.

## Nachprüfung

Nach den genannten Einzelprüfungen ab `research/task0032-ports` mit
aktiven Assertions und denselben Eingaben.

```sh
python3 -B -m unittest joint.wait_activeclock_test
python3 -B joint/wait_activeclock.py "$W/source" "$W/2995.zip" | tail -1 | sha256sum
```

SHA-256 der letzten Zeile samt Kennung und LF
`7426749106bb4fadfce56e427e2c8d963a7387bf83fe4fe671832971f17de69e`.
Die [Gegenproben](wait_activeclock_test.py) prüfen die Timerphasen,
den Zählerumlauf und die letzten freien Plätze. Keine allgemeine
Paarreduktion und keine Hardwarefreigabe.
