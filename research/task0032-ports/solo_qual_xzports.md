# Solo X44 · Feste E/A-Adressen und serielle Ringpuffer

Der [Prüfer](solo_qual_xzports.py) ordnet auf Arduino #2997 und
Native #1433 weitere **20 Schreibstellen und 15 Lesestellen** zu.
Nach den [TWI-Transferstrukturen](solo_qual_xztwi.md) und diesem
Schritt bleiben 229 Schreibstellen und 1.500 Lesestellen offen.

| Datenadresse | Schreibstellen | Lesestellen |
|---|---:|---:|
| `0x00a0` | 3 | 1 |
| `0x00a1` | 2 | 0 |
| `0x00c1` | 2 | 0 |
| `0x0102` | 1 | 1 |
| `0x0104` | 1 | 1 |
| `0x0105` | 2 | 2 |
| `0x0107` | 3 | 3 |
| `0x0108` | 4 | 4 |
| Empfang `0x0526…0x0625` | 0 | 3 |
| Versand `0x062a…0x0669` | 2 | 0 |

## Feste Adressen

Für die ersten acht Zeilen liefert die [Registerverfolgung](solo_qual_xzstatic.md)
auf allen erfassten Wegen je Befehl dieselbe Adresse. Der Prüfer
verlangt exakt den jeweiligen Wert im erweiterten E/A-Bereich unter
`0x0200`. Diese Zugriffe zählen getrennt von den SRAM-Objekten des ELF.
Die Rechnung betrifft die Adresswahl. Sie bewertet weder die Wirkung
des Registerzugriffs noch seinen Zeitpunkt.

## Ringpuffer

Die Empfangsseite bildet die drei Adressen nach dem Löschen des
oberen Indexbytes. Damit trifft jeder mögliche Index eines der 256
Nutzbytes und keines der beiden folgenden Verwaltungsbytes.

Auf der Sendeseite löschen die Startsequenz und die serielle
Initialisierung den Schreibindex bei `0x066a`. Die einzigen beiden
weiteren direkten Aktualisierungen begrenzen ihn durch die Maske
`0x3f`. Die Schleife für bis zu 63 Nutzbytes maskiert auch nach jedem
Einzelschritt vor der nächsten Verwendung. Die Prüfung umfasst alle
64 Startwerte und alle 63 Schrittzahlen. Die Quelladresse des zu
versendenden Inhalts bleibt separat.

## Wiederholung und Geltung

`python3 -IB solo_qual_xzports.py 2997.zip 1433.zip`

Acht Gegenproben verschieben vier E/A-Zeiger, zwei Empfangsadressen
und beide Masken des Sendeindex. Die bisherigen Start-, Register- und
Interruptbedingungen gelten weiter. Fremde indirekte Zugriffe dürfen
den Schreibindex nicht verfälschen. Die abschließende Abnahme bleibt
offen. `releaseProof=False`.
