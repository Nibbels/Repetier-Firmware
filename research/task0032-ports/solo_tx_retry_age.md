# Solo X44 · Wann die Z-Prüfung keinen Aufschub verlangt

**Bei freiem OCF1A und einem durchgehend laufenden Zähler genügen 159 Takte gespeichertes Z-Alter.** Hat der aktuelle Timer1 das Alter mit dem vorherigen TOP fortgeschrieben, genügen 125 Takte. Damit entfällt der Z-Aufschub an den drei untersuchten TX-Stellen. Der Aufschub wegen fehlender E-Kapazität bleibt möglich. Unter den weiteren Voraussetzungen der [Zeitrechnung für den Aufschub](solo_tx_retry.md) einschließlich beständigem OCF1A nach dem ersten Setzen genügen dann 1.131 Takte bis zur ersten zulässigen Auswahl des Extruderdienstes bei TX bis 84.

Der [Prüfer](solo_tx_retry_age.py) verwendet den sauberen Firmwarestand und das Archiv von [solo_tx_phase](solo_tx_phase.py). Die Aussagen gelten für den dort verknüpften X44 und die laufende Queue. Betrachtet wird TX bei 0xe7a6, 0xe7a8 oder 0x2d216. Das Alter ist der vorzeichenbehaftete Wert ab 0x0208 beim Lesen bei 0x2dc5e. Es gelten der normale Wertebereich von −65.535 bis 0xffffff, die üblichen Bedingungen für Stack, Register, gültige Objekte und alleinige Zeitführung durch Timer1.

## Untergrenze für die erste Zählerprobe

Alle 1.019 Zustände auf Wegen zum Lesen von TCNT1 bei 0x2d270 bilden einen azyklischen Graphen. Jede der drei betrachteten TX-Stellen liegt davor. Der Prüfer zählt ab der ersten Anweisung des Vektors bei 0xe5ba. Er verwendet für CALL und RET nur vier Takte, für JMP drei, für PUSH, POP, LDS, LDD, STS und RJMP zwei, für alle übrigen Anweisungen einschließlich bedingter Sprünge und Überspringen einen. Eine Berechnung in topologischer Reihenfolge und eine unabhängige Suche des kürzesten Wegs liefern dieselbe Schranke. Die Eintrittszeit von Timer1 und alle anderen verschachtelten Dienste dürfen in dieser Untergrenze entfallen.

| Weg bis 0x2d270 | Timer1 mindestens | Mit TX ab 61 | Ausreichendes gespeichertes Alter |
|---|---:|---:|---:|
| Alle Wege | 292 | 353 | 159 |
| Fortschreibung ab 0xe6c2 | 326 | 387 | 125 |

TCNT1 muss vom Beginn bei 0xe5ba bis zur ersten Probe pro CPU-Takt um eins steigen, ohne Rücksetzung, Überlauf oder Fremdzugriff. Das Flag bei 0x2d278 muss frei sein. Die Firmware vergleicht die auf 32 Bit erweiterte Probe vorzeichenbehaftet mit 512 minus gespeichertem Alter. Sobald die Summe aus Probe und Alter 512 erreicht, springt 0x2dc8a nach 0x2dc8e. Bei Gleichheit entfällt der Aufschub bereits.

## Zusammenhang mit dem vorherigen Z-Schritt

Bleibt das Skip-Byte beim Lesen an 0xe626 frei und ist das bisherige Alter noch nicht gesättigt, addiert 0xe6c2 den vorigen TOP plus eins. Wenn der bisherige Wert der negative Z-Zeitstempel −P ist und der vorherige TOP mindestens P + 128 beträgt, entstehen mindestens 129 Takte Alter. Das genügt auf diesem Weg. Bei bereits gesättigtem Alter von 0xffffff reicht die erste Zeile.

**Für die Ableitung aus dem vorigen TOP darf vor der aktuellen Probe kein weiterer Z-Zeitstempel geschrieben werden.** Die vier direkten Schreibstellen ab 0x31248 sind auf dem Weg über 0xec0e möglich, wenn der Zeiger auf den aktiven Eintrag zunächst null war. Der Prüfer kontrolliert den Zugang zu diesen Stellen. Bei einem weiteren Z-Schritt gilt die Tabelle für das tatsächlich neu gelesene Alter. Der vorherige TOP allein genügt dann nicht. Die indirekten Schreibstellen bei 0xdb60 und 0xdb62 müssen wie bisher auf ihre vorgesehenen Objekte zugreifen.

## Wenn die Z-Prüfung doch aufschiebt

Für die [kurze Programmierung](solo_tx_retry.md) genügt bei freiem Flag ein gespeichertes Alter ab −2.487. Bei gesetztem Flag wird TCNT1 erneut gelesen. Dann genügt für diese zweite Probe ein Stand bis 2.487. Die Werte für die Grenze unter 0xff00 sind entsprechend −64.767 und 64.767. Im ersten Fall entsteht die Frist durch Subtraktion des Alters von 512, im zweiten durch Addition von 512 zur neuen Probe.

Die Firmware schreibt bei 0xe78e und 0xe792 den vorläufigen TOP 61.000. Ist dieser TOP wirksam und wurde keine Gleichheit verpasst, liegt die zweite Probe unter der Grenze 64.767. Das Schreiben selbst belegt weder diese Bedingung noch das Alter einer vorangegangenen Z-Flanke. Auch das tatsächliche Ausbleiben des Extruderdienstes bis zur jeweils geforderten Zeit bleibt offen. `releaseProof=False`.
