# Solo X44 · Vordergrund beim Warten nach dem letzten G1

Ab `0x9fe0` genügen bei E-Vorhalt null **326 eigene Takte bis zur ersten Öffnung**. Wenn ein erster COMPA den Extruder wegen abweichender Richtung abgeschaltet hat und die Wartefunktion einen zweiten COMPA wieder freigibt, genügen **303 Takte**. Dabei entfallen 145 Takte auf den Weg bis zum Aufruf bei `0xa046`, fünf auf CALL, 148 auf `drain` und fünf auf die Rückkehr bis zur nächsten Öffnung. Ohne den Aufruf genügen ab derselben Adresse 150 Takte.

[solo_tx_wait.py](solo_tx_wait.py) erhält über `foreground` dieselben acht Argumente wie [solo_tx_foreground.py](solo_tx_foreground.py). Die beiden Ergebnisse enthalten jeweils alle elf Rückkehradressen, von denen `0xa046` innerhalb von sieben Öffnungen erreichbar ist. Die Tabelle gibt die kumulierten Takte für die ersten **fünf** Öffnungen an. Bei zwei Werten steht der allgemeine Fall zuerst und der Fall mit abgelaufener E-Wartezeit danach. Beide Rechnungen behalten auch alle Wege ohne den Aufruf. Bereits in den Graphen aufgelöste Unterprogramme tragen ihre eigenen Befehle bei. Nur vollständig gesperrte Unterprogramme werden am Aufrufer als Ganzes berechnet.

| Adresse | F1 | F2 | F3 | F4 | F5 |
|---|---:|---:|---:|---:|---:|
| 0x9fe0 | 326 / 303 | 328 / 305 | 330 / 307 | 331 / 308 | 333 / 310 |
| 0x9fde | 1 | 327 / 304 | 329 / 306 | 331 / 308 | 332 / 309 |
| 0x9fda | 2 | 3 | 329 / 306 | 331 / 308 | 333 / 310 |
| 0x9fd8 | 1 | 3 | 4 | 330 / 307 | 332 / 309 |
| 0x1e69a, 0x1e69e | 5 | 7 | 20 | 22 | 335 / 312 |
| 0x1e698, 0x1e69c | 1 | 6 | 8 | 21 | 23 |
| 0x1e696 | 2 | 7 | 9 | 22 | 24 |
| 0x1e68c | 2 | 3 | 8 | 10 | 23 |
| 0x1e694 | 1 | 3 | 8 | 10 | 23 |

Es gelten die [Bedingungen für den stationären Abschluss](solo_adc_idle.md) einschließlich gültiger Register, Objekte und Stackzugriffe. Der Vorhalt ist null, die Queue leer und der aktive Zeiger null. Der offene E-Saldo darf von null verschieden sein. Kein anderer Befehl übernimmt die E-Ausgabe. Diese Voraussetzungen sind am jeweiligen Übergang zu prüfen.

Bei Vorhalt null nimmt `0x2ee86` den Sprung nach `0x2eeae`. Damit kann allein der spätere Aufruf bei `0x2eede` die E-Ausgabe neu freigeben. Alle Wege von den elf Adressen enthalten bis zur fünften Öffnung höchstens einen Aufruf bei `0xa046` und höchstens eine Freigabe bei `0x2ee72`. Auf den Wegen durch diesen Aufruf kommen 251 Befehlsadressen vor. Außer der Freigabe können nur vier Schreibzugriffe ab `0x2ee56` die für den E-Dienst geprüften Daten ändern. Sie liegen hinter dem Test der Wartezeit bei `0x2ee36`.

Vor einer tatsächlichen Neufreigabe muss der erste COMPA mit abgeschalteter Ausgabe zurückkehren. Bei störungsfreiem Betrieb und positivem Intervall erreicht er `0xdaf8` mit abgelaufener Wartezeit. Ein Saldo null würde den Neustart verhindern. Daher weicht die gespeicherte Richtung vom Vorzeichen des Saldos ab. Der Test bei `0x2ee36` führt nach `0x2ee68` und spart 23 Takte. Von den verbleibenden 231 Befehlsadressen schreibt nur `0x2ee72` nach TIMSK0 oder in die geprüften E- und Steuerdaten. Andere Interrupts zwischen den beiden COMPA müssen die erforderlichen Werte ebenfalls erhalten. Dafür und für die RX-Fristen ist die jeweilige Gesamtrechnung nötig. `releaseProof=False`.
