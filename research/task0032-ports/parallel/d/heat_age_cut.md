# Erster Abschaltweg bei aktivem Timer3-Vergleich

**Bei der ersten noch aktiven Timer3-Fälligkeit reichen 7.963
CPU-Takte ab Vergleichsgleichheit bis PB4 und PE2 low.** Ohne
mechanischen Timer1-Rückweg genügen 7.347. RF2000-X44 Solo,
16 MHz auf [f37aed6b](x_pair.md#abschluss-auf-f37aed6b).
Die Endrechnung untersucht auch den ersten COMPA-Dienst, der
selbst die Freigabe widerruft. Sie benötigt ab Sichtbarkeit des
Vergleichs keine Untergrenze der autonomen E-Abstände.

## Geltungsbereich

Ein eingeschalteter Vergleich für Heizung 0 oder 1 läuft ab.
Das Flag wird binnen 256 Takten sichtbar und bleibt mit seinem
Freigabebit bis zur Auswahl des Timer3-Vektors oder bis zum
Abschalten wirksam. Kein fremder Widerruf, keine Neuprogrammierung
oder erneute positive Freigabe. Die [gemeinsamen Bedingungen](solo6.md)
für die bisherige Timer0-Geschichte, die Eigentümer, nur sieben
wirksame Vektoren, Registerzugriffe, Stack, Interruptzulassung
und Timer1-Rückwege gelten bis zum Schnitt. Das nächste reguläre
B-Flag muss spätestens 4.096 Takte nach Sichtbarkeit folgen und
dann bis zur Auswahl freigegeben bleiben. Die Zeit bis dahin
benötigt einen laufenden Timer0 mit gültiger Vorgeschichte.
Bei einer absichtlichen Abschaltung der Uhr oder während des
Starts vor dem ersten regulären B-Raster gilt die Grenze nicht.

Die Frage endet mit den beiden Löschbefehlen. Es folgt daraus
keine Aussage über die weitere Bewegung, das Verhalten des
Leistungsschalters oder die thermische Reaktion. Für Timer5 gilt
seine [separate Rechnung](heat_age.md#ablauf-bei-abgelaufener-freigabe).

## Drei Ausgänge aus demselben Wartefenster

[Die Prüfung](heat_age_cut.py) bindet beide Originalarchive, die
Vektorsprünge und die Befehle bis einschließlich des zweiten CBI.
Der Eintritt ist jeweils mit zehn Takten angesetzt. Die ersten
beiden Vektoren lesen TIFR3 und TIMSK3 und testen die gesetzten
Bits 1 und 2. Beim anstehenden aktiven Vergleich wird der BREQ
nicht genommen. Die beiden Timer3-Vektoren haben dasselbe direkte
Abschaltziel, auch bei automatischer Flagquittung durch Auswahl.

| Ab Auswahl | Zweiter CBI | Höchstens bis beide Ausgänge low |
|---|---|---:|
| Timer0 COMPA, Vektor 21 | 0x2b182 | 60 |
| Timer0 COMPB, Vektor 22 | 0x2b3d2 über 0x2b75c | 95 |
| Timer3 A oder B, Vektor 32 oder 33 | 0x2b3d2 über 0x2b408 | 59 |

Damit beendet die erste Auswahl eines dieser Wege nach
Sichtbarkeit die Wartezeit. Für einen COMPA, der schon abschaltet,
wird keine erfolgreiche Heizprüfung verlangt. Auch ein bei
Sichtbarkeit laufender Dienst kann den Abschaltweg erreichen.

## Gemeinsame Zeit bis zur Auswahl

Wenn die Auswahl noch vor dem ersten strikt späteren B-Flag
erfolgt, reichen bereits 4.096 und der jeweilige Endweg. Andernfalls
beginnt mit diesem B-Flag der letzte Abschnitt.

1. Ein noch aktiver A oder B muss schon vor Timer3-Sichtbarkeit
   ausgewählt worden sein. Einschließlich zehn Takten Eintritt
   genügen für beide höchstens 1.567 ohne Verschachtelung. Sie
   enden somit spätestens 1.567 nach Sichtbarkeit. Auch wenn
   das neue B-Flag bereits gesetzt ist, beträgt die Zeit bis zum
   Ende dieses Überhangs oder zum B-Flag insgesamt höchstens
   max(1.567, 4.096) = 4.096. Ein vor dem B-Flag gestarteter
   anderer nicht verschachtelbarer Dienst kann höchstens weitere
   111 Takte belegen. Nach dem B-Flag kann kein neuer niedriger
   priorisierter Dienst mehr starten.
2. Bis zur ersten Auswahl von A oder B bleiben damit nur
   Vordergrund und Timer1. Timer1 maskiert sich selbst. Der
   [erste reguläre Zugang](../../solo_timer_carry.md) kann bei
   wartendem B nicht vollständig durchlaufen werden. Es fehlt
   schon die erste verdrängende Auswahl, die noch vor dem
   Ziel zurückkehren könnte. Für den letzten frischen Eintritt
   reichen 404. Ein Timer1 noch vor der ersten Öffnung zählt
   ebenfalls als frischer Eintritt.
3. Ein älterer Timer1 ab der Öffnung hat höchstens einen offenen
   Befehl für Anschnitt oder Fortsetzung nach einem früher
   ausgewählten Dienst. Jede weitere offene Stelle führt schon
   zur Zielauswahl. Die [sechs Kurven](solo6.md) liefern für
   den laufenden Teilweg höchstens 1.782, bei Rückkehr für das
   Endstück bis RETI höchstens 1.379. Die enthaltenen Zuschläge
   für A-Freigaben werden vorsorglich beibehalten.
4. Ab dem ersten mechanischen Aufruf greift die [Abstandsrechnung
   für Rückwege](wrap_early.md#anzahl-der-rückwege) mit null
   verdrängenden B. Eine dritte Auswahl braucht mindestens 3.000
   Takte. Für die ersten zwei und den Vordergrund davor genügen
   2 × 306 + F(3) + 6 = 1.618. Also reichen j = 2 Rückwege.
   Ohne mechanischen Aufruf gilt j = 0. Der letzte terminale
   Eintritt darf den letzten regulären ersetzen.
5. Die reine Vordergrundkurve F braucht höchstens 1 + 1 + j + 1
   offene Befehle. Es zählen der Anschnitt oder die Fortsetzung,
   der alte Timer1, die j Rückwege und eine terminale Rückkehr.
   Weitere A-Freigaben verursachen keine zusätzlichen **abgeschlossenen**
   Dienste. Der erste solche Dienst ist selbst das Ziel.

Bis zur Auswahl nach den ersten 4.096 genügen also
111 + 6 + max(1.782, 1.379 + F(3+j) + 306j + 404).
Mit F(5) = 1.004 bzw. F(3) = 1.000 sind das 3.516 bzw. 2.900.
Zusammen mit der Sichtbarkeit und dem längsten Abschaltweg folgt
256 + 4.096 + 3.516 + 95 = **7.963**. Die ursprünglich verwendeten
[8.281](heat_age.md) bleiben unter ihren Voraussetzungen hinreichend.

## Wiederholung

Wie [bei der Altersprüfung](heat_age.md#wiederholung) mit der
gemeinsamen Timerrechnung und der Präfixprüfung. [Drei Tests](heat_age_cut_test.py)
prüfen den einzelnen Überhang bei jedem ersten B-Abstand, die
beiden Varianten und die Ablehnung einer offenen Auswahlgrenze.

```sh
python3 -B -m parallel.d.heat_age_cut 3006.zip 1442.zip "$OUT/solo6.json" "$OUT/heat_age_linked.json"
python3 -B -m unittest parallel.d.heat_age_cut_test
```

SHA-256 der sortierten JSON-Zeile mit LF
`f1cecbe9c2dbff0cdca31d5e12fd48d488106cf4ab24a8c922d4ccbd924c62bd`.
