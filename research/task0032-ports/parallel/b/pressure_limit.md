# Wiederzulassung bei voller E-Reservierung

**Zwei gleichgerichtete E-Flanken reichen in beiden Betriebsarten,
um die vom E-Saldo blockierte Buchung wieder zuzulassen.**
Das gilt auch für eine noch so dichte Mischfolge. Es ist eine Grenze
für die Blockade durch E. Die Ausführung eines neuen XYZ-Schritts
kann zusätzlich von Z, dem nächsten Timer1-Termin oder einem
Besitzerwechsel abhängen.

[Grenzprüfer](pressure_limit.py) auf den beiden
[Programmen und Eingaben der Richtungsprüfung](deposition.md).
X44, Diagnose auf #3002 und #1438, Arduino-Lauf fehlgeschlagen.
Gesunde Queue-Fahrt ab gültiger Bilanz, fester Vorhaltmodus,
intakte Uhren, keine Störung, kein direkter Eingriff, unveränderter
Besitzer und kein Widerruf von E. Keine Öffnung einer zusätzlichen
Entleerung zwischen zwei Versuchen. Eine Ablehnung wegen E wird
vor der Fortschreibung aller Achsen entschieden. Die E-Uhr muss
wie bei der [Dienstrechnung](revised_credit.md) bedient werden.

## Mit Advance

Vollständige Reservierung zweier Schritte bei q = p − h. Die
[Zulassung](https://github.com/Nibbels/Repetier-Firmware/blob/1f6acee1620b7bbcfa29eea233b76f39011e60a2/Repetier/ExtrusionOutput.h#L47-L60)
weist bei positiver Grundrichtung nur q = 16.383 oder 16.384 zurück.
Bei negativer sind es −32.766 oder −32.767. Im ersten Fall ist
p = q + h ≥ 16.383, im zweiten p ≤ −16.383, da h ≤ 16.383.
Damit ist auch bei entgegengesetztem DIR die Richtungswahl zulässig.
Für jede unveränderte Ablehnung bleibt der Vorhalt konstant. Der
erste Puls führt q entweder zur Zulassung oder genau einen Schritt
davor. Im zweiten Fall ist auch der nächste Puls noch ausführbar.
Bis zur folgenden Prüfung kann zusätzliche Bedienung die gewonnene
Reserve nicht wieder abbauen.

Der Prüfer zählt sämtliche 16.384 Vorhalte für beide Vorzeichen
und je drei Positionen einschließlich des ersten zulässigen Werts.
Alle 98.304 Fälle erfordern null, eine oder zwei Flanken. Die
echten Programmaufrufe übernehmen beide Vorhaltextreme bei jeweils
einem oder zwei fehlenden Plätzen. Diese Anfangswerte sind künstlich.
Ein Erreichen aus dem ausgeglichenen Druck folgt daraus nicht.

## Ohne Advance

Der Vorhalt bleibt null. Vor jeder neuen E-Buchung gilt p = 0.
Eine Aufnahme ändert p um −1, +1 oder bei positivem XY mit
Übertrag +2. Bis zur nächsten Aufnahme kann nur COMPA den Betrag
reduzieren. Auch ein einzelner Gegenschritt darf die Richtung
wechseln. Damit ist **−1 ≤ p ≤ 2** induktiv, solange die genannten
Voraussetzungen gelten. Die Probe mit −2 ist eine zusätzliche
künstliche Randkontrolle.

Die gemeinsame [Endprüfung](https://github.com/Nibbels/Repetier-Firmware/blob/1f6acee1620b7bbcfa29eea233b76f39011e60a2/Repetier/StepExecutor.cpp#L1223-L1238)
gilt auch bei geplanter positiver Übergaberate. Zwei aus der Ruhe
vorgeplante X-Linien mit je 20 X- und 20 E-Schritten bei F5880
erreichen eine gemeinsame Rate von 2.018. Bei künstlich gesetztem
Verhältnis 419.431 / 2²³ und Eingangsrest null erfolgt der Übertrag
in der letzten Buchung der ersten Linie. Die Restmenge beträgt
zwölf Einheiten. Zwei Vorwärtspulse sind noch offen.

Der letzte produktive Aufruf liefert den Wartewert 1.000, danach
liefern die beiden vor und nach dem ersten Puls eingesetzten
Prüfungen je 1.280. Die erste Linie bleibt aktiv und vollständig
abgezählt. Erst nach dem zweiten Puls übernimmt die zweite Linie
mit allen 20 Schritten. Diese Werte sind Rückgaben des Executors,
keine gemessenen Abstände zwischen Aufrufen.

## Zeitnull und Gegenprobe

Unter der zusätzlichen Bedingung F ≤ 19.585 bis zur ersten
erforderlichen Flanke und B ≤ 6.922 zur nächsten bei I = 36 bis 40
genügen **26.507 CPU-Takte** ab abgelehnter E-Zulassung. Ohne
Advance gilt die Grenze auch ab einer erfolgreichen Buchung bis
zur Deckung dieser Buchung. Die Frist setzt eine anhaltend
ausführbare Anforderung und die Aktivierungs-, Masken- und
Auswahlbedingungen voraus. Die Zeit bis zum nächsten Zutritt von
Timer1 zählt gesondert. Eine dauerhafte hohe Dichte kann viele
solche Wartezeiten verursachen.

Auf beiden Programmen prüfen je zwölf vorbereitete X/E-Fälle die
Zurückstellung vor der Richtungswahl und vor jedem nötigen Puls.
Linie, beide Fehlerfelder, Rate, X-Position, E-Rest und Saldo
bleiben bei jeder Ablehnung gleich. OCR1A erhält 512. Nach
Wiederzulassung erfolgt genau eine X-Flanke mit einer negativen
oder zwei positiven Buchungen bei übertragsbereitem Rest.
Die Dienste sind einzeln eingesetzt. Der [Zweiuhrversuch](revised_mix.md)
zeigt getrennt davon echte Zurückstellungen im Belastungsfall.
Aufruf wie bei [deposition](deposition.md) mit Modul
`parallel.b.pressure_limit`.
