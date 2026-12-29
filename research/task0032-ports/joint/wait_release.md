# X44 · Welche kurze Z-Wartefolge nach dem X-Ende noch passt

**Bei drei oder mehr der letzten Z-Warteaufrufe scheidet die
gesuchte Folge zweier E-Rückpulse aus.** Das gilt für die drei,
vier und fünf Aufrufe ab Vergleich 14, 13 bzw. 12 auf dem
[geprüften Raster](wait_span.md). Für sechs gilt die
[frühere Rechnung](wait_end.md) einschließlich der dort genannten
weiteren Intervalle. Die kürzere Rechnung gilt bei I = 36.

Von den acht offenen Startfällen mit kurzer Vordergrundlücke ab
Vergleich 14 bleiben **drei**. Die E-Richtung ist in allen dreien
bereits rückwärts. Null ist der Eintritt in die Heizfunktion. Der
Zielpuls benötigt eine Auswahl zwischen −1.785 und −1.720 und einen
weiteren Schritt danach. Er erzeugt das Ziel 225 für diesen Schritt.

| Erster betrachteter Vergleich | Noch offen am Einstieg | Zielpuls | OCR0A am Einstieg |
|---|---:|---|---|
| 15 bei −5.962 | 3 Rückschritte | zweiter | 126 bis 145 |
| 16 bei −2.961 | 2 Rückschritte | erster | 173 bis 185 |
| 16 bei −2.961 | 3 Rückschritte | erster | 173 bis 185 |

Dies sind notwendige Bedingungen. Der [Vorbereitungsfall](wait_prior.md)
mit zwei Rückschritten und OCR0A = 184 bei Vergleich 16 bleibt
enthalten. Die volle Fahrt und die Ausgabe vor diesem Vergleich
sind hier nicht simuliert.

## Wann die E-Uhr frisch startet

Es gelten zusammen die [Bedingungen am stehenden X-Ende](wait_end.md),
die [letzte innere Aktualisierung](wait_forward.md) und die engere
Spalte der [kurzen Wartefolgen](wait_span.md). Der Vorhalt wird bis
spätestens zum Einstieg auf null gesetzt. Keine neue Buchung,
Entleerung, Änderung der E-Uhr oder anderer Besitzer. Vorwärts
gebuchte Grundmenge einschließlich ECMP, anfangs ausgeglichene
Bilanz, kein Zurücksetzen seit Beginn. Am Einstieg läuft kein A.
Die Fristen für laufende E-Dienste und beständigen Bedarf gelten
auch in der letzten X-Periode. Die vorherige E-Auswahl für die
Zeitfenster unten verwendet die geprüften normalen Puls- oder
Richtungswege mit unverändertem I.

Sei q die gebuchte Grundmenge abzüglich der vorzeichenbehafteten
physischen Schritte, h der Vorhalt und P = q + h der offene Saldo.
Bei q < 0 ist seit Beginn wenigstens ein physischer Vorwärtspuls
erfolgt. Er verbraucht sein Restwort bei der Terminierung des
Folgevergleichs vollständig. Auch jeder weitere Puls und jeder
Richtungswechsel verbraucht das Restwort vollständig. Damit fallen
die beiden Fälle mit positivem Rest am Vergleich 13 weg.

Bleibt die Richtung beim Einstieg unpassend, war sie es schon
beim stehenden Ende. Seit Freigabe mit negativem q kann sich die
Richtung nur noch auf rückwärts ändern. Ebenso sind in diesem Fall
seit der Freigabe keine Schritte erfolgt. Zum Ende bleiben aus der
Saldoabschätzung also q = −2 oder −3 zu untersuchen.

1. Unmittelbar vor Freigabe ist h höchstens zwei und P höchstens
   null. Während des letzten konstanten Abschnitts kann P sich nur
   null nähern. Für P < 0 am Ende war der Saldo daher schon nach
   der vorletzten X-Flanke negativ.
2. Für P = 0 am Ende müssen q = −2 und h = 2 gelten. Die letzte
   innere Aktualisierung verwendet eine Rate von höchstens 692 und
   einen Faktor bis 152. Das Produkt ist höchstens 105.184.
   Sein ganzzahliger Anteil bei Division durch 65.536 ist höchstens
   eins. Auf zwei rundet `trackLead` nur bei positivem Bruchteil,
   vorherigem Vorhalt von mindestens zwei und vorherigem P ≤ 0 auf.
   Wegen P neu = P alt + 2 − h alt bleibt P auch hier höchstens null.
3. Ein Rückpuls oder eine Richtungswahl auf rückwärts hätte die
   Richtung bereits angepasst. Ein Vorwärtspuls ist bei P ≤ 0
   ausgeschlossen. Damit ist P konstant. Bei P ≤ −2 wäre innerhalb
   von 19.585 Takten ein Rückpuls fällig. Verfügbar sind mindestens
   47.338 − 19.551 = **27.787**. Es bleiben nur die folgenden
   Zustände der letzten konstanten Phase.

| q | h | P | COMPA vor Freigabe |
|---:|---:|---:|---|
| −2 | 1 | −1 | Einzelnen Gegenschritt halten |
| −2 | 2 | 0 | Kein Puls |
| −3 | 2 | −1 | Einzelnen Gegenschritt halten |

Falls A noch aktiv war, endet der leere oder haltende Dienst nach
spätestens 42 × 64 + 4.234 + 1 = **6.923** Takten und sperrt A.
Beim Setzen des Vorhalts auf null startet damit A frisch mit
Restwort null. Die erste Auswahl würde bereits die Richtung
umstellen. Solange die Richtung noch unpassend ist, gilt also
die vollständig geschlossene Spalte für frischen Start.

## Wie früh der vorherige E-Dienst liegen muss

Auch bei schon richtiger Richtung würde ein frischer Start ohne
vorherige Auswahl ausscheiden. Ein noch offener Fall verlangt
folglich einen bereits durchlaufenen Dienst. Ohne Reset nach dem
früheren physischen Schritt bleibt nur ein Puls oder eine
Richtungswahl als Quelle des laufenden Ziels übrig.

| Einstieg | Vorige Richtungswahl | Voriger Puls |
|---|---:|---:|
| 15 | −8.329 bis −7.048 | −8.121 bis −6.840 |
| 16 | −5.321 bis −4.488 | −5.113 bis −4.280 |

Ab Vergleich 16 muss das Flag zwischen −2.496 und −1.728
liegen. Für einen vorigen Puls sind 38 Zählerticks und 184
CPU-Takte bis zur Probe zurückzurechnen, für die Richtung 42
und 136. Der Prüfer lässt die gesamte Breite eines Zählerticks
und beide benachbarten Abtastzeitpunkte zu.

Bei Einstieg 15 muss der erste Puls vor dem Zielpuls im
Pulsfenster für 16 liegen. Ein Flag bis −5.568 müsste bereits in
den Öffnungen von 15 vor −5.113 bedient sein. Ab −4.224 wäre
es zu spät. Es bleiben die 20 Timergrenzen von −5.504 bis −4.288.
Daraus folgt die erste Zeile mit derselben Rückrechnung. Die
[Tests](wait_release_test.py) prüfen beide Zeilen durch Vorwärtszählen.

## Nachprüfung

Mit aktiven Assertions und den [Referenzeingaben](../solo_auto.md#wiederholen)
ab `research/task0032-ports` ausführen. Die Rechnung übernimmt die
getrennt nachgeprüften Fristen. Die Programmläufe prüfen die Übergänge
ohne gemeinsame Hardwarezeit zwischen den einzelnen Aufrufen.

```sh
python3 -B -m unittest joint.wait_release_test
python3 -B joint/wait_release.py "$W/source" "$W/2995.zip" "$W/1431.zip" "$W/3000.zip" "$W/1436.zip"
```

Der [Prüfer](wait_release.py) gleicht 200 Quelldateien ab und führt
je Programm 1.225 Rundungsproben und 768 Übergänge vom leeren oder
haltenden Dienst über die Freigabe und Richtungswahl bis zu den
Pulsen aus. Alle vier Berichte und 297 abgerufene Befehlsadressen
stimmen überein. SHA-256 der sortierten JSON-Zeile mit LF ist
`c8f8cc7e8420de8ce6822502b6502d18e991bed8ac207626100192a170c3a902`.

`conditional=True`, `runHistory=False`, `physicalAcceptance=False`,
`releaseProof=False`.
