# X44 · Welche Z-Uhr nach dem letzten X-Schritt zur Wartefolge passt

**Die drei [kurzen E-Fälle](wait_release.md) können nach dem hier
geprüften stehenden X-Ende die vorbereitete Z-Uhr nicht erreichen.**
Ohne eine weitere Z-Flanke ist die Gutschrift zu hoch. Mit einer
weiteren Flanke müsste die Z-Korrektur schon beim Vergleich 16
erneut einen Schritt ausgeben. Der [vorbereitete Zeitverlauf](wait_prior.md)
braucht dagegen einen pulsfreien Vergleich 16 mit 48.016 Takten
und erst beim Vergleich 17 den Z-Puls.

Dieser Ausschluss betrifft die gemeinsame Vorgeschichte. Die
vorbereiteten UART-Ausführungen bleiben reproduzierbar.

## Voraussetzungen

* Die [letzte X-Periode](wait_forward.md) gehört zu einer regulären
  X-Fahrt mit mindestens zwei X-Schritten, primärem X-Anker, intakter
  Zeitbasis und Energie null am Ende. Die letzte Energiedifferenz
  ist höchstens 457.140. Der stehende Abschluss gibt 1.000 zurück.
  Bis zum betrachteten Warteeinstieg gibt es keine neue Bewegung.
  Die Bewegung wird regulär fortgesetzt, Restzeiten bleiben erhalten.
  Kein vorzeitiges Ende, Abbruch, Wechsel des Besitzers oder Fehlerweg.
* Am TCNT1-Anker der vorletzten X-Flanke ist die Summe aus der
  **gespeicherten vorzeichenbehafteten** Z-Zeitbasis B und der
  Ankerprobe nichtnegativ. Das folgt z. B. aus regulärer vollständiger
  Gutschrift seit der letzten gespeicherten Z-Flanke und kohärenter
  Zählerprobe. Die nach unten auf null begrenzte Alterabfrage allein
  genügt dafür nicht. Auch eine Schuld von höchstens 321 Takten reicht.
* Es gelten die [Bedingungen des Timer1-Besitzers](step_third_z.md)
  für gültige Objekte, Register, Flagbeobachtungen und OCR-Schreibzugriffe.
  Keine verdeckten Treffer, fremden Löschungen, verlorenen Restzeiten
  oder Überläufe der Terminberechnung. Bei übersprungener Gutschrift
  muss der gesamte zugehörige Sollrest erhalten sein. Die Aufrufe
  15 und 16 im [Warteraster](wait_zbound.md) haben keine offene
  Restzeit. Der Korrekturtest bei 16 sieht kein offenes Timer1-Flag.
* Vom vorletzten X-Anker bis zum Z-Test bei 16 sind nur autonome
  Korrekturen als physische Z-Flanken zugelassen. Keine nominelle
  Z-Bewegung, Scan- oder Direktfahrt, kein Einachs-Sonderweg,
  keine Rücksetzung oder fremde Änderung an Motor und Korrektur.
  Z bleibt referenziert mit fester unterer Grenze. Die negative
  Korrektur bei 16 ist beweglich, der Motor bereit. Die belegte Queue
  wartet mit aktivem Ausgleich und einer Schwelle von 320 Schritten.
* Ein festes Ziel −400 bei angewandtem Wert null genügt. Allgemeiner
  sei a die angewandte Korrektur vor der Prüfung bei 16 und q das
  spätere Ziel unmittelbar vor dem Puls bei 17. Es gilt a − q ≥ 322,
  weil der Puls vor dem Warteentscheid eine Einheit abbaut. Alle
  seit dem Anker **von der Korrektur verwendeten** Ziele bis 16
  müssen kleiner als a sein. Hierfür genügt ein Abfall gegenüber
  jedem früher verwendeten Ziel von höchstens 321 Schritten, bei
  a − q = 400 von höchstens 399. Dies ist eine lokale Bedingung.
  Der Rückstand selbst darf bereits vor der letzten X-Periode groß sein.

## Kein Z-Puls seit dem Anker

Der verknüpfte Ablauf verwendet für den vorletzten X-Schritt die
Probe A und gibt D = A + P zurück. Mit Nenner höchstens 676 gilt
P ≥ ⌈32.000.000 / 676⌉ = **47.338** Takte. Der [Prüfer](wait_cadence.py)
verbindet die [Aufteilung des Vergleichs](../solo_booking_scope.md)
mit den Z-Gutschriften.

Für jeden Sollwert D ist die Summe aus gutgeschriebenem Betrag
und verbleibender Wartezeit mindestens D + 1, bis die Z-Uhr bei
16.777.215 sättigt. Ohne neue Flanke bleibt sie dann gesättigt.

* Bei TOP T und freiem Flag zählt der nächste Aufruf T + 1.
  Verbleiben D − T > 0 Takte, übernimmt der reine Zwischenaufruf
  D − T − 1 als neuen Sollwert. Zusammen ergeben sich genau D + 1.
  Bei T ≥ D genügt der gutgeschriebene Betrag allein.
* Bei nach dem Schreiben noch gesetztem Flag bleibt D + 1 als
  Rest. Auch mit übersprungener Gutschrift übernimmt der nächste
  Zwischenaufruf wieder D. Eine zusätzliche Gutschrift erhöht nur
  die Untergrenze. Mehrere solche Aufrufe ändern die Rechnung nicht.

Der letzte X-Schritt erreicht somit mindestens B + A + P Takte.
Das schließt einen Takt Reserve für die inklusive Zählung ein.
Der kurze Rückweg nach der Freigabe programmiert
TOP = max(1.000, TCNT1 + 160). Der Zuschlag besteht aus 128 und
weiteren 32 Takten. Ohne Zwischenaufruf setzt TOP 3.000 deshalb
genau TCNT1 = 2.840 voraus. Auch mit Zwischenaufrufen kommen bis
zum ersten Wartetermin mindestens 1.001 Takte hinzu.

| Erster Wartevergleich | Offene E-Rückschritte | Erforderliche Gutschrift | Minimum bei B + A ≥ 0 | Abstand |
|---|---:|---:|---:|---:|
| 15 | 3 | 45.015 | 48.339 | 3.324 |
| 16 | 2 oder 3 | 48.016 | 48.339 | 323 |

Bei tatsächlich gutgeschriebenem TOP 3.000 am Eintritt sind es
mindestens 50.339. Der Abstand sinkt um jede übernommene alte
Zeitschuld. Die Rechnung setzt keine Reihenfolge von E und UART voraus.

## Mindestens ein Z-Puls seit dem Anker

Betrachte den letzten Korrekturpuls bis unmittelbar vor Vergleich 16.
Ein positiver Puls von a − 1 auf a hätte ein Ziel von mindestens a
benötigt. Damit war die Richtung negativ. Die Firmware schreibt
nach dem Puls das Richtungsbit 128 und als Stufe höchstens 14.
Alle 15 möglichen Zustände liegen zwischen 128 und 142.

Jeder folgende Korrekturversuch sieht bei unverändertem a weiter
einen negativen Rückstand. Die Softwaregrenze kann dabei keine
Rücksetzung veranlassen. Der Motor steht nach dem letzten Puls
bereits dort, wo die Korrektur bei 16 beweglich ist. Ein Versuch
ohne fälligen Puls verändert die Stufe nicht. Das gilt auch bei
kleinem Zwischenrückstand, da die Bremsstufe erst beim Ausgeben
eines Pulses übernommen wird.

Bei 16 ist der Betrag wieder größer als 320. Die Bremsrechnung
für die letzten 15 Schritte entfällt. Bei 48.016 gutgeschriebenen
Takten und der geprüften Probenlage wird der Neustart nach
102.034 Takten nicht erreicht. Selbst jenseits dieser Ruhegrenze
wäre der Puls mit höchstens 51.017 nötigen Takten bereits fällig.
Es genügen hier höchstens (14 + 2) × 3.001 = **48.016**.
Gleichheit lässt den Schritt zu. Der erforderliche pulsfreie
Vergleich 16 scheidet aus.

## Wie viel die genaue Zeitbasis ausmacht

Für eine zusätzliche Aussage seien die beiden Abschlussflags frei,
die Probe bei `0x31008` kleiner als 2.999 und die letzte Probe
bei `0xe83c` kleiner als 2.872. Bei einem Versuch ohne Flanke,
beweglichem großem Rückstand und einem Folgevergleich mit TOP 3.000
muss dann gemäß der [Fristrechnung](wait_deadline.md) B ≤ K − 3.000
gelten. K ist das Intervall der aktiven Stufe. Die Rückgabe
Probenwert + 1 und die Anhebung um 128 bleiben beide unter 3.000.

| Stufe höchstens | K höchstens | Zulässiges B höchstens |
|---|---:|---:|
| 15 ohne neue Flanke | 51.017 | 48.017 |
| 14 nach weiterer negativer Flanke | 48.016 | 45.016 |

Damit scheidet auch B ab 45.017 bei den zusätzlichen Probenbedingungen
aus. Die Gegenprobe mit B = 45.016 und Stufe 14 behält TOP 3.000,
bei B = 45.017 erhält sie 2.999. Bei letzter Probe genau 2.872 kann
schon die Anhebung allein TOP 3.000 herstellen. Andere Zeitbasen,
stärkere Zieländerungen, ein verlorener Zeitrest oder ein früherer
Wechsel des Z-Besitzers sind gesondert zu prüfen.

## Nachprüfung

Mit aktiven Assertions und den [Referenzeingaben](../solo_auto.md#wiederholen)
ab `research/task0032-ports` ausführen.

```sh
python3 -B -m unittest joint.wait_cadence_test
python3 -B joint/wait_cadence.py "$W/source" "$W/2995.zip" "$W/1431.zip" "$W/3000.zip" "$W/1436.zip"
```

Der getrennte Lauf kontrolliert den Quellstand und die verknüpften
Befehle zur Zeitbasis, Folgefrist und Stufenwahl. Er führt je
Programm 16 kurze und 80 lange Vergleichsabschlüsse mit vorbereiteten
Registern sowie 50 vollständige Timer1-Aufrufe ohne Einschübe aus.
Alle 30 Kombinationen aus den 15 Folgestufen und Rückständen von
322 und 400 geben bei B = 48.016 eine negative Z-Flanke aus. Weitere
20 Aufrufe prüfen unter anderem die Sättigung, eine ausgelassene
Gutschrift und die Nachbarwerte der beiden TOP-Grenzen.

Die [Tests](wait_cadence_test.py) prüfen zusätzlich die Aufteilung,
die Grenzwerte und den Zielwechsel. Die vier Programme stimmen
bei 765 ausgeführten Befehlsadressen und in den Berichten überein.
SHA-256 der sortierten JSON-Zeile mit LF ist
`1cd0772d83f95d87e486e99eb0d35af2f726252a9a6319585123e56ea6152e36`.

`conditional=True`, `prepared=True`, `runHistory=False`,
`physicalAcceptance=False`, `releaseProof=False`.
