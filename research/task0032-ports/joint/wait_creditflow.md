# X44 · Welche Pakete vor dem letzten X von N17 auf der Leitung enden

**Bei einem regulären stehenden Ende von N17 ist schon N22 vollständig
übertragen, bevor der Drucker den 30. X-Schritt von N17 ausgibt.** Dazu
genügen bis zu 28 Softwarebytes einschließlich LF17 bei Veröffentlichung
von ACK17 und die unten beschriebenen Zeitbedingungen. Das gilt auch
mit den Pausen, die der [V2-Host](../solo_endpoint_binary.py) beim
Warten auf frühere Bestätigungen selbst erzeugt.

Eine leere Bewegungsqueue **nach vollständigem N17** passt damit nicht
zu einem noch laufenden Empfang von N20 oder N21 in diesem Fall.
Vor Einreihung von N17 kann die Queue durchaus leer sein. Ein
Leitungsende belegt weder die Entnahme der Daten durch die CPU noch
die Einreihung eines weiteren Bewegungsauftrags.

## Grenzen für den konkreten Auftrag

Die [V2-Geometrie](wait_job.md) ergibt die X-Ziele 30, 61 und 91.
Nach der Veröffentlichung von ACK17 müssen noch alle 30 X-Schritte
dieser Linie ausgeführt werden. Die [Befehlssperre](wait_job_e.md)
bei offener Bestätigung verhindert eine vorzeitige Ausführung. Mögliche
Arbeit an älteren Linien wird mit null angesetzt.

| Annahmen bei N17 | Bis LF17 im Ring höchstens | Vor dem letzten X sicher übertragen | Nächster Byteindex ab Beginn der Fahrt |
|---|---:|---|---:|
| Fortgesetzte X-Linie | 18 | N20 und 5 Bytes von N21 | 205 |
| Zusätzlich mindestens 17.378 eigene Planertakte vor dem ersten X | 18 | N21 und 10 Bytes von N22 | 232 |
| Stehendes Ende, ohne Planerzeit | 28 | N22 vollständig | 244 |
| Stehendes Ende, ein altes Byte mehr | 29 | N21 vollständig | 222 |

Gezählt wird ab null mit den 68 ASCII-Bytes am Anfang. N17 endet
vor Index 134, N20 vor 200, N21 vor 222 und N22 vor 244. Eine
angenommene vollständige N17-Ausführung während der letzten fünf
Bytes von N20 scheidet schon in der ersten Zeile aus. Die zweite
Zeile setzt den [geprüften Planerweg](wait_preheat.md) zwischen
Veröffentlichung und erster X-Flanke voraus. Auch der dortige
Weg über den noch wartenden N16 reicht dafür aus. Bei unterbrochener
Planung muss die Zeit separat belegt werden. Mit 23 Softwarebytes
deckt diese Zusatzrechnung noch ganz N21, mit 24 reicht sie dafür
nicht mehr.

**Erste offene Grenze bei stehendem Ende und 28 Bytes ist der Start
von N23.** Dieses Paket erfordert ACK18. Ein Kontrolllauf des echten
Hostcodes verzögert nur ACK18 um zehn Millionen Takte. N15 bis N22
behalten alle Anfangs- und Endzeiten, N23 verschiebt sich. Das ist
eine Kontrolle der Senderegel, keine Aussage über die mögliche
Wartezeit eines konkreten Firmwarelaufs.

Wird der Strom ausdrücklich ohne Lücke hinter N22 fortgesetzt,
passen in die verbleibenden 20.898 Takte vor dem letzten X noch
32 vollständige Bytes. Das sind N23 und zehn Bytes von N24.
Der nächste Index ist dann 276, bei durchgängigem Empfang ab
Ringanfang also 20 modulo 256. Bereits eine Pause vor N23 oder
N24 kann diese Zusatzrechnung ändern. Ein Gleichstand zählt nie.

## Zeitschranke aus den einzelnen Freigaben

Der [Prüfer](wait_creditflow.py) führt die Hostfunktionen für alle
259 Pakete mit drei Zeitfolgen aus. Er prüft durchgehend die
folgenden Regeln. N15 bis N19 sind ein zusammenhängender Block.
Ab N20 ist der Beginn von Paket j das Maximum aus dem Ende des
Vorgängers und dem Ende von LF der Antwort auf j − 5 plus 640
Takte. Vom Schreiben des LF in UDR bis zu diesem zweiten Termin
vergehen höchstens drei Zeichenzeiten, zwei für die UART und eine
für den Host. Ein Zeichen braucht 640 Takte. Weitere Sendepausen
sind ausgeschlossen.

Seien n die betrachtete G1-Zeile und m die Obergrenze für die
Belegung des Software-Senderings unmittelbar nach Veröffentlichung
von ACK n. Für ein älteres LF i im Ring müssen alle Antworten von
i + 1 bis n noch vollständig dahinter liegen. Ziehe deshalb ihre
Längen von m ab. Es gelten sieben Bytes bis N99 und acht ab N100.
Zusätzliche spätere Ausgaben können das frühere LF in der FIFO
nicht überholen.

* Bei einem Ergebnis von höchstens null ist LF i spätestens bei
  Veröffentlichung von ACK n an die Hardware übergeben.
* Bei einem positiven Rest d reichen d + 1 **vollständige**
  [X-Fenster](wait_xdrain.md) ab dem ersten X von n. Eines darf
  wegen belegtem UDR entfallen. Jedes weitere erfordert eine eigene
  Entnahme, solange das LF aussteht. Für diese Aussage genügt das
  Schreiben in UDR. Die zusätzliche leere TX-Auswahl ist entbehrlich.
  Vor dem ersten X muss der Sender bereits freigegeben sein, solange
  noch ein altes Byte aussteht.
* Für N17 und m = 28 bleiben für LF15, LF16 und LF17 höchstens 14,
  21 und 28 Bytes. Die Fenster 15, 22 und 29 reichen jeweils.
  **Fenster 30 wird nicht verwendet**, denn es reicht über die
  letzte X-Flanke hinaus. Das erklärt den Unterschied bei m = 29.

Es gelten die Betriebs-, Interrupt- und Besitzbedingungen der
[X-Fenster](wait_xdrain.md) für alle beanspruchten Schritte und
der [Zeitanker der fortgesetzten X/E-Linie](../solo_booking_scope.md).
Der Prüfer wiederholt am Timer1-Graphen den Mindestabstand
27 + 1.072 + 471 = 1.570 Takte. Er verwendet nur Innenabstände
derselben Linie. Beim [stehenden Ende](wait_forward.md) mit
Endenergie null, letzter Energiedifferenz höchstens 457.140 und
unveränderter letzter Periode beträgt der letzte Abstand mindestens
47.338. Ein bloßer Zeilenwechsel garantiert keinen Stillstand.
Es gelten reguläre Ausführung ohne Abbruch, keine Direktfahrt,
kein Verlust im maßgeblichen Vorlauf und unveränderte Reihenfolge
von Bestätigungen und Befehlen.

Von den 30 X-Schritten bleiben 29 Innenabstände. Die erste Zeile
der Tabelle erhält 45.530 Takte, die zweite 62.908 und die dritte
28 × 1.570 + 47.338 = 91.298. Bei Bezug auf ein späteres Fenster w
zählen nur die 30 − w verbleibenden Abstände. Dazu gehen noch die
22 eigenen Takte des Fensters ab. Die Auswahl vor der CLI liegt
noch vor dem Lesen des primären Zeitankers. Eingeschobene Dienste
im Fenster verkürzen die vom Anker aus bewahrte Periode nicht.

Beginnend mit der Zeit ab ACK n nimmt die Rechnung für jedes
Folgepaket den kleineren Rest aus bisherigem Leitungsende und
gegebenenfalls dessen eigener Freigabe. Dann zieht sie die
Paketdauer ab. Bei N17, stehendem Ende und m = 28 bleiben nach
den Paketen N18 bis N22 jeweils 77.218, 63.138, 49.058, 34.978
und **20.898** Takte. Erst bei N23 fehlt die Freigabe.

## Übrige Linien und Auftragsende

Der Prüfer untersucht alle 256 Bewegungen einzeln. N15 hat 1.402
X-Schritte, 133 kurze Linien haben 30 und 122 haben 31. Für jede
Linie mit m ≤ 28 liegen mindestens die nächsten drei Pakete vor
ihrem letzten X. Bei stehendem Ende sind es die nächsten fünf,
soweit noch vorhanden. Die geringste Reserve beim fünften Paket
ist 18.978 Takte bei N19. Die Rechnung unterstellt keinen tatsächlichen
Halt an jeder Grenze.

Für den Nachweis aller verbleibenden fünf oder weniger Pakete bei
stehendem Ende genügen für N15 sogar 63 Bytes und für N16 bis N268
jeweils die X-Schrittzahl minus zwei. N269 und N270 benötigen nur
noch vier bzw. drei Pakete bis einschließlich N273. Die abschließenden
Befehle M400, M114 und M104 haben 10, 10 und 14 Bytes. Für N269 und
N270 genügen 36 bzw. 45 Softwarebytes, weil die letzten erforderlichen
Freigaben schon bei ACK268 enden. Weitere Antworten werden dem Host
nicht als zusätzliche Eingabepakete angerechnet.

## Nachprüfung

Ab `research/task0032-ports` erhält `joint/wait_creditflow.py` wie
[wait_xdrain](wait_xdrain.md) die Referenzquelle, den Beobachter
und die vier Archive 2995, 1431, 3000, 1436. Die Prüfung wiederholt
deren vollständige Rechnung und vergleicht die Prüfsumme. Die
Planerzeit von 17.378 ist eine getrennte Bedingung aus
[wait_preheat](wait_preheat.md). Die acht [Tests](wait_creditflow_test.py)
vergleichen unter anderem die restlichen Zeiten mit der ausmultiplizierten
Hostregel, die Breite am Übergang N99 zu N100 und den letzten
zulässigen Fenstern. SHA-256 der sortierten JSON-Zeile mit LF ist
`cfd1cdc14f89a8db6f8949293bef3dc095d25734355e34f0bfb460e230c3cf8e`.

`conditional=True`, `runHistory=False`, `physicalAcceptance=False`,
`releaseProof=False`.
