# X44 · Alle fünf ersten V2-Pakete von N15 bis N19

**Alle 110 Bytes erreichen UDR0 innerhalb von 1.276 Takten nach
ihrem jeweiligen Byteende.** Der [Prüfer](wait_rxnext.py) lässt ab
dem ersten Byteende einen ganzen TX von 74 Takten als Überhang zu.
Die Veröffentlichungszeiten der Bestätigungen sind frei. Die 327
untersuchten Empfangsfenster schließen Folgen über die vier
Paketgrenzen ein.

## Voraussetzungen am Hostschnitt

Arduino #2995, die vier [Vorgeschichten bis C](wait_rxv2.md) bei
120.474.342 und das dortige engere Profil. Der Referenzhost gibt
fünf Pakete zu je 22 Bytes auf einmal frei. Die Byteenden liegen
bei C + 10.640 bis C + 80.400 mit je 640 Takten Abstand. Die
Rechnung verwendet keine späteren Messwerte. Während des gesamten
Fensters gelten die regulären [Zeit- und Registerbedingungen](wait_rxbusy.md)
einschließlich der UART-Priorität, ohne Reset, Stopp, Bremsung,
Pause, Bedienaktion, Scan, Heizungsfehler, fremde Schreiber oder
laufende oder neu erteilte direkte Aufträge. TX ohne Resend-Marker.
Es zählt nur das Präfix bis zur ersten möglichen Verspätung.

* **Falls der erste G1 eine Bewegung veröffentlicht, müssen davor
  vier Warteeinträge stehen.** Das setzt beim ersten optimierten
  Auftrag leere Queue und abgelaufenen `relaxTicks_` voraus.
  Der erste Eintrag darf schon ab dem letzten Byteende von N15
  bei +24.080 erscheinen. Bis zur letzten Frist bei +81.679 bleiben
  57.599 Takte. Nach der [Restzeitrechnung](wait_rxascii.md) können
  höchstens zwei Warteeinträge ausscheiden. Eine unvollständig
  veröffentlichte Queue, Wiederholungen und ein laufender
  `stepperWait` sind zulässig. Keine Verwerfung der Queue.
* Bis dahin gibt es keinen nominalen Schritt. Der aktive Zeiger
  ist bei jeder Vordergrundfortsetzung null, auch nach Rückgabe
  oder Entnahme eines Warteeintrags. E-Saldo und Vorhalt bleiben
  null, COMPA aus. Die [Geometrie](wait_job.py) am unveränderten
  Ort (1.432, 0, 256) liefert auch bei Änderung des Schichtbeginns
  zwischen 1 und 1.280 Schritten Korrekturziel null. Das verlangt die
  Nullversätze aus dem N15-Fall. Ohne aktive Bewegung fehlt die
  Bedingung für eine neue Erhöhung des Sense-Offsets.
* Der [Temperaturzähler](wait_rxtick.md) erreicht höchstens 320
  von 391. Der nächste Timer3-Umlauf liegt nach dem Fenster.
  [Timer0](wait_rxpoll.md) hat 20 COMPB- und fünf Überlauffälligkeiten.
  Die letzte davon betroffene ADC-Probe gehört zu B26907. Seit B26880
  gibt es keine Veröffentlichung. Es gelten die engeren Preise
  mit ruhenden Tasten und X24 aus. Die [Vordergrundkurve](wait_rxnull.md)
  beginnt mit 284, 286, 316, 317 und 321 Takten.

## Wann kann der nächste Timer1 einen Rest fortsetzen?

Sei j die Zahl der **tatsächlich im Vordergrund** verdrängten
Auswahlen zwischen der Rückkehr eines alten Timer1 und dem Eintritt
des nächsten. Für **j > 0** ist die Folge aus altem Leerlauf und
frischer Fortsetzung eines positiven Rests ausgeschlossen.

1. Im Leerlauf liefert `0xecda` genau 3.000. Bei ausgeglichener
   Korrektur liefert `0x30f90` null. Damit kann die Wahl des TOP
   ab `0xe824` die 3.000 nur anheben. Ist OCF1A bei `0xe862`
   frei, schreibt der Weg über `0xed28` den Rest null.
2. Ist das Flag gesetzt, bleibt der Rest 3.001. Nach der Freigabe
   von OCIE1A bei `0xe618` gewinnt Timer1 an der ersten zulässigen
   Auswahl vor COMPB, Überlauf, RX und TX. Der Pflichtbefehl nach
   RETI bleibt zulässig. Auch eine folgende Sperre kann die Auswahl
   verschieben, aber keinem anderen Dienst Vorrang verschaffen.
   Dann ist j = 0. Der Prüfer behält diesen Fall vollständig.
3. Der einzige direkte Schreiber von TIFR1 bei `0x35a0c` liegt im
   Start. TIMSK1 wird im betrachteten Betrieb nur von Timer1 selbst
   bei `0xe786` und `0xe618` geändert. Die weiteren Stellen gehören
   zum Start oder zum Reset. Von den vier Schreibgruppen für
   `stepperWait` ab SRAM `0x04ff` kann nur `0xe92e` einen positiven
   Rest erzeugen. Die übrigen löschen ihn bei Fehler (`0xe646`),
   Stornierung (`0xe76a`) oder Verwerfung der Queue (`0x2741c`).
   Eine neue Veröffentlichung im Vordergrund kann daher keine
   Fortsetzung erzeugen. Es gelten die geprüften Schreiber und
   intakte, exklusive Speicherzugriffe.

Die gelinkten Kontrollen umfassen 16 Fälle an den Grenzen der
TOP-Anhebung, jeweils mit und ohne gesetztes Flag. Bei einem alten
Warteeintrag oder einer alten Fortsetzung bleibt die Kombination
mit jeder neuen Timer1-Klasse zulässig.

## Grenze einer durchgehenden Empfangsanforderung

Die vier [Timer1-Graphen](wait_rxwarm.md) haben auch nach der
Einschränkung auf ausgeglichene Korrektur mindestens zehn garantierte
Öffnungen. Bis zu vier davon können durch COMPB, Überlauf und
zwei frühere RX verdrängt sein. Der Prüfer verteilt diese Dienste
wie bei [N15](wait_rxv2.md) auf alten Timer1, Vordergrund und frischen
Timer1. Er lässt bei jeder Verteilung einen früheren Abschluss zu.
Bei null bis vier Verdrängungen genügen 799, 800, 803, 1.070 und
1.072 eigene Takte ohne die verdrängenden Dienste und den UART-Rest.

| Lesung in derselben Folge | Fenster | Höchstens ab erstem Byteende | Grenze |
|---|---:|---:|---:|
| Erste | 110 | 1.276 | 1.279 |
| Zweite | 109 | 1.625 | 1.919 |
| Dritte | 108 | 1.709 | 1.919 |

Im teuersten ersten Fall reichen 74 + 803 + 286 + 80 + 33 = 1.276.
Die dritte Lesung erfolgt vor dem vierten Byteende. Insgesamt bleiben
für N15 bis N18 je 1.276 und für N19 1.262 Takte. Ohne Prüfung der
Timer1-Folge steigt der Rechenwert auf 1.304. Zwölf erste Lesungen
blieben offen. Bei 77 Takten TX reicht die Rechnung noch, bei 78
nicht mehr.

Ab N20 bestimmt die erste nummerierte Antwort den frühesten weiteren
Kredit. Die Folge darf über das Ende von N19 hinausreichen. Dieser
Übergang und der spätere aktive X-Schritt bleiben gesondert zu prüfen.
Keine Hardwarefreigabe.

```sh
python3 -B -m unittest joint.wait_rxnext_test joint.wait_rxv2_test
python3 -B joint/wait_rxnext.py "$W/source" "$W/2995.zip" "$W/Csrc" "$W/observe4" "$W/joined8" | sha256sum
```

SHA-256 der Ergebniszeile samt LF
`2d4f17093c18ddf9fdcdac90959e8df28b317f96e90175e960d0c96a8a6461ec`.
