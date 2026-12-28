# Solo X44 · Vordergrund bei Arduino und Native

**Auch für Native #1433 ergeben sich 1.734 Byte ab main.** Zusammen mit 5.594 Byte statischem SRAM und dem [bedingten IRQ-Maximum](solo_irq_preserve.md) von 144 Byte bleiben auf beiden Bauwegen rechnerisch 720 der 8.192 Byte. Die 5 Byte für den Konstruktor vor main fallen zeitlich getrennt an.

Der [Prüfer](solo_native_stack.py) verwendet Python 3.11 oder neuer, die benachbarten Dateien `solo_coreless.py` und `solo_irq_preserve.py`, den unveränderten Firmwarestand `22defc3618ba3445c4eafe324529fe8e9aa73f17` unter `current` und die [beiden vollständigen ZIPs](solo_irq_preserve.md) dieses Standes. Er prüft ihre SHA-256-Werte und die von sieben benutzten Quelldateien unter `tools/task0034`.

```sh
python3 -IB solo_native_stack.py current 2997.zip 1433.zip
```

## Welche Unterschiede bleiben?

Im Textsegment ändern sich 421 Bytes der Sprungstummel, ein Byte der Konstruktoradresse und 108 Bytes in den 13 Sprungtabellen. Der Startprüfer folgt dem Konstruktor über 0x039e bei Arduino und 0x0282 bei Native jeweils bis 0x3b2ec. Er prüft die Initialisierung von SP und EIND sowie 234 Konstruktorbefehle vor main. Die Interrupts bleiben beim Start gesperrt.

Der Prüfer verfolgt beide Programme ab main direkt im HEX. Bei jeder Sprungtabelle fasst er den geprüften Hilfscode bis EIJMP in den Kanten des Tabellensprungs zusammen. Der Vergleich mit dem jeweils eigenen Listing umfasst alle 89.940 so erreichten Befehlsadressen. Die Bereichsprüfungen, Einsprünge und Ziele jeder Tabelle werden im jeweiligen Listing geprüft. Nach Auflösung der 73 erreichten Sprungstummel stimmen zwischen beiden Bauwegen 89.867 Adressen, 96.338 lokale Kanten und 4.678 physische Aufrufstellen überein. Alle 269 Tabelleneinträge behalten ihr Ziel in derselben Reihenfolge.

Es gibt kein ICALL. Das einzige EICALL bei 0x70ca erreicht über zwei zwingende Nullzuweisungen an Z den Resetvektor. Der Prüfer schließt direkte Änderungen von EIND im Vordergrund aus und zählt die drei Bytes des EICALL vor der Neuinitialisierung von SP mit.

## Wie entstehen 1.734 Byte?

Der HEX-Durchlauf verfolgt PUSH, POP, lokale Reservierungen durch RCALL, den Abstand von Y zum Rahmenanfang und die geschützten Schreibfolgen für SPH und SPL. Er verlangt ausgeglichene Rückgaben. Der abschließende Sprung der LCD-Zeile bei 0x3064a übernimmt die bereits gezählte Rücksprungadresse. Für jeden Bauweg stimmen alle 647 lokalen Maxima und sämtliche 5.415 Kosten je Kombination aus Rahmen, Aufrufstelle und Ziel mit dem separaten Listing-Durchlauf überein.

Die Rechnung nutzt vier Wiedereintrittssperren mit sechs geprüften Aufrufen und höchstens eine rekursive Texterweiterung. Sie schließt keine Homing-Phasen aus. Die rekursive Rechnung vom Ende der Aufrufketten und die Vorwärtsrechnung aus `linked_stack.py` ergeben jeweils 8.743 Kontexte und denselben Höchstwert. Die Ausgabe `MAX_CHAIN` zeigt eine maximale Modellkette über 51 Rahmen als `Einstieg/Aufrufstelle+Byte`. Die Adressen sind hexadezimal, der letzte Eintrag mit Aufrufstelle null zählt das lokale Maximum. Eine tatsächliche Ausführung dieser gesamten Kette ist damit offen.

Sieben Gegenproben verändern nach der Eingangsprüfung den indirekten Aufruf, die Nullsetzung von Z, EIND, die Reihenfolge zweier Tabellenziele, den Konstruktorstummel, ein PUSH und ein Aufrufziel. Alle werden abgewiesen.

## Grenzen

Die Schranke setzt das AVR-ABI einschließlich Nullregister und Erhalt von Y, intakte Rücksprungadressen, gültige Zeiger und Indizes sowie ungestörte Sperrobjekte voraus. Die IRQ-Rechnung braucht zusätzlich die [Timer1-Selbstsperre](solo_irq_mask.md) und die [Eingangsbedingungen der IRQ-Objekte](solo_irq_objects.md). Die Prüfung verwendet die vorhandenen Teilprüfer für Start, Tabellen und Sperren. Die Bindung der regulären P0-Prüfung an kanonische ELF-Dateien bleibt unverändert. Gemeinsame Antwortzeit, Hardwaremessung und die Verteilungsfragen von Task0039 bleiben gesondert. `releaseProof=False`.
