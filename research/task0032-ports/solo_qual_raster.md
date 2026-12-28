# Solo X44 · Koordinatenzeile des Bettscans

**Die beiden Schreibstellen 0x1bc14 und 0x1bc16 liegen in den ersten 24 Bytes des Arbeitsrasters.** Der [Prüfer](solo_qual_raster.py) ergänzt die [Prüfung der Druckmessung](solo_qual_ui.md) auf Arduino #2997 und Native #1433. Er vergleicht die beiden Befehle in beiden Originalarchiven. Mit Python ab 3.11 und aktiven Assertions aus diesem Verzeichnis ausführen.

```sh
python3 -IB solo_qual_raster.py 2997.zip 1433.zip
```

Der bei 0x1bbde gelesene Index y liegt bei der Verwendung zwischen 0 und 11. Die beiden Befehle schreiben das obere Byte nach 0x0aa4 + 2y und das untere nach 0x0aa3 + 2y. Die Null bleibt in der Abschätzung enthalten. Die Prüfung trifft keine Aussage darüber, ob ein Messwert an dieser Stelle fachlich sinnvoll ist.

## Index und Maximalwert

Der Startcode löscht den BSS-Bereich einschließlich der Indizes und der beiden Maximalwerte. Die Initialisierung des Rasters belegt x und y bei 0x24de0 und 0x24de4 mit eins. Die Prüfung betrachtet beide Achsen gemeinsam. Damit erreicht die vorangehende Ablage über Z bei 0x1bbfe und 0x1bc00 nur die 288 Bytes für zwölf mal zwölf Zellen. Die Maxima bei 0x0bc3 und 0x0bc4 liegen direkt dahinter.

| Herkunft | Nachgewiesene Grenze |
|---|---|
| Leeren des Rasters | 0x1e40c und 0x1e410 setzen die Maxima auf null. |
| Laden eines Profils | 0x1faea und 0x1faf2 vergleichen beide Dimensionen mit zwölf. Bis zur Veröffentlichung bleibt die Adresse des lokalen Kopfs in r8 und r9 erhalten. |
| Eintragen einer Messung | 0x1bc20 und 0x1bc2c übernehmen gegebenenfalls die gerade verwendeten Indizes. |
| Wiederholen einer Messung | Die Vergleiche bei 0x24bc4 und 0x24be6 lassen nur Werte bis zum jeweiligen Maximum zu. Bis zur Übernahme in 0x0918 und 0x0919 bleiben die ausgewählten Werte erhalten. Die Prüfung verfolgt dazu die Register r12 und r13 über 574 erreichbare Unterprogramme. |

## Übergang nach einem ungültigen Schritt

Die Software speichert einen neuen Index **vor** der Grenzprüfung. Bei 0x1c04c kann damit auch ein Unterlauf als Bytewert 255 stehen. Ab zwölf fordert der Weg über 0x1c054 den Abbruch mit Grund acht an. Dieselbe Behandlung gilt für den X-Schritt bei 0x24ed8. Auch wenn ein früherer Abbruchgrund Vorrang hat, ist anschließend ein Grund gesetzt und die Wiederholungsanforderung gelöscht.

Die beiden Aufrufwege des Weiterschaltens über 0x250c6 oder den abschließenden Sprung bei 0x1c170 führen zurück in den gemeinsamen Rückgabeteil bei 0x24c70. Der zweite Weg kann über 0x25042 oder 0x25056 kommen. Vor der Rückgabe wird kein weiterer Messpunkt eingetragen.

Der Prüfer untersucht danach die erreichbaren Aufrufe ab main und die einzelnen Zweige der Scan-Verteilung. Die Sperre bei 0x0920 verhindert einen verschachtelten Durchlauf. Ein Verwerfen während des Durchlaufs wird zurückgestellt. Bei aktivem Bettscan kann weder sein Start noch der Start des Z-Scans die Abbruchmeldung löschen. Bei der nächsten Bearbeitung prüft 0x24a6c den Grund vor der Phasenauswahl. Der Abbruch setzt zuerst Phase 22 und verbraucht erst danach den Grund. Phase 22 liegt außerhalb der 21 Tabelleneinträge. Das Beenden setzt den Bettscan auf inaktiv.

Ein neuer Start löscht die Wiederholung und wählt Phase eins. Der andere Scan kann die Wiederholung in seiner achten Phase anfordern. Solange dieser Zweig sie setzen kann, verhindert der aktive Z-Scan einen Bettscanstart. Die ersten vier Bettscanphasen können stehen bleiben, abbrechen oder die nächste Phase wählen. Vor jeder erneuten Verwendung der Rasterindizes führt Phase fünf durch deren Initialisierung. Damit genügt die Grenze bei der Verwendung auch nach einem frühen Abbruch.

Elf Gegenproben verändern nach der Eingangsprüfung unter anderem den Rasterbeginn, die Grenzvergleiche, die Übergabe aus der Wiederholung und den Abbruchgrund. Beide Archive bestanden die Prüfung. Sie setzt wie die [Rahmenprüfung](solo_qual_frame.md) intakte Objekte und gesicherte Register voraus. Fremde indirekte Änderungen an Phasen, Sperren, Profilkopf, Indizes und Abbruchzustand bleiben ausgeschlossen. Die beiden Y-Stellen sind der einzige Zuwachs in der Adresszählung. `releaseProof=False`.
