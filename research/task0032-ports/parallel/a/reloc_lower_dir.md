# H1 · Widerruf vor DIR bei erneut freigegebener COMPA

RF2000-X44 Solo, 02.01.2027, 64cd6eef. **Bei neu eingeschalteter
COMPA und abgeschlossener Wartezeit kann die nächste reguläre
Z-Veröffentlichung in M400 den einzelnen Rückschritt nicht
mehr vor der Richtungswahl sperren.** Der Zeitpunkt der
Schrittflanke selbst folgt daraus noch nicht. Bei einem
laufenden Nachlauf kommt es auf dessen Restzeit an.

## Voraussetzungen

Es gelten die Bedingungen für den [regulären M400-Weg](reloc_drain_progress.md)
und die [Timerdienste](reloc_timer.md#compa-für-laufende-e-bedienung).
Leere Queue, ein offener Rückschritt nach Vorhaltfreigabe,
Advance aktiv, DIR vorwärts, keine weitere E-Buchung.
E läuft mit I = 36 bis 40. Kein zusätzliches Stück in
cooldownRemaining, intakte Freigaben, kein Fehler oder
Schutzablauf, keine fremde Übernahme. Beim neuen Start war
OCIE0A aus. Eine noch aktive Freigabe wird getrennt behandelt.

Der betrachtete Widerruf entsteht durch eine neue reguläre
Z-Berechnung in Processing mit aktivem Profil und Veröffentlichung
über 0xf0d8 bis 0xf120. Interrupts sind vor dem geschützten
Schreiben regulär offen und der gesicherte Zustand wird
wiederhergestellt. Flacher Ersatzweg und Interpolation werden
einbezogen. Pause, Direktfahrt, explizite Rücknahme von außen,
Abbruch und verschachtelte Warteaufrufe gehören nicht dazu.

## Wie früh kann der Vordergrund die nächste Sperre erreichen?

Zeitnull ist 0x18378 in drain. Der Saldo ist −1, draining
gesetzt und OCIE0A eingeschaltet. Am Ende der Berechnung stehen
noch zwei POP und RET ab 0xf14e vor der Rückkehr in den Dienst.
Erst danach kann die nächste Warteprüfung bei 0x114a8 die
Sperre bei 0x114ce auslösen. Der [Prüfer](reloc_lower_dir.py)
bestimmt für jeden Abschnitt einen kürzesten Weg auf beiden
Bildern. Die Rümpfe weiterer Aufrufe kosten in der Untergrenze
null. CALL und RET zählen nur vier Takte. Für Verzweigungen
und Skip zählt je ein Takt.

| Abschnitt bis zur nächsten Grenze | Mindestens CPU-Takte |
|---|---:|
| 0x18378 bis einschließlich RET | 11 |
| 0x11512 bis einschließlich CALL des periodischen Diensts | 24 |
| Dienst bis einschließlich CALL der Z-Berechnung | 73 |
| Berechnung bis vor das Laden bei 0xf074 | 73 |
| Bis vor Wiederherstellung des Status bei 0xf120 | 58 |
| Bis vor POP bei 0xf14e | 40 |
| **Summe** | **279** |

## Wann muss COMPA die Richtung wählen?

Bei neu aktivierter COMPA beginnt die Rechnung für den Timer
bereits vor Zeitnull mit der Probe von TCNT0 bei 0x182a8.
Abstand null oder eins belässt den natürlichen Vergleich.
Größere Abstände führen bei verbrauchter Wartezeit zu einem
neuen Ziel zwei Zählerschritte voraus. Die Programmierung
einschließlich Löschen des alten Flags ist vor der frühesten
Gleichheit nach 65 CPU-Takten abgeschlossen. Bei allen 65.536
Kombinationen von Zähler und altem Ziel genügen einschließlich
des Zählerschritts zur Flagbildung höchstens 3 × 64 = 192
CPU-Takte ab der Probe. Spätestens 192 Takte nach Zeitnull
liegt daher entweder schon eine Auswahl vor oder das Flag steht an.

Auch ein noch laufender Nachlauf mit bereits anstehendem Flag
oder höchstens 256 Takten bis zum Flag ab Zeitnull erfüllt die
folgende hinreichende Bedingung. Bei 0xf14e ist COMPA bereits
ausgewählt oder seit mindestens 23 Takten fällig. Die POP
bei 0xf14e und 0xf150 sind offen. Selbst eine durch RETI
vorgegebene erste Fortsetzung lässt die nächste Auswahl vor
der Rückkehr zu. Unter den sieben aktiven Quellen geht allein
Timer1 vor. Dessen regulärer Eingang maskiert sich bei 0x2bffe
und öffnet bei 0x2c018 mit SEI und drei NOP. Nach dem ersten
NOP erhält die anstehende COMPA Vorrang. Der Prüfer verfolgt
beide Fälle von stepperWait bis zu dieser Öffnung. Die
frühen Ausgänge wegen Störung sind ausgeschlossen.

Im COMPA-Dienst erreicht der Saldo −1 bei vorwärts gerichteter
Achse den Test von draining bei 0x2b33e. Der gesetzte Wert
erlaubt die Rückrichtung bei 0x2b366. Der Vordergrund kann
dazwischen keinen Widerruf ausführen. Die nächste Warteprüfung
kann noch vor dem Puls liegen, aber die Richtung stimmt dann
schon. Bei unveränderten Freigaben gibt COMPA den Puls trotz
eines späteren Widerrufs aus.

## Welche Hostabläufe bleiben relevant?

Die [1.920 Funktionstests](reloc_lower_resume.md) setzen die
Reihenfolge der Dienste ein. Von 960 Varianten mit erstem
Widerruf vor DIR entfallen unter diesen Voraussetzungen
folgende Reihenfolgen.

* 480 beginnen mit abgeschaltetem Vergleich. Schon der erste
  Widerruf kommt dafür zu spät.
* Weitere 240 beginnen mit aktivem Nachlauf und verlangen zwei
  Widerrufe vor DIR. Nach der ersten Ablehnung maskiert COMPA
  den Vergleich. Der zweite Versuch startet neu und kann
  nicht noch einmal vor DIR widerrufen werden.
* 240 verlangen nur einen Widerruf bei aktivem Nachlauf. Die
  Rechnung entscheidet diese Gruppe nicht vollständig. Die drei
  alten OCR-Vorgaben sind hier keine unabhängigen Zeitlagen.

Nach einem Puls mit I = 36 bis 40 liegt das Flag spätestens
(I + 2) × 64, also nach höchstens 2.688 Takten ab der Probe
bei 0x2b2f8. Sind bis 0x18378 schon 2.432 Takte seit dieser
Probe vergangen, genügen die verbleibenden 256. Bei jüngerer
Probe muss der tatsächliche Rest mit der Dauer des gewählten
Z-Pfads und dem Vordergrund bis zur nächsten Sperre verglichen
werden. Die 256 sind eine hinreichende Grenze. Ein größerer
Rest belegt noch keinen erreichbaren Widerruf. Die
[allgemeine Restzeit](reloc_drain_bound.md) bleibt konservativ.

## Wiederholung

Wie bei der [Z-Berechnung](reloc_lower_tick.md), mit den
vier Originalarchiven und dem Quellstand 64cd6eef.

    python3 -B parallel/a/reloc_lower_dir.py "$FW" "$OBJDUMP" 3006.zip 1442.zip 3007.zip 1443.zip

Je Bild 113 Adressen im regulären Timer1-Eingang bis zur
Öffnung und 49 im COMPA-Eingang bis zur Saldoprüfung.
20 veränderte Stellen auf beiden Bildern zusammen verworfen.
