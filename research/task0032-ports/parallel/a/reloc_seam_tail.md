# H1 · Die acht offenen E-Salden bei N59 bis N61

RF2000-X44 Solo, 02.01.2027, 64cd6eef. In den
[46 Läufen mit früher Lüfterfreigabe](reloc_seam.md) sind
am Ende von N59 acht E-Salden negativ. In allen acht Fällen
folgen die ausstehenden Rückpulse vor der nächsten
Grundbuchung und vor der ersten X-Flanke von N60. Dasselbe
gilt für den neuen Rückstand am Ende von N60 vor der ersten
Y-Flanke von N61. Es handelt sich um den Abbau von Vorhalt
während des Drucks. Kein zusätzlicher Rückzug vom Slicer.

## Tatsächliche Bedienung nach dem Segmentende

Takte relativ zur Entnahme des vorherigen Bewegungsplatzes.
Für einen DIR-Wechsel zählt der Schreibzugriff auf den Port,
für einen Puls der Anstieg. Die nächste Grundbuchung zählt
ab Schreiben des niederwertigen Bytes von pendingSteps.

| Schnitt | Anzahl | DIR rückwärts | Rückpulse | Erste Grundbuchung |
|---|---:|---|---|---:|
| N59 mit −1 | 1 | schon gesetzt | 274 | 48.087 |
| N59 mit −2 | 7 | 281 bis 285 | 3.060 bis 3.105 und 5.621 bis 5.693 | 48.087 bis 48.161 |
| N60 mit −1 | 8 | schon gesetzt | 273 bis 274 | 48.088 bis 48.620 |

Der kleinste beobachtete Abstand zwischen letztem Rückpuls
und erster Grundbuchung beträgt 42.395 Takte nach N59 und
47.815 nach N60. Die Flanken bleiben jeweils 31 Takte hoch.
COMPA ist beim Segmentende freigegeben, die Wartezeit null,
Advance aktiv und keine Entleerung angefordert. Das unterscheidet
diesen Fall von einem [Widerruf unter M400](reloc_lower_resume.md).

## Was aus einem einzelnen Gegenschritt wird

Während N60 sind zwei verschiedene Verläufe in jeder Aufnahme
enthalten. Die Firmware [wechselt bei aktivem Advance die
Richtung](https://github.com/Nibbels/Repetier-Firmware/blob/64cd6eefc3847c3d96bcda732c37d0db136f45ec/Repetier/ExtrusionOutput.h)
ohne Entleerung erst ab zwei ausstehenden Schritten.

1. Der Vorhalt sinkt von vier auf drei. Der Saldo wird −1.
   6.233 bis 6.234 Takte später gleicht die nächste
   Grundbuchung den Saldo aus. Es gibt keinen Richtungswechsel
   und keinen Rückpuls für diesen einzelnen Schritt.
2. Der Vorhalt sinkt von drei auf zwei. Wieder entsteht −1.
   Nach 82.187 bis 82.937 Takten sinkt der Vorhalt auf eins.
   Jetzt stehen zwei Rückschritte an. DIR wechselt 312 bis
   365 Takte nach dieser zweiten Verringerung. Beide Pulse
   werden ausgegeben. Die letzte Verringerung auf null
   hinterlässt am Ende von N60 den Rückstand aus der Tabelle.

Die Buchungen sind aus beiden Bytes der Zähler rekonstruiert.
Nach jedem abgeschlossenen Übergang gilt Motorzähler plus
Saldo minus Vorhalt gleich nomineller E-Menge. N60 fährt
79 X-Schritte mit fünf Grundbuchungen, N61 fährt 62 Y-Schritte
mit vier. Z bleibt bei 717 ohne offene Korrektur.

| Ende | Motorzähler | Saldo | Vorhalt | Nominelle Menge |
|---|---:|---:|---:|---:|
| N59 | 168 oder 169 | −1 oder −2 | 0 | 167 |
| N60 | 173 | −1 | 0 | 172 |
| N61 | 181 | 0 | 5 | 176 |

## Reichweite und Wiederholung

[Die Aufnahme](reloc_seam_tail.py) beginnt je Bauweg bei Reset.
Jeder der acht Verläufe wird an derselben Stelle wie zuvor bei
N59 protokolliert. Die Grunddatei, die Zeitdaten und das
Lüfterprotokoll stimmen byteweise mit den vorherigen Aufnahmen
überein. Anschließend läuft derselbe Prozessorzustand weiter
bis zur Rückkehr aus dem Timer1-Dienst für das Ende von N61.
Es werden weder ein neuer Befehl noch ein neues Z-Ziel eingesetzt.

[Der Prüfer](reloc_seam_tail_check.py) gleicht sämtliche
beobachteten E-Schreibzugriffe mit Pulsflanken, DIR, Buchungen
und den vorhandenen Zwischenständen ab. Pro Lauf 144 weitere
Timer1-Perioden einschließlich der bei N59 angeschnittenen
Periode. Mindestens 860 Takte Reserve für Auswahlverzug plus
404 und mindestens 70 zwischen RETI und nächstem Flag.
Höchstens 743 Takte bis UDR in den acht Folgen. Bis zum
Endschnitt bleiben von den bei N59 bestehenden Fristen für
Hotend, Bett und Timer5 mindestens 1.619.947, 1.629.163 und
1.629.675 Takte. Das ist eine Auswertung bis N61 bei gefüllter
Queue. Die Frist bei veränderter Fahrt, neuem Z-Ziel oder
Warten auf den Host bleibt offen.

Wie bei der [ersten Aufnahme](reloc_seam.md#wiederholung).
A und N enthalten die 46 Verläufe. TA und TN sind neue Pfade.

    pypy3 -B parallel/a/reloc_seam_tail.py "$BOOT" 2992.zip 1436.zip "$OBJDUMP" 3006.zip 3006.zip "$TA"
    pypy3 -B parallel/a/reloc_seam_tail.py "$BOOT" 2992.zip 1436.zip "$OBJDUMP" 3006.zip 1442.zip "$TN"
    python3 -B parallel/a/reloc_seam_tail_check.py "$OBJDUMP" 3006.zip 1442.zip 3007.zip 1443.zip "$A" "$N" "$TA" "$TN"

Acht Gegenproben verworfen. SHA-256 der acht vollständigen
Fortsetzungen je Bauweg in aufsteigender Startreihenfolge,
jeweils Grunddatei, .io und .pwm
`247fa44e7a2e51977f738c48d295185dbd813e85f6059ad30c3cca608336033e`.
