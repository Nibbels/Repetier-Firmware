# X44 · Vom ASCII-Vorlauf bis zum binären N15

**Eine Ausgabe von `ok` für N14 ist keine Startbedingung des
[Referenzhosts](wait_activeascii_host.md).** Entscheidend ist, ob der
Vordergrund die Zeile verarbeitet hat. Die [Prüfung](wait_activeascii.py)
verbindet den äußeren Schleifenkopf mit dem Leser und testet den Wechsel
von ASCII auf V2 am verknüpften Arduino-Bild #2995.

## Was zwischen zwei Freigaben passieren muss

Am ersten passenden Schleifenkopf M sind die geplanten ASCII-Bytes und
das simulierte UART-FIFO leer. Unter fehlerfreiem Empfang mit gültiger
Veröffentlichung vor RETI sind die Bytes entweder entnommen oder im
Software-Ring. Die sieben regulären Befehle bis M114 wurden bereits
aufgerufen und durch den Vordergrund entfernt. N14 M110 erhält keinen
solchen Aufruf. Es bleiben höchstens zwölf Bytes im Ring.

Die nächste Freigabe C für N15 braucht einen **anderen** Besuch an
`0x36304`. Bei einem Interrupt vor diesem CALL unterdrückt `skip` die
erneute Bewertung der Hostbedingung unmittelbar nach RETI. Der lokale
Graph ab dem CALL enthält bis zum ersten Aufruf von `readFromSerial`
46 Adressen. Jeder Weg erreicht eine der vier Stellen `0x3633c`,
`0x36346`, `0x363e8` oder `0x36408`. Der Prüfer verwirft auch einen
Zyklus vor dem Lesen. Aufgerufene Funktionen müssen regulär zurückkehren.
Nach dem Befehlsaufruf bei `0x364c2` folgt direkt das Entfernen bei
`0x364c6`.

Bei gesundem Protokoll und Terminal null, ohne vorgemerktes ACK,
geliehenen Text oder fremde Eingabe, erreicht die Pumpe über `0x1047c`
den Leser. Die Queue ist leer. Ein verbliebener Rest von N14 ist
vollständig verfügbar und passt in das Budget von 127 Bytes. Bei
erfolgreicher Verarbeitung steht der Zustand für den
[V2-Eintritt](wait_activeparse.md) deshalb schon vor C fest. Auf die
tatsächliche Aussendung des unnummerierten `ok` kommt es hierfür nicht an.
Ein früherer Empfangs- oder Sendefehler, insbesondere schon bei G28,
oder ein nicht freier Leser muss separat untersucht werden.

## Kontrollen am Bild

* Für die acht LF-Zeilen prüft der Lauf alle 384 nichtleeren
  zusammenhängenden Ausschnitte. Jeder startet mit genau dem passenden
  vorherigen Präfix. Zwei Schreibpositionen und null oder ein belegter
  Befehlsplatz ergeben 1.536 Fälle. Druckphase 0 mit Platz 0, Phase 1
  mit Platz 1, vorbereitete Altwerte, auch über beide Ringgrenzen.
  Ein regulärer Abschluss veröffentlicht die geprüften Befehlsfelder
  mit `ok 0`. Bei N14 stehen beide Zähler auf 14, kein weiterer Befehl
  und keine ACK-Vormerkung entstehen. Die vier Zeichen `ok` CR LF
  gehen direkt in den Sendering.
* Für alle 60 Nichtabschlussbytes kontrolliert der Prüfer zusätzlich
  die [Register- und Speicherabhängigkeiten](wait_activeparse.py).
  Bei allen 60 offenen Präfixen lässt eine leere Abfrage nach 200 ms
  den Inhalt bestehen. Mit künstlich vorgegebener Zeit von 201 ms
  erreicht sie `requestResend` und Phase 4. Das ist eine Gegenprobe.
* Für jeden der zwölf möglichen Reste von N14 blockiert eine volle
  Befehlsqueue die Entnahme. Nach Freigabe eines Platzes gelingt der
  Abschluss. Mit zusätzlich vorbereiteten 110 V2-Bytes in beiden
  Varianten hält der Leser exakt am LF an. Fünf weitere Besuche
  mit rechtzeitiger Entleerung lesen N15 bis N19 in Reihenfolge.
  Diese Überlappung wird künstlich vorbereitet. Sie muss im Referenzlauf
  nicht erreichbar sein.
* Bei `X9.4` liefert der AVR-Parser `0x41166667`, die direkte Rundung
  auf binary32 dagegen `0x41166666`. Beide liefern bei 152,38
  Schritten/mm genau 1.432 Schritte. Dieser Unterschied ist kein
  zusätzlicher X-Schritt.

Die Prüfungen der Abschlüsse sind vorbereitete Ausführungen. Sie setzen
insbesondere freien TX-Platz, reguläre Eingabedaten und den passenden
Anfangszustand voraus. Die Abdeckung aller Ausschnitte ist keine
Enumeration beliebiger Stapel- und Gerätehistorien.

## Wann die Altersprüfung greift

Beide ASCII-Blöcke werden am äußeren Schleifenkopf des Referenzhosts
angesetzt. Die Zeitprobe des Lesers, der das erste Byte einer solchen
Zeile entnimmt, kann nicht vor diesem Kopf liegen. Kein solcher
Aufruf ist am Schleifenkopf aktiv. Für jede Zeile genügt daher das
letzte Byteende ihres gesamten Blocks. Nach 11.920 bzw. 50.320 Takten
ist dieses Ende erreicht. Mit den [47.523 Takten Nachlauf](wait_activeend.md)
genügen 59.443 bzw. 97.843 Takte und damit **6 bzw. 8 ms**. Dafür müssen
die dortigen Bedingungen ab dem angeschnittenen Dienst am letzten
Byteende gelten, insbesondere auch bei Z-Bewegung. Keine X-Länge ist
hierfür nötig. Eine Übertragung der Dienstbedingungen auf die gesamte
Referenzfahrt oder den realen Server bleibt offen.

```sh
python3 -B -m unittest joint.wait_activeascii_test joint.wait_activeascii_host_test
python3 -B joint/wait_activeascii.py "$W/source" "$W/2995.zip" | tail -1 | sha256sum
```

SHA-256 der letzten Zeile samt LF
`f950fd60fe2864179d88f6d80debebb8eb8d5c8cbb9e6f166b3c94593416ede2`.
Keine Hardwarefreigabe.
