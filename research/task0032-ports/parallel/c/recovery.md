# V1 · Was nach einem Fletcher-Fehler noch eintreffen darf

[Quellentest](recovery.py) mit [Zusatzfällen](recovery.inc) für
`tests/serial-protocol.py` aus c48c392c0f0d8cd2fa074e57079126c48d5ed70c,
separater Git-Bestand als einziges Argument, CPython 3.12 mit Assertions und C++11.
[Serverfolgen](../../joint/solo_host_pty.md) auf Forschungsbasis da1be986.
Die Fenster sind Ausschnitte. Der Fehler und die vollständige Wiederholung am
Stück sind Modellvorgaben. Der PTY-Versuch mit fehlenden Befehlen beobachtete
nach 64 Nullbytes zuerst **nur N48** bis zur Quittung. Die folgenden Grenzen
für eine größere erste Antwort sind zusätzliche Belastungsproben.

## Speicher ab Wiederöffnung

Gesunder nummerierter V1-Strom, ein offener Block mit S Byte, sonst keine
Ankünfte. Das letzte Fletcher-Byte der ersten Zeile (L Byte) ist mit 1
XOR-verknüpft. Die Nummer und die Form bleiben intakt. Die Firmware stellt
bei Veröffentlichung der Anforderung den Ring leer. Bei der Übergabe des LF
der Resend-Zeile an UDR öffnet sie ihn wieder. Das unnummerierte ok bestätigt
keine Bewegung. R ≤ S−L Altbytes können ab Wiederöffnung noch eintreffen.
Im Test wird der Rest vor und nach dieser
Grenze aufgeteilt. Die Quellprüfung zählt die Meldung über die Testausgabe
und treibt die UDRE-ISR für die komplette Anforderung. Die folgenden
Speicherwerte enthalten weder den Hardware-FIFO noch den Parserpuffer.

| Folge | S | R maximal | Bedarf R + 64 + S ohne Lesen | mindestens zu verwerfen oder auszulesen |
|---|---:|---:|---:|---:|
| N48–53, M105 hinten | 102 | 83 | 249 | 0 |
| N54–59 aus gap, M105 vorne, ein Z-Zug | 98 | 91 | 253 | 0 |
| N58–62, M105 vorne | 83 | 76 | 223 | 0 |
| N91–95, fünf G1 | 95 | 76 | 235 | 0 |
| N58–63, M105 vorne, sechs gleichzeitig offen angenommen | 102 | 95 | 261 | 6 |
| N85–90, sechs G1 gleichzeitig offen angenommen | 114 | 95 | 273 | 18 |

Für alle 522 Aufteilungen des alten Rests und 48 Gegenproben bestanden
die 570 Quellfälle. Bei bis zu 255 Byte wird jeder Befehl einmal quittiert
und einmal an den Test-Dispatch übergeben. Ein Duplikat danach löst nur
skip und ok aus. Die kurzen V1-Suffixe mit höchstens 19 Byte je Zeile
und einem gesetzten Markerbit pro Zeilenanfang enthalten keine 31
aufeinanderfolgenden Nullbytes. Die erste frische Zeile ist mit 64
Nullbytes sicher synchronisiert. Höchstens zwei Empfangsbesuche zu
je höchstens 127 Byte genügen bis zur ersten Annahme der Wiederholung.

In den 24 künstlich überfüllten Fällen setzt die RX-ISR beim 256. Byte
das Ringverlustbit 1. Der nächste geprüfte Abbruchpfad sperrt den
Dispatch, genau ein Transportstopp. Jede dieser Aufteilungen gelingt
mit einem Leseaufruf nach dem alten Rest oder mit Warten auf die erste
nummerierte Quittung der Wiederholung. Im zweiten Fall genügen für
beliebiges S ≤ 127 insgesamt R + 64 + L ≤ 191 Plätze. Das erneute
Senden der übrigen Zeilen darf dann erst nach Annahme der ersten beginnen.

## Zeitfenster für A und D

[Rechnung und Gegenproben](recovery_bounds.py), aktive Assertions.
Zeitnull ist das Ende des beschädigten Prüfbytes. Nominal 16 MHz,
250 kBaud, 640 Takte je Byte in beiden Richtungen. Der [Sender](../../joint_start.py)
kann bei freiem UDR und Schieberegister zwei Zeichen unmittelbar
übernehmen. Der Quellpfad über GCodeInput::parseBinary, Com::printErrorFLN,
UsbSerial::write und tryWriteResendSpan benötigt 22 Diagnosebytes und
bei zweistelliger Nummer 13 Bytes bis einschließlich Marker. Erfolgreicher
TX vorausgesetzt, erreicht dieser UDR frühestens bei **+21.120**.
Erst nach allen 39 Zeichen endet das unnummerierte ok, frühestens bei
**+24.960**. Eine Hostreaktion und der Weg zurück kommen hinzu.

Bei lückenloser Fortsetzung enden 32 Altbytes strikt vor der frühesten
Marke, sofern der Rest so lang ist. Unter der strengen Zwei-Platz-Grenze
können noch zwei davon in Hardware stehen. Alle übrigen sind verworfen
oder bei der Anforderung gelöscht. Ein RX-Vektor, der UDR schon gelesen
hat, kann zwischen Lesen und Ringspeicherung weder von der Marker-ISR
noch vom Vordergrund überholt werden. Beide UART-Vektoren laufen ohne
Verschachtelung. Umgekehrt zählen erst während der Marker-ISR beendete
Zeichen vorsorglich zum neuen Rest. Ein DOR oder eine frühere Verletzung
der Zwei-Platz-Grenze ist von D getrennt zu prüfen.

Für d zu entfernende Altbytes genügt, dass das (d+2)-te Altbyte strikt
vor +21.120 endet. Für N58–63 darf bis zum achten Altbyte zusammen eine
Zusatzpause von **15.999 Takten** anfallen, für N85–90 bis zum zwanzigsten
**8.319 Takte**. Ein Takt mehr führt in dieser Rechnung zum Gleichstand.
Alle 1.092 Längenfolgen mit einem bis sechs Befehlen zu 7, 15 oder 19 Byte
erfüllen die zweite Grenze bei entsprechend begrenzter Pause. Bei bis zu
fünf Befehlen ist die Pausenbedingung für den Ring entbehrlich.

Bei längeren Lücken und maximal 95 alten Bytes ist ohne Auslesen erstmals
das **161. neue Byte einschließlich Synchronisation** gefährdet, bei
lückenloser Wiederholung +103.040 Takte ab deren erstem Startbit. Bis
dahin alle sechs bzw. 18 nötigen Entnahmen abzuschließen genügt.
Der Kredit von 127 Byte garantiert keine Sechsergrenze. Bei höchstens
120 alten Bytes (L ≥ 7) kann bereits Byte 136 bei +87.040 betroffen
sein. Die tatsächliche Vordergrundbedienung, USB-Laufzeit und Zulässigkeit
solcher Sendefolgen sind gesondert nachzuweisen. Kein ab Start erreichbarer
Überlauf gezeigt, keine Hardwareprüfung, releaseProof=False.

### Lücke und zweite oder dritte Anforderung

Für die geprüfte Vorwärtslücke und für erneute Nachforderungen fehlen die
22 Diagnosebytes. Bei zweistelligem N erreicht das 13. Präfixbyte UDR
frühestens nach **7.040 Takten**, das LF des ok endet frühestens nach
**10.880 Takten**. Zeitnull ist das Ende des lückenerkennenden Pakets,
bei der zweiten oder dritten Anfrage die Veröffentlichung des TX-Blocks.
Für jede neue Sperre wird der Software-Ring geleert. Bereits in der UART
oder im Hostkanal wartende Zeichen können weiter ankommen.

Falls bis zur Marke der i-te erwartete Altbyteabschluss spätestens bei
i × 640 liegt, sind zehn strikt vorher fällig und mindestens acht erledigt
(jeweils begrenzt auf den vorhandenen Rest, zwei Hardwareplätze abgezogen).
Im [Lückenfall](../../joint/solo_restart_six.md) ergeben 91 mögliche
Restbytes und 83 neue Bytes bis zur ersten nummerierten Quittung höchstens
174 Plätze ohne und 166 mit dieser Zusatzbedingung. Bei einem angenommenen
Rest von 95 und 102 Wiederholungsbytes plus Synchronisation genügen sechs
verworfene Zeichen, also bis zum achten Altbyte zusammen 1.919 zusätzliche
Takte. Bei 114 Wiederholungsbytes fehlen trotz acht verworfener Zeichen
noch zehn Entnahmen. Mit R ≤ 87 sind sie vor dem 169. neuen Byte
(+108.160 Takte ab erstem Startbit) hinreichend.

Bei wiederholter Anfrage ist ein alter Wiederholungsblock selbst mit
Synchronisation zu zählen. Aus dem Zeitablauf allein folgt keine Zustellung
bis zur nächsten Anforderung. Rein rechnerisch passen auch drei verzögerte
Einzelantworten à 64 + 19 Byte zusammen in 249 Plätze, sofern keine
sonstigen Bytes eintreffen. Bereits zwei verzögerte Antworten à 64 + 114
übersteigen ohne Entnahmen die Kapazität um 101. Diese Gegenprobe setzt
weder eine solche Serverreaktion voraus noch beweist sie deren Erreichbarkeit.

## Drei Grenzen der Wiederholung

[Prüfer](recovery_fault.py) mit [27 Quellfällen](recovery_fault.inc),
derselbe Firmwarebestand wie oben. Die zehn zusätzlichen Zeitlagen
verwenden das USART-Modell aus demselben Git-Objekt. Der Test hält
die Ereignisfolge an der Schnittstelle zur Empfangs-ISR fest. Zeiten
des Antwortbudgets sind vorgegebene Millisekunden der Testuhr.

### Alte Bytes und Ablauf des Antwortbudgets

Nach dem ersten angeforderten N58 wird die Übergabe der Anforderung
beobachtet. Der Befehlspuffer bleibt aufnahmebereit. Vor 64 Nullbytes
und dem richtigen M105 stehen 56 oder 57 alte Bytes, ein Ausschnitt
aus drei N59 ohne hinreichende Nullfolge.

| Alte Bytes | Erster Empfangsbesuch | Ergebnis |
|---|---|---|
| 56 | 1.999, 2.000 oder 2.001 ms | Alle 127 Bytes und Annahme mit einer Anforderung |
| 57 | 1.999 ms | Letztes Byte beim zweiten Besuch bei 2.000 ms angenommen |
| 57 | 2.000 oder 2.001 ms | Ein Byte fehlt im Parser, zweite Anforderung verwirft den Ringrest. Neue Antwort gelingt |

Eine vollständige Belegung des Rings mit der richtigen Antwort genügt
also nicht. Beim Ablauf der **Wartezeit** kommt es darauf an, ob der
Empfangsbesuch den Befehl noch vor der Zeitprüfung zulässt. Getrennt
davon muss in der **Sendephase** die Übergabe der Anforderung rechtzeitig
beobachtet werden. Die [bestehende Festlegung](https://github.com/Nibbels/Repetier-Firmware/blob/c48c392c0f0d8cd2fa074e57079126c48d5ed70c/docs/communication.md#L20-L25)
bleibt unverändert. Eine falsche Nummer oder erneut fehlerhafte Antwort
bei 1.999 ms startet keine neue Frist. Die dritte korrekte Antwort
gelingt. Nach drei erfolglosen Anforderungen folgt der definierte Stopp.

### Fehlendes M105 und Formatwechsel vor M400

N57 ohne N58, danach N59, führt zur Anforderung von N58. Die
synchronisierte Folge N58, N59 wird einmal zugelassen. Eine abweichende
Nummer mit falscher Prüfsumme kann die erwartete Zeile nicht belegen.

Im gesunden Strom ist die Reihenfolge V1 N227, V1 N228, ASCII N229 M400,
V1 N230 M114 und V1 N231 M104 S0 zulässig. Die [Prüfung der Rohform](https://github.com/Nibbels/Repetier-Firmware/blob/c48c392c0f0d8cd2fa074e57079126c48d5ed70c/Repetier/ResendEnvelope.h#L18-L28)
verlangt für eine Nachforderung bereits dasselbe etablierte Format.
Beim [Empfang einer Wiederholung](https://github.com/Nibbels/Repetier-Firmware/blob/c48c392c0f0d8cd2fa074e57079126c48d5ed70c/Repetier/GCodeInput.cpp#L811-L831)
bleibt diese Bedingung bestehen.

* Fehlt N228 vor dem ASCII-M400, ist N229 selbst beschädigt oder
  folgt ein beschädigtes N230 auf das intakte M400, endet der
  Quelltest sofort mit Unreplayable.
* Fehlt allein N229 und kommt N230 an, belegt ein gültiger Binärbefehl
  die Lücke. Die Anforderung N229 ist zulässig. Das bytegleiche
  ASCII-Original N229 wird jedoch in der binären Wiederholung verworfen.
  Keine Ausführung ab N229, nach drei Versuchen Exhausted.
  Der Test setzt voraus, dass N230 vor der Quittung von N229 eintrifft.
  Ob der Server diese Reihenfolge im Fehlerfall erzeugt, ist offen.

Die letzte Kombination grenzt den zugesicherten Reparaturumfang ein.
Sie ist kein Nachweis eines unerkannten Fehlers oder eines UART-Verlusts.
Eine Aufweichung der Formatbindung ist durch die Ergebnisse nicht begründet.

### FIFO-Frist und Überlauf

Zeitnull ist das Ende des ersten Bytes des V1-M105. Die vier
Byteenden liegen 640 CPU-Takte auseinander, die Startdetektion jeweils
608 Takte vor dem Ende. Eine erste UDR-Lesung bei +1.279 erfüllt die
strenge Zwei-Platz-Bedingung. Bei +1.280 und +1.311 ist diese Bedingung
verletzt, alle vier Zeichen bleiben hier erhalten. Bei +1.312 entscheidet
die Reihenfolge im Gleichstand. Bei +1.313 geht in beiden Reihenfolgen
das dritte Byte verloren, der vierte Wert trägt DOR. Die Folgelesungen
werden im Prüfer früh genug angesetzt, um diesen einen Fall zu isolieren.

Die Quellfälle prüfen DOR sowie getrennt FE und UPE bei gesundem Empfang,
während der Sperre und nach Wiederöffnung. Jeder dieser Fehler bleibt
gespeichert und verhindert weitere Befehlsausführung, auch mit späterem
intaktem M105. Ohne Fehler gelingt die entsprechende Gegenprobe.
Die Zeitlagen sind vorbereitet. Die Erreichbarkeit eines solchen
Leseabstands im Druck ist eine gesonderte Frage für A und D.

## Alle Positionen der gepufferten Folge

[Prüfer](recovery_stream.py) und [Quellfälle](recovery_stream.inc),
als Modul `parallel.c.recovery_stream` ab `research/task0032-ports`
mit separatem c48c392c-Git-Verzeichnis. Jeder der 443 Testprozesse
beginnt mit N14 M110 und der ursprünglichen Reihenfolge ab N15.
Der Prüfer entnimmt jeden zugelassenen Befehl einmal. Er prüft die
Wiederaufnahme bis N232, ohne die Motoren oder Zeitabläufe abzubilden.
N232 M140 S0 ist der zusätzliche Abschaltbefehl des Heizmodells.
Die Serverfolge selbst endet mit N231.

| Eingriff an genau einer Stelle | Wieder bis N232 angenommen | Unreplayable | Nach erstem Original weiter wartend |
|---|---:|---|---|
| Letztes Prüfbyte verändert, bei ASCII letzte Prüfziffer | 215 von 218 | N15, N229, N230 | keine |
| Zeile fehlt, die unmittelbar nächste Zeile trifft ein | 213 von 217 | N15, N228, N230 | N229 |

Die erste gültige nummerierte Zeile ist nötig, um nach M110 überhaupt
einen Wiederholungsmodus festzulegen. An jeder reparierbaren Stelle
folgen auf die Anforderung 64 Nullbytes und das bytegleiche Original,
danach regulär alle folgenden Zeilen. Der Lückentest wiederholt damit
auch die Zeile, die die Lücke erkennen ließ. Für N229 weist der obige
Test den Verlauf bis zum Stopp nach. Ohne eine folgende Zeile fehlt dem
Empfänger der Hinweis auf die Lücke. Der Gegenfall ohne N232 ließ nach
einem leeren Besuch N231 als letzte bestätigte Nummer stehen.

Im Duplikatlauf folgte jeder der 218 Annahmen sofort dieselbe Zeile.
Kein zweiter Eintrag, jeweils skip und unnummeriertes ok. Dieses
Verhalten ist nur eine Empfängerprobe. Bei ausgebliebenen Antworten
ließ der [beobachtete Server](../../joint/solo_host_pty.md) nach dem
zweiten wait weitere Nummern folgen.

**Bedingte V2-Gegenprobe.** Nur N229 ist als zehn Byte langes
nummeriertes Binary V2 mit M400 kodiert. Alle sechs wiederholten
Eingriffe an N228, N229 und N230 gelangen. V1 und V2 haben gemeinsamen
ReplayMode Binary. Das bestätigt die Ursache am Wechsel zu ASCII.
Diese Variante ist keine gemessene Serverausgabe, keine Änderung der
Firmware und keine Empfehlung zur Änderung der Vertrauensregeln.

## Nur als Gegenprobe mit größeren V2-Paketen

Der [V2-Prüfer](recovery_v2.py) erzeugt zu denselben V1-Feldern und
Nummern eine zweite Feldmaske null und 16-Bit-G/M. M105 umfasst
jetzt 10, der betrachtete G1 mit E 22 Byte. Es gilt dieselbe
[Ringprobe](recovery.inc) wie oben mit höchstens 127 Kreditbytes,
beschädigtem Fletcher-Endbyte und sofortiger Vollwiederholung nach
64 Nullbytes. Das ist eine vorbereitete Variante. Der gemessene
Server verwendete hier V1.

| V2-Fenster | Offen | Alt maximal | Bedarf vor Entnahmen | Nötige Entnahmen | Erstes gefährdetes Wiederholungsbyte |
|---|---:|---:|---:|---:|---|
| M105 und vier G1 ab N58 | 98 | 88 | 250 | 0 | keines |
| M105 und fünf G1 ab N58 | 120 | 110 | 294 | 39 | 146 bei +93.440 |
| Fünf G1 ab N91 | 110 | 88 | 262 | 7 | 168 bei +107.520 |

Gezählt wird ab dem ersten Startbit der Nullfolge bei 640 Takten pro
Zeichen. Selbst fünf V2-Bewegungen verlangen im ungünstigsten Fall
sieben verworfene oder gelesene Bytes. Dafür reicht in der
[Markerrechnung](#zeitfenster-für-a-und-d) eine Gesamtpause bis
zum neunten Altbyte von höchstens 15.359 Takten. Bei der Sechserfolge
mit M105 garantiert die Rechnung selbst ohne Pause nur 30 statt
39 verworfener Zeichen. Bei den dann noch höchstens 80 alten Bytes
genügen neun weitere Entnahmen vor dem 176. neuen Byte. Sechs G1
zu 22 Byte wären mit 132 Byte bereits außerhalb des Sendekredits.

Alle 289 Aufteilungen und 92 Gegenproben der V2-Variante sowie die
570 V1-Fälle wurden gemeinsam geprüft. Bei den 46 künstlichen
Überfüllungen in V2 bleibt das Ringverlustbit gesetzt. In allen
46 Fällen helfen sowohl die Entnahme des alten Rests vor der
Wiederholung als auch die erste Wiederholungszeile einzeln bis
zur nummerierten Antwort. Kein erreichbarer Verlust im Druck belegt.
Aufruf ab `research/task0032-ports` über `parallel.c.recovery_v2` mit
dem separaten c48c392c-Git-Verzeichnis als einzigem Argument.

## Zwei verspätete Fenster und fehlerhaftes N48

[Prüfer](recovery_delayed.py) und [Empfängertest](recovery_delayed.inc).
Ab `research/task0032-ports` erhält das Modul
`parallel.c.recovery_delayed` die Git-Wurzel mit beiden
[gebundenen Quellständen](source_contract.py). Aktive Assertions.
Je 675 Fälle auf c48c392c und 1f6acee1. Keine AVR-Zeitmessung.

Der [PTY-Versuch](../../joint/solo_host_pty.md) belegt zwei tatsächliche
Bytefolgen. Die Bezeichnungen gap und ack in der Tabelle kennzeichnen
ausschließlich die verwendeten Daten. Der **kombinierte** Ausfall ist
eine Gegenprobe. Die Annahmen lauten, dass nach dem geprüften N47 zwei
wait zu den beobachteten Zusatzzeilen führen, dass beide Blöcke auf dem
Weg zum Drucker verzögert sind und dass N48 jetzt entweder ein defektes
Fletcher-Endbyte hat oder ganz fehlt. Im zweiten Fall ist N49 die
erste erkannte Zeile. Nach der Anforderung beginnt der Sender wie im
beobachteten Lückenfall mit 64 Nullbytes und wartet nach dem 19-Byte-G1
N48 auf dessen Quittung. In beiden Fällen bleiben die übrigen
Originale vor der Wiederholung auf dem Draht.

| Daten | Eingriff | Rest bis N59 höchstens | Mit 83 neuen Bytes | Freie Plätze |
|---|---|---:|---:|---:|
| gap, 102 + 98 | N48 Prüfsumme falsch | 181 | 264 | −9 |
| gap, 102 + 98 | N48 fehlt | 162 | 245 | 10 |
| ack, 102 + 86 | N48 Prüfsumme falsch | 169 | 252 | 3 |
| ack, 102 + 86 | N48 fehlt | 150 | 233 | 22 |

Der Test variiert, wie viele Altbytes im RX-Interrupt erst nach der
Übergabe des Anforderungs-LF an UDR verbleiben. Der Befehl N48
wird erst nach der vollständigen Wiederholung angenommen. Bei
172 Altbytes ist der Ring vollständig belegt. Zwei Besuche mit je
127 entnommenen Bytes und ein dritter für das letzte Byte genügen.
Bei 173 Altbytes fehlt dem letzten Prüfbyte der freie Platz. Bei
181 trifft es bereits **Byte 75** der Wiederholung, also N48 Byte 11.
Bei lückenloser Wiederholung endet es 48.000 Takte nach deren
erstem Startbit. Die neun Fälle 173 bis 181 stoppen nach N47 wegen
des vollen Softwarerings. Das Verlustbit ist 1. Kein Hardware-DOR.
Je ein vorheriger regulärer Empfangsbesuch nach dem Altbestand und
vor der Wiederholung genügt in allen neun Fällen. Alle übrigen
657 Fälle kommen ohne diesen zusätzlichen Besuch bis einschließlich
N59. Nach der Quittung N48 werden N49–54 und N55–59 als zwei Gruppen
unter dem Kredit von 127 Bytes eingeliefert. Diese Aufteilung ist
eine Testvorgabe.

**Grenze am Draht.** Bei identischer Baudrate in beiden Richtungen,
intakter Zwei-Platz-Frist und derselben [ersten Diagnose](#zeitfenster-für-a-und-d)
werden mindestens neun Restbytes verworfen, wenn das elfte Altbyte
strikt vor dem frühesten Marker bei +21.120 endet. Nullpunkt ist das
Ende des defekten Fletcher-Bytes. Bis zum elften Altbyte sind somit
insgesamt 14.079 Takte an Zusatzpausen zulässig. Gleichstand bei
14.080 genügt für diese Rechnung nicht. Lückenlos fallen mindestens
30 Bytes fort. Es verbleiben höchstens 151 + 83 = 234 Plätze Bedarf.
Die neun vorbereiteten Stoppfälle sind **keine** ab Reset nachgewiesenen
Ausfälle. Sie setzen sowohl stark verspätete Altbytes als auch einen
lange ausbleibenden Empfangsbesuch voraus. Die entgegengesetzte
[frühere Rechnung](../../joint/solo_window_ring.md) mit 174 Plätzen
betrifft ein vollständig verlorenes erstes Fenster und N54 als Auslöser.
