# Solo X44 · Erste RX-Folge vor dem nächsten Timer1

**Eine gemeinsame Bedingung deckt alle 511 offenen Paare der fortgesetzten Fahrt ab, auch wenn der alte Timer1 auf die Z-Korrektur wartet und die Heizprüfung synchronisieren muss.** Die erste Timer0-COMPA-Auswahl muss mindestens 1.408 CPU-Takte nach der TX-Auswahl liegen. Für 30 der Paare ist zusätzlich ein Mindestabstand zum nächsten Timer1 erforderlich. Mit freiem TX-Marker reichen 1.398 Takte und zehn Takte weniger beim Timer1. Die Bedingungen beschränken den Nachweis auf einen Teil der möglichen Maschinenzustände.

## Was unverändert gilt

Der [Prüfer](solo_tx_return_window.py) geht auf die [fortgesetzte Fahrt mit regulärem ADC-Vorlauf](solo_tx_dms_tail.md) zurück. Die 10.196 gemeinsamen Phasen beginnen mit COMPB und Überlauf frühestens 1.532 Takte nach Beginn des verschachtelten TX. Das erste Byte endet während TX ohne älteren Rückstand. Die RX-Anforderung muss spätestens bei TX-RETI sichtbar sein. Weitere Byteabschlüsse folgen frühestens nach jeweils 640 Takten. Die Bedingungen an Queue, Heizungen, Timerbesitz, E-Dienst bei I = 36 und die [geschützte Belegungsprüfung](solo_tx_occupied.md) gelten weiter. Ein zweiter autonomer E-Dienst im Fenster und ein Neustart aus dem Vordergrund bleiben wie bisher ausgeschlossen. Der Prüfer behält die Wiederholungen für E und Z bei.

Die [zwölf Ursprünge](solo_tx_dispatch_arm.md) erlauben vor den benötigten Auswahlen keine Neuprogrammierung von E durch Timer1. Ein gültiger aktiver Vergleich mit freiem OCF0A und einem Abstand OCR0A − TCNT0 von mindestens 22 Timer-Ticks modulo 256 genügt für beide TX-Preise. Der minimale Abstand zum Flag beträgt dann 22 × 64 + 1 = 1.409 CPU-Takte. Alternativ genügt bei erhaltenem Ziel ein Puls-RETI höchstens 913 Takte vor TX oder ein DIR-RETI höchstens 1.169 Takte davor. Mit freiem Marker erhöhen sich beide Zeiten um zehn Takte.

## Wo das Timer1-Fenster gebraucht wird

Der erste Durchgang lässt den nächsten Timer1 nach den bisherigen Regeln zu. 481 von 511 Paaren beziehungsweise 430 von 460 bei freiem Marker sind damit abgedeckt. Nur die folgenden 30 erfordern die zusätzliche Rechnung. H ist der früheste zugelassene Auswahlzeitpunkt des neuen Timer1, vom Beginn des eingeschachtelten TX an. Sofern der alte Timer1 mindestens sieben Auswahlen vor RETI erreicht, gilt schon die ursprüngliche Rechnung. Die zusätzliche Bedingung betrifft ausschließlich eine frühere Rückkehr.

| Timer1 nach TX | Paare | Eigene Takte bis zum frühen RETI höchstens | H bei TX bis 84 | H bei TX bis 74 |
|---|---:|---:|---:|---:|
| 0xe7f6 | 4 | 507 | 1.196 | 1.186 |
| 0xe802 | 2 | 501 | 1.190 | 1.180 |
| 0xec26 | 14 | 635 | 1.408 | 1.398 |
| 0x28454 | 10 | 552 | 1.325 | 1.315 |

Alle Zeiten in CPU-Takten. Für die früheren Rückwege ist die Menge der möglichen Anzahlen von Auswahlen vor RETI jeweils genau {0}. Der [Kontrollflussprüfer](solo_tx_return_top.py) findet neun TX-Kontexte an diesen vier Adressen. Jeder beginnt mit CLI. Sieben Kontexte haben einen passenden Weg zu RETI. Dort ist bis zur Rückkehr kein weiterer Zustand mit gesetztem I-Bit möglich. Die übrigen beiden Kontexte bei 0x28454 haben diesen frühen Rückweg nicht.

## Warum höchstens drei RX-Auswahlen genügen

Solange die erste Empfangsfolge noch läuft, liegt am Ende des vorigen Dienstes mindestens eine RX-Anforderung vor. Sonst endet die betrachtete Folge bereits dort. Ein weiterer TX kann diese Anforderung nicht verdrängen. Unter den zusätzlichen Abständen kommen bis zur jeweils nötigen Auswahl weder Timer1 noch die drei Timer0-Dienste dazwischen. Die RX-Routine selbst öffnet die Interrupts nicht. Die 33 Takte bis UDR sind in den 82 Takten bis einschließlich RETI enthalten.

Für Auswahl n ab eins verwendet die Rechnung TX + alte Rückkehr + F(n) + (n − 1) × 82. F(n) ist die kumulierte Grenze der jeweiligen Vordergrundfortsetzung. Die späteste erste Auswahl liegt bei 84 + 635 + 520 = 1.239. Die erste Lesung kostet damit höchstens **1.272 Takte**, acht vor der strikten Grenze 1.280. Für die zweite und dritte Auswahl ergeben sich höchstens 1.323 und 1.407 Takte. Ausschließlich noch nötige Auswahlen werden berücksichtigt. Bei TX bis 74 sinken die drei Werte um jeweils zehn Takte.

Bei 18 Paaren liegt das zweite RX-RETI bereits sicher vor Takt 1.280. Bei zwölf genügt das dritte vor 1.920. Die Einteilung zählt Abbruchpunkte der Rechnung, keine beobachteten Bytezahlen. Die letzte benötigte Auswahl liegt an jedem der vier Ursprünge spätestens bei H − 1. Ein nach dieser Auswahl eintreffendes Flag kann den laufenden RX nicht unterbrechen. Zusätzlich prüft der bestehende Vergleich der Zustandsrechnung mit allen 210 Reihenfolgen die reinen Vordergrundkurven.

## Ausreichender Timerzustand

Für eine einfache hinreichende Prüfung läuft Timer1 in CTC mit CPU-Takt. Es gibt keinen alten oder verspäteten Vergleich, keinen fremden Eingriff und keinen Überlauf der Addition im regulären [Timerende](solo_tx_spacing.md). Sei C der Zähler bei TX. Es reicht, wenn **C + H < min(61.000, wirksamer Ersatz-TOP)** gilt. Der Prüfer bestätigt den vorläufigen TOP vor allen neun Kontexten und die beiden möglichen endgültigen Schreibfolgen bei 0xe854 und 0xe912. Jede Rückkehr durchläuft genau eine davon. Nach der Übergabe an den Vordergrund müssen Uhr und Ziel bis zur benötigten Auswahl erhalten bleiben.

Als Beispiel genügt für alle vier Zeilen ein tatsächlicher Ersatz-TOP von mindestens 3.000 bei C höchstens 1.591. Ein nomineller Auftrag von 3.000 allein reicht wegen einer möglichen früheren Z-Frist nicht. Ein tatsächlicher TOP von 1.000 erfüllt diese einfache Schranke für keine Zeile. Wo die [Übernahme nach der Aufwärmphase](solo_tx_dispatch.md) oder der [kurze Rückgabeweg](solo_tx_handoff.md) bereits greifen, bleiben deren eigene Bedingungen anwendbar.

Die neue Prüfung stellt keine allgemeine Zeitgarantie aus. Außerhalb dieser Abstände, bei anderem Vorlauf, nach einer Empfangslücke oder bei einem Fehlerübergang sind zusätzliche Nachweise nötig. Die 721 offenen Paare des breiten Modells werden nicht pauschal gestrichen. `releaseProof=False`.

## Wiederholung

Die [drei Eingaben](solo_tx_dispatch.md) unverändert und mit aktiven Assertions verwenden.

```sh
python3 -B "$R/solo_tx_return_window.py" "$CURRENT" "$OBSERVER" 2995.zip
python3 -B "$R/solo_tx_return_top.py" "$CURRENT" 2995.zip
```
