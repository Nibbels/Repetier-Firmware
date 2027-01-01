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
