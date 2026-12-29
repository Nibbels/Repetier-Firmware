# X44 · Beliebiges TX-Angebot an zwei Stellen

**Die Prüfung mit warmem Timerverlauf schließt bei fortgesetzter
Fahrt 14 weitere Adresspaare, im breiten Modell zwölf.** Die
[zwanzig geprüften Paare](step_any.py) liegen beim dritten NOP oder
am Schritt. Ein freies Senderegister beim Eintritt in Timer1 ist
nicht erforderlich. Auch ein weiterer TX im selben Timer1 ist
zulässig. Die Rechnung verwendet weder die beiden Rückstandsklassen
noch die Phasenmasken des [ersten Angebots](step_coverage.md).

| TX bis | Modell | Vorher | Mit warmem Vorlauf | Verbleibende Paar-Phasen |
|---:|---|---:|---:|---:|
| 84 | Breit | 273 | 261 | 2.110.114 |
| 84 | Fortgesetzte Fahrt | 214 | 200 | 1.697.362 |
| 74 | Breit | 266 | 254 | 2.045.763 |
| 74 | Fortgesetzte Fahrt | 209 | 195 | 1.655.075 |

Bei TX bis 84 entfallen 103.585 bzw. 103.487 Paar-Phasen. An der
dritten Öffnung entfallen in beiden Modellen die acht Vordergrundstellen
`0x91e0`, `0x92aa`, `0x9338`, `0xdc9c`, `0xef26`, `0x1f414`,
`0x277a0` und `0x32fe2`. Bei fortgesetzter Fahrt kommen `0xf08a`
und `0x2b4f6` hinzu. Am Schritt entfallen in beiden Modellen
`0xe432`, `0xe434`, `0xf08a` und `0x2b4f6`. Für die Heizfreigabe
bei `0xe7a8 × 0xe436` bleiben bei fortgesetzter Fahrt und TX bis 84
noch 329 der vorherigen 762 Phasen. Der [Schritt direkt vor der
Heizfreigabe](step_run.md) bleibt in diesen Summen enthalten.

## Wie weit muss die Vorgeschichte reichen?

Es gelten die [Bedingungen des Hauptberichts](progress.md) auf Arduino
#2995 für jede der beiden Modellklassen bis zur ersten Empfangslücke.
Die Tabelle verwendet zusätzlich die [autonome E-Uhr](../advance/spacing.md)
bei I = 36, die [warmen B-Preise](pwmprice.md) und den [regulären
Timer3-Vorlauf](step_third.md) schon für die hier herangezogenen
früheren Dienste. Insbesondere gelten der regelmäßige Abstand der
B-Flags und die einmalige Nutzung eines Timer3-Überlaufs auch für
zwei unmittelbar aufeinanderfolgende B vor dem Ziel-TX. Eine erneute
A-Freigabe, ein kürzerer Rest oder ein anderes Intervall zwischen dem
angerechneten früheren A und dem betrachteten Fenster sind ausgeschlossen.
Ohne diese Vorgeschichte bleibt der Hauptbericht maßgeblich.

Die [Vorgänger im Maschinenprogramm](step_terminal.md) und der
[Eintritt zum aktiven Schritt](step_grant_entry.md) sichern die
normale Klasse bei früher Rückkehr. Q bezeichnet die Auswahl unmittelbar
vor dem letzten Vordergrundbefehl. Ein dort ausgewählter Timer1 könnte
in dessen höchstens drei Takten nicht schon wieder mit Rest null
eintreten. Alle zusätzlich betrachteten Plätze dürfen frei bleiben,
einen früheren TX, RX, Überlauf oder Timer3 mit je [höchstens 111
Takten](../solo_timer_carry.md) enthalten. COMPA (A) und COMPB (B)
werden gesondert berechnet.

## Dritte Öffnung

Bis TX gibt es Q und zwei NOPs. Die [alten Zeitkurven](ready_grid.py)
belegen für jedes untersuchte Paar, dass eine erste A-Auswahl ab
Takt 260 genügt. Wurde A schon an einer der drei Stellen gewählt,
beträgt der Abstand nach dessen RETI zum nächsten A mindestens 2.321.
Selbst mit zwei B verbleiben mindestens
`2.321 − (4 + 3 + 198 + 2 + 2 × 837) = 440` Takte ab TX.

Andernfalls können höchstens zwei B zu bezahlen sein. Ab der
ersten Auswahl bis zur dritten liegen weniger als 4.096 Takte.
Drei B bräuchten dort zwei neue Treffer im Abstand von 4.096.
Die beiden zulässigen B kosten zusammen höchstens 1.488. Mit
einem anderen Dienst ergibt das für TCNT1 bei TX
`4 + 3 + 198 + 2 + 1.488 + 111 = 1.806`.
Der Prüfer wiederholt die [getrennten Aufschübe](step_third.md)
mit dieser Zählergrenze auf allen zuvor offenen Phasen.

## Drei vorherige Pflichtöffnungen

An den fünf [Nachbarstellen des Schritts](step_peers.md) liegen vor
Q zwei weitere Öffnungen. Ein bei Q wartender B ist dadurch höchstens
`1.292 + 4 + 837 + 231 = 2.364` Takte alt. Wird er dort von A verdrängt,
zählt dessen ganze Dauer. Über Q und alle drei NOPs können bis zur
Auswahl eines zweiten B höchstens der erste B, A und ein weiterer
Dienst laufen. Zusammen sind das höchstens
`2.364 + 2 + 196 + 2 + 837 + 231 + 111 + 4 = 3.747`.
Damit ist ein zweiter B ausgeschlossen. Ebenso reicht der Abstand
für zwei A nicht aus. Die Zusatzöffnung bei `0xe7ba` erfordert A.

Bei einem früheren A reicht die verbleibende Zeit ab TX für die schon
bestätigten Auswahlgrenzen bis einschließlich 473. Ohne A gilt für
TCNT1 bei TX an der dritten Öffnung höchstens
`4 + 2 + 196 + 2 + 837 + 2 × 111 = 1.263`. Am Schritt sind es
`4 + 2 + 196 + 177 + 837 + 3 × 111 = 1.549`. Die späteste kritische
neue Timer1-Auswahl am Schritt liegt bei 1.407. Für die lange
Z-Frist reichen `1.549 + 1.407 + 4 = 2.960` nicht aus. Eine markierte
Rückkehr erzwingt dagegen die erste Auswahl nach dem nächsten
Vordergrundbefehl. Die übrigen Wege werden mit bis zu 271 Takten
wiederholt.

## Wiederholen

Der [Prüflauf](step_replay.py) prüft zunächst den verknüpften
[ersten TX](step_coverage.md). Die Phasen des beliebigen TX-Angebots
entnimmt er getrennt dem Hauptlauf. Er rekonstruiert alle betroffenen
Paare, vergleicht die Zeitkurven und zählt die verbleibenden Phasen
einzeln nach. Die [Gegenproben](step_any_test.py) prüfen alle
Belegungen der früheren Öffnungen, die [Berichtsprüfung](step_replay_test.py)
unter anderem die Trennung der beiden Fälle. Unter den
[Referenzbedingungen](../solo_auto.md#wiederholen) ausführen.

```sh
python3 -B joint/step_replay.py "$W/source" "$W/observer" "$W/2995.zip" "$W/1431.zip" \
    "$W/cache" "$W/pruefung.json" --jobs 4 --report "$W/angebote.json"
```

Der Zwischenstand wird nur mit bestätigten Eingaben wiederverwendet.
Eine geänderte Firmware braucht einen neuen Abgleich. Der Nachweis
bleibt bedingt. `releaseProof=False`.
