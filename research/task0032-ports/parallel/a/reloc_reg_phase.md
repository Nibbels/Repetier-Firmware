# X44 · Alle 640 Startphasen am ersten späteren Regler R0

RF2000-X44 Solo, #3006/#1442, ELF-identisch mit der ausgewählten
Firmware 64cd6eef (#3007/#1443). Dies ist eine neue tatsächliche
Interpreter-Wiederholung des jeweils verknüpften AVR-Bildes
(nicht nur eine nachträgliche Verschiebung von Ereignislisten).

## Abzweig und Geltung

Reglerstart R0 = 144860601, gemeinsame Vorgeschichte pause
wie bei C. Beide Programme booten getrennt bis zum Abzweig
144860581; CPU/RAM, Peripherie, Timer, Queue und Sender werden
nicht manipuliert. Nur der geplante Eingangsblock (N58..N62,
83 Byte zu 640 Takten je Byte) wird auf S = R0+k für sämtliche
ganzzahligen k=0..639 verlegt. Ende des ersten Bytes S+640.
Das unveränderte Anfangsstück und die vollständige Phase 0
bis zum Watchdog-Aufruf werden mit Cs Aufnahme abgeglichen.

Bei R0 ist N56 (reines Z) aktiv, E-Saldo und Vorhalt null,
TX vollständig aus. Die [Reglergraph-Prüfung](reloc_reg_head.md)
schließt erneutes TX-Aktivieren bis zum Watchdog-Aufruf aus.
Die neue Aufnahme stoppt **am Eintritt des Watchdog-Aufrufs**,
nicht am Ende des Reglers und nicht nach Bearbeitung aller
Kommandos. H1/H2 in der Ergebnisausgabe bezeichnen die beiden
Heiz-CLI-Beginnpunkte, nicht die gleichnamigen Arbeitspakete.

Der [Aufnahmeprüfer](reloc_reg_phase.py) sichert korrekte
Empfangsreihenfolge, keine verlorenen Bytes, keine Ringabweichung,
keinen COMPA/TX, keine weitere Befehlsauswahl, Quittung,
E-Buchung, E-Flanke, Retirement oder TX-Ausgabe bis zur
Schnittstelle. Der [separate Auswerter](reloc_reg_phase_check.py)
prüft Vollständigkeit der 640 Phasen, Übereinstimmung beider
Rohdaten, ELF-Paare, Empfangszeiten und Timer0-B/O-Kalender,
B ohne ADC-Publikation, Timer1/IRQ-Grenzen, dienstfreie
RX-Gruppen und die Kostenrechnung wie in
[reloc_reg_stream](reloc_reg_stream.md). Acht mutierte
Rohdatensätze (Beginn, Byte, Frist, RX-Laufzeit, X-Koordinate,
TX-Aktivierung, B-Flag, Ringbyte) werden verworfen.

## Ergebnis

| Merkmal | Wert |
|---|---:|
| Aufnahmen | 640 je Bild, 640 identische Paare |
| Empfangene Bytes bis Schnitt | 30.625 je Bild über alle Phasen |
| Tatsächliche UDR-Lesungen | 30.618 |
| Am Schnitt noch im FIFO | 7 (je ein Byte in Phase 404..410) |
| Davon maximales Alter noch ungelesen | 132 Takte |
| Maximal bis UDR | 566 Takte |
| Maximal bis RETI | 615 Takte |
| Vollständiger 1280-Horizont, Zusatzrechnung | 29.345 |
| Gelesen, aber Horizont reicht über Schnitt | 1.273 |
| Höchste bedingte Zusatzgrenze | 900 Takte |
| Reserve in vollständigen Fenstern | 380 Takte |
| H1 ab R0 | 15.490..15.572 |
| H2 ab R0 | 28.717..28.799 |
| Watchdog-Aufruf ab R0 | 29.505..31.978 |
| Maximale O-Flag-Anerkennungszeit | 352 Takte |

Schlechteste RX-Lage k=492. Kein Fenster mit zwei gleichzeitig
zu bedienenden RX. Die sieben noch ausstehenden Bytes treffen
jeweils erst nach dem vorangegangenen RX-RETI ein. Ihre
endgültige Bedienung und der spätere Nachschub werden **nicht**
aus dieser verkürzten Aufzeichnung abgeleitet. Die 1.273
gelesenen Randbytes sind physisch abgearbeitet; nur der
rechnerische 1280-Horizont ist abgeschnitten. Für alle 640
Starts wurden beide Heiz-CLI-Eintritte erreicht, Z bleibt auf
N56, keine neue X/E-Fahrt. Teilnahme an der bisherigen
Gesamtprüfung nur innerhalb dieses gebundenen Zustands.
Keine Aussage für S<R0, S>=R0+640, andere Sendefolgen,
andere Regleraufrufe bzw. andere Sensor-/Temperaturzustände.
Kein Hardwarebeleg und keine Freigabe.

## Wiederholung

A-, C-Module und NetworkX 3.4.2 im PYTHONPATH. C aus
8602cc7fa1dae243e10ff3ad468abf8cb02908a9 mit capture-SHA
8e8ead9400fe263090315830328635e57677c46e4f02e2e0513d6ae7af714dbf;
C-Paardaten wie in reloc_reg_head.md. Für den Boot-Checkout
und Originalarchive dieselbe Vorgeschichte wie C.
PyPy 3.11. Für jedes Programm getrennt:

```sh
pypy3 -B parallel/a/reloc_reg_phase.py "$BOOT" 2992.zip 1436.zip \
    "$OBJDUMP" 3006.zip 3006.zip "$PHASE_A"
pypy3 -B parallel/a/reloc_reg_phase.py "$BOOT" 2992.zip 1436.zip \
    "$OBJDUMP" 3006.zip 1442.zip "$PHASE_N"
python3 -B parallel/a/reloc_reg_phase_check.py "$OBJDUMP" \
    3006.zip 1442.zip 3007.zip 1443.zip "$PHASE_A" "$PHASE_N" \
    "$C_A" "$C_PAIR_JSONL"
```

Der Aufnahmeprüfer erlaubt ausdrücklich einzelne Phasen zur
Diagnose. Der Auswerter verlangt ohne --prefix exakt alle
640 beider Programme. --prefix ist keine Gesamtprüfung.

SHA-256 von capture:
3eccdc686c9833876d2ff57996bb2f67780e5676ae1a83da2948059ce6f555bd.
SHA-256 der in Startreihenfolge verketteten Rohaufnahmen
(beide Programme):
5bda5673d8d16c710ed460f31601da00d127a23429779f29618fe9da30c316d8.
SHA-256 der vollständigen Prüferausgabe:
d68b14a1a35a411872ddab5dee16e17d99bd0c82bf83d7449f648bd83139b6a1.

**Nachtrag:** Die sieben am Schnitt offenen Bytes wurden in
[separaten identischen AVR-Nachläufen](reloc_reg_tail.md)
spätestens 219 Takte ab Byteende vollständig bis RX-RETI
bedient. Diese Ergänzung ändert den oben dokumentierten
Schnitt und dessen Statistik nicht.
