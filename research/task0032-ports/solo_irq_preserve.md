# Solo X44 · IRQ-Stack und Registererhalt in beiden Bauwegen

**Alle 8.670 erreichten IRQ-Befehle sind in Arduino #2997 und Native #1433 bytegleich.** Der [Prüfer](solo_irq_preserve.py) berechnet die Rückkehrzustände für jedes Programm direkt aus dem Intel-HEX. Auf allen erfassten Wegen stehen vor RETI wieder die 32 unterbrochenen Register, die Statusflags und RAMPZ bereit. Das I-Bit setzt RETI. Der Nachweis setzt intakte Objekte und die unten genannten Speicherbedingungen voraus.

Beide Push-Builds stammen von `22defc3618ba3445c4eafe324529fe8e9aa73f17`. Die Eingaben sind [Arduino #2997](https://github.com/Nibbels/Repetier-Firmware/actions/runs/52161912577/job/161296578660), Artefakt 17997638792, und [Native #1433](https://github.com/Nibbels/Repetier-Firmware/actions/runs/52161912556/job/161296578254), Artefakt 17998104001. Die sechs SHA-256-Werte beider ZIPs und der enthaltenen X44-ELF und -HEX stehen in `PINS`. Wiederholung mit Python 3.10 oder neuer und beiden vollständigen ZIPs in der angegebenen Reihenfolge.

```sh
python3 -IB solo_irq_preserve.py 2997.zip 1433.zip
```

Der Prüfer kontrolliert Größen und Adressen der ladbaren ELF-Segmente sowie die Übereinstimmung aller 247.996 Flashbytes mit dem jeweiligen HEX. Er liest alle 57 Sprungeinträge. Die sieben verschiedenen IRQ-Einstiege umfassen den gemeinsamen Einstieg der Vektoren 32 und 33. Die 530 unterschiedlichen Bytes im ausführbaren Segment liegen außerhalb der untersuchten IRQ-Befehle.

| Vektor | Verschiedene Befehlsadressen | Zustände nach Aufrufkontext | Stack mit Rücksprungadresse in Byte |
|---|---:|---:|---:|
| 17 | 7.516 | 22.101 | 103 |
| 21 | 224 | 224 | 19 |
| 22 | 809 | 1.077 | 41 |
| 23 | 45 | 45 | 12 |
| 25 | 47 | 47 | 12 |
| 26 | 48 | 48 | 11 |
| 32 und 33 je | 50 | 50 | 22 |

Der Decoder folgt beiden Seiten jedes bedingten Sprungs und jedes Überspringens. Ein Byte bleibt an einer Zusammenführung nur dann bekannt, wenn alle dort eintreffenden Zustände übereinstimmen. Jeder Aufruf speichert die Rückkehradresse und die dabei erreichte Stackhöhe. Vor jedem RET müssen beide wieder passen. Ein RCALL auf den Folgebefehl reserviert drei lokale Bytes. Die Prüfung verwendet weder das Listing noch den bisherigen Aufrufgraphen. Die Zustandszahlen unterscheiden sich daher von der P0-Rechnung.

Acht der 64 indirekten Schreibstellen verwenden den Stack. Der Prüfer verfolgt die mit SPL und SPH gelesene Adresse bis zur jeweiligen Ablage. Vier Zugriffe schreiben in die vier lokalen Bytes bei der Ratenberechnung, vier weitere in die zwei lokalen Bytes der Timer3-Momentaufnahme. Keiner trifft ein gesichertes Register oder eine Rücksprungadresse. Für die übrigen 56 Stellen gilt die Voraussetzung gültiger Zeiger und Indizes ohne Überschreibung von Sicherungen oder Systemregistern. Die neun Gegenproben verändern erst nach der Eingangsprüfung einzelne Befehle, darunter zwei Zugriffe über die geprüften lokalen Grenzen. Der Prüfer weist alle neun ab.

Nur Timer1 kann weitere Interrupts zulassen. Mit der bisherigen Selbstsperre von Timer1 genügen **103 + 41 = 144 Byte** für die IRQ-Schachtelung. Die 5.594 Byte statisches SRAM folgen auf beiden Bauwegen aus dem ELF. Mit den im Arduino-Bericht geprüften 1.734 Byte Vordergrund bleiben dort rechnerisch 720 Byte. Der Prüfer übernimmt diese Vordergrundschranke nur für die Arduino-Rechnung. Der gesamte Vordergrund, die Annahmen der Selbstsperre, die gemeinsame Antwortzeit und die Verteilungspflichten von Task0039 bleiben gesonderte Prüfungen. `releaseProof=False`.

Die nachfolgende [Vordergrundrechnung auf beiden Bauwegen](solo_native_stack.md) und die [direkte Timer1-Prüfung](solo_irq_mask.md) lösen diese beiden Annahmen im verwendeten Modell gesondert ein.
