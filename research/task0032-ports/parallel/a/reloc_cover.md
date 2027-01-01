# X44 Solo · Wann decken die E-Flanken die gebuchte Menge?

**Bei 4.952 von 5.052 Buchungen ist die Menge schon zum Buchungszeitpunkt
dauerhaft gedeckt.** Bei den übrigen 100 fehlt ein Schritt. Das sind
die ersten Buchungen der 96 Schichten und die vier Wiederanläufe nach
[zusätzlichem Leerstand](reloc_endings.md). Die Deckung folgt jeweils
nach zwei XY-Flanken und vor der dritten, spätestens 26.157 Takte nach
der Buchung. Bis zur nächsten Buchung bleiben dann mindestens 107.303
Takte. Alle Angaben gelten bei 16 MHz für die [sechs V1-Konturen](reloc_six.md)
auf [f37aed6b, Arduino #3006 und Native #1442](reloc_native_pair.md).

Pro Fahrt sind es 840 positive Grundbuchungen und zwei zusätzliche
ECMP-Schritte. Für die k-te Buchung zählt die letzte Aufwärtsquerung
des Motorstands auf k. Eine spätere Rücknahme unter k würde eine weitere
Aufwärtsquerung erfordern, weil alle Fahrten mit netto 842 enden.
Der [Prüfer](reloc_cover.py) rechnet unabhängig über das Minimum
aller verbleibenden Motorstände nach und vergleicht die Warteliste mit
[dem früheren Verfahren](../../advance/solo_finish.py). Der Saldo
q = gebuchte Menge einschließlich ECMP minus gerichteter Motorstand
bleibt bei allen Buchungen und Pulsanstiegen zwischen −9 und +1.
Das ist eine Aussage über Steuerflanken. Schlupf und Materialfluss
am Austritt gehören zur späteren Geräteprüfung.

| Beobachtung | Grenze in den Aufnahmen, CPU-Takte |
|---|---:|
| Erste Buchung bis zur erneuten Freigabe | höchstens 21.817 |
| Freigabe bis zur fehlenden Flanke | höchstens 5.315 |
| Flag bis Auswahl der COMPA | höchstens 481 |
| Flag bis Ende der COMPA | höchstens 700 |
| Abstand zweier E-Anstiege | mindestens 2.553 |
| HIGH und LOW | 31 und mindestens 2.522 |
| DIR bis zum nächsten E-Anstieg | mindestens 2.763 |
| Letzte fallende E-Flanke bis DIR | mindestens 75.754 |

Grundlage sind 14.146 COMPA-Aufrufe, 7.192 Pulse und 774 DIR-Wechsel.
Die Spaltenextrema können aus verschiedenen Verläufen stammen.

## Wie weit dürfen sich die Zeitlagen verschieben?

Die [zusätzliche native Beobachtung](reloc_arms.md) liest den Zustand
am TIMSK0-Schreibbefehl. In allen 100 Fällen gilt dort p = 2, h = 1,
DIR rückwärts oder unbekannt, Restwort null. Der erste Dienst stellt
DIR vorwärts ein, der zweite liefert den fehlenden Schritt. Mit dem
[regulären Dienstpreis](reloc_timer.md) R = 3.963 + 262 + 9 = 4.234
und [dem alten oder frisch gesetzten Vergleich](reloc_ewait.md)
genügen ab Freigabe (3 × 64 + R) + (42 × 64 + R) + 1 = **11.349**
Takte. Der erste Term deckt zwei Timerticks und die Flagbildung, der
zweite 40 Ticks für DIR einschließlich der beiden Randticks.

Selbst ab RETI des freigebenden Timer1 bis zu seinem nächsten Flag
bleiben mindestens **12.454 Takte**. Bei gleicher Eingangslage und
gleichem Folgetermin darf der restliche Dienst deshalb um die volle
genannte Frist ab RETI veranschlagt werden. Mindestens 1.105 Takte
bleiben übrig. Eine bereits abgeschlossene DIR-Wahl verkürzt den Rest.
Dafür müssen die gültige Uhr, die Frist jeder COMPA und ein durchgehend
ausführbarer Auftrag bis zum ersten Vorwärtspuls erhalten bleiben.
Unter diesen Voraussetzungen ist die erste Deckung auch bei anderer
Interruptbelegung in diesem Fenster vor dem nächsten Timer1 gesichert.

Die dauerhafte Deckung hängt zusätzlich von späteren Rücknahmen ab.
Der Weg bis zur Freigabe und die spätere Folge stammen aus den jeweiligen
Fahrten. Die 26.157 Takte gelten daher nicht allgemein bei verändertem
Nachschub oder Vorhalt. Ein zurückgehaltener einzelner Gegenschritt
kann ohne neue Anforderung oder Entleerung unbefristet warten.

## Letzter Puls vor der Positionsabfrage

Beim letzten Anstieg von Y hat N229 M400 in allen sechs Fahrten
bereits begonnen. Die letzte Entnahme folgt nach 602 Takten mit
Motorstand 843, p = −1 und h = 0. Der letzte E-Rückpuls folgt
953 bis 957 Takte nach Y. Die letzte leere COMPA endet spätestens
nach 3.599 Takten. Beim Aufruf von N230 M114 stehen die Motoren
jeweils bei X/Y/Z/E = 5.054/194/2.560/842.

N230 beginnt 13.660 bis 38.922 Takte nach Y, spätestens also nach
2,433 ms. Das Maximum liegt bei `steady`. Die frühere Grenze
von [1,066 ms für #3000](../../advance/solo_finish.md) ist für
das neue Bild nicht übertragbar. Die Aufnahmen enthalten die
Befehlsaufrufe und den E-Nachlauf. Der genaue Rückkehrzeitpunkt
aus der Wartefunktion wurde hier nicht beobachtet.

## Wiederholung

Nach [Bildabgleich](reloc_bound.py) und [Freigabeprüfung](reloc_arms_check.py)
ab `research/task0032-ports` mit aktiven Assertions. `PILOT_RAW` enthält
das gebundene Aufnahmemanifest und die sechs Hauptspuren. `NATIVE_RAW`
enthält die drei Ordner mit je zwei nativen Profilen, deren Manifesten
und den zusätzlichen `.arms`-Dateien. Die Hauptspuren müssen bytegleich
sein. Rohdaten bleiben außerhalb von Git.

```sh
export PYTHONPATH="$PWD/parallel/a:$PWD${PYTHONPATH:+:$PYTHONPATH}"
python3 -B parallel/a/reloc_cover.py "$PILOT_RAW" --native "$NATIVE_RAW" --reference
```

SHA-256 der sechs Ergebniszeilen mit LF
`7e403033f654f4566b653cddba543399369e9e03716ad05a6275523ec4fec89a`.
