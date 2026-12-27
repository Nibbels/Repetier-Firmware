# RF2000 Solo · Zwei reproduzierte RX-Verluste und ihr Vergleich am 27.12.2026

**Entwicklungsstand, kein Flash.** [Kandidat d2be5cec](https://github.com/Nibbels/Repetier-Firmware/commit/d2be5cec649a1002d8c705218560e2c287bae441) verlängert die erste Timer1-Öffnung nach dem temporären TOP um zwei NOPs. Dadurch können vor der nächsten Bewegung bis zu drei wartende Interrupts zum Zug kommen. Die gesonderte Prüfung für einen gerade fällig gewordenen E-Impuls bleibt bestehen. [Reproduktion](README.md#automatically-linked-three-opening-solo-comparison)

## Die beiden Paketfolgen

Vorgewärmter Testzustand mit X44 Auto, einem Hotend, Mesh mit neun Z-Schritten und F5880. Die Anforderung beträgt 98 mm/s. Die 256 V2-Befehle zu je 22 Bytes laufen mit 250.000 Baud, 127 Bytes Kredit und Abholung der Bestätigungen im 1-ms-Takt. Die 640 Versätze decken einen Byteabstand in CPU-Takten ab. Die Verschiebung beginnt erst nach Freigabe des jeweiligen Pakets. Die Kontrollläufe reproduzieren den Fehler im beobachteten Paketabschnitt. Die Prüfläufe am geänderten Programm gehen bis zur letzten UDR-Lesung des Pakets und prüfen auch die beiden vorausgehenden Fristen.

| Paket | Vergleich mit Verlust | Verlorenes Byte, ab 1 | Verlust bei Versatz | Geändertes Programm | Kleinste Reserve |
|---|---|---:|---|---|---:|
| N106 bei 8 mm | Versuch mit zwei Öffnungen | 14 | 444 bis 493, 50 Fälle | 640 von 640 vollständig | 418 Takte |
| N169 bei 19 mm | #2992 mit einer Öffnung | 3 | 283 bis 318, 36 Fälle | 640 von 640 vollständig | 247 Takte |

Beide früheren Versuche haben außerdem je 23 Fälle mit Schieberegisterwartezeit und einen Gleichstand an der strikten Grenze von 1.280 Takten. Die getrennte Überlaufgrenze liegt im Modell bei 1.304 Takten. Die Auswertung weist je neun Verfälschungen der Fehlerspur und je fünf Verfälschungen der geänderten Paketmessung zurück. Die ausgewählten Versätze liefern keine Fehlerrate für einen Drucker.

- Bei N106 kommt die erforderliche Bestätigung bei Takt 11.135.680 an. Auf die erste Sendemöglichkeit bei 11.136.001 folgen 13.024 zusätzliche Takte und der untersuchte Versatz. Die langsamste der 14.080 Lesungen betrifft Byte 13 bei Versatz 70 mit einem Alter von 862 Takten.
- Bei N169 endet die Bestätigung bei 17.264.000. Die Abholung liegt bei 17.280.000, die Einreihung einen Takt später und der früheste Sendebeginn bei 17.280.002. Byte 7 bei Versatz 542 erreicht 1.033 Takte. Der früheste Start liegt einen Takt später als auf #2992. Die eigene Vorgeschichte bleibt erhalten.
- Der Test beginnt bei beiden Paketen mit dem geänderten Programm. Ein Austausch einzelner Timer1-Aufrufe oder ein erzwungenes altes Linklayout fließt nicht in diese Werte ein. Die Werte gelten für die geprüften Eingänge bei q = 14.528, m = 0 und Kompensationsphase 0.

## Bindung an die ausführbaren Daten

Die lokale Prüfung vergleicht die aus GitHub bezogenen Quelldateien mit den Blob-IDs der festgelegten Commits. In dieser Arbeitsumgebung ersetzte dieser Abgleich die Git-Checkout-Prüfung. Das #2992-Archiv und die verwendeten Eingaben wurden separat geprüft. Der versionierte Prüfer verlangt saubere Checkouts. Die Diagnose ersetzt weder die Integrations-CI noch die neue P0-Prüfung des endgültigen Builds.

| Gegenstand | SHA-256 |
|---|---|
| Arduino-Archiv #2992 | `12c017339219d0682102cfa3cb3b3b8d0138366c6fbb161957244952fe1542a1` |
| RF2000-X44 HEX #2992 | `da1ef8d75b2d1b3fb86fcf92a5d836dfefcccf460691ba13aa9a35b8554177e1` |
| HEX mit zwei Öffnungen | `16caa850afba6c17298eb3c77d9856b0dd7f21fce35cc1afecc1aaee5b778723` |
| HEX mit drei Öffnungen, automatischer Link | `5a25f2718aba1af13332631dfacff84f99f252e9fd69be314e0c3531b43861c1` |
| Lokales ELF mit drei Öffnungen | `73066995b126244b9713457a9dd813e7f7aea9f4c078f0389b11f96272c03fbb` |
| Automatisch gewähltes Linkerskript | `1e0d2be192d00dede078488b4473740b5c55fa1e6bf3977326802d0701bf6239` |
| UDR-Zeiten N106, 640 × 22 vorzeichenlose 32-Bit-Werte, Little Endian | `45aa0cbf04fee14fe5e134ded1025c72043cd736dfebb0fdf87db71f114f10c3` |
| UDR-Zeiten N169 im selben Format | `b3eefe55029b15348e61a35afa59c7da09ffc80aa7ac76d312f4d1d87e93fb5b` |

Die automatische Belegung verschiebt Timer1 nach `0x9376` und die erste Öffnung nach `0x955c`. Der Prüfer liest die neuen Pfade aus der zu diesem ELF gehörenden Analyse. Die initialisierten SRAM-Daten und die Maschinenbefehle der beiden seriellen Interrupts sind unverändert. Das Programm belegt 247.952 Flash-Bytes und 5.594 Bytes globalen SRAM. Alle 4.404 verglichenen Timer1-Pfadklassen brauchen in der Obergrenze zwei eigene Takte mehr. Die Grenzen der gesperrten Abschnitte ändern sich nicht. Zeiten verschachtelter Interrupts sind in diesen eigenen Kosten nicht enthalten.
