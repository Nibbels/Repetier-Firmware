# 0032 H1 · Fortgesetzte Vorwärts-Extrusion auf RF2000-X44

Der [Prüfer](solo_e_stream.py) verbindet das [Buchungsmodell](solo_e_reserve.md) mit der [E-Dienstrechnung](solo_signed_service.md). Erlaubt sind beliebige Folgen der beiden **vollständigen Slotprofile** mixed und short, auch abgeschnitten am Ende. Maßgeblich sind die tatsächlich ausgeführten X- und E-Anzahlen je Linie mit Bresenham-Phase null. Eine Wiederholung der absoluten G-Code-Koordinaten erzeugt diese Geometrie im Allgemeinen nicht erneut. Auch bei neuen Freigaben und wechselndem Vorhalt bleibt der Saldo beschränkt. Kein Mindestabstand der X-Flanken aus der Sollgeschwindigkeit wird vorausgesetzt.

```sh
python3 -B "$R/solo_e_stream.py" "$CURRENT" "$ZIP"
```

## Ergebnis für #2995, 1b16d032

Alle Fristen in CPU-Takten. Die erste Zeile gilt bereits für jedes vorzeichenlose 16-Bit-Geschwindigkeitswort. Die weiteren Zeilen benötigen die jeweils engere obere Schranke bei jeder Vorhaltberechnung.

| Geschwindigkeit höchstens | Vorhalt L | Basisbilanz q | Offen p | Festes Ziel bis auf einen Schritt | Ab drain bis letzter Puls |
|---:|---:|---:|---:|---:|---:|
| 65.535 | 151 | −151 bis 7 | −151 bis 158 | 979.663 | 941.624 |
| 31.250 | 72 | −72 bis 7 | −72 bis 79 | 492.707 | 454.668 |
| 14.939 | 34 | −34 bis 7 | −34 bis 41 | 258.475 | 220.436 |

Ab ausgeglichener Bilanz gelten durchgängiger Besitz, Advance mit I = 36, höchstens 40 Ticks Restwartezeit, Timer0 mit Vorteiler 64 und sämtliche IRQ-Voraussetzungen von [solo_booking](solo_booking.md). Der sichtbare A-Vergleich bleibt bis zur Auswahl anhängig. Die Firmware darf bei neuem Bedarf wieder einschalten. Kein Abbruch, keine Sperre, Rücksetzung, Kalibrierung, Übernahme oder Zwischenentleerung. ECMP läuft mit durchgehendem Rest und Verhältnis von 0 bis 419.431 in Einheiten von 2⁻²³. Die geometrischen Profile allein garantieren keinen solchen Verhältnisbereich.

## Dienst nach jeder Freigabe

Aus dem geprüften IRQ-Bericht wird nur der teuerste Fall geändert. Ein niederpriorer Dienst darf noch alle 1.567 Takte kosten. Danach kann bei wartendem A bis zur Rückkehr des unterbrochenen Timer1 kein weiterer niederpriorer Dienst beginnen. Der [Fahrtgraph](solo_adc_grid.md) unter MOVING und der [anschließende Leerlauf](solo_adc_idle.md) mit leerer Queue, aktivem Zeiger null und Vorhalt null ergeben beide höchstens 676 Takte bis RETI für diesen Rückkehrfall. Ein [neuer Timer1](solo_adc_queue.md) erreicht seine Öffnungen in 206 Takten. Die Bedingungen dieser Graphen gelten an den erreichten Tests, insbesondere reguläre Fahrt ohne Fehler, Direktauftrag, Pause und Stoppbremsung. Die übrigen Fälle behalten ihre bisherigen Obergrenzen.

Damit genügen 1.567 + 676 + 1.002 + 206 + 10 = **3.461** bis zur Auswahl. Einschließlich A selbst und des übernommenen Vergleichsziels folgt R = 3.732. Für dauerhaft mindestens zwei offene Schritte derselben Richtung gilt wie in der Dienstrechnung F = 1.378 + 2 × 64 + R + 2 × (42 × 64 + R) + 1 = **18.079** bis zum ersten Puls einschließlich Neuaktivierung, Restwartezeit und einmal DIR. Danach genügen B = 38 × 64 + R = **6.164** je Puls. Ab Eintritt in drain ersetzen 323 die 1.378 Takte, damit gilt D = 17.024. Diese Rechnung braucht keinen Mindestabstand zwischen zwei A-Freigaben.

## Untergrenze der tatsächlich benötigten X-Arbeit

Jeder produktive Slot gehört zu einem eigenen, gegen Wiedereintritt geschützten Timer1 mit X-Flanke bei SBI 0x2d65e. Auf allen drei erreichbaren Aufrufkontexten im Gesamtgraphen liegen vor dem SBI mindestens 366 und ab dort bis vor RETI mindestens 278 eigene Takte. Für Linien mit E gilt der [X-Schritt](solo_tx_phase.md) mit primärer X-Achse, ohne nominales Y oder Z, mit XY-Test bei 0x2dbfa und gesetztem E-Bewegungsbit bei 0x2dc8e auch zwischen E-Überträgen. Dann sind es 443 und 327 Takte. Der Prüfer sucht die kürzesten Wege in beiden Richtungen. Eintritt, RETI, Aufschläge für Sprünge über Befehle und fremde Interrupts zählen null zusätzlich. E-freie Slots kosten damit mindestens 644, die übrigen 770 Takte.

Für jedes Fenster ganzer E-Transaktionen der Dauer t sei A die Anzahl neu gebuchter Schritte mit Zusatz. Jeder Slot erhält das Gewicht 100 B (2²³ + 419.431) bei einer fälligen Basisbuchung, sonst null. Davon gehen stets 99 × 2²³ mal die Slotkosten ab. Beide gesamten Profile haben negatives Gewicht. Nach Division durch 100 × 2²³ bleiben 107.057 bzw. 1.194.248 Takte Reserve, abgerundet. Damit genügt das größte Innenfenster oder die Summe aus größtem Suffix und größtem Präfix über alle Kombinationen. Ein zweiter Test vergleicht sämtliche Paare von Buchungsstellen innerhalb jedes Profils.

Nur die beiden Randaufrufe dürfen angeschnitten sein. Dafür werden zweimal 770 Takte gutgeschrieben. Ein weiterer Schritt deckt den ECMP-Rest im gesamten Fenster. Nach Division durch 2²³ und Abrundung folgt **100 B A ≤ 1.943.810 + 99 t**.

## Fortsetzung ohne Kapazitätswiederholung

Der Saldo q = p − Vorhalt ändert sich bei Vorhaltwechsel nicht. Nur Vorwärtsbuchungen erhöhen ihn über null. Pulse führen ihn zum negativen Vorhalt, daher bleibt q ≥ −L. Solange q ab Überschreiten von eins mindestens zwei beträgt, gilt p ≥ 2. Die Dienstgrenze ergibt 100 B (q − 1) ≤ 1.943.810 + 99 t − 100 max(0, t − F). Das Maximum bei F ergibt q ≤ 7. Schon vor der ersten denkbaren Kapazitätswiederholung ist damit Raum für beide nächsten Schritte. Dieser Schluss über jedes bisher bediente Präfix vermeidet eine vorausgesetzte unbegrenzte Zulassung.

Je L + 8 neue Schritte einschließlich ECMP erzwingen mindestens einen Vorwärtspuls im selben Fenster. Bleibt ein Ziel mit Abstand d ≥ 2 bestehen oder wandert es weiter in derselben Richtung, ist das ursprüngliche Ziel nach höchstens F + (d − 2) B bis auf einen Schritt erreicht oder überschritten. Ab drain ohne weitere Buchungen sinkt der Vorhalt auf null und D + (max(L, 7) − 1) B reicht bis zum letzten Puls. Ein einzelner gehaltener Gegenschritt vor drain hat weiter keine allgemeine Frist. Die Rechnung begrenzt weder den Nachschub vom Host noch den Zeitpunkt des Eintritts in drain. Andere Geometrien und beliebige Zustandsübergänge bleiben offen. `releaseProof=False`.
