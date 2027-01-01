# X44 · Timer0 nach den Änderungen an ECMP und Z-Hop

[Der Prüfer](timer_after.py) verwendet die vollständigen Rechnungen
für [beide Bauarten](timer_pair.md) und die [kurzen E-Intervalle](timer_short.md)
mit den Bildern des jeweils angegebenen getesteten Commits.
Die vorhandenen Prüfer bleiben unverändert. CPython 3.11 oder neuer,
aktive Assertions, NetworkX 3.4.2.

## Vorabprüfung am lokalen Programm

```sh
python3 -B timer_after.py --pilot "$CHECKOUT" "$NATIVE_1436" "$X44_DIR" "$OBJDUMP"
```

Der ursprüngliche Native-Bericht #1436 bindet die drei Binutils und das
erwartete Inventar der Timer0-Schreiben. Das lokale Verzeichnis liefert
die neuen Quelldateien, das ELF und die daraus reproduzierten Maschinen-
und Symboldaten. Der Prüfer übernimmt aus dem lokalen Verzeichnis keine
älteren Verifikationsdaten. Die Rohwortprüfung berücksichtigt die beiden
OCR0A-Zugriffe zusätzlich zu den 23 Stellen im Überlaufbericht.

Beim lokalen Z-Hop-Pilot mit ELF-SHA-256
`dff63d08a51d25c4f616322ef746b878e3ede95bba787fe51f86640cdae01747`
bestehen die Timer1-Startprüfung und die Timer0-Registerprüfung.
Nach den 13 Sprungtabellen bleiben 97.818 dekodierte Befehle und
1.300 direkte Schreibzugriffe unter der Datenadresse 512. Alle 25
Timer0-Schreiben müssen einzeln vorliegen. Das Ersetzen jedes
Schreibbefehls durch ein NOP wurde in 25 von 25 Fällen erkannt.
Die Vorabprüfung liefert keine Zeitgrenzen.

## Übertragung der Adressen

Gegenüber dem früheren Bezug #3000 wächst `PrintLine::prepareQueueMove`
um zwei Bytes und die Queue-Variante von `StepExecutor::performMove`
schrumpft um 102 Bytes. Verwendete Codeadressen zwischen den beiden
Körpern verschieben sich um zwei Bytes. Hinter beiden Körpern
verschieben sie sich um insgesamt −100 Bytes. Im Inneren dieser beiden
Funktionen wird keine alte Adresse übernommen. Der Adapter kontrolliert
die Anzahl der zu ersetzenden Konstanten in jeder betroffenen Funktion
und stellt alle Ersetzungen beim Verlassen wieder zurück. Die vollständige
neue Befehlsfolge beider geänderter Körper geht in die Graphen ein.
`ExtrusionOutput::startTimer` schreibt TIMSK0 jetzt bei `0x2ee0e`.
Der Eintritt von Timer1 bleibt bei `0xe5ba`.

## Qualifiziertes Paar

```sh
python3 -B timer_after.py --pins "$REV" "$SHA_A" "$SHA_N" "$CHECKOUT" "$ARDUINO" "$NATIVE"
python3 -B timer_after.py --clocks --pins "$REV" "$SHA_A" "$SHA_N" "$CHECKOUT" "$ARDUINO" "$NATIVE"
```

`REV` ist der getestete Commit. `SHA_A` und `SHA_N` sind die vorab
bestätigten SHA-256 der originalen ZIP-Archive. Die
[gemeinsame Bildprüfung](contour_check.md) prüft beide Bauarten und
den jeweils zugehörigen IRQ-Bericht. Die Zahl der Vordergrundzustände
und die Sprungtabellen kommen aus `a73-linked.json`. Die Zahl der
Timer1-Zustände kommt aus `task0032/irq-cpu.json`. Alle Graphen werden
anschließend auf beiden Bauwegen berechnet. Der Schnitt vor dem ersten
Timer1-Tor muss 247 Zustände ausschließen. Der Vergleich der
Programmbytes muss jede Abweichung zwischen den Bauarten auflösen.
Die Grenzen der früheren Rechnungen werden weiterhin einzeln geprüft.

`--clocks` führt gesondert die Überlauf-, `millis`- und
`micros`-Kontrollen samt Gegenproben auf beiden aktuellen Bildern
aus. Weder der lokale Vorabgleich noch ein positiver Einzeltest
belegt das vollständige qualifizierte Paar. Die früheren
Zeitgrenzen bedürfen der erfolgreichen Ausführung mit den
jeweils aktuellen Originalen und der dort genannten Annahmen.
`releaseProof=False`.
