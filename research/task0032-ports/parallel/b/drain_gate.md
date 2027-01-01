# M400 · Welche Widerrufe zeitlich ausscheiden

**Ist COMPA aus und das Restwort null, kann die nächste Z-Prüfung
die Richtungswahl nicht mehr verhindern.** In den [vorbereiteten
Gegenproben](drain.md) wurde die periodische Funktion übersprungen.
Auf dem regulären Weg braucht diese Funktion länger als die E-Uhr
bis zum ersten Vergleich. Damit scheidet bei ausbleibendem neuen
E-Auftrag auch eine endlose Folge aus Freigabe und Widerruf aus,
sofern die Wartefunktion weiter zur Entleerung gelangt.

RF2000-X44, Firmware `c48c392c0f0d8cd2fa074e57079126c48d5ed70c`,
[Arduino #3000 und Native #1436](images.py). Ein gehaltener
Gegenschritt, Advance an, Vorhalt null, I fest bei 36 bis 40,
keine weiteren Produzenten, kein Reset oder Ausfall. Es gelten
die [Dienstbedingungen](../../advance/interval.md) und die
[Voraussetzungen für M400](drain.md). Insbesondere keine
Terminalbehandlung, kein verschachtelter Besitzer, periodische
Arbeit ohne fremde Änderung an der Entleerung und Rückkehr mit
offenen Interrupts. Alle Zeiten in CPU-Takten bei 16 MHz.

## Vom ersten Aufruf bis zur nächsten offenen Stelle

1. Bei abgeschaltetem COMPA und gespeichertem Rest null liegt das
   übernommene Ziel bei Abstand 0 oder 1, ein neues bei 2.
   Ab der Zählerprobe sind einschließlich Flag höchstens
   **3 × 64 = 192** Takte nötig. Der Vergleich bleibt freigegeben.
   Die Freigabe zum Richtungswechsel steht bereits bei der Probe.
2. Zwischen zwei Prüfungen ruft die Wartefunktion bei `0xa038`
   die periodische Funktion auf. Auf allen normalen Wegen erreicht
   sie mindestens siebenmal `serviceTransportFailure`. Die
   gemeinsamen Stellen sind `0x9e04`, `0x9e54`, `0x9ecc`,
   `0x9f46`, `0x9f56`, `0x9f6e` und der Endsprung `0x9f8c`.
   Bei intaktem Transport und ohne Terminalstatus sind die internen
   Zweige dieser Funktion festgelegt. Allein ihre eigenen Befehle
   kosten mindestens 37 Takte pro Besuch. Der Aufrufer, die
   aufgerufenen Funktionen und die Zuschläge für genommene Zweige
   zählen mit null. Es bleiben **mindestens 259 Takte**.
3. Bei Rückkehr zu `0xa03c` ist somit entweder die Richtungswahl
   erledigt oder OCF0A liegt bei freigegebenem OCIE0A bereits an.
   RJMP und das nachfolgende LDS bei `0x9fcc` lassen Interrupts zu.
   Selbst bei einer noch auszuführenden Anweisung nach RETI gelangt
   COMPA vor der CLI `0x9fe0` zur Auswahl. Der einzige höher
   priorisierte Timer1 öffnet auf seinem regulären selbstgesperrten
   Weg bei `0xe7a0` mit SEI und drei NOPs. Auch dann gewinnt COMPA
   vor der nächsten Prüfung. Für den letzten Puls genügt danach
   die bereits gesetzte Richtung.

## Bei anfangs aktiver Uhr oder gespeichertem Rest

Zeitnull ist der erste Eintritt in `drain()`. Die Spalte T zählt
bis zum ersten Dienst ohne gespeicherten Wartewert. Die Fristen
stammen aus der [Dienstrechnung](drain.md). Die neue Bedingung G
betrifft nur den Fall, dass dieser Dienst **ohne** Richtungswahl
abschaltet. Dann muss binnen G Takten nach seiner Rückkehr erneut
`drain()` erreicht werden. Eine Z-Prüfung, die die Entleerung
verweigert, zählt dafür nicht.

| Startzustand | T | Letzte E-Flanke spätestens | Aufrufe mit offenem Saldo höchstens |
|---|---:|---:|---:|
| Gültiger Altzustand | 11.608 | 23.280 + G | 73 |
| Restwort null | 7.246 | 18.918 + G | 56 |
| Restwort null und COMPA aus | 4.750 | 11.672 | 28 |

Ein Widerruf löscht allein das Entleerungsbit. Der erste Dienst
ohne Wartewert erreicht daher in jedem Fall innerhalb von T entweder
DIR oder die Abschaltung. Bei Abschaltung ist der gespeicherte Rest
null. Der nächste Aufruf fällt zwingend in die letzte Tabellenzeile.
Der zeitliche Abstand G ist nur einmal nötig.

Die Anzahlgrenzen brauchen **keine Zeitvorgabe für G**. Bis zum
ersten Dienst ohne Wartewert gibt es höchstens 1 + ⌊T / 259⌋
Aufrufe. Nach einer Abschaltung kann ein weiterer Aufruf DIR
sichern. Vom erfolgreichen frischen Aufruf bis DIR kann kein
anderer Aufruf folgen. Nach DIR bleiben höchstens 6.922 Takte
bis zum Puls. Zwischen DIR und dem ersten weiteren Aufruf ist
kein voller Abstand garantiert, wenn DIR erst unmittelbar vor
der nächsten Prüfung erfolgt. Für diesen Abschnitt zählen daher
höchstens 1 + ⌊6.922 / 259⌋ Aufrufe. Die Tabelle verwendet diese
getrennten Abschnitte einschließlich der angeschnittenen Abstände.

## Nachprüfung und Grenze

[drain_gate.py](drain_gate.py) verwendet als Modul
`parallel.b.drain_gate` dieselben beiden Archive wie
[drain.py](drain.py). Der Prüfer schneidet die erreichten
Aufrufstellen aller nichtterminalen Pfade. Er führt zusätzlich je
Bild einen vorbereiteten ruhigen Durchlauf der periodischen
Funktion mit 1.758 eigenen Takten aus. Für beide Richtungen und
alte Zieldistanzen 0, 1, 2 und 255 prüft er die Übergabe auch über
den Zählerüberlauf. Die Zeiten sind bedingte Rechnungen. Sie setzen
keine Mindestdauer für die künstlich eingefügten Vektoren voraus.

Die Rechnung begrenzt die Aufrufe mit offenem Saldo. Sie begrenzt
weder die Zahl abgelehnter Z-Prüfungen noch die Zeit bis zum
ersten Aufruf oder zur Rückkehr des gesamten Befehls. Bei beliebig
lange ausstehender Z-Freigabe bleibt auch G unbestimmt. Das
Verhalten des Druckers wurde nicht gemessen.
