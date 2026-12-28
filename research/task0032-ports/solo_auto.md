# Task0032 · Automatische Prüfung der ersten RX-Folge auf X44

[Der gemeinsame Lauf](solo_auto_run.py) prüft zwölf Modelle. Für jede noch
offene Kombination aus alter Timer1-Rückkehrstelle und unterbrochenem
Vordergrund verfolgt er die relevanten Timerphasen. Die Rechnung endet
an der ersten Empfangslücke. Eine fehlende obere Schranke ist kein
beobachteter Byteverlust. Ein bestandener Fall sagt nichts über einen
neuen Firmwarestand mit anderen Voraussetzungen aus.

## Wiederholen

Benötigt werden Python 3.12 mit NetworkX 3.4.2, Git, für den
[Kalibrierungstest](solo_auto_zlimit.md) auch ein C++11-Compiler sowie
zwei saubere Quellstände und das ursprüngliche Arduino-Archiv #2995.
Die folgenden Befehle beginnen im Verzeichnis dieses Dokuments.
Die Archive und Ausgaben liegen außerhalb des Repositories.

```sh
set -eu
W=/absoluter/pfad/zum/arbeitsverzeichnis
git worktree add --detach "$W/source" 1b16d0320fe91624862b47eaf07987b5c74c0f00
git worktree add --detach "$W/observer" 0e71ea8a15103c89ce9c47b9260db9541e0947a2
python3 -B solo_auto_run.py "$W/source" "$W/observer" "$W/2995.zip" "$W/cache" \
    --jobs 4 --verify --report "$W/pruefung.json"
python3 -B solo_auto_run.py "$W/source" "$W/observer" "$W/2995.zip" "$W/cache" \
    --jobs 4 --report "$W/wiederholung.json"
```

Der erste Aufruf erzeugt fehlende Zwischenstände. `--refresh` erzwingt
eine vollständige Neuberechnung. `--verify` ergänzt die unabhängigen
Vergleiche und den EEPROM-Test. Ein vorhandener Zwischenstand bleibt
dabei verwendbar. Für eine vollständige Gegenprüfung beide Optionen
kombinieren. `--jobs 1` rechnet ohne Prozesspool. Der Bericht wird erst
nach erfolgreicher Prüfung ersetzt. Nach einem Fehler bleibt eine
eventuelle frühere Datei auf ihrem **alten** Stand.

Optional prüft `--candidate "$W/2997.zip"` die Übertragung der
statischen Tabelle. Die [Eingabeprüfung](solo_auto_build.md) untersucht
alle 210 gelesenen Archiveinträge. Bei einer geänderten Datumsziffer
ist die zusätzliche [Prüfung des konkreten Bilds](solo_auto_transfer.md)
erforderlich. Andere Änderungen stoppen die Übertragung. Die Auswertung
der verschobenen Sprungziele hilft bei der Eingrenzung der Änderungen.
Sie gibt keine geänderte Funktion frei. Der Lauf überträgt weder einen
Druckverlauf noch eine Hardwarefreigabe. Die Prüfungen für Native,
Speicher, P0 und die übrigen Aufgaben behalten ihre eigenen Eingaben.

Für eine vorhandene rohe M205-Antwort kann `--m205 "$W/m205.txt"`
die Z-Bedingung prüfen. Der Bericht enthält beide Varianten auch dann,
wenn keine Messdaten vorliegen. Niemand muss dazu einen Drucker anschließen.

## Was für den nächsten Durchgang erhalten bleibt

[Der erste Zwischenstand](solo_auto_cache.py) bindet Commit-IDs,
Archiv, Skripte und Laufzeitversionen an die offenen Phasenmasken,
Taktgrenzen und Pfadprofile. Er enthält alle zwölf Fälle. Zwei
unabhängige vollständige Läufe ergaben für 5.804.129 unkomprimierte
Bytes denselben SHA-256-Wert
`3d1f0507c3aadaca6e7280d0d6b61e92e28348f55d2e678eca5a3a069a013693`.
Die komprimierte Datei belegt 55.177 Bytes.

[Der zweite Zwischenstand](solo_auto_audit.py) speichert die Änderungen
der Masken durch die [Reset-Trennung](solo_auto_uart.md) und den
[Timer1-Wiedereintritt](solo_auto_reentry.md). Zwei Berechnungen
ergaben für 455.037 Bytes
`f3f6d02bfea0a3b6d4a9f52a048e292ac99d9f19ee3ffabdc656fd3e7420354f`.
Jeder gelöschte Phasenwert muss zuvor offen gewesen sein. Ein geändertes
Bit, eine abgeschnittene Datei oder eine falsche Prüfsumme stoppt die
Wiederverwendung. Die Erzeugung kann keine neue Prüfsumme freigeben.
Ein leeres Arbeitsverzeichnis braucht wieder den ersten Lauf.

Die [Pfadtrennung](solo_auto_paths.py) behält bei 87 von 319 teuren
Vordergrundstellen mehrere Zeitverläufe, höchstens sechs je Stelle.
Wenn die eingestellte Breite überschritten wird, bildet sie wieder das
Maximum je Spalte. Die Betrachtung aller Alternativen allein schloss
nach den vorangegangenen Spezialprüfungen kein weiteres Paar.

## Zwei Zeitgrenzen pro Paar

Zeit null ist die Auswahl von TX. A bezeichnet die früheste Auswahl
von Timer0 COMPA, T die früheste Auswahl des nächsten Timer1 nach dem
alten RETI. Ein bereits gesetztes Flag zählt mit. Der Prüfer betrachtet
die 10.196 gemeinsamen Phasen der [bisherigen Rechnung](solo_tx_combined.md).
Er behält alle dort genannten Bedingungen zu regulären Aufrufen, E,
ADC, Speicher und gesperrten Interrupts bei. Für den endgültigen Reset
und andere Fehlereintritte fehlt weiterhin der eigene Zeitnachweis.

[Die Rechnung](solo_auto_frontier.py) merkt sich die erste Auswahl,
an der der neue Timer1 Zeit verbraucht. Sie erhält diesen Index auch
bei Abläufen, deren übrige Zeitgrenzen von einem anderen Weg übertroffen
werden. Trifft eine zu späte RX-Auswahl nach A bei spätestens `a` und
einem neuen Timer1 bei spätestens `t` auf, bleibt dieser Modellweg für
`A ≤ a` und `T ≤ t` offen. War einer der Dienste bis dahin entbehrlich,
bleibt seine Koordinate im gesamten Bereich bis 2.531 offen. Die letzte
erfolgreiche RX-Auswahl liegt wegen ihrer 82 eigenen Takte vor 2.478.

Die Vereinigung dieser Rechtecke über alle Wege und offenen Phasen
ergibt eine Treppe. Ihre Gegenseite liefert die kleinsten hinreichenden
Kombinationen im verwendeten Modell. Die Prüfung umfasst die strikte
Lesefrist `Auswahl + 33 < (n + 2) × 640` nach n bisherigen RX-Diensten
und das Ende vor Takt 2.560. Die unabhängige Kontrolle vergleicht für
jede Zeitfolge und COMPB-Lage die Masken der 210 Reihenfolgen mit der
Berechnung über verzweigte Präfixe. Das sind die Permutationen von
COMPA, COMPB, Überlauf und vier RX-Diensten.

Im Bericht hat `timerBounds.byPair` die Spalten Timer1-Adresse,
Vordergrundadresse, offene Phasen und hinreichende Paare aus A und T.
Eine leere Liste bedeutet, dass diese zwei zusätzlichen Annahmen im
Modell nicht genügen. `rows` zählt für jede A-Grenze die Paare ohne
weitere Bedingung, die mit einer T-Grenze, die verbleibenden Paare
und die größte verwendete T-Grenze. `allSufficient` gilt für alle Paare
gemeinsam. Die drei unterschiedlichen COMPA-Vorgaben starten jeweils
mit ihren eigenen früheren Prüfungen und daher verschiedenen Masken.

## Welche Verkürzung einen Unterschied machen würde

[Die Sensitivitätsrechnung](solo_auto_cost.py) verkürzt probeweise
jede betrachtete Rückkehr des alten Timer1 um denselben Betrag.
`minimumCut` nennt die erste ausreichende Verkürzung bis 100 Takte.
`null` bedeutet, dass 100 Takte im Versuch nicht genügen. Die Rechnung
verwendet die ursprünglichen Eintrittsprofile als Vergleichsbasis.
Ein hypothetischer Abzug verändert weder Firmware noch Restmenge.

Vor der Aufteilung der Resetwege blieben 380 Paare offen. Für 1, 5,
10, 25, 50 und 100 Takte weniger waren es rechnerisch 3, 14, 26, 47,
89 und 168 Paare weniger. Für jede der sieben Proben einschließlich
null Takte vergleicht `--verify` alle Einzelmasken mit dem bisherigen
Prüfer. Bei einem tatsächlich geänderten Rückweg sind der neue Code
und alle davon berührten Bedingungen erneut zu prüfen.
