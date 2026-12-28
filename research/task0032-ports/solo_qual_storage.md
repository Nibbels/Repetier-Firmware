# Solo X44 · Lokale Puffer der EEPROM-Routinen

[Der Prüfer](solo_qual_storage.py) ergänzt für #2997 und #1433 zwei
Schreibstellen und elf Lesestellen aus der offenen Y-Gruppe. Die Adressen
bezeichnen AVR-Befehle. Die geprüften Daten liegen im SRAM.

| Befehlsadressen | Daten | Belegte Grenze |
|---|---|---|
| `0x5a08` | Fehlerstatus schreiben | Encoder-Byte 8 von 0 bis 8 |
| `0x5a76`, `0x5a78` | Pufferzeiger lesen | Encoder-Bytes 0 und 1 |
| `0x5a82` | Nutzdaten schreiben | Byte 0 bis höchstens 25 |
| `0x109bc/be/f8/fa` | Vergleich | Storage-Bytes 0 und 1 |
| `0x10f2c/2e/62/64` | Lesen | Storage-Bytes 0 und 1 |
| `0xadce` | Transferstatus lesen | Byte 10 im 11-Byte-Fenster |

## Encoder und Nutzdaten

Die Prüfung verfolgt r24 über die drei typisierten Wrapper und den
Helfer bei `0x66da` bis zu vier lokalen Encodern. Der jeweilige Konstruktor
liegt auf allen erfassten Wegen zum Aufruf und verwendet denselben
Rahmenabstand. Bei drei Übergaben mit zusätzlichen PUSH bleibt Y ab
der Konstruktion unverändert. Für die anderen gilt die
[Fensterprüfung des Aufrufers](solo_qual_offset.md).

Der Konstruktor speichert den Nutzdatenzeiger aus r20, die Blocknummer
und die Länge. Sieben Herkunftsstellen reservieren ab der jeweiligen
Zieladresse mindestens 26 Bytes im lokalen Rahmen. Das größte gültige
Längenbyte der Flash-Tabelle bei `0x21f3` beträgt 26. Ein gültiger Encoder
verlangt eine Blocknummer von 1 bis 21 und die passende Tabellenlänge.

Die im Prüfer gebundenen Befehlsfolgen für `bytes`, Konstruktion,
Länge, Blocknummer und Adresse ergeben folgende Grenzen.

- Die fünf direkten Aufrufe übergeben Breiten von 1 bis 5. Der Blockvergleich
  verwirft Felder außerhalb `0x0800…0x0bff`. Die Addition von Feld und
  Breite läuft daher nicht über.
- Bei Block 19 verwendet die Firmware den physischen Platz 23. Mit
  `Anfang = Blockadresse + 3` erreicht nur ein Feld mit
  `Anfang ≤ Feld` und `Feld + Breite ≤ Anfang + Länge` die Kopierschleife.
  Die zusätzliche Maskenprüfung kann weitere Fälle verwerfen.
- Der Zeiger Z läuft ab der Quelle byteweise vorwärts. Die Subtraktion
  der Quelle und die anschließende Addition von Z heben sich bis auf
  den Schleifenzähler auf. Der Zielabstand ist `Feld − Anfang + i`
  mit `0 ≤ i < Breite`. Der Prüfer zählt alle durch diese Schranken
  zugelassenen Kombinationen nach. Der Nachweis betrifft die Zieladresse.

## Leser und Voraussetzungen

Die Leser verwenden die [Registerverfolgung](solo_qual_temperature.md).
Für `0x110e0` berücksichtigt die Prüfung den zweifach geladenen Zeiger
über das lokale Fenster ab Abstand 63 und die fünf Aufrufer von
`0x16c24`. Weitere Sonderfälle sind das geteilte Registerpaar bei
`0x1c6a2`, die Ablagen bei Abstand 86/87 und 10/11 sowie die lokale
Transferstruktur ab Abstand 67.

Die Aussagen gelten bei erhaltenen AVR-ABI-Registern, r1 gleich null an
den geprüften Adressadditionen und intakten gespeicherten Zeigern,
Encoderfeldern und Sicherungen bis zur Nutzung. Sie setzen insbesondere
voraus, dass andere Zugriffe die weitergereichten Daten in den lokalen
Fenstern nicht überschreiben. Die Prüfung deckt weder die Gültigkeit
aller Quellzeiger noch sämtliche indirekten Fremdschreibzugriffe oder
das Verhalten des EEPROM-Bausteins ab.

```sh
python3 -IB solo_qual_storage.py 2997.zip 1433.zip
```

Der vollständige Lauf bindet beide Archive und die Rahmenprüfung ein.
Beide liefern dieselben 13 eindeutigen Stellen und verwerfen je zwölf
Negativkontrollen. `verify(code, graph)` gibt diese Befehlsadressen für
die Gesamtprüfung als Menge zurück.
