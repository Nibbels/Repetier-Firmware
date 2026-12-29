# X44 · Gemeinsame Wiederholung des Heizfreigabepaars

**Der gemeinsame Lauf reproduziert einen Byteverlust im vorbereiteten
UART-Modell.** Das Ergebnis heißt `modelLossReproduced=True`. Die
Firmware ist damit nicht freigegeben. Der kritische Fall betrifft
`0xec26 × 0xe438` bei Z-Warten, Heizfreigabe und einem E-Schritt vor RX1.
Bei einem gewöhnlichen TX gehen in 30 der 74 Zeitlagen im Modell
Daten verloren, beim TX mit Markertreffer in 40 von 84. Eine weitere
Zeitlage je TX hängt von der Gleichstandsregel ab.
Die [Einzelheiten zu Eingangszeiten und FIFO](wait_overlap.md)
sind für die Interpretation maßgeblich.

## Ein Aufruf für vier Abbilder

[Der Prüfer](wait_replay.py) nutzt einen Auftrag je Programm und
verwendet dessen geladenes Bild und die Kostenfunktionen für alle
folgenden Prüfungen. Die Register- und Speicherzustände werden je
Fall neu erzeugt. Die [Prüfung der vier Archive](wait_grant_pair.md)
und die Prüfungen der einzelnen Befehle bleiben erhalten.

| Gruppe | Aussage je Bild |
|---|---|
| [Z-Warten und Heizticket](wait_grant_trace.md) | 960 vorbereitete Fälle und 71.280 Lagen der ersten Byteankunft, ohne COMPA |
| [Extruder und drei Byteenden](wait_erx.md) | 599 Fälle innerhalb der strengen Zeitgrenzen, zusätzlich Prüfung der E-Dienstzeiten |
| [Vier ankommende Bytes](wait_overlap.md) | 632 Fälle mit beiden Dienst- und Gleichstandsreihenfolgen, einschließlich des Verlustfalls |
| [Voriger E-Puls](wait_eprev.md) | Zwei getrennte Vorläufe erzeugen die angesetzten Vergleichsziele für den Schritt |

Für die ersten drei Gruppen müssen die Berichte einschließlich
der Ausführungsprüfsummen mit den jeweiligen Einzelprüfungen
übereinstimmen. Der Vorläufer wird zusätzlich mit den benötigten
Vergleichsregistern und Flagzeiten abgeglichen. Die Vereinigung
umfasst 1.289 verschiedene abgerufene Befehlsadressen je Bild.
Die Gruppen teilen sich Eingaben. Sie stellen keinen gemeinsamen
Drucklauf dar. Ein voriger E-Puls belegt weder die Entstehung der
ursprünglichen Schrittbilanz noch den zeitgleichen Zustand von PWM,
UART, Heizregelung und Bewegung.

Die [statische Abschaltprüfung](wait_finish.md) nutzt getrennte
Berichte. Die [erweiterten Phasengrenzen](wait_early.md) bestehen
unter den jeweils angegebenen Bedingungen. Insbesondere schließt
eine spätere E-Auswahl den hier reproduzierten Verlauf aus.
Die vollständige Druckhistorie und die physische Abtastung bleiben
offen.

## Wiederholen

Ab `research/task0032-ports` mit [den Referenzeingaben](../solo_auto.md#wiederholen)
ausführen. Eine bis vier parallele Ausführungen sind möglich.
[Die Tests](wait_replay_test.py) prüfen auch den Fall einer abweichenden
Teilgruppe oder eines nicht passenden vorigen E-Schritts.

```sh
python3 -B joint/wait_replay.py "$W/source" "$W/2995.zip" "$W/1431.zip" \
    "$W/3000.zip" "$W/1436.zip" --jobs 4
python3 -B -m unittest joint.wait_replay_test
```

SHA-256 der gemeinsamen Ausgabe einschließlich Zeilenumbruch
`9bd3816e69afaf88a825225d9a8ebad4733ad2ebd7512f54f51ddc8e7c505600`.
`prepared=True`, `runHistory=False`, `physicalAcceptance=False`,
`releaseProof=False`.
