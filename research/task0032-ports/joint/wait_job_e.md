# X44 · Die erste Antwort muss während der langen X-Fahrt ablaufen

**Auch unabhängig von der Z-Korrektur scheidet der
[vorbereitete Ablauf](wait_prior.md) am Anfang des V2-Drucks aus.**
Wenn der Host N20 und N21 unmittelbar aneinanderreiht, endet sogar
ganz N21 vor dem letzten X-Schritt von N15. Bis dahin kann die Firmware
bei `0xec26` keinen schon gebuchten E-Rückschritt vorfinden. Das gilt
auch für einen Vorwärtsschritt und für eine Pause zwischen N20 und N21
von höchstens **801.753 CPU-Takten** unter den folgenden Bedingungen.

## Welche Vorgeschichte vorausgesetzt wird

* Der [Host](../solo_endpoint_binary.py) startet mit fünf Paketen N15
  bis N19 ohne Lücken. Die Zeichen dauern 640 Takte. Erst nach dem
  vollständigen LF von ACK15 und weiteren 640 Takten ist N20 frei.
  Sein tatsächlicher Start ist der spätere von diesem Termin und dem
  Ende von N19. Für N21 gilt dasselbe mit ACK16 und N20.
* Im [Vorlauf](wait_job.md) entleert M400 die Ausgänge vollständig.
  Weder offene E-Schritte noch Vorhalt bleiben. N15 wird vollständig
  zugelassen und fährt bei regulärer Ausführung von X = 1.432 bis 30
  mit einer steigenden X-Flanke je produktivem Timer1. Bis zum Abschluss
  bleibt der einmal laufende Bewegungsslot aktiv. Keine Wiederholung,
  verlorene oder verworfene Eingabe vor dem betrachteten Empfang,
  Direktfahrt, Fremdbuchung, Pause, Stoppbremsung oder Störung.
* Es gelten die überprüften Vektoren mit intaktem Stack, Registern
  und Objekten, Timer1-Selbstsperre, Timer0 mit Teiler 64 und festem
  [E-Intervall 36 bis 40](../advance/interval.md). Die nicht
  verschachtelbaren Dienste kehren mit RETI zurück. Nach RETI läuft
  ein Befehl, dann ist wieder eine Auswahl möglich. Der UART bleibt
  aktiv, UDRE ist bei wartenden Softwarebytes freigegeben, jedes
  Sendezeichen benötigt höchstens 640 Takte im Schieberegister.
  PWM und Überlauf behalten ihre Zähler- und Flagbedingungen.
  Der Berechnung liegen keine angenommenen Geschwindigkeiten der
  X-Fahrt oder des Vordergrunds zugrunde.

## Wie früh muss ACK15 den Softwarepuffer verlassen?

`GCodeInput` merkt die Bestätigung bei Annahme der Zeile vor.
`dispatchDeferred` sperrt die Ausführung bis zur Veröffentlichung
der ganzen Antwort. Der Sendering hält höchstens 63 Bytes. Wenn
N15 seine erste X-Flanke ausgibt, können vor seinem LF höchstens
62 Softwarebytes und ein schon gefülltes UDR stehen. Ein bereits
laufendes Zeichen kann UDR nur bis zum nächsten Zeichenstart
belegen. Nachträgliche Ausgaben reihen sich hinter dem LF ein.

Der [Prüfer](wait_job_e.py) untersucht alle 38.254 Zustände des
Timer1-Graphen von Arduino #2995 ohne Wegfilter. Die drei Kontexte
an `0x2d65e` erlauben jeweils **14 direkt aufeinanderfolgende
Interruptauswahlen** vor dem SBI, den zwölf Befehlen der
Motorbuchung und der CLI bei `0x2d688`. Die Buchung schaltet
keinen E-Dienst neu ein. Zwischen erster und letzter Auswahl
liegen 22 eigene Takte.

Von Vektoreintritt nach dem JMP bis vor SBI ergeben die kürzesten
Wege mindestens 378 Takte, von SBI bis vor RETI mindestens 281.
Verzweigungen mit demselben Nachfolger erhalten den billigeren
Preis. Für CALL, RET und RETI zählen nur vier Takte, für RCALL und
JMP drei. Kein Weg kann eine zweite solche Flanke ausgeben. Mit
RETI und dem nächsten Vektor-JMP sind das mindestens
378 + 281 + 4 + 3 = **666 Takte** je Flankenabstand. Selbst ab
der letzten Auswahl bleiben vor dem folgenden Fenster mindestens
644 Takte. Jede UDR-Übergabe kann damit höchstens ein Fenster
durch den eigenen TX-Dienst oder durch ein noch volles UDR erklären.

Bleibt LF im Ring und UDR ist schon zu Beginn frei, muss bei
ausbleibendem TX jede der 14 Stellen an einen höher priorisierten
Dienst gehen. Ohne RX kommen nur COMPA, COMPB und Überlauf infrage.
Seien deren Anzahlen a, b und o. Der Prüfer testet alle 120
Aufteilungen von 14 und bezahlt auch den letzten Dienst voll.

| Größe | Obergrenze |
|---|---:|
| Dauer t | 22 + 262a + 1.567b + 87o |
| a | 2 + ⌊t / 2.300⌋ |
| b | 3 + ⌊t / 4.096⌋ |
| o | 2 + ⌊t / 16.384⌋ |

Die [autonome A-Folge](../advance/spacing.md) hat mindestens
2.470 Takte Auswahlabstand. Eine weitere kurze Restwartezeit
wird zugestanden. Für [B und Überlauf](timer_phase.md) sind
Altflags und auch die Möglichkeit eines noch vor Fortschaltung
von OCR0B entstandenen Vergleichs eingerechnet. Keine Aufteilung
erfüllt alle drei Grenzen. Bei nur 13 Stellen wäre die Rechnung
mit sechs A, fünf B und zwei Überläufen nicht mehr ausreichend.
Das ist eine Gegenprobe zur Schranke.

Jedes ohne TX und ohne altes UDR belegte Fenster benötigt somit
mindestens ein RX. Vor der Absendung von LF15 können nach Annahme
von N15 nur noch 88 Bytes der Pakete N16 bis N19 anfallen. Wenn
LF15 bis nach dem 152. Fenster im Ring geblieben wäre, gäbe es
höchstens 62 + 1 + 88 = 151 Erklärungen für 152 Fenster. Damit
muss LF15 spätestens **vor der 153. X-Flanke** in UDR sein,
falls die Fahrt diese Flanke erreicht.

## Vergleich der verbleibenden Zeit

Vom ersten X bis zum Ende von N19 verbleiben höchstens 88 × 640
Takte. Bis zur 153. Flanke vergehen mindestens 152 × 666 Takte.
N19 ist dort also vorbei. Für LF15 bleiben höchstens zwei Zeichen
einschließlich seiner eigenen Übertragung.

| Ereignis bezogen auf die 153. X-Flanke | CPU-Takte |
|---|---:|
| Ende N20 spätestens | (2 + 1 + 22) × 640 = 16.000 |
| Ende N21 bei direktem Anschluss spätestens | 16.000 + 22 × 640 = 30.080 |
| Letzte X-Flanke von N15 frühestens | (1.402 − 153) × 666 = 831.834 |

Bei unmittelbarem Anschluss reichen für diesen Vergleich bereits
199 X-Flanken. Für N15 verbleiben 831.834 − 30.080 − 1 Takte
zulässige Lücke vor N21. Gleichstand wird nicht beansprucht.

Die aktive Zeile wird bei `0xebe0` aus `0x168b/0x168c` geladen.
Ohne den Sprung bei `0xebea` für einen Nullzeiger ist im
vollständigen Graphen kein Weg zu `0xec26` übrig. Vor der ersten
produktiven Aktivierung können Warteplätze und blockierte Plätze
keine E-Buchung erzeugen. Danach sperrt der aktive Zeiger diesen
Weg für die ganze N15-Fahrt. Damit fehlt jeweils eine notwendige
Bedingung des [Zwei-Aufruf-Versuchs](wait_prior.md). Ein möglicher
COMPA ohne Puls, spätere Pakete und andere Bewegungsfolgen bleiben
gesondert zu prüfen.

## Nachprüfung

Mit aktiven Assertions, NetworkX 3.4.2 und den
[gebundenen Eingaben](../solo_auto.md#wiederholen) ab
`research/task0032-ports`. Die Argumente von `joint/wait_job_e.py`
sind der Referenzquellstand und die vier Archive in der Reihenfolge
#2995, #1431, #3000, #1436. Die Vektor-Einsprünge und die vom
Interruptgraphen erfassten Befehle stimmen an 8.677 Adressen in den
vier Bildern überein. SHA-256 der sortierten JSON-Zeile mit
Zeilenumbruch ist
`f33b2c9543aff136928084c49ef14dae10ff47c87923e2210da2d4ca0b188ad3`.
Die sieben [Tests](wait_job_e_test.py) in `joint.wait_job_e_test`
prüfen unter anderem beide Kreditgründe, eine veränderte Hostreaktion,
die strikte Gleichstandsgrenze und das verkürzte Fenster.

`conditional=True`, `runHistory=False`, `physicalAcceptance=False`,
`releaseProof=False`. Keine Änderung des vorbereiteten Verlusttests
und keine Aussage zur tatsächlichen Druckerhardware.
