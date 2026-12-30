# X44 · Alle Paketaufteilungen von N15 bis N273

**Ab einem gesunden Abschluss von N14 erzeugt der Parser bei den 259
V2-Paketen keine erste Wiederholungsanforderung wegen Inhalt, Länge
oder Reihenfolge.** Das gilt auch bei Rückkehr zwischen beliebigen
Bytes, vollem Befehlspuffer und bereits wartenden Folgepaketen.
Mit der [Zeitgrenze für Teilpakete](wait_activestamp.md) entfällt
auch der fünfte Aufruf von `requestResend` bei `0xf5b2`.

Damit scheidet für `0xe802 × 0x27812` dieser Weg in den Transportfehler
aus. Die beiden [TX-Fristen](wait_activereplay.md), ein Fehler des
[blockierenden Schreibers](wait_activeblock.md) und die bisherige
UART-Vorgeschichte bleiben eigene Bedingungen.

## Anfang und Grenzen

Arduino #2995, tatsächliche [Paketfolge](wait_job.py) einschließlich
M400, M114 und M104 S0. Nach N14 M110 stehen beide Zeilenzähler auf
14, `waitingForResend` auf 255. Länge, Kommentar, ausgeliehener Text,
Aufnahmeflag, Wiederholungsphase, ausstehendes ACK und Terminalbyte
sind null. Der Prüfer erreicht diesen Zustand über alle acht
ASCII-Zeilen in einem Referenzlauf. Der Satz beginnt dort. Er setzt
keine bestimmte Aufteilung der V2-Bytes voraus.

Bis zum ersten untersuchten Fehler gelten die Bedingungen für
Objektbesitz, Register, unbeschädigten Stack und den alleinigen
Vordergrund. Kein Neustart, keine Fremdbytes, keine Änderung des
Terminalbytes. Gültige Queue aus zwei Plätzen, Druckphase 0 bis 13.
Die Eingabe kommt unverändert und in Reihenfolge an. Bis zur Aufnahme
bleibt jedes [veröffentlichte Byte](wait_activeloss.md) im Ring.
Die Aussagen über die Reihenfolge gelten für jedes erreichte Präfix.
Eine Garantie, wann der Vordergrund wieder läuft, ist dafür entbehrlich.

## Induktion über die Entnahmen

1. **Eintritt.** Der [Prüfer](wait_activeparse.py) übernimmt die
   Phasen- und ACK-Schranken aus der [Wiederholungsprüfung](wait_activereplay.md).
   Die gesunde Pumpe kann weder den Leseindex bei `0x1068c` verwerfen
   noch den Marker bei `0x1069e` setzen. Vor einer Entnahme müssen
   der Platztest bei `0xf4f8` und die Zeitprobe passiert sein. Ein
   voller Puffer und eine leere Abfrage lassen das Präfix stehen.
   Bei einer Leerprobe mit Länge null und Wartewert 255 entfällt
   der Altersvergleich. Für ein offenes Präfix greift die Zeitgrenze.
2. **Ein Byte.** Die Entnahme ab `0xf644` lädt den ältesten Wert
   in r22 und erhöht den Leseindex bei `0xf65e`. Bei `0xf670`
   gelten r1, r14, r15 und r17 gleich null. Die Restzahl in r16
   darf vom bisherigen Aufruf abhängen. Die verknüpfte Ausführung
   jedes Zwischenbytes erreicht `0xf692` ohne Verwendung oder
   Änderung dieser Restzahl. Sie verlängert das richtige Präfix um
   genau ein Byte und erhält die benötigten Register. Nach dem
   ersten Byte ist das Format binär, nach dem vierten steht die
   Länge 22, 10 oder 14 fest. Der Zähler beginnt bei 127. Für ein
   Paket sind höchstens 21 Rücksprünge nötig.
3. **Letztes Byte.** Für beide Schreibplätze, Belegungen null und
   eins und alle 14 Druckphasen endet der Weg bei `0xf512`. Beide
   Zeilenzähler und das genau einmal vorgemerkte ACK tragen die
   Paketnummer. Länge und Aufnahmeflag sind wieder null, der
   Wartewert ist 255. In Phase 0 bis 5 stimmen alle belegten Felder
   des veröffentlichten Befehls bytegenau mit dem Paket überein.
   In Phase 6 bis 13 wird die Zeile bestätigt, der Schreibplatz
   und die Anzahl bleiben unverändert. Dort wird kein vertrauenswürdiger
   Binärstrom eingetragen. Das nächste Paket kann erst nach Rückkehr
   und Freigabe des ACK-Platzes beginnen.

Der Test führt **5.407 Zwischenübergänge und 14.504 Abschlussübergänge**
aus. Das Präfix ist nach jedem Zwischenbyte dasselbe, ob der Aufruf
weiterläuft oder nach leerer Probe zurückkehrt. Zusammen ergeben die
5.407 unabhängigen Trennstellen bis zu 2⁵⁴⁰⁷ Aufteilungen der Folge.
Die Induktion schließt auch beliebig viele Aufrufe ohne Entnahme ein,
solange die Voraussetzungen gelten.

## Warum der Schnitt trägt

Der Interpreter verwirft Lesezugriffe auf unbestimmte Eintrittsregister,
Flags, alte Stackdaten, alte Befehlsfelder und noch nicht empfangene
Bytes. Der verschiebbare Rahmen über Y hat 71 lokale Bytes. Seine
Adressrechnung darf keine Entscheidung über Statusflags liefern.
Die Uhr am ACK-Ende darf nur in den Zeitstempel gelangen. Die direkte
Schreibersuche prüft auch Hilfsaufrufe und Interrupts. Der zweite
Aufrufer von `ReceiveFrame::append` übergibt bei `0xd6b8` eine lokale
Kopie. Für indirekte Zugriffe gelten weiterhin die Objektgrenzen.

Die Zuordnung der Paketnummer zum vorgemerkten ACK endet vor dem
Schreiben in den Sendering. Sie setzt keine pünktliche Zustellung
voraus. Der Schluss auf die [Fünferregel](wait_activeloss.md) braucht
weiter die korrekte Ausgabe und Zuordnung der Bestätigungen beim Host.

## Nachprüfung

Mit aktiven Assertions ab `research/task0032-ports` und denselben
[Eingaben](wait_activereplay.md#nachprüfung).

```sh
python3 -B -m unittest joint.wait_activeparse_test
python3 -B joint/wait_activeparse.py "$W/source" "$W/2995.zip" | tail -1 | sha256sum
```

SHA-256 der letzten Ausgabezeile einschließlich Kennung und LF
`3600656a26dee62fb4da8ac8e9c8ade3bd0c466a699f6110f3ffd0c6a6661c51`.

Der Bildlauf verwirft elf geänderte Operanden und vier Änderungen
an den Byteübergängen. Eine beschädigte Prüfsumme führt über
`0x1033c`, eine übersprungene Zeile über `0xfa3e` tatsächlich zu
Phase 4. Ein gemischter Lauf prüft den Wechsel des Ringindex von
255 auf 0, bereits vorliegende Folgepakete und die volle Queue. Die [Tests](wait_activeparse_test.py)
berechnen die Befehlsfelder, Prüfsummen und Trennstellen unabhängig.
Keine Hardwarefreigabe.
