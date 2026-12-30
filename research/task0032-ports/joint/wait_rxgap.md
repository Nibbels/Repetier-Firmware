# X44 · Erste Folgefreigaben mit beliebigen Sendepausen

**Ab dem ersten V2-Byteende sind im engen Profil alle Eingangszeiten
bis C + 97.754 mit mindestens 640 Takten Abstand abgedeckt.**
Die letzte zulässige Lesung liegt bei C + 99.033, einen Takt vor
der ADC-Veröffentlichung B26912. Für den Referenzhost umfasst das
ganz N20, wenn das LF von ACK15 bis C + 83.034 ausgeschoben ist.
Bei lückenloser Folge reichen die Schranken bis Byte fünf von N21.

Der [Prüfer](wait_rxgap.py) verwendet die Bedingungen und den
vollständigen verknüpften Bericht zum [ersten V2-Block](wait_rxnext.md)
für Arduino #2995. Sie gelten hier bis zur verlängerten Frist. Die
erste Eingabe bleibt bei C + 10.640. Ab da darf der Host Pausen
einfügen. Die [vier Warteeinträge](wait_rxascii.md) können ab
C + 24.080 eintreffen. Bis zur neuen Frist können höchstens drei
ausscheiden. Der Temperaturzähler erreicht höchstens 325 von 391.
Es gibt 24 COMPB und sieben Überläufe. Die regulären Pfade,
ruhenden Tasten, leeren E-Salden und die ausgeglichene Z-Korrektur
bleiben vorausgesetzt.

## Timer0 ohne ein vorheriges RX-Byte als Zeugen

Die [Timer1- und Vordergrundrechnung](wait_rxnext.md) zählt
Auswahlen bei durchgehend sichtbarer Anforderung. Sie gilt auch
für Timer0. Der neue Timer1 hat immer Vorrang vor B und O. Eine
Verdrängung im Vordergrund schließt daher wiederum den Wechsel vom
Leerlauf direkt zur Fortsetzung eines positiven Rests aus.

* **COMPB** hat Vorrang vor O und UART. Ein bereits gewählter
  Dienst kostet höchstens 82 Takte. Für B reichen somit ab Flag
  82 + 799 + 355 = **1.236** bis RETI. Vor dem nächsten Vergleich
  bleiben 2.860 Takte, genug für das Rückschreiben und die warme
  Wandlung. Die Rechnung beginnt mit dem geprüften Zustand bei C
  und erhält die Abstände von 4.096 Takten.
* **Überlauf** liegt jeweils 64 Takte vor einem B mit höchstens
  286 Takten. Der vorige B ist seit mindestens 4.032 − 1.236 Takten
  erledigt. Für O reichen 82 + 800 + 286 + 80 = **1.248**.
  Damit kann kein weiterer B die Grenze zuerst verletzen. Der
  letzte Überlauf im Fenster wird bis zum Schnitt ebenfalls mit
  diesem Preis belastet.

## Empfang nach einer beliebigen Pause

Beim ersten ungelesenen Byteende s muss ein noch laufender oder
anhängiger Timer0-Dienst frühestens bei s − 1.248 fällig geworden
sein. Bis zur letzten relevanten Auswahl bei s + 1.919 − 33 beträgt
die Spanne 3.134 Takte. Sie ist kleiner als die 4.032 Takte
zwischen B und dem nächsten Überlauf. Damit konkurrieren mit RX
höchstens ein einzelner B zu 355 oder der Überlauf mit dem 64 Takte
später fälligen B zu zusammen 366. Jeder Dienst zählt vollständig.
Beim Start bleibt Platz für 74 Takte alten TX oder den kürzeren
RX-Rest nach der Lesung.

Für die erste bis dritte Lesung ab s genügen **1.276, 1.625 und
1.709** Takte. Auch bei einer Pause ist die zweite Lesung frühestens
bei s + 640 fällig und ihre Frist frühestens bei s + 1.919. Die
dritte Lesung liegt vor jedem möglichen vierten Byteende. Bricht
die Folge ab, gilt die Rechnung ab dem neuen s. Am rechten Rand
zählen nur Dienste bis zur jeweiligen Frist. Ein erst danach
auftretendes Flag kann die rechtzeitige Auswahl nicht verhindern.

## Was die Hostzeiten entscheiden

Nach [der Senderregel](wait_activecredit.md) beginnt N20 bei
`max(80.400, LF15 + 640)` relativ zu C. Alle 22 Bytes benötigen
14.080 Takte. Bei LF15 = 83.035 endet das letzte Byte einen Takt
außerhalb der nachgewiesenen Eingangszeiten. Das ist keine
festgestellte verspätete Lesung. Bei LF15 bis 79.760 und LF16 bis
93.914 sind zusätzlich fünf Bytes von N21 enthalten.

In allen vier aufgezeichneten Fahrten liegen 137 Byteenden ohne
Pause im Fenster. Die beobachteten ACK-Zeiten von 39.598 und
88.685 Takten nach C sind keine Obergrenzen. Die Rechnung ist von
diesen Beobachtungen unabhängig. Eine spätere Antwort verschiebt
die zu prüfenden Bytes. Keine Hardwarefreigabe.

```sh
python3 -B -m unittest joint.wait_rxgap_test
python3 -B joint/wait_rxgap.py "$W/source" "$W/2995.zip" "$W/Csrc" "$W/observe4" "$W/joined8" | sha256sum
```

SHA-256 der Ergebniszeile samt LF
`b85c93e3fbbe98dd92932a01d7b30d4a4d3a3e75794c8e0779a982f18d32d743`.
