# X44 · Einstellungsfehler beim langen inneren X-Schritt

**Bei M205, M206 und der Speicherung des Scanpunkts genügen für
`0xe802 × 0x1168a` bei ungeteiltem Auftrag 1.329 Takte bis zum nächsten
Timer1, sofern der Bettvergleich bei TX nicht 7 oder 8 Timer3-Schritte
entfernt ist.** Der Abstand ist die Differenz
`(OCR3B − TCNT3) mod 65.536`. Die beiden Werte bezeichnen offene
Zeitlagen. Ob sie in einer Fahrt zusammen mit allen weiteren Bedingungen
auftreten, bleibt offen.

Bei angeforderter Bettleistung null genügen **1.327 Takte für alle
Aufrufer**, auch mit TX bis 84 und geteiltem Auftrag. Das ist für den
[Referenzauftrag](wait_job.py) nur dann anwendbar, wenn die Null bei den
erreichten Lesungen belegt ist. Die X-Folge selbst besteht aus G1.
Aus ihr folgt weder eine Bedienaktion noch ein Einstellungsfehler.

## Welche Aufrufe bei belegter Queue übrig bleiben

Der [Prüfer](wait_activesettings.py) findet auf Arduino #2995 sieben
direkte Zugänge zu `failSettings` bei `0x11674`. Darunter liegt der
gemeinsame Fehlerweg von `accept` mit 17 Aufrufstellen. Vor der CLI
ist das Fehlerbyte bei `0x04be` bereits gesetzt. War es zuvor gesetzt,
kehrt die Funktion vor der CLI zurück. Die volle Sperre setzt ferner
voraus, dass die beiden Terminalprüfungen den neuen Wert 7 zulassen.

| Zugang zu `failSettings` | Eigentümer | Abgrenzung |
|---|---|---|
| `0x1171a` | Externer Mesh-Transport | Sieben Aufrufer, gesondert beurteilen |
| `0x11768` | Mesh-Invalidierung | Nur über Laden, Mikroschrittwechsel oder den Leerlaufzweig von M206 |
| `0x1177c` | `accept` | Auch Lesen, Patch, Bedienmenü und Übernahme aktueller Werte |
| `0x12a9e` | M206 | Nur Ergebnis 3, 4 oder 5 aus den acht definierten Ergebniswerten |
| `0x13488` | Vollständiges Laden | Start oder erfolgreicher Leerlauftest |
| `0x1dbf8` | Wechsel der Mikroschritte | Eigener Leerlauftest |
| `0x3897c` | Freigabe der Bettgrenze | Leerlauftest |

Für den laufenden Betrieb setzt diese Einordnung eine belegte Queue
bei TX, die [geprüften Schreiber](heatwait.md) und abgeschlossene
Initialisierung voraus. Eine Queue der Länge null kann nur durch die
Veröffentlichung bei `0x17076` wieder positiv werden. Die Helfer bei
`0x117e8` und `0x10908` geben bei positivem Zähler null zurück.
Der Prüfer verfolgt beide Rückwege und fünf Aufruferzweige mit zwölf
abhängigen Aufrufstellen, einschließlich der Wiederherstellungsquittung.
Nach den Prüfungen kann bis zum Fehler keine Veröffentlichung erfolgen.
Jede wieder geöffnete Verzweigung lässt die zugehörigen Graphwege zurück.

**M205 und M206 sind keine reinen Leerlaufbefehle.** M205 liest bei
`0xca96` und prüft das Ergebnis bei `0xca9a`. M206 liest gespeicherte
Daten bereits vor der Freigabe zur Änderung. Auch eine Änderung von
DMIN oder DMAX kann ohne den Leerlauftest zulässig sein. Bei M3900
und M3901 liegt die Speicherung bei `0xd090` vor einem etwaigen
Scanstart. Die Zuordnung gilt für den jeweiligen Aufruf, einschließlich
der Speicherhelfer. Andere Bedienwege mit gleichem Helfer bleiben separat.

Beim [regulären Dispatcher](heatwait_marker.md) ist die Resend-Markierung
beim Eintritt in die Befehlsausgabe gelöscht. Vom Maschinenverteiler
bei `0xaf78` bis zur jeweiligen CLI prüft der Lauf die Rückwege und alle
dort aufgerufenen Helfer, einschließlich der Notfallbedienung. Kein Weg
erreicht die Markierung bei `0x1069e`. Damit genügen auf diesen drei
Wegen 74 TX-Takte. Das setzt den geprüften UART- und Objektbesitz,
gültige Register und Stack sowie ausbleibende Fremdeinspeisung und
Neustarts voraus. Für das Panel und den externen Mesh-Transport bleibt
die Schranke 84 erhalten.

## Wann die zweite Heizprüfung teurer wird

Es gelten die [Bedingungen der Settings-Sperre](wait_settings.md) mit
beliebiger E-Richtung und aktiver oder ruhender Messung. Der feste
Anteil einschließlich des Rahmens der zwei Heizwiderrufe kostet bis
zu 440 Takte. Für die beiden Aufrufe von `0xdc1e` bleiben folgende
getrennt nachgerechnete Obergrenzen.

| Geprüfter Ablauf | Erster Aufruf | Zweiter Aufruf | F1 bis |
|---|---:|---:|---:|
| Beide ohne neuen Fristfehler | 126 | 119 | 685 |
| Erster Fehler am Hotend | 137 | 94 | 671 |
| Erster Fehler an beliebigem Kanal | 153 | 94 | 687 |
| Erst beim zweiten Aufruf ein Fehler | 126 | 146 | 712 |

Der erste Fehler setzt das Byte bei `0x0809`. Es bleibt bis zum
zweiten Test gesetzt. Ferner löscht der erste Aufruf den Tastgrad
des Hotends. Ein erstmals im zweiten Aufruf festgestellter Fehler
betrifft daher das Bett. Dafür muss im ersten Aufruf schon dieselbe
positive Bettanforderung geprüft und akzeptiert worden sein. Das
Freigabebyte bei `0x088f` bleibt unverändert. Ist der Hotend-Tastgrad
von Anfang an null, sinken 126 und 153 auf 114 und 141.

Timer3 läuft im Normalbetrieb mit Teiler 256. Kein fremder Schreiber,
kein verdeckter Vergleichstreffer. Bis zur ersten Auswahl nach CLI sei
M die Summe aus TX, altem Timer1-Rest und F1. Bei TX plus Rest bis 532
reichen selbst 712 Takte für M ≤ 1.244. Sonst sind bei der ersten
Zählerprobe mindestens zwei Timer3-Schritte vergangen. Bis zum letzten
Betttest vergehen höchstens 84 + 487 + 152 + 296 = 1.019 CPU-Takte,
also höchstens vier Timer3-Schritte bei beliebiger Vorteilerphase.

Nach erfolgreicher erster Bettprüfung bleiben bei der zugehörigen
Zählerprobe 5 bis 12.500 Schritte und das Vergleichsflag ist frei.
Bis zur zweiten Prüfung können höchstens zwei weitere Schritte
vergehen. Ein frischer Vergleichstreffer ist damit ausgeschlossen.
Ein erstmals unzulässiger Abstand unter fünf ist nur möglich, wenn
der Abstand bei TX mindestens 5 + 2 und höchstens 4 + 4 war.
Das ergibt **7 oder 8**. Bei freiem OCF3B und 9 bis 12.500 Schritten
schon bei TX bestehen beide erreichten Bettprüfungen selbst bei ganz
früher erster Probe. Ein Hotendfehler bleibt dann zugelassen.

## Zeitgrenzen ab TX-Auswahl

Es gelten [aktiver innerer X-Schritt](wait_activecut.md) mit D ab
3.000, [CTC- und Flagbedingungen](wait_resume.md), I = 36, warme
Dienste, kein früherer RX-Rückstand und alle 10.196 gemeinsamen Phasen.
Das Zielbyte endet während TX. Die Byteenden haben mindestens
640 Takte Abstand. Kein zusätzlicher Timer3-Fehlerdienst und keine
erneute E-Freigabe. Ungeteilt bedeutet D unter 65.280. Für die jeweilige
Timer1-Frist T genügen TCNT1 ≤ 2.996 − T und Z-Zeitbasis plus TCNT1
≤ 5.998 − T. Die Z-Probe bleibt dadurch unter 6.002. Der alte Rest
beträgt höchstens 487 Takte, ungeteilt 483.

| Bedingung | TX bis | M bis | Timer1 ab | Drittes Byteende ab |
|---|---:|---:|---:|---:|
| Bettanforderung null | 84 | 1.242 | 1.327 | 1.280 |
| Hotend null, außerhalb 7/8 | 84 | 1.246 | 1.331 | 1.280 |
| Außerhalb 7/8 | 84 | 1.258 | 1.343 | 1.292 |
| Außerhalb 7/8, ungeteilt | 84 | 1.254 | 1.339 | 1.288 |
| Freies Bettflag, Abstand 9 bis 12.500 | 74 | 1.246 | 1.331 | 1.280 |
| Außerhalb 7/8, ungeteilt | 74 | 1.244 | 1.329 | 1.280 |
| Alle Abstände | 74 | 1.273 | 1.358 | 1.307 |
| Alle Abstände, ungeteilt | 74 | 1.269 | 1.354 | 1.303 |

Die ersten beiden RX-Auswahlen liegen bis M und M + 84. Daher reicht
Timer1 ab M + 85. Die erste Lesung kostet 33 weitere Takte. Die
[Rechnung für Terminalwert 7](wait_settings.py) vergleicht alle 210
Dienstfolgen mit bis zu 227 Takten für den nächsten Timer1. Der kurze
Ausgang ohne Abschaltung bleibt wie bei der Vorgängerprüfung erhalten.
Die Fristen gelten bis zur ersten Empfangslücke. Keine bedingungslose
Änderung der Paarliste und keine Hardwarefreigabe.

## Nachprüfung

Ab `research/task0032-ports` nach [wait_activecut](wait_activecut.md#nachprüfung)
mit denselben Eingaben und aktiven Assertions. Die [Tests](wait_activesettings_test.py)
prüfen unter anderem Zählerüberlauf, beide Randabstände und einen
zusätzlichen Aufruf des Markierungsschreibers.

```sh
python3 -B -m unittest joint.wait_activesettings_test joint.wait_activecut_test joint.wait_settings_test
python3 -B joint/wait_activesettings.py "$SOURCE" "$W/2995.zip" | tail -1 | sha256sum
```

SHA-256 der letzten Zeile einschließlich `WAIT_ACTIVESETTINGS` und LF
`f5677246483fffdc5fc8dcf23fb34bc3aab1847ac8feb85e47421aba9168eefa`.
