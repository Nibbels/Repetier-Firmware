# X44 · Timer1 mit einem ausgeführten UDRE-Vektor bei 0xec26

**Der negative Z-Impuls benötigt nach der TX-Rückkehr weiterhin 611 Takte,
der positive 605.** Der [Prüfer](wait_tx.py) führt im Interpreter den
verknüpften AVR-Code aus Arduino #2995 vom Timer1-Eintritt bis zu dessen
RETI aus. In 32 der 40 Hauptläufe kommt vor der CLI ein verschachtelter
UDRE-Dienst hinzu. Jeder dieser Läufe stimmt bei sämtlichen Z-Werten und
Zeiten mit dem entsprechenden [eingefügten Zeitintervall](wait_example.md)
überein. Acht Kontrollläufe lassen UDRIE0 aus.

| TX-Ring vor der CLI | TX-Takte | Ganzer Timer1 mit negativer Z-Flanke | Mit positiver Z-Flanke |
|---|---:|---:|---:|
| Leer, Dienst aus | 0 | 1.207 | 1.210 |
| Leer, Dienst an | 61 | 1.268 | 1.271 |
| Vier Bytes ohne Marker | 74 | 1.281 | 1.284 |
| Sechs Bytes, Marker nach zwei Bytes | 78 | 1.285 | 1.288 |
| Fünf Bytes, Marker nach einem Byte | 84 | 1.291 | 1.294 |

Die UART-Einstellungen entsprechen 250.000 Baud und 8N1 am 16-MHz-Takt.
Das Modell bereitet den Ring mit dem Ende einer Antwort vor. Die
[Abstandsbedingung](txready.md) lässt hinter der Markierung vier Bytes
für das abschließende `ok` einschließlich CR und LF. Der Prüfer setzt
UDRE0 für die Auswahl genau nach dem NOP bei `0xec24`. Kein höher
priorisierter Dienst steht an. Der Eintritt kostet fünf Takte, der
Vektorsprung bei `0x68` drei. Der Code ab `0x29ef0` entscheidet über
den Ring. Bei leerem Ring sperrt er den Dienst. Andernfalls endet das
Schreiben nach UDR0 nach 42 Takten ab Auswahl und das Modell löscht
UDRE0. Nur bei 84 Takten löscht der Vektor auch die Markierung.
640 Takte nach Auswahl wird der Sendepuffer im Modell wieder frei.
Die CLI bei `0xec26` sperrt weitere Dienste bis zum Timer1-RETI.

Der Prüfer bewertet die Befehlszeiten beider Spuren zusätzlich über
die Kostenfunktion aus dem Quellstand. Er vergleicht alle Register,
SREG, RAMPZ, die Rücksprungadressen, den Stack und die Speicherwirkung.
Der UDRE-Vektor belegt elf zusätzliche Stackbytes. Weitere 320 Läufe
prüfen die Wiederaufnahme bei `0xe438` mit vorbereitetem Stack in
allen 64 Ringlagen für die negative Z-Flanke. Sie enden vor Ausführung
dieser Vordergrundanweisung.

## Grenze der Vorgeschichte

Die erste Freigabe des Sendepuffers ist eine **gesetzte Modellannahme**.
Beispielsweise beträgt der Vorlauf bis zur Freigabe bei negativer
Z-Flanke 596 Takte. Für lückenlose 640-Takt-Rahmen läge der vorige
Übergang vom Puffer ins Schieberegister 44 Takte vor Timer1-Eintritt,
bei positiver Flanke sogar nur 35. Ein schreibender UDRE-Dienst allein
zwischen diesem Übergang und dem Timer1-Eintritt bräuchte mindestens
74 Takte. Dieser Ablauf liefert daher keine solche Vorgeschichte.
Auch RX, ein kompletter Druckablauf und die gleichzeitige Erreichbarkeit
einer bestimmten Heizfreigabe bleiben offen.

Mit den [Referenzeingaben](../solo_auto.md#wiederholen) aus
`research/task0032-ports` ausführen.

```sh
python3 -B joint/wait_tx.py "$W/source" "$W/2995.zip"
python3 -B -m unittest joint.wait_tx_test
```

`prepared=True`, `modeledUDRE=True`, `syntheticTX=False`,
`runHistory=False`, `releaseProof=False`.
