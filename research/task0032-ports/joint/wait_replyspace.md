# X44 · Wann die Bestätigung von N17 in den Sendering passt

**ACK17 passt selbst ohne eine einzige TX-Entnahme in den Ring**, wenn
nach ACK15 höchstens elf Softwarebytes anstehen und vor ACK16 und
ACK17 jeweils höchstens 18 weitere Bytes hinzukommen. Der [kurze
Wiederholungsweg zur Temperaturregelung](wait_preheat.md) setzt eine
zuvor aufgeschobene Bestätigung voraus. Die Platzprüfung kann diesen
Aufschub unter den genannten Bedingungen nicht ausgelöst haben.

## Zwei Statusmeldungen

Der [Vorlauf](wait_firstpump.md) liefert sieben Bytes unter seinen
Zeitbedingungen. Die schwächere Vorgabe von elf lässt zusätzlich alle
vier Bytes von M110 stehen. Eine Zeile `busy: processing` mit CR und LF
braucht 18 Bytes. Die beiden Grenzen schließen alle weiteren Ausgaben
im jeweiligen Abschnitt ein. Sie sind Voraussetzungen und folgen
nicht allein aus dem Zeitabstand für Statusmeldungen.

| Nach ACK15 | Nach Status und ACK16 | Vor ACK17 | Bedarf mit ACK17 | Frei danach |
|---:|---:|---:|---:|---:|
| 7 | 32 | 50 | 57 | 6 |
| 11 | 36 | 54 | 61 | 2 |
| 11, zusätzlich zwei Prüfbytes vor ACK17 | 36 | 56 | 63 | 0 |
| 11, zusätzlich drei Prüfbytes vor ACK17 | 36 | 57 | 64 | Aufschub |

Für einen Anfangsbestand s dürfen die beiden Ausgaben **zusammen**
bis zu 49 − s Bytes beanspruchen. Der Sendering hat 64 Positionen,
davon 63 nutzbar. Beide Antworten brauchen je sieben Bytes.
Ohne Entnahmen genügt damit bei zwei vollen Statuszeilen sogar
s = 13. Mit s = 14 reicht der Platz nicht. Entnahmen des einzigen
Verbrauchers vergrößern den freien Bereich. Auch während der
Veröffentlichung kann kein zweiter Produzent den reservierten Platz
belegen.

## Grenzfall mit echter Empfangspumpe

Der [Prüfer](wait_replyspace.py) legt die beiden binären G1 N16 und
N17 an den RX-Positionen 90 bis 133 ab. Beide Befehlsslots sind frei.
Auf jedem der vier Programme beginnt jeder Tabellenfall an allen
64 Positionen des Senderings. Vor jedem der beiden Aufrufe von
`GCodeInput::readFromSerial` führt der AVR `keepAlive(Processing)`
aus. Das Alter wird dafür zweimal auf 2.000 ms vorbereitet. Zwischen
den Aufrufen vergehen im Versuch keine gemessenen zwei Sekunden.
Die beiden Kontrollen fügen über `UsbSerial::write` zwei bzw. drei
einzelne Bytes hinzu.

* Mit 56 belegten Positionen veröffentlicht `tryWriteSpan` die
  ganze Antwort über genau einen Kopfspeicherzugriff bei `0x2a02a`.
* Mit 57 bleiben Kopf, Veröffentlichungszähler und alle 64 Ringbytes
  unverändert. N17 ist bereits angenommen. Die Antwort bleibt
  vorgemerkt und `dispatchDeferred()` liefert wahr.
* Genau ein regulärer TX-Dienst mit 74 Takten übergibt das älteste
  Byte an UDR. Beim nächsten Pumpenaufruf wird ACK17 vollständig
  veröffentlicht. Die Sperre entfällt. Der RX-Leseindex bleibt
  134, die Zahl der Befehlsslots bleibt zwei.

Diese Gegenprobe trennt die erfolgreiche Annahme eines G1 von der
Veröffentlichung seiner Bestätigung. Sie setzt gesunden Transport,
reguläre Reihenfolge und freie Befehlsslots bei Annahme voraus.
Eine spätere volle Bewegungsqueue, weitere Statusmeldungen nach
ACK17 und die tatsächliche Sendephase sind gesonderte Fragen.

## Fünf Hostkredite bei reiner ACK-Ausgabe

Im [V2-Auftrag](wait_creditflow.md) sind anfangs N15 bis N19
freigegeben. Ab N20 kann der Host Paket n erst senden, wenn LF
der Antwort auf n − 5 bereits an die UART übergeben wurde. Damit
sind bei der Antwort auf n alle Vorgänger bis einschließlich n − 5
aus dem Software-Ring entnommen. Auch ein teilweise entnommener
Vorgänger wird vorsichtig mit seiner ganzen Länge gezählt.

Sind außer den nummerierten Bestätigungen keine Bytes im Ring,
bleiben einschließlich der neuen Antwort höchstens fünf Antworten.
Bei N17 sind das höchstens 21 Bytes, bis N99 höchstens 35.
Ab N100 wächst die Zahl bis N104 in Einerschritten auf **40 Bytes**.
Bis einschließlich N273 bleiben so mindestens 23 Plätze frei.
Ein allgemeines Intervall von 18 Zusatzbytes je Befehl lässt sich
daraus nicht ableiten.

## Nachprüfung

Ab `research/task0032-ports` erhält `joint/wait_replyspace.py` die
[Referenzquelle und vier Archive](../solo_auto.md#wiederholen) in der
Reihenfolge 2995, 1431, 3000, 1436. Die 256 Läufe je Bild stimmen
an 1.352 abgerufenen Befehlsadressen überein. SHA-256 der sortierten
JSON-Zeile mit LF ist
`b0e78107b868a0f733276cb4d80b7e2bb06c32486d8e4e401971ff235be1c627`.
Die sieben [Tests](wait_replyspace_test.py) prüfen alle Ringlagen
und Füllstände sowie die Grenzen der Hostfolge.

`conditional=True`, `prepared=True`, `runHistory=False`,
`physicalAcceptance=False`, `releaseProof=False`.
