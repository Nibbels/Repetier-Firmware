# X44 Solo · Bis zur nächsten freien RX-Hardware ab G28

**In allen sechs V1- und vier V2-Fahrten reicht dieselbe bedingte
Rechnung.** Sie liefert bis zur ersten RX-Rückkehr ohne wartendes
Byte höchstens 1.239 bzw. 1.233 CPU-Takte ab dem ersten sichtbaren
Byteende. Der dritte mögliche Abschluss liegt frühestens bei 1.280.
Belegt sind die aufgezeichneten Timerfolgen und die darin verbrauchte
Arbeit. Ein anderer Start, der die Auswahl ändert, braucht erneut
die Voraussetzungen unten.

[Der Prüfer](reloc_stream.py) nutzt die [sechs V1-Konturen](reloc_six.md),
die [vier V2-Läufe](reloc_short.md) und die Zuordnung zum
[gewählten Programmpaar](reloc_pair.md). Die Einrichtung vor N15 zählt je einmal für V1 und V2. Der gemeinsame V2-Vorlauf
N15 bis N237 zählt einmal. Auch die zukünftigen Flags bis zur letzten
betrachteten Frist in diesem Vorlauf stimmen überein. V1 zählt je
vollständigem Auftrag, einschließlich gemeinsamer Abschnitte und
erneut gesendeter Bytes. Die Zahlen sind keine unabhängigen Versuche.

| Verlauf | Wartezeiten | Davon mit zwei Lesungen | U höchstens | RX-Rückkehr beobachtet | Obergrenze |
|---|---:|---:|---:|---:|---:|
| V1 Einrichtung | 69 | 3 | 583 | 945 | 1.223 |
| V2 Einrichtung | 67 | 1 | 533 | 1.030 | 1.233 |
| V1 steady | 3.978 | 2 | 287 | 841 | 972 |
| V1 fault | 4.136 | 3 | 287 | 758 | 986 |
| V1 aligned | 3.976 | 4 | 302 | 839 | 1.062 |
| V1 pause | 3.976 | 4 | 306 | 855 | 1.094 |
| V1 ack | 3.976 | 4 | 353 | 869 | 1.097 |
| V1 gap | 4.137 | 5 | 364 | 1.014 | 1.239 |
| V2 bis N237 | 4.895 | 11 | 355 | 949 | 1.188 |
| V2 ab N238, 0 ms | 757 | 3 | 326 | 968 | 1.196 |
| V2 ab N238, 200 ms | 756 | 4 | 241 | 948 | 1.176 |
| V2 ab N238, 275 ms | 760 | 0 | 214 | 627 | 960 |
| V2 ab N238, 500 ms | 758 | 2 | 296 | 768 | 971 |

## Gemeinsamer Nachweis

x bezeichnet das erste Byteende nach freiem Empfang. Wacher AVR
bei 16 MHz, RX durchgehend aktiv, kein Fremdleser. Ende genau bei
RETI zählt noch zur Wartezeit. Bis unmittelbar vor x + 1.280 können
bei 250.000 Baud höchstens zwei Zeichen enden. Die Unterbrechungen
21, 22, 23, 25 und 26 überlappen sich nicht. Timer1 kann sie in
seiner Laufzeit enthalten. Bis zur ersten RX-Lücke, längstens für
die 1.280 Takte, müssen die folgenden Grenzen gelten.

1. U ist die übrige Arbeit einschließlich aller Timer1-Eigentakte,
   gegebenenfalls laufendem TX, Vordergrund und fortgesetzten
   Befehlen. In der Aufzeichnung wird U durch Abzug der tatsächlich
   überlappenden RX- und Timer0-Dienste aus der Wartezeit bestimmt.
   Nur die Anteile im Intervall zählen. Die jeweiligen Obergrenzen
   in der Tabelle sind **Spurwerte**. Für eine andere Folge muss
   U eigenständig begrenzt werden. Die Spaltenmaxima können aus
   verschiedenen Intervallen stammen.
2. Je höchstens ein COMPA, COMPB und Überlauf mit Fristbeginn
   vor x + 1.280 und Rückkehr nach x. Angeschnittene Dienste zählen
   mit. Bereits vor x geleistete Arbeit wird nur bei diesen
   ununterbrochenen Diensten abgezogen. Wie in der
   [ersten Rechnung](reloc_resume_bound.md) kosten A, O und RX
   höchstens 231, 85 und 82. Abgedeckt sind auch die zwölf kurzen
   RX-Wege zu je 66 im verworfenen Abschnitt des
   [V1-Lückenfalls](../../joint/solo_window.md). Die Rechnung
   belastet sie mit jeweils 82. Die Rückkehr aus RX garantiert für
   sich keine Veröffentlichung im Softwarering.
3. Für B gelten die [regulären Preise von D](https://github.com/Nibbels/Repetier-Firmware/blob/cba02d1b960f84ca32a2f83df1a748c66e188fcc/research/task0032-ports/parallel/d/solo6.md)
   bis 632 und bei ADC-Veröffentlichung bis 992. Für jeden vierten
   Dienst genügen die [verknüpften PWM-Preise](reloc_light.md)
   390 und 776, ohne WDI 322 und 708. Ohne Heizrahmenbeginn und
   ohne Veröffentlichung sind mit erlaubter Tastenabfrage 604 und
   ohne WDI 536 ausreichend. Der Prüfer zählt ab der
   ersten Übernahme, prüft OCR0B, ADC und die Veröffentlichungen
   und verwendet die WDI-Phase. Timer3 läuft mit Teiler 256. Die
   Überläufe liegen 2.048 bzw. 2.816 Takte nach einem B-Flag.
   In allen Kalendern endet B früher. Damit gibt es im Dienst
   keinen neuen Überlauf. Ein altes TOV3 am Eingang ist zulässig.

Sei L zunächst U + 164. Die höchstens drei Timerdienste werden
in aufsteigender Reihenfolge ihrer Flagzeit geprüft. Liegt diese
vor x + L, erhöhen die verbleibenden Kosten des Dienstes L.
Andernfalls können weder dieser noch ein späterer Dienst die bis
dahin spätestens beendete Arbeit verlängern. Bei Gleichstand ist
die RX-Rückkehr schon wirksam. Die zweite RX-Bedienung wird auch
dann bezahlt, wenn kein weiteres Byte kommt. Bleibt L unter 1.280,
ist kein dritter RX nötig.

In zwei Fällen ist die Reihenfolge für die strikte Grenze nötig.
Bei der V2-Einrichtung bei 114.674.177 liefern U = 328 und beide RX
zunächst 492. O wird erst bei +959, B bei +1.023 fällig. Beide
einzurechnen ergäbe 1.285. In aligned bei 156.863.820 liefern
U = 96, B = 708 und O = 85 mit beiden RX zusammen 1.053.
Das A-Flag folgt erst bei +1.204. Pauschales Addieren von 231 ergäbe 1.284. In den übrigen Fenstern
genügt sogar die Summe aller drei Timeranteile. Damit sind auch
die fünf zuvor zu weit geschätzten Fälle ab N238 abgedeckt.

Für die Übertragung auf verschobene Byteenden sind der Kalender,
das E-Verhalten und U gemeinsam zu prüfen. Aus dem nominellen
Zeichenabstand allein folgt die Zeitgrenze nicht. Erneute
Paketannahme, Kapazität und Anschlussentscheidung haben eigene
Nachweise.

## Wiederholung

Nach [reloc_light](reloc_light.md) und dem V1-Paarabgleich mit
Assertions. Die beiden V1-Verzeichnisse enthalten je den Satz
aus 21 Dateien. Argumente wie bei [reloc_resume](reloc_resume.md),
danach Pilot- und natives V1-Verzeichnis. Für beide Archivpaare
ergibt die Ausgabe mit LF denselben SHA-256
`62d8f1b405e20f64b2fc189a1825cc36fe53d9b17b17b705df01163874e58925`.
Das gemischte Archivpaar wird abgelehnt.
