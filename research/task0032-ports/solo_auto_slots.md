# Solo X44 · Letzte mögliche E-Auswahl vor einer Sperre

[Die gemeinsame Zeitrechnung](solo_auto_frontier.py) übernimmt für jede
einzelne Timer1-Fortsetzung die Abschaltung von COMPA. Die frühere
[Trennung am Terminalwert](solo_tx_fg_terminal.md) behandelte vor allem
den unmittelbaren Rücksprung zur CLI. Jetzt bleibt auch jede frühere
Auswahl im alten Timer1 und vor der CLI im Vordergrund erhalten.

Sind vor RETI noch j Auswahlen möglich und stehen vor der Sperre noch
l offene Vordergrundbefehle, kann der erste COMPA höchstens die ersten
j + l Gelegenheiten nutzen. Dies gilt nur auf dem Weg mit nachgewiesener
Abschaltung und ohne früheren neuen Timer1. Tritt dieser vor der
Sperre ein, lässt die Rechnung COMPA an allen sieben Stellen zu.
Eine anstehende E-Anforderung bleibt vor der Sperre ebenfalls erlaubt.

* Bei den [Fehlerpfaden](solo_tx_heat_off.md) gilt die Schranke nur
  im Zweig mit Aufruf der Abschaltung. Der Zweig ohne diesen Aufruf
  behält alle Gelegenheiten.
* Bei `0xf08c` und `0x2b4f8` sowie dem unmittelbar vorangehenden IN
  wurde die [Abschaltung auf jedem Rückweg](solo_tx_fg_disarm.md)
  geprüft. Die davor liegenden Verzweigungen bleiben uneingeschränkt.
* Bei `0x33070` und `0x33072` gilt schon beim Eintritt die
  [Sperre durch die Kraftmessung](solo_tx_fg_inhibit.md).

Die bisherigen Annahmen über die fehlende erneute Freigabe und den
regulären Timer1 bleiben bestehen. Der Präfixlauf und die unabhängige
Kontrolle aller 210 Reihenfolgen berücksichtigen die zulässigen Stellen
getrennt. Der Test umfasst auch den Übergang unmittelbar vor der
Sperre und 200 zufällig erzeugte Kostenreihen und Sperrpositionen.

| COMPA frühestens bei 1.450, TX bis 84 | Vorher | Jetzt | Offene Kombinationen aus Paar und Phase |
|---|---:|---:|---:|
| Breit | 38 | 26 | 218.968 |
| Fortgesetzte Fahrt | 16 | 12 | 84.404 |

Ohne zusätzliche Zeitgrenze bleibt die Zahl der Paare gleich.
Für die gemeinsamen Zeitgrenzen im breiten Modell reicht nach der
[Rechnung zu Heizproben](solo_auto_ticket.md) jetzt dieselbe
maßgebende Kombination `0xec26 × 0xe438` wie bei fortgesetzter Fahrt.
Für 335 der 347 Paare genügen beide Dienste ab jeweils 1.415 Takten.
Die zwölf übrigen bleiben offen. Bei fortgesetzter Fahrt genügen
für alle 262 Paare jeweils 1.398 Takte. `releaseProof=False`.
