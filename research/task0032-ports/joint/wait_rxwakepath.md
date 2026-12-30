# X44 · Timer1 beim Wecken des ersten Extruders

**Die erste Weckanforderung braucht höchstens 770 eigene CPU-Takte
bis RETI. Ein erneuter Versuch vor Ablauf der Wartezeit braucht
höchstens 766.** Ist der vordere Eintrag gesperrt, genügen 595.
Jeder dieser Wege gibt den Eintrag wieder frei und fordert TOP 2.000
an. Die spätere erfolgreiche Aktivierung hat einen anderen Pfad.

Der [Prüfer](wait_rxwakepath.py) berechnet die Kosten für Arduino
#2995 ab der Timer1-Auswahl. Er setzt die Eingangsbedingungen voraus.
Die Zeit bis zur Auswahl und die eingeschobenen Interrupts sind
gesondert hinzuzurechnen.

## Welche Wege erfasst sind

Es gelten die [regulären Interruptbedingungen](wait_rxwarm.md)
mit ausgeglichener Z-Korrektur, betriebsbereiten XYZ-Treibern,
E-Salden und Vorhalt null, COMPA aus und `stepperWait` null. Keine
Störung, Pause, Bremsung, Verwerfung oder Direktfahrt. Die Queue
enthält einen vorderen regulären Bewegungseintrag ohne Steueraufgabe.
Der aktive Zeiger ist beim Eintritt null. Es gibt keinen weiteren
Schreiber auf die geprüften Weckdaten und den vorderen Eintrag.

* **Gesperrt** (`blocked`). Bit 7 in den Flags führt bei `0x31422`
  direkt zur Rückgabe. Die Weckdaten werden nicht benötigt.
* **Erste Anforderung** (`wake`). N15 ist ungesperrt. Die
  Bewegungsbits X und E sind gesetzt, Y und Z aus. Der gewählte
  Extruder hat ID null. Mit dem angeforderten Kanalwert `0x09` und
  `awake_ = ready_ = 0x07` ist nur E0 neu. Bei `0x30d0e` wird der
  Ausgang gesetzt. Danach werden der Zeitstempel und `awake_ = 0x0f`
  eingetragen. `ready_` bleibt `0x07`.
* **Wiederholung** (`retry`). Wie zuvor, aber `awake_ = 0x0f`,
  `ready_ = 0x07`. Bei der Zeitprobe ab `0x8b58` beträgt die
  Differenz zum gespeicherten Wert modulo 2³² weniger als 27.
  Daher überspringt `0x30d68` den Schreibzugriff bei `0x30d6a`.
  Der ursprüngliche Zeitstempel bleibt erhalten.

Alle drei Graphen müssen `0x313ca`, `0x31426`, `0x3142e` und
`0xe8f8` durchlaufen. Die aktive Adresse wird wieder null und
kein Eintrag scheidet aus. Die Kontrollrechnungen starten an allen
40 Ringpositionen und schließen einen Überlauf des Millisekundenzählers
ein. Bei einer Differenz von 27 führt der ungesperrte Wiederholungsfall
zur Freigabe und erreicht `0x31480`. Die Berechnung seiner weiteren
Laufzeit gehört nicht zu diesem Nachweis.

## Verknüpfte Zeitgrenzen

Alle Angaben enthalten acht Takte für Eintritt und Vektorsprung.
Bei Leseproben gilt der Beginn des ersten Bytezugriffs. Beim
Schreiben von OCR1A zählt der Abschluss des Low-Byte-Zugriffs.

| Ab Auswahl | Gesperrt | Erste Anforderung | Wiederholung |
|---|---:|---:|---:|
| Knoten mit Aufrufkontext | 360 | 460 | 459 |
| Vorläufiger TOP 61.000 geschrieben | 163 | 163 | 163 |
| Millisekundenprobe bei `0x8b58` | entfällt | 562 | 546 |
| Letzte garantierte Öffnung | 325 | 629 | 625 |
| TCNT1-Probe bei `0xe8fa` | 489 | 664 | 660 |
| OCR1A geschrieben bei `0xe912` | 503 | 678 | 674 |
| Bis einschließlich RETI | 595 | 770 | 766 |
| Garantierte Öffnungen | 10 | 59 | 59 |
| Höchstens mögliche Öffnungen | 10 | 60 | 60 |

Ab der letzten Öffnung bei `0x3147c` bleiben im Weckpfad
höchstens 141 eigene Takte bis RETI. Bei gesperrtem Eintrag
sind es ab `0xec26` höchstens 270. Die kurze Programmierung kann den
angeforderten TOP anheben, wenn die Zählerprobe plus 160 über
2.000 liegt. Für die tatsächliche nächste Periode sind zusätzlich
das auslösende Flag, die Wartezeit bis zur Auswahl, die eingeschobenen
Dienste und ein mögliches schon anhängiges Flag zu prüfen.

## Unterbrechbare Stellen

Nach `SEI` wird die unmittelbar folgende Grenze ausgelassen.
Beim inneren Aufruf sichert `0x8b54` das bereits gesperrte I-Bit
in r18. `0x8b68` öffnet daher keine weitere Stelle. Der äußere
Aufruf sichert bei `0x30cb0` dagegen I = 1 in r17. Der Prüfer
verlangt, dass der zugehörige Lesezugriff vor jeder Wiederherstellung
liegt und das Register dazwischen unverändert bleibt. Er berücksichtigt
auch Schreibzugriffe auf Registerpaare. Für die Obergrenze zählt
`0x30cc0` direkt nach der Wiederherstellung mit. Für die garantierten
Öffnungen wird diese Stelle ausgelassen. Die Unterbrecher müssen
die vereinbarten Register und den Stack wiederherstellen.

Die [Kurvenrechnung](wait_rxwarm.py) ergibt die folgenden oberen
Grenzen für null bis sechs verdrängte Auswahlen. `old` und `fresh`
messen bis zur Auswahl, `ret` bis zur Rückkehr.

| Eigene Takte | 0 | 1 | 2 | 3 | 4 | 5 | 6 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Alle drei, `old` und `fresh` | 170 | 171 | 172 | 233 | 234 | 321 | 322 |
| Gesperrt, `ret` | 270 | 271 | 272 | 273 | 274 | 361 | 362 |
| Weckanforderung oder Wiederholung, `ret` | 141 | 143 | 148 | 150 | 151 | 153 | 154 |

## Wiederholung

```sh
python3 -B -m unittest joint.wait_rxwakepath_test
python3 -B joint/wait_rxwakepath.py "$W/source" "$W/2995.zip" "$W/Csrc" | sha256sum
```

SHA-256 der Ergebniszeile samt LF
`9c9c33a7966e4a333ac6a8b33140caa7dfb583d30debfe3e818bcbd51374bb1a`.

Die [Tests](wait_rxwakepath_test.py) prüfen die Statuswiederherstellung,
veränderte Register, Auswahlgrenzen und einen unerlaubten Weg an
der Zählerprobe vorbei. Keine Hardwarefreigabe.
