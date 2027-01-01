# COMPB mit höchstens einer TOV3-Quittierung

**RF2000-X44 auf 1f6acee1 braucht unter der unten genannten
Vorlaufbedingung höchstens 992 CPU-Takte von der Auswahl bis RETI.
Ohne ADC-Veröffentlichung genügen 632.** Bei 16 Timer0-Ticks
bleiben nach COMPA mindestens 17 × 64 + 1 − 48 = 1.041 Takte bis
zum nächsten autonomen Flag. Damit schließen 992 + 2 < 1.041 die
Folge A, B, A an den ersten drei offenen Stellen von Timer1 ohne
erneute E-Freigabe aus. Die vollständige Fristrechnung bleibt separat.

Der [Prüfer](b_once.py) überträgt die Zählung aus
[A, 7543151c46e834291941f5fb9332509438c41246](https://github.com/Nibbels/Repetier-Firmware/blob/7543151c46e834291941f5fb9332509438c41246/research/task0032-ports/parallel/a/reloc_17.md)
auf die [Diagnosearchive](current.py) Arduino #3002 und Native #1438.
Er benutzt die Bildprüfung aus [wrap_current.py](wrap_current.py).
Der spätere Linked-Schritt von #3002 ist fehlgeschlagen. Die Aussagen
gelten für die verknüpften X44-Anweisungen unter den
[Zugriffs- und Timerannahmen](wrap18.md), einschließlich der alleinigen
Zugriffe auf die vier privaten PWM- und Heizvariablen. Keine Freigabe.

## Wege im verknüpften COMPB

Ohne Einschränkung der Timer3-Überläufe und privaten Variablen
liefert der maskierte COMPB-Rumpf höchstens 1.557 Takte. Das erlaubt
höchstens einen neuen Timer3-Umlauf im Rumpf. Ein altes TOV3 kann
noch gesetzt sein. Der so begrenzte Graph mit den vier privaten
Variablen enthält 61.243 Zustände und 66.644 Kanten. Für jede Folge
der überwachten Instruktionen berechnet der Prüfer den längsten Weg
mit den Kosten des tatsächlich genommenen Zweigs. Die weitere
Beschränkung des Heizprobenzustands aus dem CI-Bericht bleibt ungenutzt.

| ADC-Weg | TOV3-Quittungen | Rumpf mit RETI | Mit 10 Eintritt |
|---|---:|---:|---:|
| Keine Übernahme | 0 | 593 | 603 |
| Übernahme, Zähler steigt | 0 | 622 | 632 |
| Veröffentlichung | 0 | 853 | 863 |
| Veröffentlichung | 1 | 982 | 992 |
| Veröffentlichung | 2 | 1.122 | 1.132 |

Jeder Weg prüft ADCSRA bei `0xe016`. Eine Übernahme liest erst
ADCL, dann ADCH, prüft den Zähler bei `0xe036`, erhöht ihn oder
setzt ihn bei Veröffentlichung auf null und startet den Wandler
bei `0xe13e` erneut. Die [Zählerprüfung](../../solo_timer_carry.py)
kontrolliert die Schwelle 32 sowie die Schreibstellen im aktuellen
Bild. Unter sechs aufeinanderfolgenden B kann daher höchstens einer
veröffentlichen. Dies gilt auch mit ausgelassenen Übernahmen.

Vor jeder Veröffentlichung prüft `0xde54` das Überlaufbit. Bei
gesetztem Bit folgt der Aufruf bei `0xde56`. Jeder Eintritt bei
`0xd13e` gehört zu einer mit 1 geschriebenen TIFR3-Löschung bei
`0xd1fa`. Der zweite Aufruf bei `0xde74` ist möglich, der dritte
bei `0xde8a` im Graphen unerreichbar. Die Zeile mit zwei Quittungen
zeigt, warum eine Bedingung für die Vorgeschichte nötig ist.

## Wann die 992 gelten

Timer3 läuft normal mit Teiler 256 und ohne Zählersprünge. Zwischen
zwei Überläufen liegen 65.536 × 256 = 16.777.216 Takte. Ausreichend
ist eine Prüfung mit freiem oder anschließend gelöschtem TOV3 so
kurz vor dem betreffenden B, dass bis zu dessen Ende weniger als
eine Periode vergeht. Das gilt auch für einen bereits laufenden B
am Fensterrand. Eine gleichzeitige Flagsetzung und Löschung wird
hier nicht aufgelöst.

* Bei warmem, aktivem Einzelwandler, höchstens 14 × 128 Takten bis
  zum fertigen Ergebnis und alleiniger Übernahme samt Neustart in
  B gilt 4.032 + 1.567 + 14 × 128 = 7.391 < 8.192. Nach jeder
  Übernahme genügt spätestens der übernächste B. Auch der Beginn
  des Vorlaufs muss abgedeckt sein. Das erste Ergebnis ist bereits
  verfügbar oder die Wandlung läuft spätestens beim ersten B-Flag
  des Vorlaufs beziehungsweise stammt aus dem fristgerechten
  vorigen B. Dann fehlen keine zwei Ergebnisse hintereinander.
  Eine erst bei der ersten verspäteten ADC-Prüfung begonnene
  Wandlung allein würde dafür nicht reichen.
* Bei gültigem Zähler 0 bis 31 ergeben 64 abgeschlossene reguläre B
  mit fristgerechtem OCR0B mindestens 32 Übernahmen und mindestens
  eine Veröffentlichung. Vom damaligen B-Flag bis zum Ende des
  jetzigen fristgerechten B genügen 64 × 4.096 + 4.032 + 1.567 =
  267.743 Takte. Für diese Rechnung genügt die grobe Rumpfgrenze.
  Beim ersten möglichen OCR0B-Fehler betrifft das nur frühere,
  verdrängende B. Für die spätere Überlaufrechnung muss die B-Frist
  bereits feststehen.
* Für den Beginn prüft der Code das Rücksetzen von Timer3 ab
  `0x3608c`, das Löschen bei `0x360ba` und den Start bei `0x360be`.
  Erreicht das erste wirksame B-Flag nach dem Löschen das Modell in
  weniger als 16.509.473 Takten, reicht dieser Anfang auch für die
  ersten 64 fristgerechten Dienste. Die Zeit bis zum ersten Flag
  ist eine Voraussetzung. Ohne gesicherten Beginn oder Vorlauf
  bleibt die Zeile mit zwei Quittungen erhalten.

## Wiederholung

Wie bei [wrap18.py](wrap18.py) ab `research/task0032-ports` mit aktiven
Assertions, Python ab 3.11 und NetworkX 3.4.2. SOURCE zeigt auf
`1f6acee1620b7bbcfa29eea233b76f39011e60a2`.

```sh
python3 -B -m parallel.d.b_once "$SOURCE" 3002.zip 1438.zip
python3 -B -m unittest parallel.d.b_once_test
```

Die [vier Tests](b_once_test.py) prüfen zusammenlaufende Wege,
fehlende und zusätzliche Löschungen, beide strikten Zeitgrenzen
sowie die 64 Dienste für alle zulässigen Anfangszähler.
