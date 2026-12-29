# X44 · Welche Statusentscheidungen die vier Modellläufe treffen

**In allen vier Läufen gibt die Firmware zwischen ACK78 und ACK79
genau einmal `busy: processing` aus.** Bei der vorigen Prüfung
fehlte noch eine Millisekunde. Die Zusatzpausen vor N238 lösen
weder eine Wiederholungsanforderung noch `wait` aus. Selbst bei
500 ms Pause war das höchste geprüfte Datenalter 475 ms und der
Empfangsrahmen leer.

## Das erste fällige Busy-Signal

Zu Beginn der Aufzeichnung steht `lastBusySignal` auf 6.000 ms.
Die letzte negative Prüfung erfolgt bei 7.999 ms. Bei **8.006 ms**
beträgt das Alter 2.006 ms. Der folgende Vergleich sieht bei
8.013 ms bereits die erneuerte Marke. Alle weiteren Prüfungen bis
zum Ende der Aufzeichnung bleiben unter der
[Schwelle von 2.000 ms](wait_notices.md). Die vier Läufe teilen
diesen Ablauf bis zur Ausgabe.

| Ereignis | Takt im Modell |
|---|---:|
| Prüfung mit Alter 2.006 ms | 128.154.157 |
| Erstes Byte im Sendering veröffentlicht | 128.154.245 |
| Letztes der 18 Bytes veröffentlicht | 128.162.325 |
| Beginn des Speicherns von 8.006 ms | 128.162.345 |

Zwischen Vergleich und Speicherung liegen alle 18 einzelnen
Kopfänderungen für den Text einschließlich CR und LF. Jede weitere
Beobachtung bis zum Ende zeigt 8.006 ms als Busy-Marke. Das bestätigt
den [Befund zur ausbleibenden Erneuerung bei einer ACK](wait_notices.md)
für die beobachteten Abläufe.

## Warum der Host trotz der Pause kein wait erhält

Die Tabelle zählt nur Vergleiche zwischen den Veröffentlichungen
von ACK15 und ACK269. Alle Vergleiche mit leer erkanntem RX liegen
nach ACK237 und vor dem ersten Byteende von N238. Das Datenalter
zählt ab dem letzten produktiven Empfangsaufruf. Der Host plant die
Pause bereits vor der Annahme von N237 ein.

| Zusatzpause | Busy-Prüfungen | Prüfungen bei leer erkanntem RX | Davon Alter über 200 ms | Höchstes Datenalter |
|---:|---:|---:|---:|---:|
| 0 ms | 652 | 0 | 0 | entfällt |
| 200 ms | 578 | 332 | 0 | 176 ms |
| 275 ms | 578 | 482 | 98 | 250 ms |
| 500 ms | 578 | 1.139 | 755 | 475 ms |

Die 200-ms-Prüfung setzt einen **offenen Teilrahmen oder eine
laufende Wiederholungsanforderung** voraus. An jeder aufgezeichneten
Entscheidung sind Rahmenlänge und Wiederholungsstatus 0 bzw. −1.
Somit wird dieser Zweig auch bei den 853 höheren Alterswerten
übersprungen. Daraus folgt keine allgemeine Zeitgarantie für
Teilrahmen. Für `wait` müssten mehr als 1.000 ms vergangen sein.
Diese notwendige Bedingung scheitert bereits unabhängig von der
hier nicht protokollierten Befehlsqueue. Die eine ältere
`wait`-Zeile im ASCII-Vorlauf liegt vor dieser Aufzeichnung.

## Abstände der Paketannahmen

Tᵢ ist das Sample des letzten `readFrame`-Aufrufs bei der Annahme
von Nᵢ. Der erste beobachtete Vergleich nach jeder ACK15 bis ACK269
ist hier ein Busy-Test vor der nächsten ACK. Sein Datenzeitstempel
ist noch **genau Tᵢ**. Die Folgerung nutzt den vollständigen,
gesunden V2-Strom mit lückenloser Paketfolge und genau einem
Leser. Eine Erneuerung wegen Leerlauf hätte einen früheren
Leerlauftest erfordert. Ein neues Lesen von Nutzdaten hätte einen
Teilrahmen hinterlassen oder die nächste ACK ausgelöst. Eine noch
vorgemerkte ACK sperrt ihrerseits den Busy-Test. Es gibt keine
Trennbytes oder leeren Rahmen.

| Pause | T₂₃₇ → T₂₃₈ in ms | Größter Einzelabstand | Größter Abstand über fünf Antworten |
|---:|---:|---:|---:|
| 0 ms | 8.998 → 9.005 | 34 ms bei N39 bis N40 | 94 ms bei N39 bis N44 |
| 200 ms | 8.998 → 9.174 | 176 ms bei N237 bis N238 | 202 ms bei N233 bis N238 |
| 275 ms | 8.998 → 9.249 | 251 ms bei N237 bis N238 | 280 ms bei N234 bis N239 |
| 500 ms | 8.998 → 9.474 | 476 ms bei N237 bis N238 | 502 ms bei N233 bis N238 |

Als Gegenprobe genügt am linken Rand das letzte Vergleichssample
vor der jeweiligen ACK. Es liegt spätestens bei Tᵢ. Ein Leerlauftest
im selben Leseaufruf hätte genau Tᵢ verwendet. Am rechten Rand
reicht der erste danach beobachtete Datenzeitstempel auch als
Obergrenze. Selbst so bleiben die 254 Einzelabstände pro Lauf
bei höchstens 477 ms und die 250 Fünferabstände bei höchstens
502 ms. Damit gelten die beiden Zeitbedingungen der
[Statusrechnung](wait_notices.md) in diesen Läufen.

## Uhren und ausgeführte Befehle

Der [Prüfer](wait_clocks.py) übernimmt den [Abgleich der Leitungs-
und Ringdaten](wait_actual.py) und verwendet aus jeder
[Zusatzspur](wait_visits.py) nur die Statusentscheidungen. Die
Aufzeichnung beginnt, sobald der Host die ersten binären Pakete
eingeplant hat. Sie reicht bis zum Ende des Laufs. Eine vor der
Interruptauswahl sichtbare Adresse zählt erst, wenn der Vordergrund
den zugehörigen Befehl auch ausführt.

| Byteadresse in X44 #2995 | Beobachtung |
|---|---|
| `0xf440` | Beginn des Ladens von `lastBusySignal`. Y enthält den geprüften Zustand. |
| `0xf572` | Beginn des Ladens von `timeOfLastDataPacket` nach leerem RX-Test und bei gesundem Transport. |
| `0xf48e` | Erster Speicherzugriff zur Erneuerung von `lastBusySignal`. Der alte Wert steht noch im RAM. |

Die Register r12 bis r15 enthalten den Wert aus `millis()`. Der
Prüfer rekonstruiert ihn zusätzlich aus der Zeitfolge der
Interruptdienste. Ab dem ersten geschützten Laden bei `0x8b58`
brauchen die vier Ladebefehle acht eigene Takte, die
Wiederherstellung von SREG einen, RET fünf und die beiden
Registerkopien zwei. Bis zur ersten Tabellenadresse folgen drei
Takte für Zustandstest und Sprung, bis zur zweiten zehn Takte
für RX-Indizes, Wiederholungsstatus und zwei übersprungene Sprünge.
Der Prüfer zählt ab der jeweiligen Marke **19 bzw. 26 eigene Takte
zurück**. Er berücksichtigt nur Einschübe an Befehlsgrenzen und
zieht verschachtelte Dienste innerhalb von Timer1 nur einmal ab.

Nach k vor diesem Sample beendeten Timer0-Überlaufdiensten beträgt
der Zähler ⌊128k / 125⌋ ms ab Initialisierung. Jeder dieser
Dienste muss abhängig vom Rest 80 oder 85 Takte dauern. Der Wert
bei `0xf48e` stammt noch vom zugehörigen Busy-Test. Beim Vergleich
auf `Calibrating` hat `sbiw` inzwischen vier von Y abgezogen.
Für `Processing` ist deshalb vor der Speicherung 0xfffd zu sehen.

Über die gesamten vier Aufzeichnungen einschließlich der Ränder
stimmen alle **7.144 rekonstruierten Samples** mit den Registern
überein. Bei 116 Vergleichen liegt ein Interruptdienst zwischen
Sample und Vergleich. In 14 Fällen ist die Millisekundenuhr beim
Vergleich bereits weitergelaufen.

## Nachprüfung

[wait_clocks.py](wait_clocks.py) erhält bei aktiven Python-Assertions
das Verzeichnis mit der gebundenen Referenz `binary.json` und je
einem Satz `.json`, `.obs`, `.visits` für die Pausen 0, 200, 275 und
500 ms. Die [elf Tests](wait_clocks_test.py) prüfen Schwellen,
Überlauf, Interruptgrenzen, Speicherung und die Bedingungen für
die Rekonstruktion von Tᵢ. SHA-256 der sortierten JSON-Zeile mit LF
ist `5bfe6b57a0b84be3eb34cead437fc48abbe9ef39bdfbcb4bb835b035e6ddf09f`.

Die Beobachtungen gelten für diese vier simulierten Läufe von
RF2000-X44 #2995. Andere Zeitlagen und reale Hardware bleiben offen.
`runHistory=True`, `physicalAcceptance=False`, `releaseProof=False`.
