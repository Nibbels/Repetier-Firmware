# X44 · Nachprüfung auf Arduino #3000

Der [Abgleich](step_date.py) bestätigt für das geprüfte Arduino-X44
die bedingten statischen Ergebnisse zum [ersten wartenden
TX](step_coverage.md) und zum [beliebigen TX-Angebot](step_any.md).
Die vorherige Tabelle bleibt getrennt erhalten. Die neuen Zeilen
verlangen zusätzliche Annahmen an den Vorlauf.

Die [frühere Übertragung](progress.md#übertragung-auf-arduino-3000)
muss unverändert vorliegen. Zusätzlich werden die Programmdateien,
Symbole, Eingabestände, der ursprüngliche Vergleichsbericht, die
Geltungsbereiche und alle übergebenen Modelle geprüft. Von den
247.996 geladenen Bytes ändert sich nur die M115-Datumsziffer an
`0x1191`. Für die RX-Grenzen gelten die gleichen Besitz- und
Zugriffsvoraussetzungen auch für die betrachteten Vorgänger. Die
Untersuchung belegt keinen bestimmten Ablauf auf dem geänderten
Programm. Sie überträgt weder das Native-Ergebnis noch eine Freigabe
für den Drucker.

## Wiederholen

Ab `research/task0032-ports` mit den [geprüften Eingaben](../solo_auto.md#wiederholen)
und dem vollständigen Vergleichsbericht für beide Archivpaare ausführen.
Die [Gegenproben](step_date_test.py) prüfen fehlende und vertauschte
Modelle, geänderte Vorgänger, den Umfang und die lokale Wiederholung.

```sh
python3 -B joint/step_date.py "$W/source" "$W/observer" "$W/2995.zip" "$W/1431.zip" \
    "$W/cache" "$W/vergleich.json" "$W/integration" "$W/3000.zip" \
    --review-delta --jobs 4 --report "$W/angebote-3000.json"
```

Der erste Aufruf stellt fehlende Berichte über die geprüften Vorstufen
her. Die lokale Wiederholung prüft die Programme und die Ergebnisse vor
der Wiederverwendung. `--review-delta` wiederholt auch die einzelne
Änderungsprüfung. Ein und vier Prozesse lieferten mit und ohne diesen
Zusatz denselben Übertragungsbericht.

| Lokale Ergebnisse | SHA-256 |
|---|---|
| Schritt an der Heizfreigabe | `777046311079b01f44ffcf43cc81aa84bd89a00ddfe9a8a6a5450bd3d5ac439a` |
| Erster wartender TX | `cd18fd226e9de1e1608f0a6823f91dafe206bca894cd76e274f0cfda1c160fde` |
| Beliebiges Angebot mit warmem Vorlauf | `58690901fcb133c8a26c29ddf8ae92e8ec6aba76e804d48558dcd0f083457abd` |
| Statische RX-Übertragung auf #3000 | `0e9cd8d700dc90637ca4234a4c99c5031b196a85fbb8dcb505c6ab5552b08945` |

Die Sonderprüfung mit zusätzlichem Z-Alter bei einem beliebigen
Angebot ist in diesen vier Berichten nicht enthalten. Die Nachprüfung
setzt keine erzeugten Archive oder Berichte im Repository voraus.
`releaseProof=False`.
