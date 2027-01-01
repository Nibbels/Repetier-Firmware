# RF2000-X44 Solo · Kurze Timer1-Abstände und 17 Timer0-Ticks für E

Gegenstand ist das lokale [Pilotprogramm](reloc_timer.md) mit ELF-SHA-256
`9c95d83b6f60111159ab09180e8d5e2f6fdc7f74720c48c096e717f2be4af375`.
Alle Zeitwerte sind CPU-Takte. Die Bedingung ab 18 in
[timer_short](timer_short.md) betrifft die E-Wartezeit I auf **Timer0**
mit Teiler 64. Timer1 läuft ohne Teiler. Sein normaler Schrittplan
verwendet `minimumStepIntervalTicks = 512`. Bei der tatsächlichen
TOP-Wahl wirken unter anderem TCNT1, die Reserven von 128 bzw. 160
und ein eventuell schon anstehendes Flag. Die Timer0-Rechnung erlaubt
einen sofort fälligen nächsten regulären Timer1 nach seiner Rückkehr.

## Bestehende Konturen

[reloc_17_profiles.py](reloc_17_profiles.py) liest die sechs bereits
vorliegenden Pilotprofile über die festgelegte `capture.json` und ihre
Prüfsummen. Das Fenster entspricht [contour_check](contour_check.py).
Beide Timer1-Auswahlen liegen ab N15 und vor N230. In jeder Zeile gibt
es genau ein Paar mit Flagabstand unter 18 × 64 = 1 152. Beide Aufrufe
dieses Paares enden vor der ersten COMPA. Zwischen den Auswahlen liegt
jeweils eine Auswahl der angegebenen Timer0-Art.

| Profil | Kleinster Flagabstand | Kleinster Auswahlabstand | Timer0 im kurzen Paar | Flagabstand ab Timer1 mit COMPA, mindestens |
|---|---:|---:|---|---:|
| steady, fault | 1 138 | 1 245 | COMPB | 2 805 |
| gap | 1 138 | 1 245 | COMPB | 2 783 |
| aligned, pause | 1 138 | 1 175 | OVF | 2 805 |
| ack | 1 139 | 1 150 | OVF | 2 805 |

Die beiden Minima können zu verschiedenen Paaren gehören. Bei ack
folgen auf die Flags 128 846 233 und 128 847 372 die Auswahlen
128 846 234 und 128 847 384. Verlangt man eine E-Schrittflanke im
ersten der beiden Aufrufe, steigt das beobachtete Minimum des
Flagabstands in allen sechs Profilen auf 2 812. Die Flanken prüft
`motor` anhand der Portwechsel und des zuständigen COMPA. Diese
endlichen Befunde schließen andere Kollisionen außerhalb dieser
Verläufe nicht aus. Die spätere TOV3-Bedingung lässt sich in diesen
Profilen direkt kontrollieren. Die ersten 32 B enden vor dem ersten
Timer3-Umlauf. Jede 32. Ausführung veröffentlicht eine Probe. Vom
B-Flag der vorigen Veröffentlichung bis zum Ende eines folgenden B
vergehen höchstens 32 × 4 096 + 4 032 + 1 567 Takte.

## Erzeugbare E-Intervalle

[reloc_17.py](reloc_17.py) prüft im AVR-Code die beiden EEPROM-Blöcke
6 und 17. Mit Beschleunigung 3000, Startwert 8, Advance 30 und
Nullversatz akzeptiert `validBlock` die folgenden Kombinationen.
Modus 7 bzw. Maximalwert 100 werden als Gegenproben abgewiesen.

| Modus | Schritte/mm | Maximalwert E | I |
|---|---:|---:|---:|
| 5 | 280 | 25, 53 | 36, 17 |
| 6 | 560 | 25, 27, 28, 99 | 18, 17, 16, 5 |

Auch **jedes I von 1 bis 16** wird in diesem Versuch erzeugt. Dazu
dienen synthetische Blockinhalte mit Modus 6, Maximalwert 99 und
`floor(250000 / (99 × I)) + 1` Schritten/mm. Die Blockgrenzen
allein garantieren daher keine Mindestwartezeit von 17.

Die Simulation setzt die beiden Felder des aktuellen Extruders ein
und führt den Ausschnitt ab +0x182 bis vor +0x1e8 von
`Extruder::applyCurrentSettings()` einschließlich `prepareInterval`
und der gesperrten Veröffentlichung aus. Bei positiver Richtung,
leerem Saldo und deaktiviertem COMPA erzeugt `setLeadSteps(2)` zwei
Schritte. Der Test umfasst ein altes Ziel mit Abstand 0 und 1 sowie
die Neuprogrammierung bei Abstand 2. Er prüft die Portwechsel, OCR0A
und das Abschalten nach der letzten Wartezeit. Das ist eine
Funktionsfolge mit vorgegebenen Zählerständen. Eine durchgehende
EEPROM-Übernahme und der konkrete Zeitpunkt der Schritte bleiben offen.

## Zusatzbedingung für 17 bis 254

Es gelten [Timer0 und frühe Rückwege](reloc_timer.md) mit regulärem
Raster, laufendem Vorteiler und gültiger Vorgeschichte. I und jeder
positive Rest liegen in 17 bis 254. Zusätzlich darf jeder verdrängende
oder angeschnittene B höchstens einmal TOV3 quittieren.
Der unverfeinerte B-Rumpf braucht höchstens 1 557 Takte. Das sichert
unabhängig höchstens einen **neuen** Timer3-Umlauf in B. Im so
begrenzten Graphen sind von den drei statischen Aufrufstellen zur
Synchronisierung nur die ersten beiden erreichbar. Vor Einschränkung
der Probenwerte liefert die längste Strecke einschließlich RETI bei
0, 1 und 2 Quittungen 853, 982 und 1 122 Takte. Der letzte Fall
erfordert ein altes Flag und einen weiteren Umlauf. Mit der
Zusatzbedingung genügen 982 + 10 = **992** einschließlich Eintritt.

Ein hinreichender Fall ist ein bereits geprüfter oder zurückgesetzter
TOV3-Zustand höchstens 64 reguläre B-Raster zuvor bei durchlaufendem
Timer3 /256 und den alleinigen geprüften Zugriffen. Vom damaligen
B-Flag bis zum Ende des aktuellen B reichen
64 × 4 096 + 4 032 + 1 567 = 267 743 Takte, weniger als 65 536 × 256.
Dazwischen liegt höchstens ein Umlauf. Jede ADC-Veröffentlichung
passiert den ersten TOV3-Test und quittiert ein dort gesetztes Flag.
Bei warmem aktivem ADC, Konversionsdauer bis 14 × 128, lückenloser
Quittierung und Neustart nach jeder Übernahme genügt eine Vorgeschichte
von 64 abgeschlossenen, fristgerechten B aus dem regulären Betrieb.
Wegen 4 032 + 1 567 + 14 × 128 < 2 × 4 096 ist spätestens im
übernächsten B die neue Probe bereit. Aus mindestens 32 Übernahmen
folgt eine Veröffentlichung. Für den ersten möglichen Fristfehler
zählen nur ältere B als Verdränger. Für OVF ist die B-Frist bereits
nachgewiesen. Ohne geeigneten Vorlauf bleibt die Zusatzbedingung
gesondert nachzuweisen.

## Abstände und Schranken

Je erneuter A-Freigabe bleibt eine Auswahl mit 262 Takten am
Schreibzugriff eingepreist. Alle übrigen A heißen hier frei. Das
erste freie A kann einen positiven Rest vorfinden. Bis zum zweiten
freien Flag vergehen ab der ersten Auswahl mindestens
101 + 18 × 64 + 1 = **1 254** Takte. Nach RETI bleiben mindestens
18 × 64 + 1 − 48 = **1 105**. In der ersten Timer1-Öffnung gibt es
keine erneute Freigabe. B und zwei Fortsetzungen brauchen höchstens
994 Takte. Damit passt A, B, A nicht hinein. Ohne Zusatzbedingung
wären 1 134 Takte anzusetzen.

Ein Stück bis 254 wird vollständig abgezogen. Nur `resetClock` kann
erneut einen positiven Rest hinterlassen und schaltet dabei A ab.
Bei erneutem Einschalten verbraucht `startTimer` den Rest oder
überlässt ihn der bereits eingepreisten ersten Auswahl. Ab dem
zweiten freien A kostet daher der Weg bis zum nächsten freien Flag
mindestens 175 + 18 × 64 + 1 = **1 328** ab Auswahl. Ein
Richtungswechsel braucht schon 119 + 41 × 64 + 1. Bei neuem
Einschalten muss zuvor A enden. Selbst der kürzeste entspannte
Rumpf kostet 110, zusammen mit der eingepreisten Auswahl bis zum
nächsten freien Flag mindestens 110 + 1 254. Alle freien Flags
liegen auf demselben 64er-Raster. Ab dem zweiten freien Flag
liegen zwei aufeinanderfolgende freie Flags mindestens **1 344** Takte
auseinander, weil die Auswahl frühestens am Flag beginnen kann.

Bis Horizont H passen einschließlich des Anschnitts höchstens
`2 + floor((H + 262 − 1254) / 1344)` freie A. Für 4 032, 8 128 und
16 384 bleiben es 4, 7 und 13. Die sechs Pfadkurven, die Grenze von
23 offenen Befehlen und die Zahl der frühen Timer1-Rückwege werden
wie in [timer_short](timer_short.md) neu geprüft. Vier freie A vor
der Zielauswahl bei 3 920 erfordern ein bereits aktives erstes A,
denn 1 254 + 2 × 1 344 = 3 942. Dann bleiben diesem höchstens
3 920 − 1 105 − 2 × 1 344 = 127 Resttakte. Es verdrängt den
ansonsten möglichen niedriger priorisierten Anschnitt.

| Fenster | Obergrenze | Strikte Frist |
|---|---:|---:|
| B-Flag bis OCR0B ohne laufenden B | 3 967 | 4 032 |
| Mit laufendem B | 3 453 | 4 032 |
| Überlauf bis Quittung | 15 851 | 16 384 |

Bei I = 16 fällt die Gegenrechnung auf 1 190 + 2 × 1 280 = 3 750.
Der Ausschluss vier neuer A gelingt damit nicht. Eine reale
Überschreitung ist daraus nicht ableitbar. Der Nachweis ist lokal,
bedingt und ohne Freigabe. `releaseProof=False`.

## Erweiterung ab 16 im selben Lauf

[D hat die vierte autonome COMPA im direkten Fenster ausgeschlossen](https://github.com/Nibbels/Repetier-Firmware/blob/d89b364c5ff0cdd96b0241b20f4a5a99b0e0c271/research/task0032-ports/parallel/d/pilot16.md).
Der zusätzliche Test am Ende von `bound` übernimmt diese Rechnung
direkt für die jeweils berechneten Kosten. Die bisherige Rechnung
für 17 bleibt als Gegenprüfung erhalten. Dieselben Voraussetzungen
für TOV3 und das reguläre B-Raster gelten weiter. Jedes positive
autonome Reststück muss ebenfalls wenigstens 16 Ticks betragen.

Nach einem freien A bleiben bis zum nächsten mindestens
17 × 64 + 1 − 48 = 1.041 ab RETI. Ein B mit höchstens einer
Timer3-Quittierung und zwei Fortsetzungen benötigt bis zu 994.
Zwei Lücken übersteigen mit 2.082 bereits das alte Timer1-Fragment.
Drei Lücken zwischen vier freien A benötigen mindestens 3.123.
Nach Abzug der bezahlten freien Dienste trägt das direkte Fenster
höchstens 3.020 für diese Lücken. Damit reichen drei freie A
und 3.946 bis OCR0B.

Für die Fenster mit einem alten B oder mit Überlauf ergeben sich
ab Auswahl mindestens 1.190 bis zum nächsten freien Flag und dann
mindestens 1.264 je weiterem. Der erneute Start nach einer bereits
berechneten COMPA hat den Mindestanteil 110 für den Rumpf.
Im Fenster von 8.128 genügen sieben und in 16.000 dreizehn A.
Die errechneten Zeiten 3.453 + 4.096 und 15.851 schließen beide
Fenster. Die ungekürzte Größe 16.384 ließe vierzehn A zu.
Für I unter 16 bleibt diese Folgerung offen.

## Wiederholung

Wie [reloc_timer](reloc_timer.md), mit aktiven Assertions. Der erste
Aufruf enthält die bisherige Zeitrechnung. Das zweite Programm
benötigt die sechs vorhandenen Profile aus [reloc_capture](reloc_capture.py)
mit der gemeinsamen Datei `capture.json`, SHA-256
`1ab1184311c9954271faf9eb6bf73b41cd0933a5c18422192bdd3c7374961c08`.

```sh
python3 -B reloc_17.py 2992.zip 1436.zip "$OBJDUMP" 3000.zip "$CHECKOUT" --pilot "$X44_DIR"
python3 -B reloc_17_profiles.py "$PILOT_CAPTURE_DIR"
```
