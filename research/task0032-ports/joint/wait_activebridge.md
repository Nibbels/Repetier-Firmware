# X44 · Rückkehr nach dem Transportstopp

**Die Grenze von 5n + 114 eigenen Takten bleibt über `RET 0x2786e`
erhalten.** Der [Prüfer](wait_activebridge.py) verfolgt auf Arduino
#2995 die nächsten 302 Befehlsadressen einschließlich der Helfer.
Es gelten die Bedingungen für den [wiederholten Empfang](wait_activeafter.md)
mit vollem Transportstopp aus `0x711a`, unverändertem Terminalwert 3,
intaktem Stack und erhaltener AVR-Aufrufkonvention.

Die Auswahl vor `0x27812` verlangt freigegebene Interrupts. Der
vorherige IN bei `0x27810` hat SREG in r28 gesichert. Die Rückgaben
der Helfer erhalten r28. Beide OUT bei `0x27844` und `0x27868` stellen
damit das gesetzte I-Bit wieder her. Das anschließende POP von r28
ändert SREG nicht. Bei `0x711e` liefert die Prüfung von Terminal
minus eins gegen sechs den Rückgabewert eins in r24. Bis zum RET
bei `0x712e` gibt es keine weitere Sperre.

## Wohin die Rückgabe führt

| Zugang zu `serviceTransportFailure` | Anzahl | Ende der Prüfung |
|---|---:|---|
| CALL im periodischen Dienst, außer den beiden UI-Wegen | 7 | Eintritt in Temperaturverwaltung oder Displaypflege |
| CALL aus der Hauptschleife | 5 | Gleiche beiden Eintritte |
| CALL bei `0x9ede` oder `0x9ef4` | 2 | RET des periodischen Dienstes bei `0x9f1c` |
| JMP bei `0x9f8c` nach acht POP | 1 | RET bei `0x712e` direkt zum übergeordneten Aufrufer |

Die ersten zwölf Wege erreichen `serviceThermalEmergency` bei
`0x8fdc`. Bei erneutem Eintritt über `0x9df2` verhindert Terminal 3
den aktiven Transportdienst, die Sonderbehandlung für Wert 1 und
einen weiteren Stopp. Beim Rücksprung zu `0x36414` ergibt
`commandsBlocked` eins. Das gespeicherte r15 sperrt die Ausführung
auch bei vorhandenem Kommando. Mit Temperaturtick endet die Prüfung
vor `0x2b740`, sonst vor `0x30728`. Bis dahin bleibt jeder
Vordergrundabstand bei höchstens fünf Takten.

Die beiden UI-Wege können bei `0x1e5c0` und `0x22262` sperren.
Die Wiederherstellungen aus r25 und r28 schließen beide Sperren.
Einschließlich des folgenden Befehls kosten sie höchstens 20 und
38 Takte. Selbst zusammen benötigen sie nur 48 zusätzliche Takte
über den Ansatz von fünf je Intervall. Auf die letzte frühere Sperre
folgen mindestens sechs gewöhnliche Intervalle. Kein Fenster von
bis zu sieben Intervallen verbindet diese Sperre mit der neuen.

Für die Fenster bis zu den genannten Grenzen bleiben damit selbst
bei noch ausstehendem Timer1 die Lesungen bis 1.225, 1.312 und
1.399 sowie die nächste freie Öffnung bis 1.453 gedeckt.
Die 21 Aufrufer des periodischen Dienstes sind als Rücksprungziele
erfasst. Ihre anschließende Arbeit, Fenster über die neuen Grenzen
hinweg und freier Platz im Software-Empfangsring bleiben offen.

## Nachprüfung

Mit denselben [Eingaben](wait_activeafter.md#nachprüfung) und
aktiven Assertions ab `research/task0032-ports`.

```sh
python3 -B -m unittest joint.wait_activebridge_test joint.wait_activeafter_test
python3 -B joint/wait_activebridge.py "$W/source" "$W/2995.zip" | sha256sum
```

SHA-256 der Ausgabezeile mit `WAIT_ACTIVEBRIDGE` und LF
`b36dca6fc3e669aae256261773bf6f91921e7ed30b94a84fc09bd36ca3e94101`.
Die [Tests](wait_activebridge_test.py) prüfen Rücksprungplätze,
fehlende Sperren oder Wiederherstellungen und übergreifende Fenster.
Der verknüpfte Lauf verwirft fünf zusätzliche geänderte Operanden.
Keine bedingungslose Kürzung der Paarliste und keine Hardwarefreigabe.
