# X44 · Abschalten der Extrudermotoren

Der [Prüfer](fgwait_motors.py) deckt im [gemeinsamen RX-Modell](verification.md)
sechs weitere Paare des Arduino-Bildes #2995 ab. Die Zahlen gelten jeweils
für das breite Modell und die fortgesetzte Fahrt mit sofort möglichem COMPA.

| TX bis | Z-Schwelle | Zuvor offene Paar-Phasen dieser sechs Paare | Danach |
|---:|---|---:|---:|
| 84 | beliebig | 40.966 | 0 |
| 84 | ab 15 | 40.938 | 0 |
| 74 | beliebig | 40.926 | 0 |
| 74 | ab 15 | 40.898 | 0 |

Die vier Wartepaare beginnen bei `0xec24` mit `0xa70e` oder `0xa710` und
bei `0xec26` mit `0xa70c` oder `0xa70e`. Die beiden übrigen Paare sind
`0x28454 × 0xa70e` und `0x31464 × 0xa710`. Vor der CLI bei `0xa710`
bleiben PUSH und IN mit eigenen Auswahlen erhalten. Es gibt genau drei
Aufrufer. Ihre Voraussetzungen werden getrennt geprüft.

## Alle Motoren abschalten

Der Sprung bei `0x7ece` setzt voraus, dass die beiden vorangehenden
Motorfreigaben erfolgreich waren. Andernfalls wäre auch der letzte
Test negativ. Die Interrupts können den Terminalstatus nur auf 1 oder 2
setzen, beides sperrt die Freigabe. Damit wurden beide 32-Bit-Werte der
Z-Korrektur bei `0x7d98…0x7db4` unter Interruptsperre auf null gesetzt.

Auf allen Wegen bis zum Sprung kann der Vordergrund das Ziel nur nochmals
löschen. Die drei möglichen Schreibwege des Timer1 zur ausgeführten
Korrektur prüfen vorher eine Differenz ungleich null. Jeder einzelne
wird nach Freigabe seines Testzweigs im Kontrolllauf wieder erreichbar.
Damit bleiben Ziel und Ist auch bei belegter Queue gleich.

- Von `0xec26` bleibt der [Weg über die Queueprüfung](../solo_tx_cmp_wait.md)
  mit höchstens 522 Takten. Die Prüfung umfasst die Warteverzweigung vor
  dem ersten Lesen der Queuegröße.
- Bei `0x31464` braucht die Rückkehr über den Aufwärmeintrag höchstens
  290 Takte. Für `0x28454` sind selbst bei Einbeziehung aller sieben
  syntaktischen Aufrufkontexte 414 ausreichend. Der einzige Weg über
  SEI bei `0x2d1ac` hat eine weitere Auswahl und gehört zu den bereits
  geprüften längeren Folgen.
- Der Abbruch der Pause bei `0x7eae` löscht das Beobachtungsbyte und
  die Pausenphase. Interrupts können die Phase anschließend nur auf
  1 oder 2 setzen. Daher entfällt bei `0x16ae4` die lange Buchung der
  verworfenen E-Schritte. Die CLI kostet einschließlich des ersten
  Befehls nach der SREG-Wiederherstellung höchstens 191 statt 214 Takte.

## Beide Scans

Die Aufrufe bei `0x24c4e` und `0x25742` verlangen einen erfolgreichen
Abschluss von `waitForMotion(AllOutputs, Cancel)`. Das Ergebnis stammt
aus der letzten erfolgreichen Prüfung der Queue, der Direktfahrt und
des E-Abbaus. Eine frühere Warteiteration darf Befehle bearbeiten.
Die erfolgreiche Iteration setzt den Vorhalt auf null und liefert nur
bei ausstehender Schrittzahl null Erfolg.

[Die Prüfung des Stillstands](fgwait.py) erhält bei leerer gültiger
Queue ohne aktiven Eintrag und ohne Direktfahrt diese drei Zustände
gegen alle acht Interrupts. Jede der drei gelösten Bedingungen lässt
die Freigabe bei `0x313c0` wieder zu. Der Timer1 erreicht bei Vorhalt
null auch die Buchung bei `0xed0a` nicht. COMPA kann noch laufen,
findet aber keine E-Schuld vor. Die [bestehende Pfadprüfung](../solo_tx_balance_cut.py)
ergibt höchstens 164 Takte mit zehn Takten Eintritt, also 162 mit
dem [geprüften Eintritt von acht Takten](timer.md). Der erfolgreiche
Sperrweg braucht ab CLI höchstens 183 Takte und schaltet COMPA ab.
Auf dem Ablehnungsweg liegen alle sieben Auswahlen innerhalb von
61 eigenen Takten. Für ihn bleibt die volle COMPA-Zeit erhalten.

[Die Scanprüfung](fgwait_scan.py) verfolgt die Heizbettphase über die
Sprungtabelle und die Sperre gegen erneuten Aufruf. Phase eins setzt
zuvor die Kompensation aus. Die einzige Aktivierung verlangt eine freie
Scanphase. Während der Wartezeit verschiebt die Firmware einen Abbruch
bis zur Rückkehr aus dem Scan. Beim Z-Offset-Scan muss die erfolgreiche
Route das Bettprofil neu geladen und damit die Kompensation ausgesetzt
haben. Die elektrische Endlage darf sich weiterhin ändern.

Die leere Queue schließt beide Rückgabestellen aus. An den beiden
Wartestellen liegt die Queueprüfung noch voraus. Bei ausgeschalteter
Kompensation entfällt jedoch die Prüfung der Z-Schwelle. Der erneute
Lauf über den IRQ-Graphen ergibt höchstens 608 Takte ab `0xec26`
mit beiden Ausgängen der Flagtests. Die gemeinsame Folgerechnung kann
bis zu fünf Takte für den Neueintritt abziehen. Zum Ausgleich rechnet
der Prüfer in beiden verkürzten Wartefällen mit fünf Takten Zuschlag.
Bei `0xec24` bleibt der NOP davor erhalten.

## Gegenproben und Geltung

Im Verzeichnis `research/task0032-ports` mit der [Prüfumgebung](../solo_auto.md)
und aktiven Assertions ausführen.

```sh
python3 -B joint/fgwait_motors.py "$W/source" "$W/2995.zip"
python3 -B -m unittest joint.fgwait_motors_test
```

Der [Test](fgwait_motors_test.py) öffnet alle 10.196 Phasen je Paar,
reproduziert die vier bisherigen Maskensummen und vergleicht die
Präfixsuche mit allen 210 Reihenfolgen. Ein künstlicher COMPA-Zuschlag
von zwei Takten bleibt in beiden knappen Scanpaaren abgedeckt. Bei
drei zusätzlichen Takten sind alle Phasen wieder offen.

Es gelten die bisherigen Bedingungen für die gültige Queue, die
eindeutigen Schreiber der privaten Objekte, die verknüpften
Vordergrundaufrufe, Stapel, Register und Interruptfolge. Insbesondere
setzt die Prüfung reguläre Initialisierung und unverfälschte indirekte
Zugriffe auf Scanphase, Pausenstatus und Bewegung voraus. Die Aussage
endet an der ersten RX-Lücke. `releaseProof=False`.
