# X44 · N253 nach dem Wiederanlauf bei 500 ms Pause

**Die 22 Bytes von N253 passen zwischen die Aktivierung und den
ersten X-Schritt.** Der [Prüfer](wait_rxforkidlearm.py) beginnt
an einem neuen, per SHA-256 gebundenen Schnitt der
[Wiederholung](wait_rxforkfgboot.md) für Arduino #2995.
Zeitangaben beziehen sich auf C = 120.474.342.
Der [Nachlauf von N252](wait_rxforkidlewait.md) reicht bis
+31.599.255. Die Schritte vom letzten Warteeintrag bis zur
Rückkehr an den Dispatcher sind hier Beobachtungen. Ein Beweis
aller Laufzeiten des Aktivierungspfads steht damit noch aus.

| Schnitt | Aktion | Aktiver Zeiger | Belegung | Tick-Wort |
|---:|---|---:|---:|---:|
| +31.571.785 | Schleifenkopf vor N252 | 0 | 9 | 0 |
| +31.608.883 | Erste Öffnung nach Timer1 | 3.496 | 9 | 256 |
| +31.619.189 | Schleifenkopf vor N253 | 3.496 | 10 | 0 |

Timer1 wird bei +31.605.426 fällig. B34604 folgt 40 Takte
später. Die Auswahl von Timer1 liegt bei +31.605.484,
die von B bei +31.605.649 und dessen OCR-Schreibzugriff bei
+31.605.732. Beim ersten Schnitt nach der Rückkehr aus Timer1
ist das Feature-Bit noch gesetzt. Beim folgenden Dispatcher
ist es gelöscht. Erst hier beginnt die Rechnung für N253.
Beide Schnitte haben 5.304 empfangene und gelesene Bytes,
dieselbe aktive Zeile mit 31 ausstehenden Schritten und
dieselbe Position X6796 bei Z-Korrektur −5.

## Bedingungen im Empfangsfenster

* Die erfasste Timer1-Konfiguration hat TOP 47.338. Der nächste
  Vergleich liegt bei +31.652.765. Bis dahin schreibt kein
  anderer Dienst in die Timer1-Peripherie. E-Schuld und Vorhalt
  sind null, der Kanal A ist gesperrt. Das gesetzte A-Flag
  gehört zum alten, bereits abgeschalteten Dienst.
* Die beiden Heizziele und die im vorigen Abschnitt belegten
  Fristen gelten weiter. Die Eingangsbedingungen des
  [ruhigen G1-Vordergrunds](wait_rxforkfgquiet.md) bleiben
  erforderlich. Die sechs B-Termine B34608 bis B34613 erzeugen
  keine neuen Temperatur-, Feature- oder Korrekturaufträge.
  Mit den zwei Überläufen und den bisherigen UART-Kosten bleiben
  höchstens 599 Takte für B und 680 für O.
* N253 reicht von +31.631.047 bis +31.644.487.
  Die [63 Einzel- und Folgerechnungen](wait_rxforkidlerx.md)
  ergeben höchstens **646, 730 und 814 Takte** bis zur
  ersten, zweiten und dritten Lesung. Das größte beobachtete
  Einzelintervall beträgt 258 Takte. Nach dem Nachlauf bis
  +31.646.406 verbleiben **6.359 Takte** zum nächsten Timer1.

Damit sind ab N238 in der 500-ms-Fahrt 352 Bytes bedingt
abgedeckt. Die Eingangsannahmen und die Sperre für den
Hardwareversuch bleiben bestehen.

## Wiederholung

```sh
python3 -B -m unittest joint.wait_rxforkidlearm_test
python3 -B -m joint.wait_rxforkidlearm snapfg30c observe4 idle30-wait.out mot28-forkx.out forkcut28.out cal28-forkgrid.out fg30-quiet.out
```

SHA-256 von `WAIT_RXFORKIDLEARM` einschließlich LF
`4d0eec59620de5e46b6dbe851926eb8e428c9fd9b25ef1b217d77266bf822d61`.
