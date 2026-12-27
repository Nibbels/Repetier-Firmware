# Solo · Auch der letzte kurze Teil einer langen E-Wartezeit

**RF2000-X44 auf Arduino #2995** hält bei wirksamen E-Schrittintervallen ab 30 Timer0-Ticks unter den folgenden Voraussetzungen beide Timer0-Fristen ein. Das schließt die Wartezeit von 40 Ticks nach einem Richtungswechsel, Wechsel des Intervalls über den vorgesehenen Eigentümer und eine beliebige Zahl voller 254er-Stücke ein. Die bisherige Rechnung in [solo_timer_fences.md](solo_timer_fences.md) bleibt für ihren engeren Bereich anwendbar.

| Ziel | Ohne mechanischen Rückweg | Schon gesperrt | Neue Sperre | Strikte Frist |
|---|---:|---:|---:|---:|
| OCR0B ohne laufenden B | 3.946 | 3.628 | 3.768 | 4.032 |
| OCR0B mit laufendem B | 3.817 | 1.935 | 3.639 | 4.032 |
| Überlauf bis Quittung | 14.473 | 8.603 | 14.779 | 16.384 |

Einheit ist ein CPU-Takt. Die kleinsten verbleibenden Reserven sind 86 und 1.605 Takte. Für die schnellere Überlaufrechnung ist die Lage des B-Rasters zum Überlauf wesentlich. Für den Bereich von 31 bis 254 ohne diese Lagebeziehung gelten weiterhin die früheren Grenzen.

## Ausführung

[solo_timer_chunks.py](solo_timer_chunks.py) verwendet Python ab 3.11 mit aktiven Assertions und NetworkX 3.4.2. CURRENT bezeichnet den sauberen Git-Stand `1b16d032`, ARDUINO das vollständige Archiv #2995. Der Prüfer wiederholt alle Graphprüfungen der Rechnung zu [frühen Rückwegen](solo_timer_bypass.md) und Sperren. Alle Zugriffs-, Takt-, Initialisierungs- und Betriebsannahmen dort gelten auch hier, mit dem erweiterten Intervallbereich und dem unten genannten Raster.

```sh
python3 -B "$R/solo_timer_chunks.py" "$CURRENT" "$ARDUINO"
```

## Welche Folgen von A möglich sind

A bezeichnet COMPA und B bezeichnet COMPB. `PhysicalEClock::takeOffset` zieht höchstens 254 ab und addiert einen Tick zum geplanten Stück. Die drei Abtaststellen in A liegen mindestens 101 Takte nach Beginn des Rumpfs. Für ein Stück c liegen daher zwischen aufeinanderfolgenden autonomen Auswahlen mindestens `101 + 64 × (c + 1) + 1` Takte. Bei c ab 30 sind es mindestens 2.086, beim kleinsten Schlussstück noch 230.

Ein Stück unter 30 kann nur der letzte Teil einer langen Wartezeit sein. Der Eigentümer startet bei null oder mit einer ganzen Wartezeit. `resetClock` überschreibt beim Abschalten jeden Rest. Das andere Abschalten in `serviceTimerCompare` erfolgt erst bei leerem Rest. Die Übernahme eines unmittelbar bevorstehenden Vergleichs in `startTimer` verbraucht kein Stück. Eine bereits vorgefundene Teilwartezeit muss aus demselben gültigen Ablauf stammen.

Unmittelbar vor einem kurzen Schlussstück musste ein ganzes 254er-Stück ablaufen. Auch wenn dessen Abtastung bei einer erneuten Freigabe lag, dauert es ab dieser Abtastung mindestens 16.321 Takte bis zur Auswahl. Dazwischen kann kein anderes A liegen. Eine Rücksetzung würde den Rest verwerfen. Zwei kurze autonome Abstände erfordern somit mindestens `230 + 16321 + 230 = 16781` Takte. Selbst der größte Horizont H einschließlich eines laufenden A umfasst nur 16.384 + 262 Takte. Für jeden weiteren Zugriff auf die A-Freigabe bleibt wie bisher eine zusätzliche Auswahl im Preis der Pfadkurve enthalten.

Daraus folgen als Grundkontingent `a = 1 + floor((H + 262 + 2086 − 230) / 2086)` Auswahlen, also 3, 5 und 9 in den drei Fenstern. Auswahlen infolge neuer Freigaben werden zusätzlich bezahlt. Die Zählung benötigt keine obere Schranke für die Länge des Auftrags.

## Drei Öffnungen am Anfang von Timer1

Zwei unmittelbar aufeinanderfolgende A passen in keine zwei der ersten drei offenen Stellen. Für einen kurzen Abstand muss das erste A den Rest verarbeiten, ohne STEP auszugeben. Die verknüpfte [Pfadprüfung](solo_pair.py) ergibt für alle Wege ohne STEP höchstens 202 Takte einschließlich Eintritt. Mit dem Fortsetzungsbefehl sind es weniger als 230. Bei einem normalen Abstand ist sogar A, B, A ausgeschlossen, da `236 + 1402 + 2 < 2086`. Zwischen den drei Stellen gibt es keine neue Freigabe.

Für einen Durchgang ist deshalb mindestens ein B nötig. Nur ein einziger Durchgang darf mit genau einem B auskommen. Dieser muss die Folge A, B, A verwenden. Mit b verdrängenden B ist die Zahl m vollständiger Durchgänge höchstens `floor((b + 1) / 2)`.

## Die drei Fenster

**B ohne Vorgänger.** Hier ist b null. Bei einem alten Timer1, der noch bis RETI gelangt, reicht die Endstückkurve für vier offene Befehle. Zwischen dem ersten und einem dritten autonomen A wären mindestens 230 + 2.086 Takte nötig. Für die ersten beiden A und das dazwischenliegende Timer1-Teilstück genügen aber höchstens `2 × 236 + 1814 = 2286`. Das Endstück kann nur einmal A erneut freigeben. Damit reichen bis zur dritten autonomen Auswahl höchstens drei Fortsetzungsbefehle einschließlich des einen zusätzlichen A. Der Vergleich wäre bei 29 Ticks nicht mehr hinreichend. Bleibt Timer1 im Fenster durchgehend aktiv, verwendet der Prüfer separat die längere Fragmentkurve mit zwei möglichen Freigaben.

**B mit laufendem Vorgänger.** Der Schnitt liegt 4.096 Takte früher. Der verdrängende B muss bei Eintreffen des Zielflags noch laufen. Deshalb bleibt die Wartezeit auch nach A2 zusammenhängend. Bei b = 1 ohne Durchgang genügt die allgemeine Rechnung. Bei einem Durchgang müssen A1, B und A2 die drei Stellen füllen. Vor A1 lag das ganze 254er-Stück. Somit passt in den Horizont von 8.128 Takten vor A1 keine frühere Auswahl von A, auch kein angeschnittener Dienst. Der eine verdrängende B wird erst im neuen Durchgang gebraucht. Das alte Endstück benötigt deshalb nur einen offenen Befehl.

- Ab Auswahl A2 bis RETI dieses Durchgangs kann kein weiteres autonomes A beginnen. Vor einem solchen A wären höchstens die drei Öffnungen und eine weitere nach einer erneuten Freigabe zu bezahlen. Die Präfixkurve ergibt `1480 + 236 < 2086`. Eine erneute Freigabe ist dabei schon eingepreist.
- Bis zu einer vierten autonomen Auswahl wären ab A2 mindestens 4.172 Takte nötig. Mit A2, A3 und allen neuen Freigaben genügen höchstens `1480 + 2 × 236 + max(1455 + 404, 1041 + 2 × 306) = 3811`. Das enthält wahlweise den letzten Eintritt oder die frühen Rückwege nach einer neuen Sperre. Drei autonome A genügen daher für den gesamten Fall mit Durchgang. Erst nach der Addition aller Posten werden die 4.096 Takte abgezogen.

**Überlauf.** Der Start setzt OCR0B auf 64. Alle B schreiben genau 64 weiter. Das gerade nachgewiesene Einhalten der B-Frist stellt dieses Raster bis zum ersten denkbaren verspäteten Überlauf sicher. Der Vergleich bei Zählerstand 192 wird 64 Takte später sichtbar, also 4.032 Takte vor dem Zählerumschlag. Der zugehörige B hat dann bereits sein Ziel geschrieben. Er darf noch aktiv sein. Vor dem nächsten Umschlag gibt es höchstens vier weitere B einschließlich des Vergleichs bei null. Damit sind b = 4 und m höchstens zwei. Bei der ersten Freigabe eines bis dahin inaktiven B entsteht kein älterer Bedienauftrag. Vorausgesetzt ist das normale Start- und Vergleichsraster, keine beliebige Neusetzung von OCR0B.

## Frühe Rückwege und Kontrolle der Kurvenlänge

Für den Fall einer neuen Sperre gilt die [gemeinsame Begrenzung der Wiederholungen](solo_timer_fences.md#wie-viele-frühe-rückwege-in-die-wartezeit-passen) mit den nach m Durchgängen noch möglichen B. Der letzte terminale Weg darf dabei als letzter der j Aufrufe zählen. Er quittiert denselben Timer1-Vergleich und es folgt kein weiterer Aufruf. Ist er der erste, genügt allein sein Eintritt. Vor einem solchen letzten Eintritt zählen nur die vorausgehenden mechanischen Wege für die Mindestzeit. Ein neuer regulärer Rückzug ist auf dem Pfad mit neuer Sperre weiterhin ausgeschlossen.

Für die erste Rechnung vor dem Ausschluss einer neuerlichen Freigabe und vor der engeren Falltrennung sind die gröberen a von 3, 5 und 9 maßgeblich. Alle Pfadkurven reichen bis zu 23 offenen Befehlen. In Timer1 genügen `1 + a + 1 + m + 2 + b`, im Vordergrund ohne mechanischen Weg `a + 6 + b − m`. Bei neuer Sperre reichen `a + 3 + b − m + j` zuzüglich der beiden vorläufigen Vordergrundfreigaben. Selbst mit einer gesonderten letzten Rückkehr und vorläufig j gleich vier genügen höchstens 23. Im Sonderfall mit einem Durchgang und nur einem B bleiben mit a = 5, j = 2 und den beiden Freigaben zwölf. Erst danach wird a auf drei eingeschränkt. Die volle Vordergrundkurve für den Nachweis ab A2 kann also verwendet werden.

Der Nachweis begrenzt B und die Überlaufquittung im geprüften Modell. Die Ein-Tick-Reststücke erlauben keine Übertragung aller UART- und E-Abstandsrechnungen. Intervalle unter 30, beliebig übernommene Register- oder Restzustände, weitere Bilder, mechanische Ausführung und ein tatsächlicher Reset sind nicht abgedeckt. `releaseProof=False`.
