# Solo X44 · Zielobjekte indirekter IRQ-Schreibzugriffe

**Alle 56 noch zu untersuchenden ST/STD-Stellen der Interrupts haben auf beiden Bauwegen eingegrenzte Ziele.** Unter den unten genannten Eingangsbedingungen trifft keine davon den Stack, SREG oder den Stackzeiger. Die übrigen acht der insgesamt 64 Stellen schreiben in die [geprüften lokalen Stackbytes](solo_irq_preserve.md).

Der [Prüfer](solo_irq_objects.py) verwendet die dort angegebenen Arduino- und Native-Archive vom Commit `22defc3618ba3445c4eafe324529fe8e9aa73f17`. Er liest die Speicherobjekte samt Größe und Abschnitt unmittelbar aus der Symboltabelle jeder ELF-Datei. Die Befehlsfolge kommt aus dem jeweiligen HEX. Beide Python-Dateien im selben Verzeichnis verwenden.

```sh
python3 -B solo_irq_objects.py 2997.zip 1433.zip
```

| Objekt | Stellen | Mögliche Ziele im Datenadressraum |
|---|---:|---|
| Extruderausgabe | 8 | 0x0a35 bis 0x0a38 sowie 0x0a43 und 0x0a45 |
| Angeforderte Leistung | 3 | 0x07ec und 0x07ed |
| Status der Heizprobe | 5 | 0x088c bis 0x088e |
| ADC-Werte, Zeitstempel, Veröffentlichungszeiten, Bereitschaft | 9 | 0x0871 bis 0x088b |
| Leerlaufplanung | 5 | 0x070f bis 0x0713 |
| RX-Daten | 1 | 0x0526 bis 0x0625, vor dem ersten Index bei 0x0626 |
| Nur Queue | 14 | Jeweils eines der 40 Objekte mit 65 Byte ab 0x0c63 |
| Nur Direktfahrt | 9 | Felder 60 bis 64 des Direktobjekts ab 0x0816 |
| Queue oder Direktfahrt | 1 | Feld 3 des jeweiligen Objekts bei 0x2c97a |
| Bewachte Z-Flanke | 1 | PORTF bei 0x0031 |

Jeder Aufrufkontext wird getrennt fortgeschrieben. Für Indexwerte verfolgt der Prüfer die einzelnen Möglichkeiten einschließlich Übertrag und Adresshälften. Bei verschiedenen Ursprüngen oder uneinheitlichen Zuständen an einer Zusammenführung gilt ein Wert als unbekannt. Ein unbekanntes Schreibziel bricht die Prüfung ab. Der Vergleich prüft die Adressmenge jeder einzelnen Stelle. Die Tabelle fasst diese Mengen zusammen. Vier Gegenproben verändern jeweils eine Adresskonstante. Obwohl die resultierenden Adressen weiter im SRAM liegen, weichen die Zielmengen ab.

## Queue und Direktfahrt

Der Vorderindex muss beim Eintritt zwischen 0 und 39 liegen. Der aktive Zeiger muss null sein oder auf den Beginn eines der 40 Queue-Einträge zeigen. Der Prüfer kontrolliert beide Umläufe von 39 auf null, die Multiplikation mit 65 und die Addition von 0x0c63. Beide Veröffentlichungen des aktiven Zeigers schreiben die richtige Folge der Adresshälften. Die beiden Löschpfade schreiben null. Der Prüfer verfolgt beide möglichen Belegungszustände vom Vektoreintritt bis zum erneuten Lesen bei 0x28464. Dort ist der aktive Zeiger auf allen verbleibenden Wegen belegt. Der größte mögliche indirekte Zugriff trifft Feld 64 des letzten Eintrags bei 0x168a. Das Zeigerfeld beginnt erst bei 0x168b.

Beim vorbereiteten Nachfolger lässt die Rückgabe die berechnete Adresse oder null zu. Der Zweig bei 0x2d102 übernimmt nur eine Adresse ungleich null. Beim Abschluss über `finishMove` erhält die gemeinsame Stelle bei 0x2c97a beide Objektklassen. Erst CPSE bei 0x2c97c trennt die Aufrufe mit r22 gleich null oder eins. Ohne diese Trennung ließen sich neun weitere Stellen auch der Queue zuordnen.

## Geltungsbereich

Die ADC-Position muss beim Eintritt zwischen 0 und 2 liegen. Der einzige direkte IRQ-Schreibpfad erhöht die Position oder setzt sie nach Kanal 2 zurück. Für den RX-Index sind alle 256 Werte zugelassen. Es gelten weiterhin das Nullregister an den geprüften ABI-Stellen, die Selbstsperre von Timer1, die Eigentümerschaft der Queue und des ADC-Zustands sowie der Erhalt der unterbrochenen Register. Insbesondere dürfen keine fremden Zugriffe die Eingangsbedingungen zwischen den geprüften Transaktionen verletzen. Der Nachweis erfasst die indirekten Schreibstellen in den Interrupts. Er beantwortet weder die Gültigkeit aller Vordergrundzeiger noch die gemeinsame Laufzeitfrage oder die elektrische Freigabe. `releaseProof=False`.
