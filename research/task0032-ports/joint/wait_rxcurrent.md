# X44 · Vergleich der Z-Eingänge zwischen Arduino #2995 und #3000

**Alle 73.728 Pfade stimmen überein.** Die 4.718.592 UDR-Alter je
Programm erreichen höchstens 954 Takte bei Zeichen 44. In 24 der
2.048 Präfixe mit kurzer Fortsetzung ist der leere Sender noch
freigegeben. Die obere Grenze für den Anschnitt bleibt bei 62 Takten.

Der [Vergleich](wait_rxcurrent.py) verwendet die
[Archivbindungen von #3000](wait_rxbuild.md) für
`c48c392c0f0d8cd2fa074e57079126c48d5ed70c`. Er wiederholt den Start,
G28 und die [Verzweigungen der Z-Eingänge](wait_rxpins.md) auf dem
neuen Programm. Geprüft wird der vollständige Ergebnisbericht gegen
die Bindung des [ASCII-Nachweises](wait_rxprefix.md) für #2995.
Darin enthalten ist die Prüfsumme über jede Bitfolge, alle 64
Lesealter je Blatt und bei kurzer Fortsetzung die Verzögerung,
UDRIE0 und die Vordergrundadresse am Schnitt. Der gemeinsame Wert
für diese Folge ist
`eeca91f24427d610a403752db90125a819e76a6f8dc82babfa721277b3607357`.

Die Eingaben außerhalb der bezeichneten Z- und DIR-Lesungen sind
fest, einschließlich des UART-Starts. Offen bleiben die Übertragung
der statischen Schranken, abweichende Vorgeschichten, native Bilder
und der reale Server. Keine Hardwarefreigabe.

Ab `research/task0032-ports` mit aktiven Assertions. In `RUN` liegen
die vier gebundenen Hauptspuren von #2995 für die Gegenprobe des
durchgehend hohen Pfades. Die Verzweigung selbst läuft auf #3000.

```sh
python3 -B -m unittest joint.wait_rxcurrent_test
python3 -B joint/wait_rxcurrent.py "$FW2992" "$ZIP2992" "$BOOT" "$OBJDUMP" "$ZIP3000" "$RUN" --jobs 7 | grep '^WAIT_RXCURRENT ' | sha256sum
```

SHA-256 der Ergebniszeile samt LF
`5589d23c05a792b16d34eb8c2776d72d054c420e47af63b0102a0a54a2689f1e`.
