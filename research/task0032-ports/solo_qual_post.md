# Solo X44 · Alle indirekten Lese- und Schreibstellen über Y

**Je Programm sind 3.465 Schreibstellen und 3.847 Lesestellen über Y zugeordnet.** Zu den [7.307 Befehlsadressen mit festem Abstand](solo_qual_y.md) kommen fünf mit nachträglicher Erhöhung hinzu. Eine Stelle mit vorherigem Dekrement von Y kommt im Vordergrund beider Anwendungen nicht vor.

| Stelle | Zugriff | Grenze im jeweiligen Aufruf |
|---|---|---|
| 0x1ba3e | [Driftmessung](solo_qual_postdrift.md) | 28 Schreibzugriffe in `scanPressure` |
| 0x6dae | [Textausgabe](solo_qual_posttext.md) | Bis zum Nullbyte im Dezimalpuffer oder im belegten Empfangsrahmen |
| 0x8786 | [Ereignisspeicher](solo_qual_postlog.md) | Genau 26 gelesene Bytes |
| 0x11078 | [EEPROM-Nutzdaten](solo_qual_postlog.md) | Bis zu 26 gelesene Bytes im lokalen Puffer |
| 0x8a36 | [BedMesh-Prüfsumme](solo_qual_postmesh.md) | Vier oder 14 feste Bytes, sonst bis zu 64 Bytes |

Der [Gesamtprüfer](solo_qual_post.py) führt zuerst alle bisherigen Einzelprüfungen einschließlich der Gegenproben auf Arduino #2997 und Native #1433 aus. Er liest die Befehlswörter an allen erreichten Befehlsanfängen im Vordergrundgraphen. Aus einer zweiten, getrennten Dekodierung der indirekten LD-, ST-, LDD- und STD-Befehle ergibt sich die folgende Verteilung. In jeder Zelle steht die Zahl der **Schreibstellen / Lesestellen**. Schleifendurchläufe werden je Befehlsadresse nur einmal gezählt.

| Registerpaar | Fester Abstand einschließlich null | Danach erhöht | Vorher verringert |
|---|---:|---:|---:|
| Y | 3.464 / 3.843 | 1 / 4 | 0 / 0 |
| X | 108 / 358 | 200 / 476 | 12 / 3 |
| Z | 837 / 1.734 | 63 / 106 | 0 / 0 |

Die beiden Adressmengen stimmen in jeder Zelle überein. Bei Aktualisierung des Zeigers überlappt das Datenregister in keinem der drei Fälle mit einem der beiden Zeigerregister. Vier Gegenproben je Bild ändern die Richtung des Speicherzugriffs, die Art der Zeigeränderung, den verwendeten Zeiger oder das Datenregister. Der Prüfer fordert für die fünf zusätzlichen Y-Stellen jeweils genau eine Zuordnung.

Für X und Z ist die Tabelle eine Bestandsaufnahme. Sie weist keine allgemeinen Zielgrenzen für diese Zugriffe nach. Flash-Lesezugriffe und direkte Speicheradressen sind davon getrennt. Es gelten weiterhin intakte Speicherobjekte, gesicherte Zeiger und Register, der kontrollierte Interruptzugriff und die jeweiligen Bedingungen der Einzelprüfungen. Insbesondere muss der Empfangsrahmen bis zur Ausgabe seinem Kommando zugeordnet bleiben. Die vollständige Besitzfolge über Abbruch und Neustart ist hier offen. Die bedingte Stackreserve bleibt bei 720 Byte. `releaseProof=False`.

Beide unveränderten Archive in der angegebenen Reihenfolge übergeben. Python ab 3.11 mit aktiven Assertions verwenden.

```sh
python3 -IB solo_qual_post.py 2997.zip 1433.zip
```
