# 0032 H1 · E-Dienst bei Richtungswechseln und wechselnder G1-Folge

Im regulären X44-Betrieb genügt für beide [256-G1-Profile](solo_e_reserve.md) eine Eigenschaft jeder einzelnen ausgeführten Linie. Auf mindestens sieben primäre X-Schritte kommt höchstens eine E-Grundbuchung. Bei der [80-mm-Fahrt](solo_group_long.md) reichen die 12.191 X und 896 E sogar für das volle Verhältnis der Extrusionskompensation. Die Ankunftszeiten und die Abfolge der Linien können variieren. Neue Timerfreigaben, Vorzeichenwechsel und E-freie Zwischenfahrten bleiben zugelassen. Das Verhältnis bezieht sich auf die quantisierten Schritte einschließlich des E-Rundungsrests.

```sh
python3 -B "$R/solo_e_density.py" "$CURRENT" "$ZIP"
```

Der [Prüfer](solo_e_density.py) verwendet #2995, 1b16d032, und die Bedingungen für den [signierten E-Dienst](solo_signed_service.md) mit den allgemeinen Preisen B = 6.666, F = 19.585 und D = 18.530 ab drain. Es gelten insbesondere Advance, I = 36, alter Rest höchstens 40 Ticks, intakte Timer, die dort geregelte IRQ-Zulassung, ununterbrochener Besitz und normalisierter durchgehender ECMP-Rest ab ausgeglichener Bilanz. Die Sollperiode geht nicht in die Rechnung ein.

## Ergebnis

Seien L der maximale Vorhalt, q der offene Saldo abzüglich des Vorhalts und p der offene Saldo. Dann gilt **−L − U ≤ q ≤ U und |p| ≤ L + U**. Bei ausschließlich positiven Grundbuchungen gilt sogar q ≥ −L. Die letzten drei Spalten gelten bedingt für L ≤ 34 und zählen CPU-Takte.

| X je E mindestens | ECMP höchstens in 2⁻²³ | U | Dauer mit dauerhaft mindestens zwei offenen Schritten einer Richtung | Festes Ziel bis auf einen Schritt | Ab drain bis letzter Puls |
|---:|---:|---:|---:|---:|---:|
| 7 | 0 | 4 | 4.039.183 | 259.561 | 265.172 |
| 7 | 419.431 | 5 | 15.824.671 | 266.227 | 271.838 |
| 12.191 / 896 | 8.388.608 | 5 | 6.625.591 | 266.227 | 271.838 |

Die Schranken schließen die E-Kapazitätswiederholung bis zum Vorhaltlimit L = 16.383 aus. Vor der ersten denkbaren Ablehnung liegen q und p selbst dann sicher im zulässigen Bereich. Netto L + 2U + 1 Buchungsschritte einschließlich ECMP in einer Richtung erzwingen im selben Fenster mindestens einen Puls dieser Richtung. Bei bestehenbleibendem oder weiterlaufendem Ziel gelten F + (L + U − 2) B bis auf einen Schritt. Ab Eintritt in drain ohne neue Aufträge sind es D + (L + U − 1) B bis zum letzten Puls. Ein einzelner Gegenschritt ohne dauerhaften weiteren Bedarf oder Entleerung bleibt zeitlich offen.

## Eigenzeit je X-Schritt und Zeit zwischen Grundbuchungen

Eine Linie mit E hat X als Primärachse, kein nominales Y oder Z, und durchläuft die [X-Schritt-Tests](solo_tx_phase.md). Jede ihrer produktiven Timer1-Ausführungen enthält genau eine Flanke bei 0x2d65e. X und E bleiben als Bewegungsachsen gesetzt. Eine Z-Korrektur ist erlaubt. Die weiteren geprüften Zweige verlangen freigegebenes Advance, keine Maschinen- oder Heizfehler, keine gesperrte E-Ausgabe, keine Überfahrt, Stoppbremsung, Direktfahrt oder Pause. Beim letzten Schritt gibt es mit Advance keine Wartebedingung auf nominale E-Schuld bei 0x2dc10. Vorher verbleibt nach dem Dekrement bei 0x2d94a eine positive Restzahl. Dann führt 0x2d99e über den Aufruf zur Aktualisierung des Vorhalts.

Die kürzesten Wege im Befehlsgraphen kosten vor dem SBI mindestens 504 Takte. Ab SBI bis vor RETI folgen mindestens 466, bei positiver Restzahl 520. Der Prüfer berechnet die Mindestkosten für übersprungene und verzweigende Befehle auf jeder Kante. Eintritt, RETI und andere Interrupts steuern null weitere Takte zur Untergrenze bei. Somit zählen H = 1.024 eigene Takte pro innerem Slot und mindestens 970 am Linienende.

Auf einer Linie mit N X und e positiven oder negativen Grundbuchungen liegt die j-te Buchung im Slot ⌊jN/e⌋ ab null. Der zugehörige Abschnitt läuft bis vor die nächste Buchung oder bis zum Linienende. Für N/e ≥ r enthalten m aufeinanderfolgende Abschnitte mindestens ⌊mr⌋ Slots. Bei einem Linienwechsel erreicht das erste Suffix mindestens seinen aufgerundeten Anteil. Nur das letzte Präfix darf abrunden. E-freie Linien dazwischen kosten in der Rechnung null. Pro Abschnitt kann höchstens ein Linienende vorkommen. Für ein Fenster mit k ≥ 1 Grundbuchungen zählen die ersten k − 1 Abschnitte, abzüglich des eventuell angeschnittenen ersten Slots. Damit gilt

    t ≥ max(0, H ⌊(k − 1) r⌋ − 54 (k − 1) − H).

## Prüfung für unbegrenzte Fortsetzung

Der Betrag der signierten Buchungssumme ist höchstens A(k) = k + ⌈kρ⌉ für das größte ECMP-Verhältnis ρ, da nur die Differenz des Anfangs- und Endrests zählt. Für x = q oder x = −q − L kann nur eine Buchung x von höchstens eins auf mindestens zwei bringen. Solange dieser Zustand besteht, gilt

    x ≤ 1 + A(k) − max(0, ⌈(t − F) / B⌉).

Der Prüfer maximiert diese ganze Zahl über k. Mit T = Hr − 54 und Δ = T − B(1 + ρ) ist die rechte Seite höchstens 2 + (T + 2H + F − kΔ) / B. Bei positivem Δ fällt diese obere Grenze ab der geprüften Stelle dauerhaft unter den bereits erreichten Höchstwert oder auf ihn. Im zweiten Tabellenfall genügen 77 Buchungszahlen. Bei sechs X je E und demselben ECMP würde Δ negativ. Das allein zeigt keine Überlast der Firmware.

Für eine zusammenhängende Folge mit mindestens zwei offenen Schritten einer Richtung kommt höchstens die Vorhaltdifferenz L hinzu. Damit passen höchstens K = ⌊(LB + T + 2H + F) / Δ⌋ Buchungen in diese Folge. Auch ohne weitere Buchung endet sie spätestens nach F + (L + A(K) − 1) B Takten. Diese Rechnung schließt einen Beginn allein durch eine Vorhaltänderung ein.

Die Aussagen gelten für die ausgeführten Geometrien und die genannten Betriebsbedingungen. Eine Nominalgeschwindigkeit, die mechanische Toleranz, die Versorgung über den seriellen Eingang und die Zeit bis zur Entleerungsanforderung bleiben getrennte Fragen. `releaseProof=False`.
