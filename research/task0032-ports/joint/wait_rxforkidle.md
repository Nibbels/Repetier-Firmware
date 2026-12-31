# X44 · Timer1 nach 500 ms Pause bis einschließlich N244

**Bis zum Ende der ersten 154 Bytes samt Nachlauf kann Timer1
höchstens den ersten Warteeintrag entnehmen.** Bei jeder Rückkehr
in den Vordergrund ist der aktive Zeiger null. E-Saldo und Vorhalt
bleiben null, COMPA bleibt abgeschaltet. Das gilt auch bei
teilweiser Veröffentlichung der Warteeinträge. Der
[Prüfer](wait_rxforkidle.py) setzt den [Eingang bei +31.146.026](wait_rxforkcut.md)
und das reguläre Profil von Arduino #2995 voraus. Alle Zeiten
zählen ab C = 120.474.342.

## Was Timer1 sehen kann

Am Eingang sind Lese- und Schreibindex eins. Queue, Aktivzeiger,
`stepperWait` und Relaxationszähler sind null. Alle vier Antriebe
sind softwareseitig bereit. Das alte A-Flag ist gesetzt, sein
Interrupt gesperrt. Die Z-Korrektur ist bei −5 ausgeglichen.
Die Rechnung setzt die unveränderten Versätze und das bestätigte
Z-Plateau bei nominal X = 6.796, Y = 0, Z = 256 voraus. Ohne neue
nominale Bewegung bleiben diese Koordinaten auch beim Abruf des
Korrekturauftrags von B34500 gültig.

Die verknüpfte [Prüfung der Veröffentlichung](wait_rxascii.md)
umfasst 440 Fälle. Der erste reguläre optimierte G1 mit Bewegung
reserviert vier Warteeinträge vor dem Bewegungseintrag. Bleibt
eine Bewegung aus, bleibt auch die Queue leer. Der erste sichtbare
Warteeintrag hat Flags 1, einen Schwellenwert von drei und keine
Steueraufgabe. Der Lookahead überspringt ihn, Wiederholung und
Gruppierung können ihn nicht ersetzen. Bit 7 der Flags bleibt
gelöscht. Das gilt auch, wenn Timer1 während der vier einzelnen
Veröffentlichungen eintritt.

* Leer bleibt der Zeiger null. `onIdleTick` kann keinen Vorhalt
  abbauen. Die erste spätere Anhebung des Relaxationszählers auf 70
  liegt hinter der Veröffentlichung der Warteeinträge.
* Bei einem bis drei Einträgen aktiviert Timer1 den vorderen Platz
  kurz und gibt ihn ohne Entnahme frei. Ab vier entnimmt er genau
  einen und löscht den Zeiger. Keine dieser Entscheidungen startet
  die Bewegungsinitialisierung.
* Die Fortsetzungen bedienen die Z-Korrektur und die Restzeit.
  Die [Aufteilung in 32.769, 32.769 und 34.463 Takte](wait_rxforkx.md)
  lässt bis +31.247.476 keine zweite reguläre Entnahme zu. Selbst
  mit sofortiger Veröffentlichung bleiben 928 Takte Abstand.

Vorausgesetzt sind der ungestörte G1-Ablauf ohne Abbruch,
Fremdschreiber, Treiberabschaltung, Direktfahrt oder Stornierung,
die regulären Heizfristen und die unveränderte Register- und
Stackdisziplin. In diesem Ablauf kann auch der Vordergrund den
A-Dienst bei leerem E-Saldo nicht scharf schalten.

## Obergrenzen für den verknüpften Code

| Weg | Knoten | Öffnungen | Eigene Takte bis RETI | Bis TOP 61.000 | Ab TCNT1 bis RETI | Mindestzuschlag |
|---|---:|---:|---:|---:|---:|---:|
| Leer | 399 | 10 | 635 | 163 | 115 | 128 |
| Warteeintrag bleibt | 368 | 36 | 608 | 163 | 106 | 160 |
| Erste Entnahme | 472 | 17 | 759 | 163 | 115 | 128 |
| Fortsetzung | 365 | 10 | 580 | 195 | 115 | 128 |

Die [Pfadrechnung](wait_rxwarm.md) schränkt die Graphen auf
bereite Z-Achse, ausgeglichene Korrektur und das gelöschte
Sperrbit ein. Sie lässt die Entscheidungen über ein nachgelaufenes
Flag zunächst offen. Die Anzahl möglicher und garantierter
Öffnungen stimmt für jeden Weg überein. Bis zum vorläufigen
TOP und ab der letzten Zählerprobe gibt es keine. 172 Ausführungen
im verknüpften Code prüfen alle Belegungen einschließlich der beiden
Fortsetzungen und Gegenproben an den Anhebungsgrenzen.

Bei höchstens 249 eigenen Vordergrundtakten bis zur Auswahl und
höchstens 495 Takten je fremdem Dienst sind einschließlich sechs
zusätzlicher Takte bis zu 750 Takte Anlauf möglich. Der erste
Aufruf hat keinen laufenden Vorgänger. Bis spätestens 750 + 195
ist der vorläufige TOP geschrieben, noch vor dem kleinsten
vorherigen TOP 2.000. Selbst 36 volle Fremddienste lassen bis
zum endgültigen Vergleich die Phase unter 61.000. Die Anhebung
ab der TCNT1-Probe hält die Rückkehr strikt vor der neuen
Fälligkeit. Damit kann jeder nächste Aufruf wieder ohne laufenden
Vorgänger beginnen. Bei den langen Intervallen bleiben sogar
750 + 759 + 17 × 495 + 128 < 32.768. Diese Aussagen betreffen
nur den geprüften Zeitraum. Ein am Ende noch laufender Aufruf
begründet keine Frist für spätere Eingaben.

Die RX-Lesefristen sowie die Gültigkeit der Vordergrundkosten
sind getrennt nachzuweisen. Keine Hardwarefreigabe.

## Wiederholung

```sh
python3 -B -m unittest joint.wait_rxforkidle_test
python3 -B -m joint.wait_rxforkidle source 2995.zip Csrc boot28b forkcut28.out cal28-forkgrid.out
```

SHA-256 von `WAIT_RXFORKIDLE` samt LF
`958b9d5d11b1d08468364e3d71ff426d6f90fa92a136d2e114d6c531a8043742`.
