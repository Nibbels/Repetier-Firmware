# Task0032/0039 · Automatische Nachprüfung für RF2000-X44

**Nachprüfung vom 29.12.2026 für die Builds vom 28.12.2026.** Die Softwareprüfungen
[Arduino #3000](https://github.com/Nibbels/Repetier-Firmware/actions/runs/52395578140/job/162070784726),
[Native #1436](https://github.com/Nibbels/Repetier-Firmware/actions/runs/52395577794/job/162070784690) und
[Simulation #1956](https://github.com/Nibbels/Repetier-Firmware/actions/runs/52395577929) auf
[`c48c392c0f0d8cd2fa074e57079126c48d5ed70c`](https://github.com/Nibbels/Repetier-Firmware/commit/c48c392c0f0d8cd2fa074e57079126c48d5ed70c) bestanden.
Die Simulation führte [archived-linked-costs](https://github.com/Nibbels/Repetier-Firmware/actions/runs/52395577929/job/162070787191)
und [current-compare-phase-clock](https://github.com/Nibbels/Repetier-Firmware/actions/runs/52395577929/job/162070787725)
aus. Die bedingten historischen Zusatzjobs waren übersprungen.
Die Änderung betraf nur die Nachweise. Die Firmware blieb unverändert.
Der Druckertest ist weiterhin zurückgestellt.

[Prüfanleitung, Eingaben und Skripte](https://github.com/Nibbels/Repetier-Firmware/blob/2d9c2bb7e4fe6a8d7da3a43fb23404408d93a6c2/research/task0032-ports/solo_auto.md) ·
[Stand von H1 bis H4](Task0032.md) · [Bisherige Messungen](Task0032-solo-groups.md) ·
[Aufgaben beider Bauwege](Task0039.md)

## Gemeinsame Zeitgrenzen

Die letzte Prüfung ließ bei TX bis 84 Takten im breiten Modell
348 und bei fortgesetzter Fahrt 262 Paare offen.
Ein Paar ist die Rückkehrstelle im alten Timer1 zusammen mit der Stelle
des unterbrochenen Vordergrunds. Es bleibt offen, wenn für mindestens
eine der 10.196 gemeinsamen Timerphasen der Zeitnachweis bis zur ersten
Empfangslücke fehlt. Diese Zahlen sind keine gemessenen Byteverluste.

| Bei TX bis 84 Takte | Vorher | Jetzt | Offene Kombinationen aus Paar und Phase |
|---|---:|---:|---:|
| Breites Modell | 348 | 328 | 2.530.590 |
| Fortgesetzte Fahrt | 262 | 259 | 2.054.577 |

Die Klassen überschneiden sich. Die fortgesetzte Fahrt verlangt unter
anderem regulären ADC-Vorlauf und den zweiten Widerruf.
[Die Kurvenprüfung](https://github.com/Nibbels/Repetier-Firmware/blob/2d9c2bb7e4fe6a8d7da3a43fb23404408d93a6c2/research/task0032-ports/solo_auto.md#wie-viele-zeitkurven-müssen-wir-wirklich-prüfen)
fasst die hinreichenden Zeitgrenzen für COMPA und den nächsten Timer1
zusammen. Bei gleichen Mindestabständen bestimmt in der fortgesetzten
Fahrt die Kombination aus Z-Warten und Heizprobe die Grenze aller 259
Paare. Werden die Abstände je Timer1-Stelle getrennt nachgewiesen,
sind 13 Zeitkurven maßgebend. Die vollständige Liste pro Paar bleibt erhalten.

Die [Heizprobe](https://github.com/Nibbels/Repetier-Firmware/blob/2d9c2bb7e4fe6a8d7da3a43fb23404408d93a6c2/research/task0032-ports/solo_auto_ticket.md) nach Z-Warten
braucht auf dem direkten Weg zur ersten Lesung höchstens
84 + 625 + 537 + 33 = 1.279 Takte. Das ist ein Takt unter der
strikten Grenze. Eingeschobene Dienste zählen zusätzlich. Die
[Abschaltung des E-Vergleichs](https://github.com/Nibbels/Repetier-Firmware/blob/2d9c2bb7e4fe6a8d7da3a43fb23404408d93a6c2/research/task0032-ports/solo_auto_slots.md)
begrenzt die möglichen Stellen für einen solchen Dienst. Die
[Zustände beim Scanstart](https://github.com/Nibbels/Repetier-Firmware/blob/2d9c2bb7e4fe6a8d7da3a43fb23404408d93a6c2/research/task0032-ports/solo_auto_scanentry.md) und
[der gemeinsame Widerruf](https://github.com/Nibbels/Repetier-Firmware/blob/2d9c2bb7e4fe6a8d7da3a43fb23404408d93a6c2/research/task0032-ports/solo_auto_revoke.md) schließen
jeweils drei weitere Paare im breiten Modell. Bei freiem TX-Marker
entfallen durch die [Fehlerpfade](https://github.com/Nibbels/Repetier-Firmware/blob/2d9c2bb7e4fe6a8d7da3a43fb23404408d93a6c2/research/task0032-ports/solo_auto_fault.md)
zwei zusätzliche Paare. Die [Analyse des Bewegungsfehlers](https://github.com/Nibbels/Repetier-Firmware/blob/2d9c2bb7e4fe6a8d7da3a43fb23404408d93a6c2/research/task0032-ports/solo_auto_faultclock.md)
trennt zwei Aufrufe während der Pause von dem Aufruf nach dem
Abschalten der E-Uhr. Das schließt 13 weitere Paare im breiten
Modell bei beiden TX-Grenzen, davon 83.228 Kombinationen aus
Paar und Timerphase bei TX bis 84.

Bei TX bis 84 bestimmt jetzt `0xec26 × 0xe438` auch im breiten Modell
die gemeinsamen Fristen für 316 der 328 Paare. Ein Beispiel sind beide
Dienste frühestens 1.415 Takte nach TX-Auswahl. Bei fortgesetzter
Fahrt genügen für alle 259 jeweils 1.398 Takte. Die tatsächlichen
Auswahlzeiten sind noch zu belegen. Für zwölf Fehlerübergänge
reichen die beiden Fristen im breiten Modell allein nicht aus.
Die [Z-Kalibrierung](https://github.com/Nibbels/Repetier-Firmware/blob/2d9c2bb7e4fe6a8d7da3a43fb23404408d93a6c2/research/task0032-ports/solo_auto_zlimit.md) bleibt
eine gesonderte Bedingung.

Die [E-Uhr](https://github.com/Nibbels/Repetier-Firmware/blob/2d9c2bb7e4fe6a8d7da3a43fb23404408d93a6c2/research/task0032-ports/solo_auto_cooldown.md) hinterlässt nach vollständigem
Zurücksetzen bei festem Intervall 36 nur die Wartewerte 0, 36 oder 40.
Der autonome Folgeabstand beträgt unter den bisherigen Timer- und
Besitzbedingungen mindestens 2.470 Takte. Für die reguläre fortgesetzte
Fahrt reicht deshalb beispielsweise eine letzte autonome COMPA-Auswahl
höchstens 1.072 Takte vor TX bei unveränderter Kette, zusammen mit
dem nächsten Timer1 frühestens 1.398 Takte nach TX.

[Die getrennte Rechnung für Warten, Schritt und Richtungswechsel](https://github.com/Nibbels/Repetier-Firmware/blob/2d9c2bb7e4fe6a8d7da3a43fb23404408d93a6c2/research/task0032-ports/advance/spacing.md)
ermöglicht zwei Zeitstempel. Unter denselben Bedingungen bei Intervall
36 gelten für die COMPA-Grenze von 1.398 Takten folgende Höchstwerte
für die bereits vergangene Zeit bei TX. Es genügt eine der beiden
Zeitangaben. Die Timer1-Bedingung bleibt bestehen.

| Voriger E-Dienst | Ab seiner Auswahl | Ab Ende seines RETI |
|---|---:|---:|
| Warten | 1.072 | 924 |
| Schritt | 1.146 | 923 |
| Richtungswechsel | 1.346 | 1.179 |

Beide Programme der Referenz bestehen je 84 Ausführungen und
zehn Gegenproben. Die 930 Vergleiche der Altersgrenzen mit den
einzelnen Zeitkurven stimmen für den seriellen RX-Bericht und
beide kombinierten Berichte überein. Die Umrechnung nach RETI
setzt den ungestörten Weg ab der Zählerprobe voraus. Sie
verändert die Zahl der noch offenen Paare nicht.

**Nächster Schritt für H2.** Die tatsächlich möglichen gemeinsamen
Vorgeschichten dieser beiden Auswahlen begrenzen, einschließlich gesetzter
Flags, beider Heizkanäle und Schrittwiederholungen. Die zwölf Fehlerpfade,
eine Wiederfreigabe des E-Timers, andere Phasen und weitere Empfangsfolgen
brauchen eigene Betrachtungen. Ein beobachteter Lauf kann die gemeinsamen
Bedingungen nicht belegen.

## Advance bei festem E-Intervall

Der [neue Vergleich](https://github.com/Nibbels/Repetier-Firmware/blob/2d9c2bb7e4fe6a8d7da3a43fb23404408d93a6c2/research/task0032-ports/advance/interval.md) prüft
Arduino #2995 und Native #1431 mit festem E-Intervall von 36 bis 40
Timer0-Ticks. Je Bild bestehen 144 Kalibrierungsfälle, 3.276
COMPA-Übergänge, 63.336 Schwellenprüfungen, 224 gehaltene
Einzelschritte mit Entleerung und zehn Buchungsfolgen mit
Rundungsüberträgen. Die folgenden Grenzen gelten bei mindestens
sieben X-Schritten je E-Grundbuchung, ECMP bis 419.431 / 2²³,
fortbestehendem Bedarf und den dort belegten Dienstbedingungen.

| Intervall | Bis auf einen Schritt | Vollständig bei passender Richtung oder mindestens zwei fehlenden Schritten |
|---|---:|---:|
| 36 | 26.251 | 32.917 |
| 37 | 26.315 | 33.045 |
| 38 | 26.379 | 33.173 |
| 39 | 26.443 | 33.301 |
| 40 | 26.507 | 33.429 |

Die Zeiten sind CPU-Takte. Bei Intervall 40 kann bereits die
20. Buchung den zweiten Zusatzschritt auslösen. In der früheren
Rechnung mit mindestens 7.272 Takten zwischen zwei Buchungen
kostet das 272 Takte zusätzlich. Die sieben nachgewiesenen
Rücksprünge aus Timer1 bringen den Mindestabstand auf 7.307
Takte. Damit gelten die Tabellenwerte auch mit der Rundung.
Bei Vorhalt bis 34 bleibt der Betrag des offenen Saldos bei höchstens
39 Schritten. Für Intervall 41 reicht diese Dichtebedingung
nicht mehr. Für einen gehaltenen einzelnen Gegenschritt ohne
Folgebedarf oder Entleerung gilt weiterhin keine allgemeine Frist.
Die tatsächliche Nachlieferung und die Erfüllung aller Voraussetzungen
unter Dauerlast bleiben offen. Die RX-Prüfung behält ihre eigene
Intervallbedingung.

## Indirekte Speicherzugriffe

Die [gemeinsame Inventur](https://github.com/Nibbels/Repetier-Firmware/blob/2d9c2bb7e4fe6a8d7da3a43fb23404408d93a6c2/research/task0032-ports/solo_auto_inventory.py) zählt jede
Befehlsadresse einmal. Sie bestimmt alle Zielmengen pro Programm neu
und prüft die Übereinstimmung der beiden Bauwege.
Vorher waren 193 von 1.220 Schreibstellen und 1.448 von 2.677 Lesestellen
über X oder Z offen. Im letzten Stand blieben davon 30 Schreibstellen
und 247 Lesestellen. Jetzt sind pro X44-Programm **alle 3.897 Stellen**
zugeordnet. Es gelten weiterhin die Bedingungen an
gültige Zeiger und Indizes, Register, Stack, Puffernutzung und Lebensdauer.

| Zusätzliche Zuordnung je Programm | Schreiben | Lesen |
|---|---:|---:|
| [Aktueller GCode](https://github.com/Nibbels/Repetier-Firmware/blob/2d9c2bb7e4fe6a8d7da3a43fb23404408d93a6c2/research/task0032-ports/solo_auto_memory.md) | 4 | 473 |
| [Weitere Schreibziele](https://github.com/Nibbels/Repetier-Firmware/blob/2d9c2bb7e4fe6a8d7da3a43fb23404408d93a6c2/research/task0032-ports/solo_auto_writes.md) | 38 | 0 |
| [Temperaturregelung](https://github.com/Nibbels/Repetier-Firmware/blob/2d9c2bb7e4fe6a8d7da3a43fb23404408d93a6c2/research/task0032-ports/solo_auto_thermal.md) | 45 | 118 |
| [Bewegung](https://github.com/Nibbels/Repetier-Firmware/blob/2d9c2bb7e4fe6a8d7da3a43fb23404408d93a6c2/research/task0032-ports/solo_auto_motion.md) | 18 | 258 |
| [Empfang, Ereignisspeicher und Anzeige](https://github.com/Nibbels/Repetier-Firmware/blob/2d9c2bb7e4fe6a8d7da3a43fb23404408d93a6c2/research/task0032-ports/solo_auto_rest.md) | 25 | 269 |
| [Weitere Objektgrenzen](https://github.com/Nibbels/Repetier-Firmware/blob/2d9c2bb7e4fe6a8d7da3a43fb23404408d93a6c2/research/task0032-ports/solo_auto_finalxz.md) | 33 | 83 |
| [Scan und Interpolation](https://github.com/Nibbels/Repetier-Firmware/blob/2d9c2bb7e4fe6a8d7da3a43fb23404408d93a6c2/research/task0032-ports/solo_auto_scanxz.md) | 10 | 37 |
| [EEPROM](https://github.com/Nibbels/Repetier-Firmware/blob/2d9c2bb7e4fe6a8d7da3a43fb23404408d93a6c2/research/task0032-ports/solo_auto_eepromxz.md) | 9 | 83 |
| [Bewegungsplanung](https://github.com/Nibbels/Repetier-Firmware/blob/2d9c2bb7e4fe6a8d7da3a43fb23404408d93a6c2/research/task0032-ports/solo_auto_motionxz.md) | 0 | 61 |
| [Profile, TWI und Messdaten](https://github.com/Nibbels/Repetier-Firmware/blob/2d9c2bb7e4fe6a8d7da3a43fb23404408d93a6c2/research/task0032-ports/solo_auto_profilexz.md) | 3 | 22 |
| [Bibliothek und Motorströme](https://github.com/Nibbels/Repetier-Firmware/blob/2d9c2bb7e4fe6a8d7da3a43fb23404408d93a6c2/research/task0032-ports/solo_auto_libxz.md) | 4 | 12 |
| [UART und Display](https://github.com/Nibbels/Repetier-Firmware/blob/2d9c2bb7e4fe6a8d7da3a43fb23404408d93a6c2/research/task0032-ports/solo_auto_outputxz.md) | 0 | 2 |
| [Messkurven und Profilversatz](https://github.com/Nibbels/Repetier-Firmware/blob/2d9c2bb7e4fe6a8d7da3a43fb23404408d93a6c2/research/task0032-ports/solo_auto_tracexz.md) | 0 | 10 |
| [Ereignisse und Ausgabe](https://github.com/Nibbels/Repetier-Firmware/blob/2d9c2bb7e4fe6a8d7da3a43fb23404408d93a6c2/research/task0032-ports/solo_auto_logxz.md) | 3 | 7 |
| [Temperaturregler](https://github.com/Nibbels/Repetier-Firmware/blob/2d9c2bb7e4fe6a8d7da3a43fb23404408d93a6c2/research/task0032-ports/solo_auto_limitsxz.md) | 1 | 13 |
| Insgesamt | 193 | 1.448 |

Je Programm bestehen 334 Gegenproben und weitere elf für die E-Uhr.
Das Feld `pendingXZ` ist leer. Für die letzten 1.641 Zuordnungen
stimmen die Zielmengen pro Befehlsadresse auf #2995, #1431, #3000
und #1436 überein. Das schließt die Gültigkeit des M117-Textes bis zur
Anzeige ein, auch wenn vorher ein älterer Befehl entnommen wird.
Die Kennung der sortierten Ziele ist
`b52beeab9e4cc0e66d4d4679e2f346e68828ebcdd436108692edfc2a13eb77f7`.
Die Zuordnung ersetzt keine allgemeine Prüfung beliebiger Zeiger.
H3 und H4 bleiben für die endgültigen Programme an ihre Bedingungen
und die gemeinsame Abnahme gebunden.

Der [lokale Wiederholungslauf](https://github.com/Nibbels/Repetier-Firmware/blob/2d9c2bb7e4fe6a8d7da3a43fb23404408d93a6c2/research/task0032-ports/solo_auto_xzaudit.py)
darf die Inventur nur bei identischen Archivpaaren, Prüferquellen und
Laufzeitversionen übernehmen. Der direkte Inventuraufruf sowie
`--refresh` beim gemeinsamen Prüfer rechnen alles neu. Neue Bilder
brauchen eine eigene Prüfung. P0 und der Native-Vergleich laufen
bei jeder Wiederholung.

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
`e23bd0124a69b1cc6483ea830b526c43bee82892f692a0f45247d32702b59f2e`.
Die beiden RX-Zwischenstände wurden unabhängig neu erzeugt und
byteweise verglichen. Die abschließende RX-Gegenprüfung der Referenz
ergab mit einem und vier Prozessen denselben Bericht. Alle 54
Python-Einzeltests der Automatisierung bestanden.
Neun Prüfungen vertauschter oder gemischter Archivpaare lehnten die
Eingaben bereits vor dem Start der parallelen Auswertung ab.

Die [dauerhaften Eingaben #2995 und #1431](Task0032-m400.md#task0039-und-reproduzierbare-eingaben)
bleiben die Referenz. Die Nachprüfung kann ausschließlich mit diesen
beiden archivierten ZIPs laufen. Beim erneuten Lauf dieser Referenz
stimmten alle zwölf RX-Modelle einschließlich der zusätzlichen
Z-Varianten und die vollständige Liste der offenen Speicherstellen
mit dem aktuellen Paar überein. Der Referenzbericht hat SHA-256
`e3e9f4abadfc9f9b6acbae655606a8179ff754395df61513ff125b9d060edfa6`.
Der gesonderte Abgleich der späteren
Datumsvariante erfordert die tatsächlichen CI-Archive. Keine weitere
Kopie der Zwischenergebnisse im externen Archiv.
Die [statische RX-Übertragung](https://github.com/Nibbels/Repetier-Firmware/blob/2d9c2bb7e4fe6a8d7da3a43fb23404408d93a6c2/research/task0032-ports/solo_auto_transfer.md)
prüft insbesondere das zusätzliche EEPROM-Inventar in #3000.
Hostverläufe, physische Abnahme und Freigabe werden nicht übertragen.
