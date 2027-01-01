# X44 Solo, 256 kurze G1 mit vier Sendepausen

Die beiden neuen V2-Fahrten mit 0 und 200 ms ergänzen die
[275 und 500 ms](reloc_v2.md) bei unverändertem Reset, Modell, Sender,
Mesh, X44 Auto und Hotend. Die Pause vor N238 beginnt bei Takt
143.644.506. Bis vor dem frühesten ersten Byteende 640 Takte später
stimmen die Eingaben, Planertests, Speicherungen und Motorausgänge
überein. Alle vier Läufe enden nach M400 bei **7.802/0/254/896**
Schritten X/Y/Z/E. Je 259 Quittungen bei 5.666 V2-Bytes, höchstens
fünf offene Rahmen und 110 Byte.

## Zeit am 16-MHz-Modell

Vom Aufruf N15 bis zum Aufruf N272 (M114) in CPU-Takten. Die Spalte
Timer1 zählt nur eigene Arbeit. Jeder verschachtelte Dienst zählt einmal
beim inneren Vektor. Eine zweite Rechnung über die Vereinigung aller
IRQ-Zeitintervalle bestätigt diese Zuordnung.

| Pause | Gesamt | Timer1 | Übrige IRQ | Außerhalb IRQ | RX-Zweierfolgen |
|---:|---:|---:|---:|---:|---:|
| 0 ms | 31.472.346 | 14.011.599 | 3.481.889 | 13.978.858 | 15 |
| 200 ms | 32.227.465 | 14.017.054 | 3.541.940 | 14.668.471 | 16 |
| 275 ms | 33.032.878 | 14.109.642 | 3.615.677 | 15.307.559 | 12 |
| 500 ms | 36.260.658 | 14.796.140 | 3.870.692 | 17.593.826 | 14 |

Die drei Pausen verlängern das Fenster gegenüber 0 ms um 47,19 / 97,53 /
299,27 ms. Wer die ganze Sendepause zur ununterbrochenen Fahrtdauer
addiert, zählt die währenddessen ausgeführte Bewegung doppelt.

Die RX-Zählung umfasst je 5.734 Bytes einschließlich Einrichtung.
Liegt beim RETI des RX bereits das nächste Byte vor, zählt es zur
selben Folge. Höchstens zwei Bytes, erste Lesung bis 898, zweite bis
341 Takte ab jeweiligem Byteende. Das sind Beobachtungen dieser vier
Eingaben. Andere Ankunftsphasen brauchen eine eigene Fristrechnung.

| Pause | N17–269, Takte | Streuung | Minimum bis N238 | X-Abstand vor N238 | X-Abstand vor N239 | Negative E-Schritte |
|---:|---:|---:|---:|---:|---:|---:|
| 0 ms | 26.566.931 | 11,89 % | 39 | 4.166 | 4.386 | 7 |
| 200 ms | 27.324.804 | 13,77 % | 14 | 4.157 | 4.167 | 7 |
| 275 ms | 28.128.554 | 17,00 % | 2 | 49.281 | 48.887 | 19 |
| 500 ms | 31.355.172 | 20,84 % | 0 | 3.651.035 | 6.751 | 15 |

Das mittlere Zeitfenster reicht von der ersten bis zur letzten der
7.710 positiven X-Flanken von N17 bis N269. Die Streuung bezeichnet den
Variationskoeffizienten der X-Geschwindigkeit über 245 gleitende Fenster
von der ersten X-Flanke einer Zeile bis zur ersten acht Zeilen später.
Die X-Abstände sind in CPU-Takten angegeben. Die negativen E-Schritte
gelten für die ganze Fahrt. Das Minimum zählt belegte Bewegungsplätze
vom Pausenbeginn bis unmittelbar vor Veröffentlichung von N238.
Ohne Pause ist die Queue in 109 Zeitfenstern voll, sonst in 82.
Bei 0 und 200 ms koppelt der Planer die Segmente an beiden Grenzen.
`MotionPlanner::limitJunction` quantisiert Austritt und Eintritt
getrennt. Die Sollwerte betragen 3.703 auf 3.704 und 3.704 auf 3.703
Schritte/s, jeweils kontrolliert bei Veröffentlichung und Entnahme.
Zwei erzwungene Gleichsetzungen und eine falsche Testbelegung werden
je Fahrt erkannt. Bei 275 ms bleiben zwei geplante Halte. Nur bei
500 ms läuft die Queue vorzeitig leer, nach N237.

Die Fenster entsprechen [solo_build_check.py](../../solo_build_check.py)
und [solo_group_feed_check.py](../../solo_group_feed_check.py).
Die Auswertung ermittelt die erste wirksame COMPB aus dem gemeinsamen
Vorteiler und der Löschung des Startflags neu, hier Takt 10.345.984.
Die 459 Takte auf dem ruhigen RF1000-Pfad von `769412d1` sind
kein X44-Kostenwert. Keine Zeitkorrektur, keine geänderte
Gruppierungsstrategie und keine allgemeine Termingarantie.

## Bindung an #3006 / #1442

Auf `f37aed6b` stimmt das Arduino-Ausführungsbild mit dem Piloten
überein. Für Native liefen die beiden neuen Fälle noch einmal auf
dem eigenen Bild. Nach Austausch allein der ELF-Kennung in der
erwarteten Datei stimmt der gesamte jeweilige Bytestrom.
Die [Zuordnung der längeren Pausen](reloc_v2_bind.md) bleibt separat.
Die folgenden SHA-256 beziehen sich auf die neuen Rohspuren außerhalb
von Git.

| Fahrt | SHA-256 |
|---|---|
| Pilot 0 | `841f065e670b05e34c3c74e3eb2919684817ecdeafd011a91b49e7fbf5213cac` |
| Pilot 200 | `de80837e0d490d2745d4b4bfa7b57ed57502852ea3a8cb0f36069ec3f67a3c7b` |
| Native 0 | `206ea7637d41fcedd06fdfa69569909e58d946956dfb6b4d81eb6d9c1a9cc5b3` |
| Native 200 | `e90d99e65b90225a4aa350ba2c69c7936fc9d6ecc57fb889e96a7cafe406e2ee` |

## Wiederholung

Wie bei [V2](reloc_v2.md), mit NumPy für CPython und aktiven Assertions.
`V2` ist der vorhandene
Ausgabeordner der drei V2-Fahrten, `SHORT` und `NATIVE` sind neue Ordner.
Die [Aufzeichnung](reloc_short.py) ändert im geprüften V2-Skript nur
Pausen und Fallauswahl. Der [Prüfer](reloc_short_check.py) bindet alle
vier Rohspuren. Die zusätzliche Paarprüfung verwendet die
[Originalarchivprüfung](reloc_v2_bind.md) für die beiden neuen Fälle.

```bash
export PYTHONPATH="$A:$C:$PORTS"
common=("$BASE" "$Z/2992.zip" "$Z/1436.zip" "$DUMP" "$Z/3000.zip" "$PILOT" "$SHORT")
pair=(--pair f37aed6bc53913fe7100cc0869e352e302e53b6a \
  5c63b1ab2d6d10b99a39122e63323c592317d1f545710575fd069aeb44bb58bb \
  ac7baf6c9d77d18abad124a93729c54c1a6356860be0fe0f2673af9587809c73 \
  "$Z/3006.zip" "$Z/1442.zip" --v2 "$V2" --native "$NATIVE")
pypy3 -B "$A/reloc_short.py" "${common[@]}"
pypy3 -B "$A/reloc_short.py" "${common[@]}" "${pair[@]}" --capture
python3 -B "$A/reloc_short.py" "${common[@]}" "${pair[@]}"
```

SHA-256 der vier Ergebniszeilen mit LF
`e88906334092db689f9ec14a0fa944b309d5fecb51f3b07dfefeb820e7d3fbac`.
