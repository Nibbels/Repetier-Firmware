# X44 · Wie viel Empfangsspeicher zwei Sendefolgen brauchen

**Auch verspätete Zustellung ist möglich.** Wenn N48 bis N53
nur aufgehalten wurden und N54 bis N59 sofort dahinter ankommen,
können beide Fenster gleichzeitig im Empfangsring liegen. Die
[beobachteten 102 und 98 Byte](solo_host_pty.md#was-nach-fehlenden-antworten-passiert)
passen zusammen mit 55 Byte Reserve in die 255 nutzbaren Plätze.
Der [Test am Empfängerquellstand](solo_window_ring.py) hat zuerst
alle 200 Byte eingelagert. N48 bis N59 wurden danach jeweils
einmal in Reihenfolge angenommen und quittiert.

## Wenn N48 wirklich fehlt

Im [AVR-Versuch](solo_window.md) provoziert der sieben Byte lange
N54 M105 die Nachforderung. Von den 98 Byte können dann noch
höchstens 91 übrig sein. Beim Veröffentlichen des Antwortblocks
leert `UsbSerial::tryWriteResendSpan` den Softwareempfang.
Bis zur Übergabe des letzten Zeichens der Resend-Zeile an UDR0
verwirft der RX-Interrupt weitere Eingaben. Was vom alten Fenster
danach noch ankommt, steht vor der Synchronisation im Ring.

Vor `ok 48` folgen vom Server 64 Nullbytes und der 19-Byte-G1.
Selbst bei vollständig pausierendem Vordergrund reichen hier
**91 + 64 + 19 = 174 Plätze**. Bei einem Budget von 127 Bytes
je Besuch genügen im Test höchstens zwei Besuche bis zur Annahme
der ersten Wiederholung. Die 200 Byte der gespeicherten Originale
kommen in diesem Fall gerade nicht zusammen mit den 64 Nullbytes.

Die Prüfung variiert die Länge des behaltenen Endes von 0 bis 91.
Vor dem ersten neuen Besuch ist N47 weiterhin die letzte angenommene
Nummer. Die alten Bytes und die Nullfolge führen zu keinem neuen
Befehl. Die Wiederholung von N48 beendet die Wiederherstellung.
Anschließend nimmt der Test N49 bis N54 und N55 bis N59 gruppenweise
entgegen. Gruppierung und Pausen sind Testvorgaben. Der Serverversuch
belegt die Originale und die Pause vor `ok 48`.

## Grenze der Rechnung

Bei anfangs leerem Ring belegen zwei auf je 127 Byte begrenzte
Folgen zusammen höchstens 254 Plätze. Bei vollständigem Verlust
der ersten Folge genügen nach der Anforderung für die zweite
Restfolge und denselben Wiederholungsanfang höchstens
(127 − 7) + 64 + 19 = 203 Plätze. Voraussetzungen sind derselbe
sieben Byte lange Auslöser, geordnete Ankunft, höchstens ein
zusätzliches Fenster ohne Quittung und keine weiteren Eingaben.
Das ist eine Speicherrechnung. Sie gibt dem Server keinen größeren
Kredit und sagt nichts über beliebige Paketlängen, weitere Fenster,
Protokollfristen oder die rechtzeitige Bedienung der Hardware.
Die Parseraussage betrifft die geprüfte Bytefolge.

## Nachprüfung

Ab `research/task0032-ports` mit aktiven Assertions unter CPython
3.12.16 und g++ 14.2.0. `python3 -B -m joint.solo_window_ring`
erhält als einziges Argument das Integrationsrepository.
Der Prüfer bindet die Git-Bäume `Repetier` und `tests` aus
[`c48c392c`](https://github.com/Nibbels/Repetier-Firmware/tree/c48c392c0f0d8cd2fa074e57079126c48d5ed70c).
Getestet wurde `abebf1fd` mit denselben Bäumen. Er ergänzt in einer
temporären Kopie den bestehenden Hostaufbau um die Fensterdaten.
Der Test startet mit N46 M110, dem geprüften N47 und zwei
`wait` nach je 1.001 ms Testzeit. Jede Belegung startet in einem
eigenen Prozess. Reale Bewegungen und IRQ-Laufzeiten gehören
zum getrennten AVR-Versuch.
