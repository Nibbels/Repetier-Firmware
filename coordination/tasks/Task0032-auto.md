# Task0032/0039 · Automatische Nachprüfung für RF2000-X44

**Arbeitsstand der Builds vom 28.12.2026.** Die Softwareprüfungen
[Arduino #3000](https://github.com/Nibbels/Repetier-Firmware/actions/runs/52395578140/job/162070784726),
[Native #1436](https://github.com/Nibbels/Repetier-Firmware/actions/runs/52395577794/job/162070784690) und
[Simulation #1956](https://github.com/Nibbels/Repetier-Firmware/actions/runs/52395577929) auf
[`c48c392c0f0d8cd2fa074e57079126c48d5ed70c`](https://github.com/Nibbels/Repetier-Firmware/commit/c48c392c0f0d8cd2fa074e57079126c48d5ed70c) bestanden.
Die Simulation führte [archived-linked-costs](https://github.com/Nibbels/Repetier-Firmware/actions/runs/52395577929/job/162070787191)
und [current-compare-phase-clock](https://github.com/Nibbels/Repetier-Firmware/actions/runs/52395577929/job/162070787725)
aus. Die bedingten historischen Zusatzjobs waren übersprungen.
Die Änderung betraf nur die Nachweise. Die Firmware blieb unverändert.
Der Druckertest ist weiterhin zurückgestellt.

[Prüfanleitung, Eingaben und Skripte](https://github.com/Nibbels/Repetier-Firmware/blob/51282969a1bb74ccfba5a653802befe1ecd19373/research/task0032-ports/solo_auto.md) ·
[Stand von H1 bis H4](Task0032.md) · [Bisherige Messungen](Task0032-solo-groups.md) ·
[Aufgaben beider Bauwege](Task0039.md)

## Gemeinsame Zeitgrenzen

Die ältere Zusammenfassung nannte 384 bzw. 299 offene Paare.
Vier davon waren am Anfang dieses Durchgangs bereits geklärt.
Ein Paar ist die Rückkehrstelle im alten Timer1 zusammen mit der Stelle
des unterbrochenen Vordergrunds. Es bleibt offen, wenn für mindestens
eine der 10.196 gemeinsamen Timerphasen der Zeitnachweis bis zur ersten
Empfangslücke fehlt. Diese Zahlen sind keine gemessenen Byteverluste.

| Bei TX bis 84 Takte | Vorher | Jetzt | Offene Kombinationen aus Paar und Phase |
|---|---:|---:|---:|
| Breites Modell | 380 | 348 | 2.667.918 |
| Fortgesetzte Fahrt | 295 | 262 | 2.087.442 |

Die Klassen überschneiden sich. Die fortgesetzte Fahrt verlangt unter
anderem regulären ADC-Vorlauf und den zweiten Widerruf.
[Die Kurvenprüfung](https://github.com/Nibbels/Repetier-Firmware/blob/51282969a1bb74ccfba5a653802befe1ecd19373/research/task0032-ports/solo_auto.md#wie-viele-zeitkurven-müssen-wir-wirklich-prüfen)
fasst die hinreichenden Zeitgrenzen für COMPA und den nächsten Timer1
zusammen. Bei gleichen Mindestabständen bestimmt in der fortgesetzten
Fahrt die Kombination aus Z-Warten und Heizprobe die Grenze aller 262
Paare. Werden die Abstände je Timer1-Stelle getrennt nachgewiesen,
sind 13 Zeitkurven maßgebend. Die vollständige Liste pro Paar bleibt erhalten.

Im breiten Modell genügen für 335 Paare gemeinsam mindestens 2.446 Takte
vor COMPA und 1.337 vor dem nächsten Timer1. Für zwölf Fehlerübergänge und
eine Heizprobe gibt es im Modell keine ausreichende Kombination dieser
beiden Bedingungen. Die [Z-Kalibrierung](https://github.com/Nibbels/Repetier-Firmware/blob/51282969a1bb74ccfba5a653802befe1ecd19373/research/task0032-ports/solo_auto_zlimit.md)
hilft bei der Heizprobe. Für die Allgemeinaussage wurde sie nicht vorausgesetzt.

Die [E-Uhr](https://github.com/Nibbels/Repetier-Firmware/blob/51282969a1bb74ccfba5a653802befe1ecd19373/research/task0032-ports/solo_auto_cooldown.md) hinterlässt nach vollständigem
Zurücksetzen bei festem Intervall 36 nur die Wartewerte 0, 36 oder 40.
Der autonome Folgeabstand beträgt unter den bisherigen Timer- und
Besitzbedingungen mindestens 2.470 Takte. Für die reguläre fortgesetzte
Fahrt reicht deshalb beispielsweise eine letzte autonome COMPA-Auswahl
höchstens 1.072 Takte vor TX bei unveränderter Kette, zusammen mit
dem nächsten Timer1 frühestens 1.398 Takte nach TX.

**Nächster Schritt für H2.** Die tatsächlich möglichen gemeinsamen
Vorgeschichten dieser beiden Auswahlen begrenzen, einschließlich gesetzter
Flags, beider Heizkanäle und Schrittwiederholungen. Die zwölf Fehlerpfade,
eine Wiederfreigabe des E-Timers, andere Phasen und weitere Empfangsfolgen
brauchen eigene Betrachtungen. Ein beobachteter Lauf kann die gemeinsamen
Bedingungen nicht belegen. H1 bleibt bei der bisherigen Einzelbewegung
mit offener Prüfung des Nachschubs und von Advance unter Dauerlast.

## Indirekte Speicherzugriffe

Die [gemeinsame Inventur](https://github.com/Nibbels/Repetier-Firmware/blob/51282969a1bb74ccfba5a653802befe1ecd19373/research/task0032-ports/solo_auto_inventory.py) zählt jede
Befehlsadresse einmal. Sie bestimmt alle Zielmengen pro Programm neu
und prüft ihre Gleichheit einschließlich der offenen Adressen.
Vorher waren 193 von 1.220 Schreibstellen und 1.448 von 2.677 Lesestellen
über X oder Z offen. Auf jedem X44-Programm sind jetzt **30 Schreibstellen
und 247 Lesestellen** offen. Es gelten weiterhin die Bedingungen an
gültige Zeiger und Indizes, Register, Stack, Puffernutzung und Lebensdauer.

| Zusätzliche Zuordnung je Programm | Schreiben | Lesen |
|---|---:|---:|
| [Aktueller GCode](https://github.com/Nibbels/Repetier-Firmware/blob/51282969a1bb74ccfba5a653802befe1ecd19373/research/task0032-ports/solo_auto_memory.md) | 4 | 473 |
| [Weitere Schreibziele](https://github.com/Nibbels/Repetier-Firmware/blob/51282969a1bb74ccfba5a653802befe1ecd19373/research/task0032-ports/solo_auto_writes.md) | 38 | 0 |
| [Temperaturregelung](https://github.com/Nibbels/Repetier-Firmware/blob/51282969a1bb74ccfba5a653802befe1ecd19373/research/task0032-ports/solo_auto_thermal.md) | 45 | 118 |
| [Bewegung](https://github.com/Nibbels/Repetier-Firmware/blob/51282969a1bb74ccfba5a653802befe1ecd19373/research/task0032-ports/solo_auto_motion.md) | 18 | 258 |
| [Empfang, Ereignisspeicher und Anzeige](https://github.com/Nibbels/Repetier-Firmware/blob/51282969a1bb74ccfba5a653802befe1ecd19373/research/task0032-ports/solo_auto_rest.md) | 25 | 269 |
| [Weitere Objektgrenzen](https://github.com/Nibbels/Repetier-Firmware/blob/51282969a1bb74ccfba5a653802befe1ecd19373/research/task0032-ports/solo_auto_finalxz.md) | 33 | 83 |
| Insgesamt | 163 | 1.201 |

Pro Programm laufen 112 Gegenproben für diese Gruppen und elf für die E-Uhr.
Der Bericht enthält die 277 offenen Adressen unter `pendingXZ` in 82
Gruppen. Bei vier Gruppen überlappen sich die Symbolbereiche. Die Namen
dienen der Arbeitsplanung. `dispatchScanWork` enthält sechs offene
Schreibstellen und acht Lesestellen. In `extendLookahead` bleiben
14 Leser, die von der im Bewegungseintrag gespeicherten Primärachse
abhängen. Für beide Gruppen die Gültigkeit der jeweiligen Auswahl
bis zur letzten Verwendung prüfen.
H3 und H4 bleiben einschließlich Abschlussprüfung am endgültigen
Programmpaar offen.

## Eingaben und Abgleich

| Originalarchiv | Byte | SHA-256 |
|---|---:|---|
| [Arduino #3000 · 18094033428](https://github.com/Nibbels/Repetier-Firmware/actions/runs/52395578140/artifacts/18094033428) | 90.703.102 | `a8c159c328c84489b84590159efcedd30d77278b408c08a12cb7cafd3b853f6a` |
| [Native #1436 · 18094805850](https://github.com/Nibbels/Repetier-Firmware/actions/runs/52395577794/artifacts/18094805850) | 31.460.900 | `3cdde602ca19e80e4f0a0ffdcacb7f1bbff32007813cf000102b2a58f042adbc` |

ZIP-Prüfsummen, CRC, eindeutige Namen, Maps, 20 Arduino- und zwölf
Native-Bilddateien sowie acht Wiederherstellungsabschnitte geprüft.
Diese 32 Dateien und acht Abschnitte sind zum jeweiligen Vorgänger
[Arduino #2999](https://github.com/Nibbels/Repetier-Firmware/actions/runs/52381727873) und
[Native #1435](https://github.com/Nibbels/Repetier-Firmware/actions/runs/52381727855) bytegleich.
Die ELF- und HEX-Werte unten betreffen die Anwendung ohne Bootloader.

| Board | Bauweg | ELF SHA-256 | HEX SHA-256 |
|---|---|---|---|
| RF1000 | Arduino | `5808a750f995dca0929bcd65f9dd2a5610ae2ad1622feac2e5f3e936ae6b5b4c` | `41fcf8d3e64d18756174fa572013a0a21f654de73e55515e5a0954b4e7d6af7d` |
| RF1000 | Native | `46c43fbf8db92ad550fd435a2998798f346433c854f9eaa87062c70ea885a617` | `903f26f2a4128679d52eb2f65b38d7b3a75b275d5b8e1d71ba8cafa059affc40` |
| RF2000 | Arduino | `62a40948119f4f569beda8e64088ddf0b51c7de20d689fa2317c5a9ea8edc8ca` | `b5f04bde9fc3841fe3586fd56ce5f546ea8b45bb5b9ac5f6a40246a6cae4affe` |
| RF2000 | Native | `93acdf21f5baca9232c5302674d32d62107d908ee297c681973c12babcc26784` | `70023753ab098cc8552f102cefdd392bb2acde23873d9c90c4bd38635a4d37b9` |
| RF2000v2 | Arduino | `626b71d0a00823f4cf0013386b5278252abb73074ac79275cd3fdf680b837ac5` | `ef0483890a4d9173324237234a102eb3177c674635c3e9db78dcd74caad06afd` |
| RF2000v2 | Native | `b58fbb595c24c827101b07a4007c085c7a6e7aa997f86030644815b4c960b8d4` | `06849d2fcebad57a28cbf91e89d98e009bb344b4b26990f475a5b6dba0b94d81` |
| RF2000-X44 | Arduino | `1a8fe4e72721cbf3cc5e54ac4f015d4e6c3c36e6ca6a27d0244fae9ab7183d09` | `3de4a0f144044c5385150710b21f6a1a7e65c8d986fa68a847a01de28314a89c` |
| RF2000-X44 | Native | `ab0c8b875f973f58bbffd356c7d37c1c7d4387ad4ccd1222fb4dbe8ca1c56ae6` | `4805741a9bc46c7045b69656be4b73e8dc7c3e08040b3f5061acf5d00893fc5e` |

Die [strenge P0-Nachprüfung](https://github.com/Nibbels/Repetier-Firmware/blob/c48c392c0f0d8cd2fa074e57079126c48d5ed70c/tools/task0034/global-a73-evidence.py)
läuft zusätzlich zur normalen CI mit verknüpftem Programm und erzwungenem P0-Nachweis.
Bei #2999 fehlte zunächst die Bindung an die geänderte Datumsziffer von M115.
Nach dem Einzelvergleich aller vier Programme wurden die zusätzlichen
Prüfsummen für ELF, Listing und Eigentumsnachweis hinterlegt.
Die bisherigen Werte und alle Einzelprüfungen bleiben wirksam.
Mit diesem Prüfer bestehen #2995 und #2997 mit je 414 Gegenproben,
#2999 und #3000 mit je 417. Alle vier haben 48 von 48 Prüfungen bestanden.

Auf #3000 und #1436 erklärt der Native-Vergleich alle Abweichungen,
in Tabellenreihenfolge 562, 548, 621 und 530 Byte je Board.
Die sechs Gegenproben bestehen. Die getrennten Einzelaufrufe und
der gemeinsame Prüfer liefern dieselben SHA-256-Werte der Standardausgabe.

- P0 auf #3000 mit 48 Prüfungen und 417 Gegenproben ergibt `cf6cab3944436a144a37acdc9db63c64bd90e4547c6a120e5bde0b5f769ddf4d`.
- Bauwegvergleich #3000 mit #1436 ergibt `56cfb189d9e8aca753f2bc2552075bd407e74aaeba5a978d3cf15535174769c5`.

Der kombinierte lokale Bericht zu #3000 und #1436 mit Python 3.12.16
und NetworkX 3.4.2 hat SHA-256
`d6825411449d81840a2077bbf815e1f348a3d6f05dbd0aa57267c2b82c640642`.
Der vollständig neu berechnete RX-Bericht war mit der Wiederholung
aus den geprüften Zwischenergebnissen bytegleich. Die RX-Rechnung
mit Gegenprüfung dauerte bei diesem Vergleich 313 bzw. 31,9 Sekunden.
Alle 44 zusätzlichen Python-Einzeltests der Automatisierung bestanden.
Diese Laufzeiten schließen P0, Speicherinventur, Bauwegvergleich und
die eigentlichen CI-Builds aus.

Die [dauerhaften Eingaben #2995 und #1431](Task0032-m400.md#task0039-und-reproduzierbare-eingaben)
bleiben die Referenz. Die Nachprüfung kann ausschließlich mit diesen
beiden archivierten ZIPs laufen. Beim erneuten Lauf dieser Referenz
stimmten alle zwölf RX-Modelle einschließlich der zusätzlichen
Z-Varianten und die vollständige Liste der offenen Speicherstellen
mit dem aktuellen Paar überein. Der Referenzbericht hat SHA-256
`95e8ddca84085a5d57ec60f82dc802794a378c68ebb260909c451006f6701928`.
Der gesonderte Abgleich der späteren
Datumsvariante erfordert die tatsächlichen CI-Archive. Keine weitere
Kopie der Zwischenergebnisse im externen Archiv.
Die [statische RX-Übertragung](https://github.com/Nibbels/Repetier-Firmware/blob/51282969a1bb74ccfba5a653802befe1ecd19373/research/task0032-ports/solo_auto_transfer.md)
prüft insbesondere das zusätzliche EEPROM-Inventar in #3000.
Hostverläufe, physische Abnahme und Freigabe werden nicht übertragen.
