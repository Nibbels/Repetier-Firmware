# X44 · Timer1 bei 5.774 bis 5.420 Schritten je Sekunde

[SLOWX](wait_rxslowx.py) untersucht die 78 Schritte in N123 bis
N138 für #2995. Ausgangspunkt ist [TURNCUT](wait_rxturncut.md)
nach X3633 bei C + 11.497.708. Der aktive Eintrag N88 enthält noch
25 von 31 Schritten. Für die Prüfsumme über N88 bis N105 wird
allein sein Restzähler auf 31 zurückgesetzt. Die Berechnung verwendet
jeweils den Rest am betreffenden Schnitt. N97 und N98 haben
ausnahmsweise beide die Länge 30.

| Paket | Erfasste Schritte | Linienwechsel | Positiver E-Puls |
|---|---|---|---|
| N123 | X3658–3662 | X3658 | X3659 |
| N124 | X3688–3692 | X3688 | X3689 |
| N125 | X3715–3719 | X3719 | – |
| N126 | X3738–3742 | – | X3742 |
| N127 | X3765–3769 | – | X3765 |
| N128 | X3796–3800 | – | – |
| N129 | X3818–3823 | – | X3818 |
| N130 | X3841–3844 | X3841 | X3842 |
| N131 | X3868–3872 | X3871 | X3872 |
| N132 | X3899–3903 | X3902 | X3903 |
| N133 | X3930–3933 | X3932 | X3933 |
| N134 | X3959–3964 | X3962 | X3963 |
| N135 | X4000–4004 | – | X4004 |
| N136 | X4029–4033 | – | X4031 |
| N137 | X4049–4052 | – | – |
| N138 | X4074–4077 | – | X4075 |

## Wurzel und Vorhalt

Die beiden Geschwindigkeitsabnahmen beginnen bei X3775 und X3989,
jeweils zwischen den Fenstern. Die Intervalle ab Anker vor der
TOP-Sicherung betragen 2.772 Takte in N123 bis N127, 2.870 in
N128 bis N134 und 2.953 in N135 bis N138. Schon das kleinste
Intervall plus 572 Takte zum Anker abzüglich vier Takten liegt
über 3.000. Die AVR-Proben prüfen beide Ergebnisse der
Sicherungsanhebung für den langen TOP-Pfad.

Die niedrigere Austrittsenergie erzwingt bereits vor dem ersten
Geschwindigkeitsabfall eine neue Wurzelberechnung. Bei X3962
wechselt die Linie zu N99 mit Eingang 31.080.625 und Ausgang
29.376.400. Der Pfad nimmt bei `0x3167a` den Zweig zu
`0x3167c` und bei `0x316d4` den Zweig zu `0x316d6`.
Der Horizont bleibt bei 68. Die folgenden Grenzen enthalten
die eigenen Takte des Timer1-Aufrufs.

| Schritte | Untergrenze | Obergrenze |
|---|---:|---:|
| X3962 | 3.484 | 4.445 |
| X3765 und X3963 bei OCR0A-Abstand 0 oder 1 | 1.492 | 2.314 |
| X3765 und X3963 bei größerem Abstand | 1.510 | 2.332 |
| X3766–3769 und X3964 | 1.380 | 2.194 |

Die übrigen Klassen stimmen mit [TURNX](wait_rxturnx.md) überein.
Für jeden Schritt von X3634 bis X4077 wird geprüft, dass der
ganzzahlige Vorhalt bei 13 bleibt. Die Multiplikation der
abgeschlossenen Rate mit dem Faktor der danach aktiven Linie
ergibt nach Division durch 65.536 entweder 13 oder 12 mit Rest.
Im zweiten Fall setzt das Aufrunden einen ausgeglichenen Saldo
voraus. Der Nettozähler folgt ausschließlich den Grundschritten
und steigt von 273 auf 324.

## Z-Korrektur und Geltungsbereich

Bei X4068 zwischen N137 und N138 korrigiert die Bewegung Z um
einen negativen Schritt. Für N138 muss nach X4073 die Position
(2.701, 0, 255) mit dem Z-Block `[255, 256, 0, -1, -1]` vorliegen.
Die vier Aufrufe ab X4074 erhalten diesen Block im SRAM und
lassen ihn unverändert. Für die übrigen 15 Fenster wird der
Block `[256, 256, 0, 0, 0]` geprüft. Die Entstehung der Korrektur
zwischen den Fenstern ist separat nachzuweisen.

Für jede der 78 Positionen prüfen drei Belegungen (3, 29, 40),
drei AVR-Ausgangszustände und vier OCR0A-Abstände die gewichteten
Kanten und die Zustandsübergänge. Das ergibt 2.808 Timer1-Aufrufe.
Vor der gemeinsamen Zeitrechnung muss `bind` alle 16 beobachteten
Eingänge einschließlich der aktiven Linien und zweier Nachfolger
bestätigen. Der [COMPA-Einschub](wait_rxlead.md) vor der Rundung
ist eine Voraussetzung. Die RX-Fristen und der durchgehende
Zeitablauf bleiben separat zu prüfen. Keine Hardwarefreigabe.

## Reproduktion

Die [Tests](wait_rxslowx_test.py) prüfen auch ein falsches
Z-Ziel, einen falschen Vorhalt und veraltete Energiegrenzen.
Eingaben sind die Ergebniszeilen mit LF und das Speicherbild
nach X3633 mit 8.704 Bytes und 32 Registern. Alternativ ersetzen
die sechs Simulationseingaben von TURNCUT das Speicherbild.

```sh
python3 -B -m unittest joint.wait_rxslowx_test
python3 -B joint/wait_rxslowx.py "$W/source" "$W/2995.zip" "$W/Csrc" \
  "$TURNX" "$TURNCUT" "$SNAPSHOT" | sha256sum
```

SHA-256 von `WAIT_RXSLOWX` mit LF
`e9bbc923124bc84f9f64cd444b39a2a5f3cc5aa9800e7fb88e8843900250ff2f`.
