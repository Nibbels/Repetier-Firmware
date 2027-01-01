# Vor der ersten Heizfreigabe nach N58

**Im lokalen ECMP-Pilot ist N63 bereits vor der Freigabe zu Ende,
selbst wenn alle Interruptkosten entfallen.** Das betrifft den
fünf Befehle offenen V1-Verlauf `aligned` mit dem geänderten
StepExecutor, noch ohne Änderung an PrintLayers. Einzelprofil
aus dem Bootmodell mit ursprünglicher Sendeverzögerung. Keine
Übertragung einer alten Zeitlage auf ein anderes Programm.

## Beobachtung

Zeitnull ist der Eintritt in den Regler nach dem M105 bei
156.096.370 CPU-Takten. Bis zur ersten Heiz-CLI vergehen 12.333
Takte. Der [Prüfer](grant_bound.py) zerlegt sie in 6.698
Vordergrund, 2.492 Timer1, 930 COMPB, 820 RX und 1.393 TX.
Die 18 Bytes von `busy: processing` mit CR/LF sind vor der
ersten CLI versandt oder an die Hardware übergeben. UDRIE ist
wieder aus. Vor der zweiten Freigabe wird kein ACK59 veröffentlicht.
Alle zehn verbleibenden Byteenden von N63 fallen auf +169 bis
+5.929. Für N64 braucht der Host die vollständige Antwort.

Der [frühere Verlauf](../../joint/solo_restart_gate.md) hatte 16
offene Byteenden und 17 Bytes im Sendering. Die sechs zusätzlich
möglichen Abschlüsse sind für die Vorgeschichte wesentlich.
Weder der Statusbefehl noch die ursprüngliche Sendeverzögerung
allein legen die Restmenge am Reglereintritt fest.

## Bedingter Vergleich mit dem 16-Byte-Rest

Unter den [Drahtbedingungen von C](https://github.com/Nibbels/Repetier-Firmware/blob/99c20d43864b85e7d33d6aef2722f396207b653e/research/task0032-ports/parallel/c/early_b.md)
liegen bei +170 bis +9.770 noch 16 Enden. Betrachtet wird die
offene Auswahl s vor der Sperre im Timer1, der genau die erste
Heiz-CLI unterbricht. Die schon abgeschlossenen RX-Dienste sind
vollständig, kein älteres Byte wartet oder ist in Bearbeitung.
Drei weitere Enden setzen bei 13 vorherigen s < 8.490 voraus.
Bei einem Ende weniger sinkt das verfügbare Budget um 640 und
der erforderliche Aufwand um höchstens 82 Takte.

Bedingungen für den Vergleich sind der gleiche Vordergrundpfad mit
den beobachteten offenen Stellen im Modell und mindestens 17
bereits veröffentlichte Bytes mit UDRIE an. Kein Nachfüllen oder
Sperren, normaler UART-Betrieb mit 640 Takten je Zeichen, 74 Takte
pro Schreib-TX und 82 pro intakter RX-Aufnahme. Der Aufwand des
unterbrechenden Timer1 bis s und der PWM-Dienst bleiben unberechnet.

1. [Der Beobachter](grant_open.py) lässt ausgewählte Interruptstellen,
   gesperrte Grenzen und die gemäß Modell übersprungenen Stellen weg.
   Nach Abzug sämtlicher ISR-Zeit bleiben 4.146 verschiedene
   Vordergrundstellen bis zur ersten CLI.
2. Die [Intervallrechnung](../../joint/wait_ack.py) lässt 640 Takte
   anfängliche Nichtverfügbarkeit und je Schreib-TX ein beliebig
   platziertes geschlossenes Intervall über 640 weitere
   Vordergrundtakte zu. Nach neun solchen Intervallen bleiben
   mindestens 136 Stellen offen. Solange TX verfügbar ist, benötigt
   jede davon einen eigenen höher priorisierten Vektor. Dessen
   Eintritt und RETI kosten allein zehn Takte.
3. Bei n Schreibzugriffen und u unverdeckten Stellen ergibt sich
   mindestens 6.698 + 74n + max(10u, 82 · 13). Das Maximum vermeidet
   doppelte Anrechnung desselben RX. Auch ein leer gelesener Ring
   ist zugelassen, ab dann entfällt die Stellenforderung. Über alle
   n wird das Minimum bei zehn Schreibzugriffen erreicht. **8.504
   Takte** reichen um 14 Takte über die Grenze. Bei erstem Ende
   +184 herrscht Gleichheit. Bei +185 genügt diese Rechnung nicht.

Das ist eine Bedingung für den
[frühen COMPB-Fall von D](https://github.com/Nibbels/Repetier-Firmware/blob/fefa786e9bee01cd500185dc7e8e98c813e68f04/research/task0032-ports/parallel/d/early_b.md).
Kein Nachweis einer gemeinsamen Vorgeschichte mit 16 Enden im
geänderten Programm. Ein anderes Sendefenster, eine frühere
Freigabe, unterbrochene Zeichenfolgen oder kürzere RX-Dienste
brauchen eine eigene Rechnung.

## Wiederholen

[Aufnahme](grant_open.py) wie bei [contour_capture.py](contour_capture.py),
nur Profil `aligned`, mit dem [lokalen Diagnoseprogramm](contour_sites.md).
Die Pilotwerte beziehen sich auf die einzelne abgeschlossene Fahrt.
Das übrige Programm wurde für den Schichtfix zurückgestellt.
Den [Prüfer](grant_bound.py) mit CPython, NumPy, NetworkX 3.4.2,
dem Ergebnisverzeichnis und den beiden SHA-256 aufrufen.

| Datei | SHA-256 |
|---|---|
| aligned | `da195965b70394d2778a4564d1dfd2d0cc27c6f42fe49b54ad2dce1a73dc70f0` |
| aligned.open | `82107acf6275b963139959966475b07830a94eb0ed27e9aaf463cfefeda3d518` |
