# X44 · Auf welcher Seite der Vorhaltfreigabe liegt der erste E-Puls?

**Für die untersuchte Folge aus zwei aufeinanderfolgenden
physischen E-Schritten kann der erste Puls auch vor der Freigabe
des letzten X-Vorhalts nicht rechtzeitig liegen.** Die späteste
mögliche alte Auswahl ist −1.833, der früheste benötigte Zeitpunkt
−1.785. Das ergibt **48 Takte** Abstand.

Der [Nachweis für die Zeit nach der Freigabe](wait_anchor.md)
schließt die drei kurzen Einstiege sowie den unmittelbaren
X-Abschluss aus. Zusammen decken beide Rechnungen die angegebene
Pulsfolge bei regulärem stehendem X-Ende ab.

## Voraussetzungen für die Reihenfolge

Es gelten die [Bedingungen für die letzte X-Periode](wait_forward.md)
und die [Rückwärtsrechnung](wait_settle.md) bei Advance mit I = 36.
Insbesondere gilt hier der [intakte primäre Zeitanker](../solo_booking_scope.md).
Die letzte innere Veröffentlichung enthält die nachgeführte E-Uhr.
Danach kommen bis zum beobachteten Puls im Heizablauf keine
Grundbuchung, Entleerung, Rücksetzung, neue Vorhaltanforderung
oder fremde Richtungsänderung. Der einzige noch mögliche Wechsel
des Vorhalts ist das Setzen auf null im regulären X-Abschluss.

Die erste E-Auswahl muss zwischen −1.785 und −1.720 liegen.
Sie setzt aus TCNT0 = 188 den Vergleich 225. Der nächste autonome
A-Dienst nach der Freigabe muss ebenfalls pulsen. Zwischen beiden
liegt kein weiterer E-Dienst. Ein Richtungswechsel würde eine eigene
Auswahl verbrauchen. Beide physischen Schritte brauchen deshalb
dieselbe Richtung. Der Zeitnullpunkt ist der Eintritt in die
Heizfunktion, der frische Timer1-Treffer liegt bei +40.

## Rückwärts vom letzten X-Vergleich

T ist der letzte **Nominalvergleich** für X. Er liegt vor oder
bei 40 − 1.001 = **−961**. Der X-Abschluss verlangt bereits
mindestens diesen Abstand zum nächsten Treffer. Weitere
Warteaufrufe vergrößern ihn nur. Selbst die früheste gesuchte
Auswahl liegt somit frühestens 824 Takte vor T.

Vom vorletzten X-Schritt bis T liegen mindestens 47.338 Takte.
Die letzte innere Vorhaltveröffentlichung U liegt spätestens
19.551 Takte nach diesem Schritt. Damit verbleiben ab U bis T
mindestens **27.787**. Diese Rechnung braucht die Frist bis zum
Nominalvergleich. Ein Mindestabstand der beiden X-Flanken allein
würde nicht ausreichen.

Seien q die Grundbuchungen abzüglich der vorzeichenbehafteten
physischen E-Schritte und h der nichtnegative Vorhalt.
Unmittelbar vor dem ersten Puls ist q + h der wartende Saldo.
Nach dem ersten Puls und der Freigabe ist der Saldo q − 1 bei
einem Vorwärtsschritt und q + 1 bei einem Rückschritt.

### Zwei Vorwärtspulse

Erforderlich wäre q ≥ 2. Vom vorletzten X-Schritt bis zur ersten
Auswahl vergehen mindestens 47.338 − 824 = **46.514** Takte. Bei
mindestens sieben X-Schritten je E-Grundbuchung und dem
[geprüften ECMP-Rest](../advance/interval.md) reicht die Frist
von 26.251 Takten bereits für q ≤ 1. Ohne weitere Buchung
bleibt das erhalten. Ein Rückpuls ist nur bei q + h < 0 möglich,
er kann daher q höchstens auf null erhöhen.

### Zwei Rückpulse

Erforderlich wäre q ≤ −2. Vor der ersten Auswahl muss der
Rückschritt bereits seit U ausführbar gewesen sein. Ein
nichtnegativer Saldo kann sich bei unverändertem Vorhalt durch
einen Puls nur null nähern. Ein gehaltener einzelner Gegenschritt
bei vorwärtiger Richtung bleibt ohne Änderung stehen. Bei bereits
rückwärtiger Richtung ist auch der letzte Einzelpuls ausführbar.

* Begann der ausführbare Bedarf vor U, liefert der [frühere
  Schnitt](wait_settle.md) bei spätestens T − 6.923 schon q ≥ −1.
  Dieser Schnitt liegt sicher vor der gesuchten Auswahl, auch bei
  einem angeschnittenen E-Dienst. Bis dahin und weiter bis zur
  Auswahl können nur Rückpulse q erhöhen.
* Begann er bei U, betrug der bisherige Vorhalt höchstens drei.
  Mit höchstens einem alten Rückschritt gilt somit −q ≤ 4.
  Vor dem gesuchten Puls dürfen höchstens zwei Rückpulse erfolgt
  sein. Die zweite vollständige Bedienung ist spätestens nach
  20.511 Takten beendet. Danach genügen 38 Timerticks, 3.963 Takte
  bis zur Auswahl und vorsorglich nochmals neun für die Freigabe
  eines alten Ziels. Die [Dienstgrenze](../advance/interval.md)
  enthält für den letzten Aufruf weitere 262 eigene Takte.
  Diese fallen erst **nach** der gesuchten Auswahl an.

Damit liegt die späteste Auswahl des dritten Pulses bei
U + 20.511 + 38 × 64 + 3.963 + 9 = **U + 26.915**.
Das ist höchstens T − 872 und damit spätestens −1.833.

Liegen beide Pulse nach der Freigabe, sind bei Freigabe
mindestens zwei und nach der [Saldenrechnung](wait_end.md)
höchstens drei Rückschritte offen. Jetzt greift der [Ausschluss
ab X-Ende](wait_anchor.md). Andere Pulsphasen, neue E-Aufträge
oder ein Wechsel des Bewegungsbesitzers bleiben offen.

## Nachprüfung

Mit aktiven Assertions ab research/task0032-ports ausführen.
Der [Prüfer](wait_limit.py) bindet auch die Rechnung für spätere
Auswahlen ein. Die [Tests](wait_limit_test.py) prüfen Vorzeichen,
mögliche Ausgangsbeträge und die Zeit der letzten Auswahl.

```sh
python3 -B -m unittest joint.wait_limit_test
python3 -B joint/wait_limit.py
```

SHA-256 der sortierten JSON-Zeile mit LF ist
`0b0e431840ec957ee88e1a78f3e5403102a8161ddb3b3ef49e5991c22b7c906f`.

`conditional=True`, `runHistory=False`, `physicalAcceptance=False`,
`releaseProof=False`.
