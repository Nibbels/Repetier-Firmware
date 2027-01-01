# X44 · Nachschub am letzten ausführbaren E-Auftrag

[Der Prüfer](reloc_tail.py) verbindet [Bs zwei mögliche Endlagen](https://github.com/Nibbels/Repetier-Firmware/blob/d9390045f541f077a711130020d97b95c3238bcf/research/task0032-ports/parallel/b/final_arm.md)
mit [Ds Zeitrechnung](https://github.com/Nibbels/Repetier-Firmware/blob/9ba1fcd3ffa4f0ec5063ce81da873b265f6b9774/research/task0032-ports/parallel/d/before_current.md)
und den Verläufen von [reloc_capture](reloc_capture.py). Bezug T ist
der Schreibzugriff auf die Zahl der Queue-Einträge bei der letzten
Entnahme vor der Pause im unveränderten Lauf. Einheit CPU-Takte bei
16 MHz. Die Verschiebung betrifft nur das erste Startbit des Wiederanlaufs
und darf frühestens bei T − 771 beginnen. Die [beiden Versuche vor
diesem Fenster](reloc_refill.md) haben einen anderen Vorlauf.

## Bedingte Grenze

Im lokalen Programm 9c95d83b liefert die neue Graphrechnung 38.223
Zustände für Timer1 und 47 für RX. Die sieben Funktionsbereiche sind
mit Namen, Anfang, Länge und den im bisherigen Prüfer verlangten
Befehlen gebunden. Die Entnahme schreibt bei 0x31eaa auf 0x1697.
Die Beobachtung folgt bei 0x31eae. Der geschützte letzte Abschnitt
der Vorhaltänderung, der offene Abschnitt und die geschützte Entnahme
brauchen mindestens 71 + 36 + 25 Takte. Das erste geänderte Byte
wirkt frühestens bei T − 131. Der alte E-Auftrag ist dann geschützt.
Ab Start T − 664 bleibt auch die Entnahme selbst zeitlich gleich.

Vorausgesetzt sind der ungestörte stehende Ausgang bei aktivem
Advance mit Intervall 36, normale Prioritäten im wachen Prozessor,
leerer Empfänger, gültige Speicherzugriffe, keine zusätzlichen
E-Buchungen oder Timeränderungen und keine anderen veränderten
Eingaben vor der ersten RX-Auswahl. Im Modell wirken Startbits erst
beim Byteende. Bis zur Auswahl sind keine anderen direkten Leser von
UCSR0A oder UDR0 erreichbar. Jeder der vier RX-Wege liest nach 33
und kehrt nach 66 bis 82 Takten zurück.

* Ändert RX die Entnahmezeit, liegen vor der frühesten folgenden
  TX-Auswahl am kritischen Timer1-Schnitt mindestens
  −131 + 66 + 25 + 235 + 207 = 402 Takte relativ zu T.
* Bleibt die Entnahmezeit gleich, sind es mindestens 235 + 207 = 442.
  Ein bereits vor +402 anstehender, freigegebener COMPA hat Vorrang.

## Gemessene Vorgeschichte in aligned und pause

T = 145.990.040. Vom Ende des vorletzten Timer1 mit X-Flanke bis
zur letzten X-Flanke liegen 46.925 Takte. Schon diese Untergrenze
übertrifft die für die beiden engeren Endlagen angesetzten 26.508.
Am Leerstand gilt Netto 164, Saldo −1, Vorhalt 0. Der vorige Puls
ging rückwärts, ihm folgte noch eine leere Bedienung. Am Ende steht
ein einzelner Rückpuls mit passender Richtung aus. Das Flag wird bei
+40 fällig. COMPA beginnt bei +240, die E-Flanke steht bei +355,
RETI bei +471. Der folgende leere Dienst endet bei +3.008.

Verschiebt der erste neue Empfang die Pulsbedienung, muss er vor
COMPA gewinnen, spätestens bei +239. Also wird spätestens bei +272
gelesen, entsprechend höchstens 403 Takten Lesealter. RX endet bis
+321. Das zweite Byte kann frühestens bei +509 enden, mindestens
188 Takte später. Das ist eine Grenze bis zur ersten Empfangslücke
unter der genannten Bedingung. Sie sagt nichts über eine spätere
Lücke, neuen Vorhalt oder eine laufende Heizfreigabe aus.

Beim verlorenen Antwortfenster `ack` steht Z an der Entnahme
143.189.764 noch zwei Schritte auseinander. Verfügbare Zeit ab
vorigem RETI 46.664. COMPA ab +237, Flanke bei +352, RETI bei +468,
leer bei +2.959. Dieselbe Rechnung liefert 400 Takte Lesealter und
191 Takte Abstand. Auch bei `gap` ist Z um zwei Schritte versetzt.
T = 141.615.779, verfügbare Zeit 46.940, Flag +93, Auswahl +240,
Puls +355, RETI +471, leer +2.990. Für diesen Verlauf gilt ebenfalls
403 und 188. Sechs Veränderungen pro Fahrt an E-Zustand,
Flagzeit, Auswahlzeit, Verluststatus und altem Empfang werden erkannt.

## Wiederholung

CPython mit NetworkX 3.4.2 und aktiven Assertions. Zuerst
Firmware-Checkout und Ds Ordner `parallel/d` auf 9ba1fcd3.
Danach entweder `--pilot` mit dem Verzeichnis des versuchten X44
oder `--pair` mit Commit, beiden SHA-256 und beiden Archiven in
Reihenfolge Arduino und Native. Im Versuch wird der Graph nur
einmal ausgewertet. Für jede bereits geprüfte Rohspur folgen
`--trace`, Datei und SHA-256. Der Paarlauf verlangt Spuren des
getesteten Commits. Die Übertragung auf die neuen Originalarchive
ist offen.
