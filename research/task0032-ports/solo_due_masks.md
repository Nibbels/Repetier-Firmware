# Task0032 · Timer1-Sperren bei E und Advance

**Ab `steady` wächst die längste konservative Sperre um 33 Takte.** Alle 33 entfallen auf `updateAdvanceSteps` im direkten Rückweg. Der maximierende Pfad durchläuft dort 67 statt 34 Takte. Die neue kurze Prüfung des Vorhalts allein erklärt diesen Anstieg nicht. Der Pfad setzt eine bereits geschlossene Transaktion fort und erreicht die Rückkehr aus dem Vektor ohne weitere Freigabe. Ob alle seine Datenbedingungen gleichzeitig eintreten können, bleibt offen.

## Lokale Obergrenzen in CPU-Takten

| X44-Bild | Gesamtmaximum | E direkt | E Queue | Vorhalt setzen | Vorhalt prüfen |
|---|---:|---:|---:|---:|---:|
| #2995 | 1.378 | 201 / 784 | 144 / 721 | 228 / 556 | – |
| triple | 1.378 | 201 / 784 | 144 / 721 | 232 / 560 | – |
| due | 1.378 | 209 / 795 | 153 / 733 | 228 / 556 | – |
| stack | 1.378 | 209 / 795 | 153 / 733 | 232 / 560 | – |
| steady, sooner, level, ahead | 1.411 | 209 / 795 | 153 / 733 | 254 / 609 | 6 / 345 |

- **E** zeigt je zwei Maxima für Sperren durch die Kapazitätsabfrage. Das erste endet vor der nächsten möglichen Interruptannahme, das zweite mit RETI. Der [Prüfer](solo_due_masks.py) bindet das Lesen von `advanceEnabled_` bei Offset 15 in beiden `performMove`-Varianten. Er zählt auch den gesperrten Vorlauf. Damit verlängert `due` die lokale Queue-Grenze um 9 beziehungsweise 12 Takte, obwohl das globale Maximum gleich bleibt.
- **Vorhalt** zeigt zuerst die Sperre nach einer bei offenem Fenster ausgeführten CLI. Danach folgt die gesamte Sperre, wenn schon die CLI selbst in einem gesperrten Abschnitt liegt. Die unmittelbar folgenden Ladebefehle lesen die Sperrgründe bei Offset 16 oder den Vorhalt bei Offset 2. Die Maxima aus den einzelnen Spalten dürfen nicht addiert werden.

Der [Prüfer](solo_due_masks.py) wertet den unveränderten Timer1-Graphen des regulären Inventurlaufs aus, auch bei späterer Ablehnung. Vor- und Rückwege müssen sich im selben vollständigen Zustand einschließlich Rücksprungkontext und Interruptfreigabe treffen. Die Verzögerung nach SEI und SREG-Freigabe ist enthalten. Ein laufender Befehl, Vektoreintritt und der wiederaufgenommene Befehl nach RETI sind separat anzusetzen. Die Maxima stimmen mit dem allgemeinen Sperrwert und der kumulativen Kurve bei null offenen Befehlen überein. Das sind Obergrenzen des Graphen. Eine gemessene UART-Latenz oder ein H2-Nachweis lässt sich daraus allein nicht ableiten.

## Unveränderte Prüfungen

Die reguläre Inventur besteht für #2995 und `due`. Die sechs übrigen Bilder einschließlich `triple` scheitern an `queuedOnRamp=false`. Separat bestehen die verlinkten Schleifen- und Einzel-Schritt-Prüfungen überall. Der verlinkte Pfadtest besteht für #2995, `due`, `triple`, `stack`, `steady` und `sooner`.

Bei `level` und `ahead` scheitert der Pfadtest zusätzlich an der Zuordnung des nominellen Z-Schritts. Er erwartet genau einen Schreibort für den Takt der Z-Korrektur im Queue-Executor. Beide Varianten schreiben den Wert 15 an SRAM-Adresse `0x020d` an zwei Stellen. In `level` sind es `0x2d744` und `0x2dc1e`, in `ahead` sind es `0x2d73e` und `0x2dc10`. Die separate Rücksetzung bei bereits erreichter Korrektur ist für diese Klassifikation vom nominellen Z-Schritt zu unterscheiden. Die Ablehnungen bleiben bestehen. `releaseProof=False`.

## Wiederholung

`CHECKER` bezeichnet den unveränderten Stand `22defc36`, `ARCHIVE` das Build-Archiv #2995, `R` dieses Verzeichnis und `g` den Ordner der lokalen Versuche einschließlich [triple](solo_cruise_host.md#wiederholung). Jeder Aufruf kann auch ein einzelnes Bild prüfen. Ein erfolgreicher Programmlauf bestätigt die erwarteten Ergebnisse einschließlich der Ablehnungen.

```sh
python3 -B "$R/solo_due_masks.py" "$CHECKER" "$ARCHIVE" "$g/triple" \
    "$g/due" "$g/stack" "$g/steady" "$g/sooner" "$g/level" "$g/ahead"
```
