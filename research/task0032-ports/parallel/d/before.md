# Nachschub im letzten laufenden Timer1

**Bei den vier V1-Halten reicht ein Startbit ab 771 CPU-Takten vor
dem ursprünglichen Leerstand**, um den letzten alten E-Puls als
Ursache des [vorbereiteten Verlusts](../../joint/wait_powered.md)
auszuschließen. Dabei darf sich der Zeitpunkt der Entnahme verschieben.
Die bisherige [Grenze von 168 Takten](../../joint/solo_restart_idle.md)
ließ schon das erste Byte erst nach Rückkehr vom Puls enden. Hier
darf das Byte noch bei belegter Queue fertig werden.

## Schnitt und Voraussetzungen

Null ist das Ende des Schreibens nach `0x168f` bei `0x28480` im
**unveränderten** Verlauf. Auf Arduino #3000 im
[Beobachter](../../joint/solo_contour.py) ist das der Eintrag in
`retired`. Die [vier alten Pulsdienste](../../joint/solo_restart_idle.md)
enden bei +471, +471, +468 und +469. Jeder kostet 231 Takte.
Das zugehörige Flag ist spätestens bei Auswahl sichtbar, also bei
+240, +240, +237 und +238. Der spätere Dienst ist leer.

Es gilt der [stehende Austritt](../../joint/wait_return.md) des
letzten normalen G1 über `0x2d0aa` mit aktiver, freier
Advance-Steuerung, Intervall 36, intakter Heizfreigabe und gesundem
Druckbetrieb. Keine Fremdaufträge, Scans, Störung, Entleerung oder
weitere E-Freigabe. Die [Besitzerregeln](../../joint/wait_writers.md)
gelten bis zur nächsten Bewegung. Der Empfänger ist leer, der
Vorlauf unverändert bis zum ersten verschobenen Byteende. Ein
Start wirkt im V1-Modell nach 640 Takten. Wie bisher reicht der
Bereich bis zum ursprünglichen Sendebeginn. Andere Ursachen einer
Änderung vor diesem ersten Byte sind ausgeschlossen.

## Rechnung

Der [Prüfer](before.py) benutzt den Timer1-Graphen des geprüften
Programms. Die Zeitanteile zählen **mindestens** so viele eigene
CPU-Takte. Verschachtelte Interrupts können sie nur verlängern.

| Von | Bis | Takte |
|---|---|---:|
| Letzte Vorhalt-CLI `0x312c8` | Erste Auswahl `0x3131c` | 71 |
| Erste Auswahl | Entnahme-CLI `0x28454` | 36 |
| Entnahme-CLI | Belegung null | 25 oder 28 |
| Belegung null | Altes RETI einschließlich | 235 |
| Frischer Timer1 nach Vektorsprung | TX-Auswahl bei `0xec26` | 207 |

Damit hat die Vorhalt-CLI spätestens bei −132 begonnen. Ein erstes
Byteende ab −131 wahrt diesen Schnitt. Bis `0x3131c` ist die
Auswahl gesperrt. Die Nullsetzung des Vorhalts und eine eventuelle
E-Freigabe sind daher in beiden Verläufen identisch. Bei
`0x28454` liegen die letzte X- oder Y-Entscheidung und die
Festlegung auf das stehende Ende bereits zurück. Der Vordergrund
kann keinen Nachfolger mehr anschließen. Für einen Sendebeginn ab
−664 liegt selbst die Entnahme-CLI schon vor dem ersten Byteende.
Dann bleibt der Zeitpunkt des Leerstands gleich.

Für die erste Abweichung gibt es zwei Möglichkeiten.

* **Noch in Timer1.** Die neue RX-Auswahl kann an einer der 17 offenen
  Stellen bis einschließlich `0x28454` eintreten. Selbst wenn alle
  fremden Dienste einschließlich RX kostenlos wären und die letzte
  Stelle schon bei −131 erreicht würde, käme der kritische TX frühestens
  bei −131 + 25 + 235 + 207 = **+336**. Eine Verschiebung der Entnahme
  nach vorn ist in dieser Rechnung enthalten.
* **Später oder gar nicht.** Der alte Timer1 endet frühestens bei +235.
  Das ergibt mindestens +442 bis zur kritischen Stelle. Der alte
  Aufruf selbst erreicht `0xec26` nach dem Schnitt nie.

Von −131 bis +240 passen keine zwei [autonomen E-Dienste](../../advance/spacing.md)
mit mindestens 2.470 Takten Auswahlabstand. Der E-Auftrag der
unveränderten Fahrt steht also bei einer früheren Abzweigung bereits
fest. Weder RX noch TX, COMPB oder Überlauf schreiben ihn um.
Ohne vorzeitige Bedienung bleibt das Flag bis zur Auswahl gesetzt.
COMPA hat Vorrang vor TX, läuft ohne Verschachtelung und gibt den
einzelnen Rückschritt aus. Bei einer Abzweigung erst nach seiner
Auswahl ist der Pulsdienst bereits gesichert. An `0xec26` kann in
beiden Fällen höchstens der [leere COMPA](first_e.md) übrig sein.

## Übertragung und Grenzen

Auch ohne die vier Zeitstempel genügt B an `0x3131c` ein einzelner
ausführbarer Puls bei passender Richtung, Vorhalt und Restzeit null
sowie ein eingeschalteter Vergleich mit Flag binnen **502 Takten**.
Der früheste kritische TX benötigt ab dort 36 + 25 + 235 + 207 = 503.
Bei frischer Freigabe mit Rest null **vor** der Freigabe reicht
die [Grenze von drei Timer0-Ticks](../../joint/wait_span.md) von 193 Takten ab
Beginn der Zählerprobe. Ein mitgebrachter Rest von 36 kann die
Grenze verletzen. Auch mehrere alte Pulse sind gesondert zu prüfen.

Für einen abweichenden Druckablauf muss C die erste Änderung und
den leeren Empfänger belegen. Die Verschiebung selbst ist keine
neue UART-Frist. Die bedingten Leseschranken für die
[leere Queue](../../joint/solo_restart_idle.md) oder die
[direkte Übernahme](first_e.md) benötigen am späteren TX wieder
deren eigene Phasen- und Empfangsvoraussetzungen. Insbesondere wäre
ein früher schon wartendes RX kein neues leeres Empfangsfenster.

## Nachprüfung

Ab `research/task0032-ports` erhält das Modul `parallel.d.before`
mit aktiven Assertions und NetworkX 3.4.2 den Quellstand
`c48c392c0f0d8cd2fa074e57079126c48d5ed70c`, Arduino #3000 und
Native #1436. Die Archive sind per SHA-256 gebunden. Der Prüfer
vergleicht alle 7.517 Timer1-Befehlsadressen einschließlich
Vektorsprung zwischen beiden ELF-Dateien. Die vier alten Endzeiten
stammen aus dem gebundenen Bericht auf
`da1be9862c0d32691a700fae8f18ca82482cea24`, ohne erneute Fahrt.
Die sortierte JSON-Zeile mit LF hat SHA-256
`cf82a9fc8fadcc52914e1dc72a0d18f7e72565f1a5b883c3fe2309d0271f0ef0`.
Die [vier Tests](before_test.py) prüfen beide Schnitte, alle 17
Stellen, Gleichstand und restzeitabhängige Aktivierung.
