# Wie lange bleibt RX direkt nach einer Sendepause belegt?

Auf dem ursprünglichen Arduino-X44 #3000 (c48c392c) werden für
64.027.058 mögliche erste Byteenden **höchstens zwei Bytes am Stück**
aus einem ununterbrochen belegten Empfänger gelesen. Nach der ersten
Lücke kann eine andere Interruptfolge entstehen. Dafür liefert diese
Rechnung keine Aussage. Auch die neuen Programme brauchen eigene Läufe.

| V1-Profil | Erstes zulässiges Ende | Letztes Ende | Queue leer | Lagen mit zwei Bytes | Größtes Lesealter Byte 1 / 2 |
|---|---:|---:|---:|---:|---:|
| pause | 124.379.640 | 156.379.640 | 146.025.721 | 30.285 | 1.029 / 489 |
| ack | 140.440.427 | 156.445.835 | 143.222.416 | 19.311 | 982 / 426 |
| gap | 139.457.395 | 155.479.042 | 141.656.229 | 19.015 | 933 / 548 |

Zeiten in CPU-Takten ab dem Startpunkt der
[Originalspuren](../../joint/solo_native_contours.md).
Lesealter ab Abschluss des jeweiligen UART-Zeichens. Bei pause
beginnt N58 M105 nach der Quittung N53 mit variabler Pause bis
zwei Sekunden. Bei ack und gap setzt N54 M105 frühestens unmittelbar
nach dem ersten `wait` und spätestens wie im Modell nach dem zweiten
ein. Die fehlenden N48…53 in gap machen N54 bei der späteren
Verarbeitung ungültig. Die Frage hier betrifft den Empfang davor.

## Intervall und Ausführung

Der [Beobachter](restart.py) folgt der unveränderten Ausführung
bis zur ersten möglichen Auswahl. Ohne RX bezeichnen p und q zwei
aufeinanderfolgende offene Auswahlgrenzen ohne fällige höhere Quelle.
Alle Byteenden s mit p < s ≤ q wählen RX bei q, auch wenn sonst
TX gewonnen hätte. Bis q gibt es keine weitere Abfrage von RXC oder
UDR. Der Beobachter prüft diese Annahme sowie die wirkliche Wahl an
jeder betrachteten offenen Grenze. Der erste Lesezeitpunkt q + 33
ist durch den durchgehend gesperrten RX-Eintritt bestimmt.

* Falls q + 33 < s + 640, ist das nächste Byte beim Lesen noch
  unterwegs. Sonst wird die echte Ausführung ab q einschließlich
  Register, Stapel, Timer und weiterer Eingaben im Abstand 640 in
  einem eigenen Prozess fortgesetzt. Die ursprüngliche Ausführung
  liefert weiterhin die nächsten Ausgangszustände.
* Pro Intervall reicht der früheste Zeitpunkt. Solange bei jeder
  Entnahme das Folgebyte schon da ist, bleiben RX-Priorität,
  gelesene Daten und Zeitfolge gleich. Eine spätere Lage kann die
  Folge nur früher unterbrechen. Gleichheit zählt vorsorglich als
  belegt. Ein Fehler oder eine Lesezeit ab 1.280 bricht die Prüfung
  ab. Die Verschiebung unterstellt keine dritte FIFO-Stelle.
* Der [Gegenprüfer](restart_check.py) teilt jedes dieser Intervalle
  nach den wirklichen Lesungen auf und zählt die enthaltenen
  Takte separat nach. Auch die unveränderten Rohdaten und die
  Abstände zwischen RX-Auswahlstellen sind an die ursprünglichen
  Prüfsummen gebunden. 370, 315 und 313 Verzweigungen genügen.
  Sieben Gegenprüfungen müssen scheitern.

Bei pause fallen 197 Lagen mit zwei Bytes auf einen Zustand bei q mit
belegter Queue, freigegebenem COMPA und offenem Z-Ziel. Das belegt
das Zusammentreffen der drei Zustandsmerkmale. Eine Z-Flanke, ein
E-Puls oder eine Heizfreigabe folgt daraus nicht. Bei leerer Queue
trat in keiner der Zweierfolgen ein offenes Z-Ziel bei q auf.

## Wiederholen

Ab `research/task0032-ports` unter Linux mit aktiven Assertions.
`parallel.a.restart` als Python-Modul mit `arduino`, dann den
[sechs Originaleingaben](../../joint/solo_native_contours.py) vom
35798809-Checkout bis zum #1436-Archiv und einem frischen
Ausgabeverzeichnis ausführen. Für die Aufnahme PyPy 3.11 mit
NetworkX 3.4.2, danach `parallel.a.restart_check` mit CPython,
NumPy, NetworkX und dem Ausgabeverzeichnis. Die Vergleichsoption
für ein zweites Verzeichnis verlangt zusätzlich identische
Native-Dateien. Der hier berichtete Zusatzversuch lief vollständig
nur für Arduino. Das ältere Paarergebnis gilt für die unverschobenen
Spuren. Keine Freigabe und kein Hardwareversuch.
