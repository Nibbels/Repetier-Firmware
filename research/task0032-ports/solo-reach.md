# RF2000 Solo · Bedingungen am Beginn eines Zeitfensters

Untersucht wird das Standardprogramm RF2000-X44 aus [#2994](https://github.com/Nibbels/Repetier-Firmware/actions/runs/52096765307) auf `92c853c816a87ebafe1fb12def40e025cdf3eb31`. Für alle Aufrufe gelten die [Eingaben der Zeitprüfung](three-opening.md). `CHECKOUT` bezeichnet hier den Quellstand von #2994 und `CI2994` das vollständige Arduino-Archiv mit SHA256 `3a01fe8f4560426aa9a56beeff89abdc22825b9eb1973383709078cd1ee131d4`. Die Tests laufen im Verzeichnis der Skripte mit aktiven Assertions. In der Arbeitsumgebung wurden die Quelldateien anhand der Git-Blob-IDs geprüft. Die Ergebnisse sind modellabhängig und ändern keine Freigabebedingung.

## Vordergrund mit kurzen Sperren

```bash
python3 solo_short.py "$CHECKOUT" "$CI2994"
```

[solo_short.py](solo_short.py) rechnet den bisherigen Fall `short_one` auf denselben 105.885 Zuständen des Vordergrunds nach. Die Ausschlüsse in [mask_windows.py](mask_windows.py) gelten für die gesamte begonnene Transaktion an beiden Grenzen. Ein maskierter Snapshot der Heizungsuhr darf höchstens einen Synchronisierungsaufruf enthalten. Der frühere Maximierer bei drei offenen Befehlen enthielt den ausgeschlossenen Aufruf der Heizungsrücknahme bei `0x2ca50`. Der Prüfer trennt dort und bei der ausgeschlossenen Entleerung bei `0x2c6d0` die beiden Fragmente. Beide Seiten bleiben als mögliche Startpunkte erhalten.

| Rechnung | Vordergrund bei drei offenen Befehlen | Lesen 1 spätestens | COMPB höchstens für strikte Grenze | Letzte RX-Rückkehr spätestens |
|---|---:|---:|---:|---:|
| Bisherige Rechnung | 399 | 1.279 | 588 | 2.535 |
| Nur Trennung bei der Heizungsrücknahme | 377 | 1.257 | 610 | 2.516 |
| Beide Trennungen, Kosten je genommener Kante | 332 | 1.212 | 655 | 2.470 |
| Zusätzlich ohne die Stellen 0x2c67e und 0x1ba56 | 329 | 1.209 | 658 | 2.468 |

Alle Werte sind CPU-Takte. Lesungen und Rückkehr verwenden **588** für COMPB. Die Spalte für den höchstzulässigen Preis variiert nur diesen Preis. Mit jeweils einem Takt mehr scheitert die Rechnung. Die neue Bewertung der Verzweigungen und Überspringbefehle begrenzt den Snapshot auf 187 statt 229 Takte. Das Programm selbst ist unverändert.

Für die dritte Zeile betragen die vier Leseschranken 1.212, 1.815, 2.328 und 2.417 ab Abschluss des ersten Bytes. Eine unabhängige Aufzählung mit festem Eintritt von Timer1 liefert für das vierte Byte 2.416. Vorausgesetzt sind [die Klassen von joint_prefix](joint_prefix.py) mit einer ununterbrochen wartenden Empfangsfolge, ohne älteres Byte, ohne laufende Sendebehandlung, höchstens einem neuen Timer1 mit den dortigen Bewegungs- oder Leerlaufpfaden einschließlich Z, je höchstens einem COMPB und Überlauf sowie höchstens einem COMPA **erst nach der ersten RX-Auswahl**. Für eine zuvor anstehende COMPB- und Überlaufanforderung genügen bei fortlaufendem Raster, korrekter Neuprogrammierung und ohne verlorene Ereignisse maximal 1.625 bzw. 13.913 Takte Alter am Anfang. Dann kann das nächste Ereignis frühestens bei 2.471 liegen. Die 68 Takte bis zur ersten Grenze belegen keine allgemeine Reserve für weitere Interrupts.

## Befehlsannahme vor und nach einem Transportstopp

```bash
python3 solo_resume.py "$CI2994"
```

[solo_resume.py](solo_resume.py) startet das Programm an Adresse 0 und stellt im Leerlauf zwei `M115` zu. Die erste Abfrage ist mit `ok 0` bestätigt und noch in der Warteschlange. Die zweite liegt mit fünf ungelesenen Bytes im Empfangsring. Die Kontrolle ohne Störung gibt beide Versionsantworten aus.

Ein vorgegebener Status für Datenüberlauf, Rahmen- oder Paritätsfehler vor der Befehlsausführung führt in allen drei Fällen zum Transportstopp. Kein alter Befehl gelangt zur Ausführung. 25 weitere Bytes lösen keinen Befehl aus. Beim Datenüberlauf bleiben auch nach fünf Meldungen, der OK-Taste am Gerät und einer weiteren Gruppe von 25 Bytes die Anzeige und die Sperre bestehen. Ein bereits versandtes `ok` ist somit kein Beleg für die Ausführung.

Beim Datenüberlauf startet der Prüfer die Anwendung getrennt unmittelbar nach der Stopproutine und nach der Meldungsfolge mit übernommenem SRAM und EEPROM sowie zurückgesetzter Peripherie. Zuvor ist die Warteschlange einmal belegt und einmal leer. Beide Durchläufe entfernen die alten Befehlsdaten und lassen den EEPROM-Inhalt unverändert. Drei Schleifendurchläufe melden nur `wait`. Eine neu zugestellte Abfrage liefert genau eine Bestätigung und eine Versionsantwort.

Dieser Funktionstest benutzt simulierte Geräte, Tasten, Takte und serielle Ereignisse. Er zeigt zwei Neustartpunkte im Leerlauf. Die Dauer eines realen Resets, der Bootloader, das Verhalten des Servers und die Fortsetzung der bewegten N169-Spur sind offen.

## Übergabe des letzten E-Schritts

Der [Prüfer für fünf Entleerungswege](solo_handoff.md) stellt die stabile Einzelumkehr im Leerlauf nach. Die bedingte Zeit bis zur tatsächlichen Flanke beginnt am jeweiligen Übergabepfad. Zwischen dem Lesen des Statusregisters und dem Sperren der Interrupts bleibt eine Unterbrechung möglich.
