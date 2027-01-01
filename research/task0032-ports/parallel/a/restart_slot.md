# H2 · Ein neuer E-Auftrag und der TX nach der Z-Korrektur

**Solange der erste neue XY-Eintrag aktiv bleibt, scheidet der
vorbereitete Verlust bei `0xec26` durch einen neuen E-Puls aus.**
Die Aktivierung selbst und die Entleerung vor ihr brauchen eigene
Zeitgrenzen. Der Ausschluss betrifft diesen einen TX im Timer1.
Andere TX-Stellen während der Fahrt bleiben möglich.

## Gemeinsame Bedingung ab dem Wiederanlauf

Für die vier V1-Halte gilt der [Zustand nach dem letzten alten Puls](../../joint/solo_restart_idle.md).
Saldo, Vorhalt und Restwartezeit null, keine laufende Entleerung,
DIR rückwärts. Normale Eigentümer, warme Timer, aktive Heizungen
zulässig, keine Störung, Pause per Bedienung, Direktfahrt oder fremde
E-Anforderung. Der erste G1 beginnt aus Ruhe. Die verworfene Kopie
von N54 im Fall gap veröffentlicht keinen solchen Auftrag.
Die Zeitrechnung setzt vor dem ersten untersuchten Fehler korrekte
Aufnahme und Buchung voraus. Für die spätere Folge genügt die
übertragene Länge. Keiner ihrer Befehle muss angenommen worden sein.

1. Vor dem ersten produktiven Aufruf ändern weder ein Aufwärmplatz
   noch die Aktivierung mit Eintrittsrate null den E-Auftrag.
   [B, 9acc0190](https://github.com/Nibbels/Repetier-Firmware/blob/9acc019047f259feec44eff19896161712d72208/research/task0032-ports/parallel/b/restart.md)
   trennt die erste Grundbuchung vom Vorhalt. Bereits der erste Slot
   kann bei ECMP-Übertrag ausführbar werden. Dieses frühe Ereignis
   ist hier zugelassen. Bei nahtlosem Anschluss kann schon die
   Übergabe selbst den Vorhalt ändern. Diesen Fall nicht gleichsetzen.
2. [HAL.cpp](https://github.com/Nibbels/Repetier-Firmware/blob/c48c392c0f0d8cd2fa074e57079126c48d5ed70c/Repetier/HAL.cpp#L817-L860)
   verzweigt vor der Z-Korrektur auf den Nulltest des aktiven Zeigers.
   Der [Prüfer](restart_slot.py) bindet beide X44-ZIPs und prüft
   unmittelbar im ELF den Test bei `0xebe0` bis `0xebea` und die
   Befehle ab `0xec0e` bis `0xec26`. Es gelten die
   [Kontrollfluss- und Besitzbedingungen](../../solo_tx_slots.md).
   Die positive Belegung allein genügt nicht. Bei einer tatsächlich
   aktiven Fahrt kann dieser TX nicht eintreten, auch wenn Timer1
   gerade einen Z-Zwischenvergleich abarbeitet.
3. [StepExecutor](https://github.com/Nibbels/Repetier-Firmware/blob/c48c392c0f0d8cd2fa074e57079126c48d5ed70c/Repetier/StepExecutor.cpp#L201-L294)
   behält den aktivierten, ungestörten Eintrag bis zur vollständigen
   Abarbeitung. Der [Abschluss](https://github.com/Nibbels/Repetier-Firmware/blob/c48c392c0f0d8cd2fa074e57079126c48d5ed70c/Repetier/StepExecutor.cpp#L1225-L1236)
   kann sich durch E-Rest noch verzögern. Kein Vorziehen der letzten
   Flanke, kein Clipping, keine vorzeitige Leerung. Die unmittelbare
   Übernahme nach TX hat [D, 4c79410f](https://github.com/Nibbels/Repetier-Firmware/blob/4c79410faa497e54f1590a03c8a24bd17aa89ff8/research/task0032-ports/parallel/d/first_e.md)
   separat bis zur ersten Empfangslücke begrenzt. Deren 1.272 Takte
   gelten nur beim dortigen direkten Pfad mit höchstens leerem A.

## Welcher Teil der Übertragung noch vor dem Ruhestand endet

Zeitnull ist das Ende des letzten Bytes des **ersten neuen G1**,
N59 nach N58, N56 nach N54 und N55 oder die gültige Wiederholung N48.
Ein früherer Start der Bewegung ist ausgeschlossen. Keine Zeitgutschrift
für Parser, Planung, Wahl oder erste Flanke. Bei L vollständigen Schritten
und Innenabstand g ist der früheste letzte Schritt bei (L−1)·g.
Für k weitere Bytes im selben Ausschnitt fällt ihr letztes Ende auf
640·k plus die Summe aller zusätzlichen Lücken ab Zeitnull.
Die [Innenabstände von C, 2b64cfe1](https://github.com/Nibbels/Repetier-Firmware/blob/2b64cfe1e9dfe3ad9b540209df9e6154f36ef8c8/research/task0032-ports/parallel/c/windows.md)
setzen insbesondere intakte Anker und Restzeitführung, reguläre
Einzelschritte und mindestens 1.072 Takte Sollperiode voraus.
Die TX-Dienstrate und die regelmäßige Hostreaktion aus der dortigen
Kreditrechnung gehen hier nicht ein.

| Ausschnitt | Schritte | g | Weitere Bytes | Abstand ohne Lücken | Zulässige zusätzliche Lücken zusammen |
|---|---:|---:|---:|---:|---:|
| pause / aligned bis N63 | X +79 | 1.482 | 76 | 66.956 | 65.675 |
| ack bis N59 | Y −63 | 1.485 | 53 | 58.150 | 56.869 |
| gap bis zur gültigen Kopie N48 | Y +62 | 1.485 | 0 | 90.585 | entfällt |

CPU-Takte bei 16 MHz. Die letzte Spalte hält selbst die volle
Frist von 1.280 Takten nach dem letzten Byteende **streng vor**
der frühesten letzten Flanke. Sie setzt keine bestimmte Leselatenz
voraus. In gap sind die 64 Nullbytes schon vor Zeitnull vorbei.
Spätere Pakete nach neuer Quittung verlängern den Ausschnitt nicht
automatisch.

**Schwächere gemeinsame Annahme.** Für alle 192 XY-Extrusionen
je geprüfter Paketfolge mit mindestens 62 Flanken reichen selbst
1.072 Takte Innenabstand und bis zu fünf unmittelbar folgende
Pakete à höchstens 19 Bytes. Es bleiben 61·1.072 − 95·640 = 4.592
Takte. Zusätzliche Lücken bis zusammen 3.311 Takten erhalten den
strikten Abstand. Bei 3.312 entsteht Gleichstand. Ein sechstes
zusätzliches Paket zu 19 Bytes ist durch diese Rechnung nicht gedeckt.

Die Rechnung ist eine Trennung der Zeitfenster, kein allgemeiner
RX-Nachweis. Ein alter E-Auftrag, eine frühere Eingabe während der
Bremsung, ein späteres Fenster nach erneuter Kreditvergabe oder ein
anderer Pfad bei aktivem Eintrag bleiben gesondert zu prüfen.
Wiederholung als Python-Modul `parallel.a.restart_slot` ab
`research/task0032-ports`, Assertions aktiv, Originalarchive #3000
und #1436. Je Bild erkennt der Prüfer drei geänderte Befehle.
