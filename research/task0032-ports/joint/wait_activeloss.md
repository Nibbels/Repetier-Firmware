# X44 · Welche Empfangsfehler den Transportstopp auslösen können

**Unter der Fünferregel kann der Empfangsring den ersten Verlust
im V2-Auftrag nicht verursachen.** Löst bei `0xf15a` eines der unteren
sieben Bits den [Transportstopp](wait_activepair.md) aus, muss bei
dieser Vorgeschichte schon ein früherer RX-Dienst ein Fehlerbit
des UART gesehen haben. Er liegt vor dem Test im Vordergrund, also
auch vor dem betrachteten Timer1 an der späteren CLI. Die Sperre kann
dann nicht der Ursprung dieses ersten Fehlers sein.

## Wie viel Platz der Auftrag benötigt

[ASCII-Vorlauf und 259 V2-Pakete](wait_activedirect.md#geprüftes-v2-profil),
leerer Empfangsring bei der Initialisierung. Ausschließlich dieser
Datenstrom, keine zusätzlichen Bytes, keine Wiederholung oder fremde
Bestätigung. Der Host gibt höchstens fünf Pakete vorab frei. Für jedes
weitere muss die jeweilige nummerierte Bestätigung vorliegen. Jede
solche Bestätigung erfordert die vollständige Entnahme bis einschließlich
des bestätigten Pakets durch den Vordergrund. Diese Zuordnung ist eine
Voraussetzung. Der Zeitpunkt der Entnahme darf sonst beliebig sein.

Nach k bestätigten Paketen können höchstens die nächsten fünf ganz oder
teilweise vorliegen. Der [Prüfer](wait_activeloss.py) betrachtet alle
Präfixe einschließlich der letzten drei Pakete mit 10, 10 und 14 Bytes.
Für fünf Pakete reichen **110 Byte**, selbst wenn jedes Byte schon
im Ring läge. Selbst die Überzählung aller 68 ASCII-Bytes ergäbe nur
178. Der Ring hat 255 nutzbare Plätze. Die 127 Byte Hostkredit und
das unabhängige Leselimit bleiben unverändert. Ohne Vorlauf passen
elf volle G1 noch in den Speicher, zwölf benötigen 264 Byte.
Das ist eine Gegenprobe, keine Erhöhung des Hostkredits.

## Verknüpfte Zugriffe auf Arduino #2995

Die üblichen Bedingungen für Stack, Register, korrekte Zeiger und
Alleinbesitz der Objekte gelten, insbesondere kein Neustart und keine
fremden Schreiber. Der Nachweis verwendet die 256 möglichen Startwerte
beider Indizes. Eine Unterbrechung der Vordergrundentnahme vor dem
Tail-Schreiben zählt das gelesene Byte vorsorglich weiter zum Rückstand.

* `0x29f7c` liest den Status vor UDR0. Die Maske `0x1c` übernimmt
  FE0, DOR0 und UPE0. Bei fehlerfreiem Status und bisherigen Flags
  null setzt nur ein voller Ring Bit 0. Die Adresse `0x0526 + head`
  liegt selbst bei 255 unter dem ersten Indexbyte `0x0626`.
* Nach dem Start schreibt allein RX den Schreibindex. Der Vordergrund bewegt
  den Leseindex nach dem Lesen bei `0xf65e` oder leert den Ring unter
  CLI bei `0x1068c`. Der Übertragungsmarker setzt allein Bit 7 und
  nur bei zuvor freien Flags. RX lässt ein gesetztes Bit 7 stehen,
  TX löscht höchstens dieses Bit. Ein gesetztes unteres Bit bleibt
  erhalten. Mit Marker darf der Dienst Daten bewusst verwerfen.
* Die [Gegenproben](wait_activeloss_test.py) prüfen alle Startindizes
  bis zum ersten verweigerten Byte und nach genau einer Entnahme,
  alle Paketfenster sowie die Priorität der Fehlerbits. Der Bildlauf
  prüft 65.536 Indexpaare, 131.072 Flagfälle und sieben geänderte
  Operanden.

## Abgleich mit den vier Simulationen

Die [aufgezeichneten Veröffentlichungen](wait_actual.py) der ACKs
liegen in allen 1.036 Fällen nach der letzten zugehörigen UDR-Lesung.
Die kleinsten Abstände bei 0, 200, 275 und 500 ms Pause betragen
10.951, 6.387, 10.951 und 6.443 CPU-Takte. Pro Fahrt stimmen alle
5.734 Bytes in Reihenfolge und Inhalt überein. Der größte Abstand
vom Byteende bis zur UDR-Lesung beträgt 948 Takte. Diese Beobachtung
allein belegt keine allgemeine Frist und keine Entnahmezeit im
Software-Ring.

## Nachprüfung

Ab `research/task0032-ports` mit aktiven Assertions, den Eingaben für
[die direkte Sperre](wait_activedirect.md) und den vier JSON- und
OBS-Dateien aus der [Fahrtenprüfung](wait_activevisits.md).

```sh
python3 -B -m unittest joint.wait_activeloss_test
python3 -B joint/wait_activeloss.py "$W/source" "$W/2995.zip" "$W/traces" | tail -1 | sha256sum
```

SHA-256 der letzten Zeile samt Kennung und LF
`106fb2e7179db65540dfdbfaa7c7e6575f1b4d76547a026175beb74fc9fcd579`.
Die Entstehung eines früheren DOR und andere Transportursachen bleiben
getrennt zu prüfen. Keine Hardwarefreigabe.
