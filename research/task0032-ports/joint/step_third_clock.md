# X44 · Timer1 vor der dritten Öffnung

**Ein voriger TOP ab 930 schließt an drei CLI-Stellen einen erneuten
Vergleich bis zum Test bei `0xe796` aus.** Wurde unmittelbar vor dem
letzten IN kein COMPB (B) bedient, genügt TOP ab 313. Die Grenzen
gelten bei der [dritten Öffnung](step_third.md) in fortgesetzter
Fahrt für die Heizfreigabe `0xe438` und die Abschaltungen `0xf08c`
und `0x2b4f8`. Die Kraftmessung bei `0x93aa` benötigt eine eigene
Rechnung. Dort entscheidet schon die E-Kapazität.

## Wie alt kann der Zähler sein?

Der [Prüfer](step_third_clock.py) verfolgt auf Arduino #2995 die beiden
Auswahlstellen vor IN einschließlich aller Verzweigungen. Wie bei der
[Rechnung am Schritt](step_peers.md) dauern sie zusammen höchstens
vier Takte. Das IN kostet einen. Der [Terminalzustand](step_terminal.md)
ist in dieser Vorgeschichte null. Ein B unmittelbar vor IN ist also
von einem B an den ersten beiden NOP getrennt. Auch mit dem ganzen
zulässigen Rückstand liegen die beiden Auswahlen nicht weit genug
auseinander für zwei B. Ein Timer1 vor dem IN scheidet bei Rest null
durch den Mindestabstand von 13 Takten aus. Ein COMPA (A) an dieser
Stelle würde den nächsten A bis mindestens 1.110 verzögern. Für die
verbliebenen Einwände müsste A bereits bis Takt 259 nach TX gewinnen.

* Gewann vor IN ein B, so mussten am Anfang von Timer1 der Überlauf
  (O) und RX vor TX gewinnen. Der zu O gehörige B ist spätestens
  nach 64 Takten sichtbar. Schon der Überlaufkörper braucht mindestens
  67. B kann beim TX nicht mehr anstehen, weil er Vorrang hätte. Der
  letzte B war also der zu O gehörige aus PWM-Zeile null. Es genügen
  `728 + 1 + 196 + 4 = 929` bis zur ersten Öffnung.
* Andernfalls kostet der Dienst vor IN höchstens 111 Takte. Für
  diese Zeile gilt `111 + 1 + 196 + 4 = 312`. Bei einem B unter den
  ersten beiden Diensten im Timer1 gilt dieselbe Schranke für das
  Alter seines Flags bei der ersten Öffnung. Ein früher sichtbares
  Flag hätte schon vor IN gewonnen.

Die Grenzen enthalten den [ganzen Eintritt](step_grant_entry.md) und
vier Takte Reserve. Der ursprüngliche Timer1-Vergleich wird bei der
Auswahl quittiert. War er schon vor der Auswahl vor IN sichtbar,
hätte Timer1 dort gewonnen. Bei hinreichend großem vorigem TOP kommt
bis zum Schreiben des vorläufigen TOP und dem Test bei `0xe796`
kein weiterer Treffer hinzu. Ab dort gilt der vorläufige TOP 61.000.
Wie bei der [Timerprüfung](step_retry.md) muss ein schon erfolgter
Vergleich rechtzeitig sichtbar sein. Ein übergangener Vergleich und
Fremdzugriffe sind ausgeschlossen.

TCNT1 bei der Auswahl von TX ist höchstens
`max(929 + 2 + 85 + 82, 312 + 2 + max(728 + 85, 837 + 82)) = 1.233`.
Ein neues Zurücksetzen kann diesen Wert nur verkleinern.

## Schnitt mit den Timerphasen

Bei B unter den ersten beiden Diensten zieht die Prüfung je PWM-Zeile
vom B-Abstand 4.096 das Flagalter, zwei eigene Takte, B und den
anderen Dienst ab. Ohne B folgt das frühere B-Flag 64 Takte nach O.
Bis TX vergehen ab dem Flag mindestens 232 Takte für B, ein
Vordergrundtakt, 118 bis zum NOP, zwei NOP und zweimal mindestens
66 für die beiden Dienste. Für O und RX muss außerdem das frühere
Byte am NOP schon mindestens `640 − 84 − 2 − 85 − 82 = 387` Takte
vorliegen können. Die Tabelle gilt je Paar für TX bis 84 bei
[beiden Altersgrenzen](ready_age.md) und den drei genannten CLI.

| RX / B und O | Ohne weitere Vorgabe | Vergleich noch möglich bei TOP ab 313 | Bei TOP ab 930 |
|---|---:|---:|---:|
| 691 / 1.523 | 4.319 | 1.144 | 0 |
| 968 / 1.206 | 4.002 | 827 | 0 |

Die letzten beiden Spalten betreffen nur das Flag. Für das Entfallen
des Z-Aufschubs muss auch das [gespeicherte Alter](../solo_tx_retry_age.md)
reichen. Der E-Aufschub bleibt separat zu prüfen.

Wäre ein durchgehend zugelassenes A bis Takt 61 sichtbar, würde es
spätestens die zusätzliche Öffnung bei `0xe7ba` bekommen. Der Test
bei `0xe7b2` liegt mindestens `61 + 1 + 2 + 2` Takte nach Auswahl
von TX. Vier Takte Reserve sind enthalten. Bei A an dieser Öffnung
gewinnt RX am Schritt und endet bis `84 + 177 + 231 + 82 = 574`,
vor dem zweiten Byte. Gewinnt RX direkt am Schritt, endet es noch
früher. Für die verbleibende Folge muss daher A am Schritt gewinnen.
Das neue Flag liegt in den Takten 62 bis 259. Die tatsächliche
Auswahl darf später als das Flag liegen. Das Zeitfenster setzt
ununterbrochene Freigabe und unveränderte Flagbildung voraus.

Die [Gegenrechnung](step_third_clock_test.py) zählt jede der 16.384
Positionen von der vorherigen B-Flanke her nach. Die Eingaben und
Betriebsbedingungen der [dritten Öffnung](step_third.md) gelten
weiter. Die Untersuchung endet an der ersten RX-Lücke.
`releaseProof=False`.
