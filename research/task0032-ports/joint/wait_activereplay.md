# X44 · Erste Änderung der Wiederholungsphase vor 0x711a

Für den [V2-Referenzfall](wait_activedirect.md) bleibt bei
`0xe802 × 0x27812` nur der reguläre Transportaufruf. Hier geht es um
sein drittes Fehlermerkmal, Phase 4 bei `0xf162`. Die unteren sieben
Verlustbits und der Fehler beim blockierenden Schreiben sind unabhängig.

**Ergebnis.** Solange der Parser keine Wiederholung anfordert und beide
unten beschriebenen TX-Fristen eingehalten werden, bleibt die Phase
null. Der Stopp kann dann nicht über dieses Merkmal den ersten
Empfangsverlust verursachen. Ein gültiger Bytestrom allein reicht
dafür nicht. Schon ein zu spät fortgesetztes Teilpaket oder ein
fehlender Sendefortschritt kann Phase 4 auslösen.

## Erster Übergang

Beginn am ersten Schleifenkopf mit gesundem Protokoll, ohne offenes
ACK und ohne laufende TX-Frist. Es gelten die Annahmen des
[Vorgängers](wait_activedirect.md) zu Speicher, Interrupts, Terminal
und alleinigem Vordergrund. Kein Reset oder Neustart der UART. Der
[Prüfer](wait_activereplay.py) erfasst zwölf direkte Schreiber von
`0x0720` im verknüpften Programm und kontrolliert die IRQ-Schreiber.
Für den ersten Übergang aus null bleiben drei Stellen.

| Adresse | Ziel | Voraussetzung |
|---|---:|---|
| `0xf34e` | 4 | `requestResend` ohne zulässige Wiederholung |
| `0xf39a` | 1 | `requestResend` mit zulässiger Wiederholung |
| `0xd51c` | 4 | ACK- oder Fortschrittsfrist abgelaufen |

Die übrigen Wege der Wiederholungssteuerung benötigen bereits eine
andere Phase. Ein doppeltes Vormerken eines ACK bei `0x36e46` scheidet
aus. Mit Terminal null führt nur `0x1047c` zu `readFrame`. Der Test
bei `0x10468` verlangt ein freies ACK-Feld. Von beiden Stellen, die
ein ACK vormerken, ist bis zur Rückkehr kein zweites Vormerken möglich.
Der Transportdienst selbst kann noch bei `0x70ec` über `0xd51c`
Phase 4 setzen, unmittelbar vor der Fehlerabfrage bei `0x7110`.

## Empfang mit dem verknüpften Parser

Zwei vorbereitete Durchläufe geben dem Parser den gesamten
[ASCII-Vorlauf und die 259 V2-Pakete](wait_job.py) bis N273, jeweils
rahmenweise oder byteweise. Die Kommando-Queue und der TX-Ring werden
zwischen den Rahmen geleert. Bei konstanten Zeitstempeln bleiben alle
267 bzw. 5.734 Aufrufe in Phase null. Der Prüfer kontrolliert für jeden
Rahmen Zeilennummer, ACK und Queue-Belegung. Das sind zwei definierte
Stückelungen. Für andere Abläufe bleibt die korrekte, geordnete
Rahmenverarbeitung Voraussetzung.

| Gegenprobe nach N14 M110 | Beobachtung |
|---|---|
| Erstes Byte N15, RX-Ring leer, Abfrage nach 200 ms | Fortsetzung und ACK 15 möglich |
| Gleiche Abfrage nach 201 ms | Sofort Phase 4, Ursache 1 |
| Letztes Prüfbyte von N15 um ein Bit verändert | Sofort Phase 4, Ursache 1 |
| N15 angenommen, gleicher Bitfehler in N16 | Phase 1, dann 2 und Anforderung von N16 |
| N15 angenommen, weiter mit N17 | Ebenfalls Anforderung von N16 |
| N15 angenommen, N15 wiederholt | `skip 15`, Phase null |

Maßgeblich ist das Alter seit der letzten Datenverarbeitung bei
leerem RX-Ring und gepuffertem Teilrahmen. Eine lange Pause an einer
sauberen Rahmengrenze genügt dafür nicht. Nach M110 ist noch kein
geprüfter Binärstrom etabliert. Daraus erklärt sich der Unterschied
zwischen N15 und N16. Nach einem vorigen Fehler bleiben die weiteren
Wiederholungswege offen.

## Zwei unabhängige TX-Fristen

Der Dienst misst die Zeit bei `0xd3de` und versucht zuerst, ein
vorgemerktes ACK vollständig zu veröffentlichen. Er vergleicht beide
Alter als Differenz modulo 2³² mit 2.000 ms. Die folgenden hinreichenden
Bedingungen verwenden dieselbe fortlaufende Millisekundenuhr.
Sei **L** die längste Dauer eines durchgehend belegten TX-Rings
ohne Entnahme im Inneren des Intervalls.

**ACK.** Nur ein nach dem Versuch weiter offenes ACK kann seine Frist
verletzen. Für die ersten sieben ASCII-Antworten reichen 42 von
63 Plätzen, wenn höchstens 21 andere Bytes belegt sind. M110 sendet
sein einfaches `ok` separat. Im [Fünferfenster](wait_replyspace.py)
benötigen die V2-ACKs einschließlich des neuen ACK höchstens 40 Plätze.
Höchstens 23 andere belegte Bytes einschließlich Resten aus dem Vorlauf
genügen daher beim Versuch. Das Fenster setzt die Freigabe über das
empfangene Zeilenende des fünftletzten ACK voraus.

Alternativ gilt bei beliebiger Anfangsbelegung und höchstens **k**
anderen veröffentlichten Bytes seit dem Vormerken die Bedingung
`k < 56` und `(8 + k) · L < 2000 ms`. Ein erfolgloser Versuch für
höchstens acht ACK-Bytes setzt noch mindestens 56 belegte Plätze voraus.
Bei zwischenzeitlicher Leerung wären höchstens k Plätze belegt.
Seit dem Vormerken gab es also maximal `63 + k − 56` Entnahmen und
höchstens `8 + k` Teilintervalle ohne Entnahme. Die Grenze gilt auch
bei einem späten ersten Versuch, sofern dieser dann erfolgreich ist.

**Fortschritt.** Der Dienst bildet die Zahl veröffentlichter Bytes
abzüglich der Ringbelegung modulo 65.536. Leere beim Platztest
deaktiviert die Frist. Ein neuer Zählerstand oder die erste aktive
Probe startet sie neu. Zwischen zwei aufeinanderfolgenden aktiven
Zählerproben müssen weniger als 65.536 Entnahmen liegen, damit gleiche
Werte einen Stillstand belegen. Sei **H** der größte Abstand der
Zeitstempel aufeinanderfolgender aktiver Prüfungen ohne Deaktivierung.
Dann genügt `2 · H + L < 2000 ms`.

Der Faktor zwei berücksichtigt die zwei Lesezeitpunkte des TX-Endes.
Die letzte Entnahme kann zwischen `0x2a04a` und `0xd498` liegen.
Die erste aktive Zählerprobe kann deshalb schon einen leeren Ring
vorfinden. Bei unverändertem Zähler bis zur Prüfung n gab es ab dieser
ersten Probe keine weitere Entnahme. Spätestens die zweite aktive
Probe sieht auch beim zweiten Lesen einen belegten Ring. Ihr zweites
Lesen liegt vor dem Zeitstempel der dritten Prüfung und damit höchstens
2 · H nach dem Start. Bis zur Prüfung n vergehen danach höchstens L.
Bei nur zwei Prüfungen gilt schon H.

16 vorbereitete Prüfungen trennen Fortschritt, Platz für sieben Bytes
und beide Fristen bei 1.999 und 2.000 ms, auch über den Uhrüberlauf.
Eine weitere Probe fügt die letzte Entnahme zwischen beiden Lesezugriffen
ein. Ohne zwischenzeitliche Leerprüfung löst ein neu belegter Ring
nach 2.000 ms sofort Phase 4 aus. Die zeitlichen und mengenmäßigen
Voraussetzungen sind keine gemessenen Garantien für eine Druckfahrt.

## Nachprüfung

Ab `research/task0032-ports` mit aktiven Assertions, NetworkX 3.4.2,
Quellstand `1b16d032` und Arduino-Archiv #2995. Optional folgt als
drittes Argument das Elternverzeichnis der 200 Sketch-Dateien in
`Repetier`.

```sh
python3 -B -m unittest joint.wait_activereplay_test
python3 -B joint/wait_activereplay.py "$SOURCE" "$W/2995.zip" | tail -1 | sha256sum
```

SHA-256 der letzten Zeile einschließlich LF
`45822d8532be7f71d7897196dec8f5d8bc146e1fdd5d72270489a49510373b4d`.
Die allgemeine Paarliste bleibt unverändert. Keine Hardwarefreigabe.
