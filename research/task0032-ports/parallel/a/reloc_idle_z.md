# X44 · Nach der letzten Queue-Bewegung bis zum Ende von M400

**Bei fester, erreichbarer Z-Korrektur im regulären Leerlauf
genügen unter den unten genannten Bedingungen 136.178 CPU-Takte
je noch nötigem Z-Schritt.** Das sind 8,52 ms aufgerundet bei
16 MHz. Die Zeit bis zum nächsten Aufruf der Wartefunktion und
die anschließenden E-Pulse zählen getrennt. Die zehn vollständigen
Aufnahmen benötigen nach der letzten Entnahme keinen Z-Puls mehr.

## Aufgezeichnete Enden

[Sechs V1-Konturen](reloc_six.md) und [vier V2-Fahrten](reloc_short_clock.md)
auf dem [gewählten Paar](reloc_pair.md). Zeitnull ist der Wechsel
der Belegung von eins auf null am Ende des Auftrags. M400 läuft
bereits. Die letzte RX-Rückkehr und alle XYZ-Flanken liegen davor.
Bei V2 schließt schon die [vorher verfügbare Strecke](reloc_tail_queue.md)
die Entleerung durch M400 im letzten Empfangsfenster aus.

| Spuren | Letzte Z-Flanke mindestens so lange vor null | E-Rückpulse ab null | Letzter E-Anstieg | Letzte COMPA zurück | Aufruf M114 |
|---|---:|---:|---:|---:|---:|
| V1 | 4.129.709 | 1 | 351–355 | 2.938–2.997 | 13.058–38.320 |
| V2 | 731.615 | 2 | 2.936–2.967 | 5.530–5.561 | 21.046–23.795 |

Jedes HIGH dauert 31 Takte. Das Nettoergebnis bei M114 und am Ende
ist 842 in V1 und 896 in V2. Das sind Rückpulse im vorbereiteten
Druckablauf. Die [reinen Rückzugsbefehle](verify-crossing.md#reine-e-befehle-und-druckbahn-auf-f37aed6b)
sind eigene Prüfungen. Die Zeit bis M114 umfasst den restlichen
Vordergrundweg. Der Eintritt in `drain()` ist in den Aufnahmen
nicht als eigener Zeitpunkt erfasst.

## Stabiles Ziel im Leerlauf

Zeitnull für die folgende Rechnung liegt unmittelbar nach einem
regulären Timer1-RETI mit leerer Queue. Keine aktive Linie, Pause,
Direktfahrt, Sperre, Störung, Achsenübernahme, neue Buchung oder
weitere Zieländerung. Z bereit, Weg frei und durchgehend zulässig.
Ein Endanschlag kann `correctionCanMove()` auf falsch setzen, obwohl
eine Differenz bleibt. Das ist eine eigene Situation.

1. Es gelten die [Bedingungen für den Timer1-Dienst](reloc_held.md#vom-flag-bis-reti)
   einschließlich Timer0, intakter E-Uhr, Speicher, ADC, Interrupts
   und begrenzter Folgedienste. Keine neue E-Aktivierung im
   laufenden Timer1 über die dortige Höchstzahl hinaus. Ab Flag
   genügen H = 42.500 bis RETI. Der alte Vergleich darf bis zum
   vorläufigen TOP nicht erneut treffen. Bei kurzen Perioden ist
   Auswahlverzug + 404 < alte Periode ausdrücklich vorausgesetzt.
   Im gemessenen Leerlauf bis einschließlich des ersten Flags nach
   M114 beträgt die Reserve mindestens 931 Takte.
2. Erster Flagabstand höchstens 42.661, Restauftrag höchstens
   3.001. Der Leerlauf setzt das Ziel 3.000, ein Restdienst
   höchstens Rest minus eins. CMP darf das Ziel verkürzen.
   Die Anhebung bis Zählerstand plus 128, sogar plus 160, ergibt
   **höchstens 42.661** einschließlich Vergleich. Der Nachlauf
   benötigt höchstens 115. Beide Wege besuchen die Z-Korrektur
   einmal je Aufruf, sofern Z weiter bereit und die Differenz
   noch offen ist. Ein reiner Restdienst braucht keine zusätzliche
   vollständige Leerlaufperiode.
3. Bei sauberer Epoche ohne ausgelassene Gutschrift zählt
   `ComparePhaseClock` die vollen Perioden und die laufende Phase.
   Das effektive Alter am Start sei nichtnegativ vor Begrenzung.
   Spätestens 51.017 Takte später reicht es für jede Stufe von
   `CmpCadence`, auch nach Richtungswechsel oder Rampenreset.
   Sättigung bei 16.777.215 bleibt ausreichend. Bis zum folgenden
   Flag und dessen RETI genügen zusammen weitere 42.661 + H.
   Die neue Probe nach dem Puls liegt vor RETI. Ab dort ist das
   effektive Alter wieder nichtnegativ.
4. Bei unbekanntem Anfangsalter darf die erste Gutschrift entfallen.
   Das Alter am Epochenanfang ist nie kleiner als −65.535. Wenn
   danach alle Perioden zählen, genügt einmalig die Zugabe
   42.661 + 65.535 = 108.196. Die [Headerprobe](reloc_idle_z.cpp)
   zeigt die Grenze an einem letzten Schritt. Bei weiter
   ausfallenden Gutschriften gilt die Rechnung nicht.

## Anschluss an die E-Entleerung

Für z noch fahrbare Schritte sei Z die obige Zeit, bei z = 0 null.
Erreicht der Vordergrund nach deren Abschluss innerhalb von G Takten
die Warteprüfung einschließlich Eintritt in `drain()`, ist bis dahin
höchstens Z + G vergangen. Bei Vorhalt null, gültiger alter Uhr,
I fest von 36 bis 40 und fortgesetzter Freigabe genügen ab dort
[18.530 + (n − 1) × 6.922](reloc_timer.md#compa-für-laufende-e-bedienung)
bis zum letzten von n offenen E-Pulsen für n ≥ 1. Bei n = 0 entfällt
dieser Term. Eine nächste erfolgreiche Prüfung und der Rückweg
gehören zur Befehlsdauer. G ist eine zusätzliche Voraussetzung.
Bei erneuter Zieländerung kann gerade der einzelne Gegenschritt vor
DIR eine [weitere Freigabe](reloc_ewait.md) brauchen. Weder die
Aufnahmen noch diese Summe liefern eine allgemeine Frist bei
fortgesetzt wechselndem Soll oder fehlendem Vordergrunddienst.

## Wiederholung

[Prüfer](reloc_idle_z.py) nach den Paarprüfungen, mit der Umgebung
von [reloc_held](reloc_held.md), C++11 und aktiven Assertions.
Er prüft die Archive, zehn Sketchquellen, die Zeitrechnung und
die zehn Enden. Die C++-Probe arbeitet mit den drei unveränderten
Headern aus #3007.

```bash
python3 -B "$A/reloc_idle_z.py" "$Z/3007.zip" "$Z/1443.zip" "$PILOT_DIR" "$NATIVE_DIR" "$CLOCK"
```

SHA-256 der Ausgabe mit LF
`186a6ba12da03658f3af89ed31c818f1cbcbaafc154e8780ff038ae7f95a8e47`.
