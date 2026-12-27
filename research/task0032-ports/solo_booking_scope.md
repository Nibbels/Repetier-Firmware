# 0032 H1 · X-Flanken und Gruppierung bei F5880

**Entscheidung für RF2000-X44 #2995.** Der vorhandene Ausführer mit einem Schritt pro Timer1-Aufruf kann die angeforderten 98 mm/s auf dem kurzen Abschnitt von N16 bis N270 nicht halten. Für die verwendete Geometrie liegt schon die optimistische Obergrenze des Mittelwerts unter **69,15 mm/s**. Die E-Rechnung mit mindestens 1.072 Takten zwischen X-Flanken innerhalb einer produktiven Linie hat dagegen Reserve.

Zuerst [solo_booking.py](solo_booking.md) ausführen. Für den nachfolgenden [Prüfer](solo_booking_scope.py) stehen `R`, `CURRENT` und `ZIP` für dieselben Eingaben, insbesondere den unveränderten Quellstand `1b16d032`. Hinzu kommt NetworkX 3.4.2. Die JSON-Datei dokumentiert das Ergebnis jenes Laufs. Der Prüfer berechnet den Timer1-Graphen getrennt aus dem Archiv.

```sh
python3 -B "$R/solo_booking_scope.py" "$CURRENT" "$ZIP" booking.json
```

## Welche Schritte die Grenze tragen

Beide langen Folgen haben ab N15 9.174 X-Flanken, davon 1.402 rückwärts auf der Anfahrt und 7.772 vorwärts auf den 255 kurzen Linien. Die Anfahrt und die drei vorbereiteten Linien gehen nicht in die Geschwindigkeitsrechnung ein. Selbst wenn alle Linienwechsel keine Zeit kosten, bleiben 7.772 − 255 = 7.517 Innenabstände. Die folgenden Grenzen gelten jeweils innerhalb einer fortgesetzten X-Linie mit E-Anteil, auch in Schritten ohne einzelne E-Buchung.

- **Zahlenbereich.** Der G1-Test prüft den aktivierten Maximalwert bis 14.939 Schritte/s, jeden Sollabstand und die Slotfolge. Bei eingehaltenem Energieprofil liegen beide ganzzahligen Wurzeln höchstens bei 14.939. Damit passen die Energie von höchstens 223.173.721 und der Summennenner bis 29.878 in 32 bzw. 16 Bit. Für den positiven Nenner d liefert ⌈32.000.000 / d⌉ mindestens 1.072 Takte. Schon 14.940 auf beiden Seiten ergäbe 1.071. Der Prüfer verwendet zusätzlich das Host-Resultat des Archivs über sämtliche 65.536 Nenner. Die größte positive Periode plus 16-Bit-Anker und ein Resttakt beträgt 32.065.536 und passt auch in den vorzeichenbehafteten Langzeitrest.
- **Verlinkte Ausführung.** Im Graphen mit 38.254 Zuständen liegt höchstens ein abgeschlossener Slot je Aufruf. [edge_floor.py](edge_floor.py) findet vom Timer1-Funktionsbeginn bis einschließlich X-Flanke mindestens 471 Takte bei gesetztem E-Bit, freiem Z-Bit und zugehöriger Bresenham-Aktualisierung. Ohne E-Prämisse sind es 383. Von der X-Flanke bis zum frühestmöglichen Lesen des Zeitankers vergehen mindestens 27 weitere Takte. Der nächste fortgesetzte Queue-Schritt verwendet die volle Periode zuzüglich dieses Ankers. Interrupt-Eintritt und ein zusätzlicher CTC-Takt bleiben ungenutzt.
- **Folge.** 27 + 1.072 + 471 = **1.570 Takte** je Innenabstand. Mindestens 7.517 × 1.570 = 11.801.690 Takte für 7.772 Flanken bei 16 MHz und 152,38 Schritten/mm ergeben die genannte Obergrenze. Das ist eine Untergrenze der Dauer aus dem Programm. Der isolierte G1-Test misst keine vergangene Peripheriezeit.

### Warum ein Zwischenvergleich keine Zeit zurückholt

Vorausgesetzt sind intakter synchroner Timer1 im CTC-Betrieb ohne Vorteiler, kohärente Zähler- und TOP-Zugriffe, korrekte Flag-Sichtbarkeit, ungestörter Besitz und eine unverändert fortgesetzte Bewegung. Es darf kein Abbruch, keine Verwerfung der Restzeit, kein Wechsel zu Direktfahrt oder Pause und kein fremdes Rücksetzen des Timers oder Löschen eines alten Flags dazwischenkommen.

Am Anker mit Zählerstand a und Folgeperiode P ist das Ziel D = P + a. Bis zum nächsten Nominalvergleich sind mindestens D − a Takte zu erhalten. Zwei Fälle gelten auch bei jeder Fortsetzung mit einem neuen D und dem dann aktuellen a.

- **Altes Flag sichtbar.** Die Firmware bewahrt D + 1 auf, der nächste reine Dienst übernimmt wieder D. Nach t Takten kann der Zähler b höchstens a + t sein. Daher ist t + D − b mindestens D − a, selbst wenn die Meldung schon vor der Probe entstand.
- **Kein altes Flag.** Der nächste Vergleich gehört zum programmierten TOP p. Vom Ausgangszustand bis zum CTC-Neustart vergehen mindestens p + 1 − a Takte. Bei p ≥ D ist das Ziel erreicht. Andernfalls bleiben D − p Takte im Speicher. Beim Dienst mit Zählerstand b lautet das neue Ziel D − p − 1. Bis dahin vergingen mindestens p + 1 − a + b Takte. Auch diese Summe mit dem neuen Rest D − p − 1 − b beträgt mindestens D − a.

Das Argument gilt für beliebig viele solche Zwischenvergleiche vor der nächsten Flanke. Es setzt voraus, dass nach dem abschließenden Flagtest kein weiterer alter Vergleich unsichtbar nachgeliefert wird. Es begrenzt weder die Dauer eines Interrupts nach oben noch die tatsächliche Geschwindigkeit nach unten.

## Wie weit sich die E-Annahme lockern lässt

Unter den [Dienst-, Vorhalt- und Rundungsannahmen](solo_booking.md) bei höchstens 419.431 ECMP-Einheiten ergibt sich für die Zahl offener Schritte Folgendes.

| Mindestabstand innerhalb jeder Linie | Betrag offen | Ab Entleerung bis letzter Puls |
|---:|---:|---:|
| 1.570 Takte auf dem heutigen Pfad | ≤ 40 | 278.504 Takte |
| 1.072 Takte | ≤ 40 | 278.504 Takte |
| 1.071 bis 939 Takte | ≤ 41 | 285.170 Takte |

Bei 938 Takten scheitert die 90-%-Rechnung an den ganzen 30er-Linien. Bei 1.570 Takten reicht dasselbe Verfahren bis 6.340.465 von 2²³ ECMP-Einheiten mit höchstens 43 offenen Schritten. Für den vollen Verhältnisbereich wären mindestens 1.789 Takte nötig.

**Gegenrechnung für Gruppen.** Ersetze den Einzelabstand durch eine Mindestdauer von max(0, 1.071 m − J) für jedes Fenster von m aufeinanderfolgenden Innenabständen. Bei 419.431 Einheiten sind J bis 3.831 Takte zulässig. Die ganze 30er-Linie benötigt mindestens 27.228 Takte bei 29 Abständen. Bei J = 3.832 bleibt ein Takt zu wenig. Für eine rechnerisch zusammengezogene Gruppe von g Schritten alle g × 1.071 Takte gilt J = (g − 1) × 1.071. Die Fälle g = 2, 3 und 4 ergeben jeweils höchstens 41 offene Schritte. Bei g = 5 reicht diese Rechnung nicht.

Das ist eine Lastprüfung mit unveränderter Reihenfolge der E-Buchungen zwischen den jeweiligen X-Flanken. Die vorgezogene Sammelbuchung mehrerer Slots wäre davon nicht erfasst. Eine reale Gruppe müsste außerdem Pulsbreiten, IRQ-Bedienung, Rundung, Energie, Bremsung, Z und Nachschub erneut nachweisen. Die kleinste tragfähige Gruppe bleibt offen. Ein neues Taktverfahren mit geändertem Anker wäre gesondert zu beurteilen.
