# Solo X44 · Heizfehler und alter Überlauf im Vordergrund

**Von den [662 offenen Paaren](solo_tx_fg_state.md) bleiben 650.** Die breite Rechnung lässt einen Heizfehler auf beiden Kanälen und ein bereits gesetztes Timer3-Überlaufflag zu. Sie benötigt keinen regulären ADC-Vorlauf. Von den 6.200 Phasen ohne frühes COMPB und ohne frühen Überlauf von Timer0 sind noch 466 Adresspaare in mindestens einer Phase offen.

## Zwei Widerrufe unter derselben Sperre

Die Aufrufe bei 0xdca0 und 0xdca6 betreffen nacheinander Kanal null und eins. Die [bereits nachgewiesene Null](solo_tx_revoke.md) bei 0x07ec gilt auch dann, wenn der erste Aufruf den Fehlerzweig nimmt. Der [Prüfer](solo_tx_fg_lease.py) prüft die festen Kanäle zusätzlich an den Verzweigungen zur Auswahl der Abschaltbits und der Ausgänge. Die Tabelle zeigt eigene Takte innerhalb der beiden Aufrufe, ohne CALL.

| Erster Aufruf | Kanal null höchstens | Kanal eins höchstens | Summe höchstens |
|---|---:|---:|---:|
| Fehleraufruf zugelassen und Fehlerbyte danach gesetzt | 157 | 98 | 255 |
| Ohne Fehleraufruf, zweiter Aufruf weiterhin offen | 130 | 150 | 280 |

Im ersten Fall schreibt 0xdb50 eine Eins nach 0x0809. Die zweite Fristprüfung kann bei 0xdbc6 den Sprung zum negativen Ergebnis nicht überspringen, falls sie diese Stelle erreicht. Beide Aufrufe liegen in einem ununterbrochen gesperrten Abschnitt. Daher genügt die gemeinsame Obergrenze von 280 Takten. Ab 0xf08c und 0x2b4f8 sinkt F(1) von 501 auf 457. Bei der positiven Heizanforderung schließt ein Fehleraufruf bei der Eingangsprüfung den langen Freigabeweg über 0xe45a aus.

## Timer3 während einer Momentaufnahme

Die [Momentaufnahme](solo_adc_wrap.md) bleibt vom ersten Test bei 0xde54 bis zur Rückkehr gesperrt. Sie dauert selbst nach der alten Rechnung höchstens 467 CPU-Takte. Bei normalem Timer3 mit Teiler 256 liegen 16.777.216 Takte zwischen zwei Überläufen. Neben einem alten Flag kann somit höchstens ein neuer Überlauf auftreten. Jeder Synchronisierungsaufruf quittiert das Flag bei 0xd1fa. Sieht der Test bei 0xde66 ein gesetztes Flag, bleibt es bis 0xde72 gesetzt. Der anschließende Aufruf bei 0xde74 quittiert es. Bei 0xde84 kann kein weiteres Flag anstehen. Damit genügen 323 Takte für die Momentaufnahme, auch bei zwei Synchronisierungen.

Ab 0x1f414 sinkt F(1) von 606 auf 462, ab 0xe438 von 862 auf 691. Die Gegenprobe reproduziert alle sieben bisherigen Kurvenwerte an 279 Vordergrundadressen, 90 Kurven werden kürzer. Die [fortgesetzte Fahrt](solo_tx_dms_tail.md) behält ihre bereits strengeren Grenzen. Wie bisher gelten gültige Objekte, Register und Timerbesitz. Die drei Eingaben und aktiven Assertions entsprechen dem Vorgänger. Die Aussage endet an der ersten Empfangslücke. `releaseProof=False`.
