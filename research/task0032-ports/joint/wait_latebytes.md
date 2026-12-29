# X44 · Die letzten Bytes vor dem Bewegungswechsel

**Im V2-Modell endet jedes Paket N21 bis N273 vollständig vor der
letzten X-Flanke der Bewegung, deren Bestätigung es freigegeben hat.**
Damit kann bei der regulären Heizfreigabe nach ACK n für n = 17 bis
269 während **aller** Byteenden von Paket n + 4 weder eine leere
Bewegungsqueue noch ein schon aktiver Bewegungsauftrag n vorliegen.
Ein älterer Auftrag kann aktiv sein. Die Überlappung selbst ist offen.

Für ACK17 und N21 endet das 22. Byte spätestens vor X29 von N16.
Bis X31 bleiben unter den bisherigen Bedingungen mindestens 13.012
Takte. Für alle 253 Zuordnungen zusammen beträgt die kleinste Reserve
vor dem jeweiligen letzten X **3.978 Takte**.

Der [Prüfer](wait_latebytes.py) verwendet die Bedingungen von
[wait_backlog](wait_backlog.md) einschließlich der geordneten
X-Schritte der Referenzfahrt, der vollständigen
[X-Fenster](wait_xdrain.md) und des [Hosts](wait_wireprefix.md) ohne
zusätzliche Sendepause. Nach ACK15 stehen höchstens elf Softwarebytes
an. In je fünf aufeinanderfolgenden Antwortabständen zusammen und
kürzeren Anfangsstücken ab ACK15 kommen höchstens 18 Zusatzbytes dazu.
Diese Bedingung umfasst sämtliche Statusausgaben. Die erfolgreiche
reguläre Bewegung mit X als Primärachse, eingehaltenen Energiegrenzen
und erhaltenen Timerfristen wird vorausgesetzt.

## Die Belegung bei der Planung entscheidet

Sei i = n − 1. Das LF von ACK i gibt Paket i + 5 frei.
Entscheidend ist der Parameter `occupancy` beim Planen von i. Er wird
in `PrintLine::prepareQueueMove` **vor** einer möglichen Zusammenlegung
bestimmt. Das ist weder die Belegung bei der späteren Aktivierung
noch die Zahl der noch ausstehenden logischen G1.

### Höchstens vier Plätze

Bei neuer Aufwärmphase setzt der Planer den Parameter auf vier.
Andernfalls nimmt er die aktuelle Belegung. Bis einschließlich vier
erzwingt `paceShortMove` mindestens 150.000 Takte für die Berechnung
des Sollintervalls. Unterhalb von 250.000 Takten beträgt das größte
positive Gewicht (4 − 2) / (4 + 1) = 2/5. Mit Eingang null ergibt sich
250.000 − 100.000. Bei null oder einem Eintrag ist das Gewicht negativ.
Größere Eingangswerte ab der Schwelle bleiben erhalten. Auch die
Sonderbehandlung sehr kleiner Vorschübe liegt darüber.

| X-Schritte | Abgeschnittenes Intervall mindestens | vMax höchstens in Schritten/s | Periode mindestens in Takten |
|---:|---:|---:|---:|
| 30 | 5.000 | 3.200 | 5.000 |
| 31 | 4.838 | 3.307 | 4.839 |

Der Prüfer rundet die Zwischenwerte auf binary32. Die Achsengrenzen
können das Intervall nur verlängern. Die korrigierte ganzzahlige
Division ergibt ⌊16.000.000 / Intervall⌋. Die Nachschubschätzung
kann dieses vMax nur senken.

### Mehr als vier Plätze

Jetzt lässt sich ein Teil der Senderarbeit **vor** die erste eigene
Flanke von i verlegen. Die [Befehlssperre](wait_job_e.md) verhindert
den Eintritt in den Planer, solange ACK i noch aussteht. Ein
erfolgreiches `tryWriteSpan` führt nach der Veröffentlichung auch
`armTransmit` aus. Bei der Belegungsprobe ist ACK i daher bereits
freigegeben oder entnommen.

Von den alten Plätzen sind höchstens vier Aufwärmeinträge. Wegen
der [FIFO-Reihenfolge](wait_occupancy.md) ist der letzte alte Platz
der Bewegungsplatz von i − 1. Wäre er bereits entfernt, müssten auch
alle älteren Plätze entfernt sein. Nur der vorderste Platz darf
aktiv sein. Somit steht **jedes** X-Fenster von i − 1 noch zur
Verfügung, selbst wenn Timer1 gleich nach der Probe übernimmt.

* Bei i = 16 reichen auf N15 bereits 64 der 1.402 Fenster für
  alle 63 Softwarebytes bis LF16 und einen anfangs belegten UDR.
* Ab i = 17 ist vor X1 von i − 1 das vom LF von i − 2 freigegebene
  Paket schon vollständig übertragen. Das folgt induktiv aus der
  vorherigen Rechnung, beginnend mit [N20 vor Ende von N15](wait_wireprefix.md).
  Auch in UDR kann deshalb kein Byte bis zu diesem LF mehr warten.
  Bis zum LF von i bleiben inklusive eines eventuell in UDR wartenden
  Bytes höchstens zwei Antworten und der Zusatztext, also 8 + 8 + 18
  = 34 Bytes. Mindestens 30 Fenster gehören noch zu i − 1.
* Das letzte Fenster von i − 1 reicht über dessen letzte steigende
  Flanke hinaus. Für eine Frist **an dieser Flanke** wäre es unzulässig.
  Hier zählt der Stand vor X1 von i. Der [Timer1-Graph](wait_job_e.md)
  erlaubt nur eine X-Flanke je Aufruf. Auch beim direkten Anschluss
  endet das letzte Fenster daher rechtzeitig. Selbst wenn dort gerade
  ein Byte geschrieben wurde, berechnet der Prüfer bei X1 von i
  erneut ein belegtes UDR. Für maximal vier verbliebene Softwarebytes
  genügen so **fünf eigene Fenster**.

## Wiederholung, Anschluss und geteilte Timerzeit

`storeRepeat` verlangt gleiche Deltas und gleiches vMax. Es prüft
auch unter Interruptsperre erneut, dass noch mindestens drei Plätze
vorliegen. Ist die Queue inzwischen zu kurz, wird i separat eingereiht.
Beim Zusammenlegen bleiben beide logischen Wege erhalten.
`finishQueuedSegment` setzt erst nach der ersten Hälfte
`FLAG_REPEAT_DONE`, lädt das volle primäre Delta und initialisiert
Pfad und Energie erneut. Ein bereits verdoppelter Platz lässt sich
kein drittes Mal zusammenlegen. Ist i − 1 selbst die zweite Hälfte,
stehen bei der tiefen Planung auch deren eigene Fenster noch aus.
Die Rechnung schreibt dem Übergang zwischen den Hälften **null Takte**
gut. Sie verwendet weder für Wiederholungen noch für benachbarte
Plätze eine angenommene Pause oder einen Halt.

Die Nachplanung ändert Anschlussgeschwindigkeiten und das erreichbare
Energieniveau. Sie erhöht kein veröffentlichtes vMax. Die Rechnung
benötigt keinen bestimmten Wert von `reserveQueuedExit`. Bei frischem
Start, Wiederholung und nahtlosem Anschluss prüft die Initialisierung
die Eintrittsrate gegen vMax. Die Intervallskala ist null oder
mindestens 1.024 und kann die Zielrate nur reduzieren. Der normale
Energieschritt bleibt unter dem größeren von bisheriger und gewünschter
Energie oder erreicht diesen Wert. Auf der Bremsrampe nimmt die Energie
ab. Eine wiederverwendete Periode stammt aus derselben Bewegung.
Damit sind bei regulärem Profil beide ganzzahligen Wurzeln höchstens
vMax. Für einen positiven Summennenner d gilt die exakte Periode
⌈32.000.000 / d⌉ mit d ≤ 2 × vMax. Bei zwei Nullwurzeln hat das
Ruhedreieck einen Nenner von höchstens vMax.

Für Innenabstände gilt die [Zeitankerbedingung](../solo_booking_scope.md#warum-ein-zwischenvergleich-keine-zeit-zurückholt).
Die letzte TX-Auswahl liegt vor der CLI und vor der primären
Zählerprobe. Der fortgesetzte Schritt fordert Periode plus Anker an.
Bei vorzeitigem Vergleich mit TOP p bleibt vom Ziel D der Rest D − p.
Nach p + 1 Takten übernimmt der Zwischendienst D − p − 1. Bei sichtbarem
altem Flag bleibt D + 1 gespeichert und der Dienst übernimmt wieder D.
Die Rechnung verlangt synchronen CTC ohne Vorteiler, kohärente Zugriffe,
sichtbare Flags und unveränderten Besitz auch über alle Teilvergleiche.
Kein Verwerfen des Restes, unerkannter Umlauf, Abbruch, Direktweg
oder Pausenwechsel. Die Sollperiode allein wäre ohne diese Bedingungen
keine Schranke des Flankenabstands.

## Frist für das ganze Paket

Sei m die bisherige Mindestreserve vom Ende des vorigen Pakets bis
zum letzten X der vorigen Bewegung. Für i = 16 beginnt sie bei 862.666
Takten. Bei x eigenen X-Schritten, w nötigen Fenstern, Innenabstand G
und Paketlänge L in Bytes ist die neue Reserve mindestens

`min(m + (x − 1) × G, (x − w) × G − 22 − 3 × 640) − L × 640`.

Bei geringer Belegung genügt wie in [wait_backlog](wait_backlog.md)
die eigene Antwort samt Zusatztext, maximal 26 Fenster. Das vorige LF
hat UDR bereits verlassen. Bei höherer Belegung gelten die fünf Fenster
von oben. Pro Zeile wird das kleinere Ergebnis beider Fälle an die
nächste Zeile weitergegeben. Der Fall darf bei jedem G1 wechseln.

| Belegung bei Planung | Engster Innenabstand der maßgeblichen Zeile | Kleinste Reserve vor dem letzten X |
|---|---:|---:|
| Bis vier | 5.000 | 3.978 |
| Ab fünf, regulärer X/E-Weg | 1.570 | 23.228 |
| Ab fünf, nur allgemeine Timer1-Schranke | 666 | 628 |

Auch bei der schwächeren dritten Zeile bleibt die erste Zeile an die
Zeitankerbedingung gebunden. Ein zusätzliches belegtes Fenster bei
30 Schritten würde im ersten Fall zu −1.022, im dritten zu −38
Takten führen. Die Zuordnung von UDR und Vorgängerfenstern ist
also wesentlich.

## Reichweite und Nachprüfung

Bei der regulären Heizfreigabe nach ACK n ist i mindestens eingereiht
oder der [Planer wartet mit voller Queue](wait_backlog.md). Im ersten
Fall steht das letzte X von i im ganzen Paket noch aus. Im zweiten
Fall bleiben ab dem Volltest mindestens 30 ältere Plätze belegt.
Wurde auch n selbst schon veröffentlicht, gilt die Rechnung für
dessen eigenes Paket n + 5 bis n = 268 erneut. Eine Bestätigung
allein belegt diese zusätzliche Veröffentlichung nicht.

Nur bei verlustfreiem Empfang bis zum jeweiligen letzten erkannten
Start folgen außerdem aus dem [Empfangsmodell](wait_arrival.md)
mindestens 19 UDR-Lesungen bei den 250 Paketen mit 22 Bytes, sieben
bei N271 und N272 und elf bei N273. Die Entnahme des ganzen Pakets,
seine Annahme durch den Parser und die aktiven Timer1-Wege bleiben
offen. Aus den 253 Zuordnungen entfällt kein Adresspaar bedingungslos.

Der Prüfer erhält die [gebundene Quelle](../solo_auto.md#wiederholen)
und die JSON-Zeile von [wait_backlog](wait_backlog.md). Er prüft deren
SHA-256, wiederholt die Belegungsrechnung und kontrolliert die
Quellstellen einschließlich vier absichtlicher Gegenproben. Die
[Tests](wait_latebytes_test.py) prüfen unter anderem alle 65.024 kurzen
Divisoren, die zwölf geometrisch gleich langen Nachbarpaare mit
gemeinsamem Platz als Möglichkeit, den geteilten Timer und beide
Hostgrenzen in absoluten Takten. SHA-256 der sortierten JSON-Zeile
mit LF ist `6b438ae99df4b1b6c6c7eadd5fa341dcd863726bb40d2f8b9bcc55256b3cfb4b`.

`conditional=True`, `prepared=True`, `firstGapOnly=True`,
`runHistory=False`, `physicalAcceptance=False`, `releaseProof=False`.
