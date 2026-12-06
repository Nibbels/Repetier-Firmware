## Auftrag und präzisierte Zielsetzung

Bitte prüfe die folgenden zwei einfachen Schätzverfahren kritisch und lege dafür nachvollziehbare Vergleichstests im bestehenden Z-Scan-Forschungsaufbau an. Danach soll eine begründete Entscheidung stehen: **besser, schlechter oder mit den vorhandenen Daten noch nicht entscheidbar**.

Die zentrale Präzisierung des Owners lautet:

> Wiederholbarkeit und eine korrekte Meshform sind wichtiger als ein möglichst genauer absoluter Kontaktpunkt. Ein gleichbleibender gemeinsamer Höhenversatz darf bestehen bleiben und über den vorhandenen manuellen ZOffset ausgeglichen werden.

Die genannten 0,03 mm sind ein Beispiel für eine mögliche manuelle Einstellung, kein aus dieser Diskussion abgeleiteter Korrekturwert.

Dabei müssen drei Dinge sauber unterschieden werden:

- **Ein fester Gesamtversatz:** akzeptabel, wenn er über Messstellen und Wiederholungen ausreichend gleich bleibt.
- **Ein wechselnder Gesamtversatz zwischen Scans:** unerwünscht; eine einmalige ZOffset-Einstellung gleicht ihn nicht aus.
- **Ortsabhängige Fehler innerhalb des Meshs:** unerwünscht, auch wenn sie bei jedem Scan gleich auftreten.

Gesucht ist zunächst eine **zuverlässige, wiederholbare Z-Marke aus der Kraft-Weg-Kurve**. Diese Marke muss nicht exakt dem allerersten physikalischen Kontakt entsprechen.

## 1. Hauptkandidat A: Plateau plus Lastgerade

Modell:

\[
p(x)=b+k\max(0,x-c)
\]

Dabei bezeichnet:

- \(x\) die Z-Koordinate mit einheitlicher Orientierung in Richtung zunehmender Kompression;
- \(p\) den entsprechend vorzeichenrichtig ausgewerteten DMS-Wert;
- \(b\) den unbelasteten Grundwert;
- \(k>0\) die effektive Laststeigung;
- \(c\) die gesuchte Z-Marke am gemeinsamen Knick.

Alle geeigneten Messpunkte gehen gemeinsam in eine Ausgleichsrechnung ein. Die Steigung wird aus mehreren Kraft-Weg-Paaren bestimmt.

### Warum dieser Ansatz zuerst?

Er hat nur drei freie Parameter und entspricht unmittelbar der Idee „erst weitgehend frei, dann belastet“. Ein konstanter Druckoffset verändert \(b\), eine gleichmäßige positive Skalierung des Drucksignals verändert \(k\); bei unveränderten Z-Stützstellen und gleicher Kurvenform bleibt der geschätzte Knick \(c\) mathematisch gleich.

Auch ein abgerundeter realer Übergang kann damit eine brauchbare Messmarke liefern. Der verbleibende Versatz ist unter der neuen Zielsetzung akzeptabel, **wenn er reproduzierbar und räumlich ausreichend einheitlich ist**.

Das muss ausdrücklich getestet werden: Unterschiedliche Steifigkeit, Übergangsbreite, Messfenster oder Lastgeschichte dürfen aus diesem Versatz keinen wechselnden Meshfehler machen.

## 2. Gegenkandidat B: Zwei Geraden mit gemeinsamer Knickstelle

Modell:

\[
p(x)=b+m x+q\max(0,x-c)
\]

Der erste Abschnitt hat die Steigung \(m\), der belastete Abschnitt die Steigung \(m+q\). Gesucht wird ein belegbarer positiver Steigungswechsel \(q>0\). Kandidat A ist der Spezialfall \(m=0\).

### Welches konkrete Problem soll B lösen?

B kann einen gemeinsamen linearen Drucktrend über Z aufnehmen. Addiert man zu allen Messpunkten denselben Trend \(u+v x\), ändern sich im idealen Fit nur \(b\) und \(m\); die Fehlerkurve über den möglichen Knickpositionen und damit der optimale Knick bleiben unverändert.

Das ist ein gezielter möglicher Vorteil gegenüber A bei Drift.

**Die Grenze dieser Aussage:** Ein linearer Zeitdrift wird nur dann zu einem linearen Trend über Z, wenn Zeit und Z innerhalb der betrachteten Messfolge entsprechend zusammenhängen. Bei wechselnden Schrittweiten, variablen Wartezeiten, Relaxation oder gekrümmtem Drift ist diese Eigenschaft nicht automatisch gegeben. Deshalb echte Zeitstempel mitführen und den tatsächlichen Ablauf prüfen.

B hat einen zusätzlichen freien Parameter. Gerade bei wenigen freien Messpunkten kann die zusätzliche Baseline-Steigung den Schnittpunkt auch unruhiger machen. B soll deshalb nur gewinnen, wenn der gemessene Nutzen diesen Nachteil rechtfertigt.

## 3. Gemeinsame, einfache Berechnung

Für eine nach Z geordnete Messreihe alle zulässigen Trennstellen zwischen den Messpunkten untersuchen.

Für jede Aufteilung:

1. Bei A den freien Abschnitt durch seinen Mittelwert und den belasteten Abschnitt durch eine Ausgleichsgerade beschreiben.
2. Bei B auf beiden Seiten jeweils eine Ausgleichsgerade berechnen.
3. Den Schnittpunkt bestimmen.
4. Prüfen, ob er im zugehörigen Trennintervall liegt und die Steigungsbedingungen erfüllt.
5. Die gesamte quadratische Abweichung aller Messpunkte bewerten.

**Die beiden Geraden sollen einen gemeinsamen Knick bilden.** Ein beliebiger Sprung zwischen zwei unabhängig angepassten Abschnitten ist ein anderes Modell.

Für eine Gerade reichen Anzahl und Summen von \(x\), \(p\), \(x^2\), \(xp\) und \(p^2\). Diese Summen lassen sich beim Verschieben der Trennstelle fortschreiben.

Ein wichtiger mathematischer Randfall: Liegt der freie Schnittpunkt außerhalb des Trennintervalls, darf er nicht einfach festgeklemmt werden, während die übrigen Parameter unverändert bleiben. Die Intervallgrenzen müssen jeweils mit neu angepasstem kontinuierlichem Modell geprüft werden. Auch der Fall ohne positiven Steigungswechsel gehört in die Bewertung.

Für B lässt sich die Anpassung bei festem Knick mit einem kleinen, zentrierten System aus zwei skalaren Gleichungen lösen. Eine allgemeine Matrixbibliothek oder ein nichtlinearer Universaloptimierer ist dafür nicht erforderlich.

Bitte diese Berechnung unabhängig gegen eine einfache, hochauflösende Referenzsuche prüfen, einschließlich Randfällen und schlecht bestimmten Datensätzen. Das überprüft zunächst die Mathematik; die AVR-Kosten sind anschließend gesondert zu messen.

## 4. Welche Messreihe verwenden?

Als erste Untersuchung sind **8–20 räumlich verteilte Messpunkte einer monotonen Bewegungsrichtung** sinnvoll. Die Zahl allein genügt nicht: Es müssen ausreichend belastete Punkte und ein ausreichend langer freier Abschnitt enthalten sein.

Die Rückfahrt ist ein naheliegender Startpunkt, wenn dort belastete Messungen und anschließend ein freier Bereich verfügbar sind. Die konkrete Auswahl soll sich am bestehenden Probeablauf orientieren.

Anfahrt und Rückfahrt zunächst getrennt auswerten. Unterschiedliche Steigungen oder Schnittpunkte können reale Hysterese, Materialverdrängung oder Relaxation ausdrücken. Ein pauschaler Mittelwert beider Richtungen könnte diese Effekte in eine scheinbar präzise Höhe verwandeln.

**N=2 und die Anzahl der Fitpunkte sind verschiedene Größen:**

- N=2 bedeutet zwei frische ADC-Konversionen für eine Messentscheidung.
- Acht bis zwanzig Fitpunkte bedeuten mehrere räumliche Stützstellen der Kraft-Weg-Kurve.

Beide Mechanismen können sich ergänzen. Der Vergleich muss ihre Messzeit und Wirkung getrennt sichtbar machen.

Für die erste Versuchsdefinition beispielsweise mindestens drei verschiedene Z-Stützstellen je Abschnitt vorsehen. Diese Zahl ist ein Ausgangspunkt für die Untersuchung, keine bereits begründete Produktionsschwelle. Räumliche Spannweite und erkennbarer Steigungswechsel sind ebenso wichtig.

Ein rein flacher oder durchgehend gerader Datensatz darf nicht zwangsläufig einen gültigen Kontaktknick liefern, nur weil irgendeine Aufteilung den kleinsten Fehler hat.

## 5. Bewertung: Den erlaubten Offset richtig behandeln

Für Scan \(r\), Messort \(i\), bekannte Bettgeometrie \(z_i\) und geschätzte Höhe \(\hat z_{r,i}\):

\[
e_{r,i}=\hat z_{r,i}-z_i
\]

Den gemeinsamen Fehler des jeweiligen Scans bestimmen:

\[
g_r=\frac{1}{M}\sum_i e_{r,i}
\]

Und den verbleibenden Formfehler:

\[
s_{r,i}=e_{r,i}-g_r
\]

Mindestens folgende Größen ausweisen:

| Größe | Bedeutung |
|---|---|
| Mittlerer gemeinsamer Offset | Darf reproduzierbar von null verschieden sein |
| Streuung und größter Unterschied von \(g_r\) zwischen Wiederholungen | Globales Hoch- und Runterrutschen ganzer Scans |
| RMS, größter Betrag und Peak-to-Valley der Formfehler \(s_{r,i}\) | Fehler der Meshform |
| Streuung der Formfehler je Messort über Wiederholungen | Lokales Wackeln |
| Fehlannahmen, Wiederholungen, vollständige Scans und Abbrüche | Verhindert einen scheinbaren Genauigkeitsgewinn durch Aussortieren schwieriger Fälle |

Zusätzlich einen einzigen Offset aus Referenzläufen bestimmen, **einfrieren** und auf unabhängige Prüfläufe anwenden. Das entspricht dem Nutzer, der einmal seine erste Lage passend einstellt.

Die individuelle Zentrierung jedes Scans ist eine nützliche Formdiagnose. Als alleinige Erfolgskennzahl würde sie jedoch genau das unerwünschte globale Höhenwackeln verstecken.

Keine zusätzliche Ebene oder Neigung aus den Fehlern herausrechnen: Eine falsch gemessene Bettneigung gehört zum Meshfehler.

Die Größen sowohl für die ursprünglichen Messpunkte als auch für die tatsächlich gespeicherte und angewandte Korrektur auswerten. Die bestehenden Höhenbezüge und die Mesh-Aufbereitung müssen in der vollständigen Bewertung enthalten sein.

## 6. Vergleichsstände und Testaufbau

Gegenüberstellen:

- den vorhandenen Community-Vergleich;
- den aktuellen Scan-Kandidaten mit N=1;
- den vorhandenen N=2-Forschungsstand;
- Kandidat A;
- Kandidat B unter denselben Messbedingungen wie A.

Der N=2-Befund bleibt ein wichtiger Vergleich: Er verbessert die bisherigen Rauschfälle, löst aber die vorhandenen Wellen- und späten Freigabefehler nicht allgemein. Einige bereits schlechte Fälle werden bezüglich ihrer Meshform schlechter. Diese Gegenbeispiele müssen erhalten bleiben.

Die Untersuchung in zwei Stufen durchführen:

**Stufe 1: Auswertung identischer Messdaten.**  
A und B dieselben gespeicherten, frischen Tupel aus Z, Zeit und DMS erhalten lassen. Das isoliert den Nutzen der Mathematik. Zuerst klären, was die vorhandenen Messfolgen bereits hergeben.

**Stufe 2: Vollständiger Scanablauf.**  
Die tatsächlich benötigte Datenaufnahme, Bewegung, Wartezeit, Rückfahrt, begrenzte Wiederholungen, Quantisierung und Mesh-Speicherung im Caller-Replay berücksichtigen. Falls zusätzliche Stützstellen nötig sind, deren Zeit- und Ablaufkosten hier vollständig erfassen.

Bei unterschiedlichen Laufzeiten dieselbe physikalische Störung als Funktion der absoluten Zeit verwenden. Ein gleicher Zufallsseed bei unterschiedlich vielen Abfragen genügt für einen fairen Vergleich nicht. Mehrere fest dokumentierte Startphasen und unabhängige Prüffälle verwenden.

## 7. Kleiner, aussagekräftiger Testsatz

### A. Mathematik und problematische Daten

Rauschfreie Knickkurven sowie abgerundete Übergänge mit beispielsweise 8, 12 und 20 Punkten prüfen.

Dazu gehören:

- unterschiedliche Drucknullpunkte und positive Signalskalierungen;
- unterschiedliche Steifigkeiten und Übergangsbreiten;
- linearer Trend über Z sowie tatsächlicher Zeitdrift;
- einzelne Ausreißer und korreliertes Rauschen;
- zu kurze freie oder belastete Abschnitte;
- nahezu parallele Geraden;
- ausschließlich Plateau oder ausschließlich Lastgerade;
- Knick außerhalb des Messfensters;
- Schritt- und ADC-Quantisierung sowie numerische Grenzfälle.

Gerade bei abgerundeten Übergängen untersuchen, wie stark sich die Z-Marke mit Punktverteilung und Messfenster verschiebt.

### B. Vorhandene Gegenbeispiele

Den bisherigen 100-Punkte-Rauschfall und die vorhandenen vollständigen Caller-Fälle unverändert mitführen.

Besonders relevant sind kontaktlose Fehlannahmen, Wellenstörungen, verschobene Baselines, zu späte Freigabe, Hysterese und Relaxation. Die bereits bekannten Fehler dürfen nicht durch bequemere Modellannahmen verschwinden.

### C. Meshform und Wiederholungen

Mindestens eine geneigte Ebene und eine bekannte nicht ebene Fläche verwenden, beispielsweise eine Mulde mit zusätzlicher lokaler Erhebung.

Dieselbe Bettgeometrie mit ortsabhängiger Steifigkeit, Übergangsbreite und Baseline untersuchen. Hier entscheidet sich, ob der vermeintliche Restoffset wirklich global bleibt.

Wiederholungen mit veränderten Rauschphasen und Störungsverläufen durchführen. Die Bettgeometrie dabei unverändert lassen. Ein immer ausgegebenes flaches Mesh wäre zwar wiederholbar, aber kein brauchbarer Erfolg.

### D. Aufwand und bestehende Schutzfunktionen

Alle frischen ADC-Konversionen, zusätzliche Stützstellen, vollständige Scanzeit und Wiederholungen mitzählen.

Die bestehenden Kraft-, Weg-, Frische-, Settling- und Serviceanforderungen bleiben verbindlich. Rohwert- beziehungsweise Extremwertschutz muss unabhängig vom Mittelwert oder Geradenfit wirksam bleiben.

Ein unbestimmter Fit soll über die vorhandene begrenzte Wiederholungs- oder Abbruchlogik behandelt werden. Deren Kosten und Erfolgsquote gehören in die Ergebnisse. Die Untersuchung soll innerhalb der bestehenden Lastgrenzen auskommen.

## 8. Auswahlregel und erwartetes Ergebnis

**A ist der bevorzugte Ausgangspunkt. B erhält den Vorzug nur bei einem belegbaren Vorteil durch die zusätzliche Baseline-Steigung.**

Die Entscheidung soll beantworten:

1. Werden Meshform und Wiederholbarkeit tatsächlich besser?
2. Bleibt ein gemeinsamer Offset über Wiederholungsscans stabil?
3. Welche bisherigen Fehlannahmen werden beseitigt, welche bleiben und welche entstehen neu?
4. Was kostet das an Messzeit, Abbrüchen und begrenzten Wiederholungen?
5. Wie groß sind Implementierungs-, Ressourcen- und Qualifikationsaufwand?

Niedrigere Fitresiduen allein reichen nicht. Ein genauerer absoluter Kontaktpunkt bei schlechterer Wiederholbarkeit wäre unter der neuen Zielsetzung ebenfalls kein Fortschritt.

Die bisherigen Genauigkeitsbudgets als vorhandene Vergleichsmaßstäbe weiter ausweisen. Aus dieser Diskussion entstehen keine neuen Produktionsschwellen.

Eine gerundete Übergangsfunktion mit zusätzlichem Breitenparameter wird erst wieder interessant, wenn A und B einen konkreten, relevanten Fehler zeigen, der aus wechselnder Übergangsrundung entsteht. Wurzeltransformationen und die Extrusionsidee bleiben für diese Untersuchung nachrangig.

## 9. Anschluss an den vorhandenen Forschungsstand

Die bisherigen Kurvenstudien haben Teile der Idee bereits untersucht. Die neue Untersuchung soll darauf aufbauen: gemeinsamer Mehrpunktfit, systematische Knicksuche und ausdrückliche Bewertung von Formtreue und Wiederholbarkeit.

Relevante Ausgangsdokumente:

- [Aktueller Z-Scan-Checkpoint](https://github.com/Nibbels/Repetier-Firmware/blob/c7aa2003df84b5b5d64159d52581ad56cabdb5c6/docs/z-offset/update-checkpoint.md)
- [N=2-Forschung und erhaltene Gegenbeispiele](https://github.com/Nibbels/Repetier-Firmware/blob/c7aa2003df84b5b5d64159d52581ad56cabdb5c6/docs/z-offset/pressure-window-research.md)
- [Bisherige Untersuchung der Entlastungskurve](https://github.com/Nibbels/Repetier-Firmware/blob/c7aa2003df84b5b5d64159d52581ad56cabdb5c6/docs/z-offset/unloading-curve-research.md)
- [Unterschiedliche Belastungs- und Entlastungskurven](https://github.com/Nibbels/Repetier-Firmware/blob/c7aa2003df84b5b5d64159d52581ad56cabdb5c6/docs/z-offset/elastoplastic-curve-research.md)

Beim Erstellen dieser Übergabe standen `update/zscan` auf `bc7f925f`, die Forschungsbranch `research/zscan-contact-witness` auf `c7aa2003` und `ai-firmware-review` auf `932c8e20`. Vor Arbeitsbeginn die aktuellen Refs und Zuständigkeiten prüfen; alte CI-Ergebnisse bleiben an ihre tatsächlich geprüften Stände gebunden.

Bitte im bestehenden Z-Scan-Arbeitsbereich und gemäß `AGENTS.md` weiterarbeiten, die vorhandenen Testaufbauten und GitHub Actions nutzen und die Produktionsintegration bei ihrem zuständigen Worker belassen.

**Diese Übergabe beschreibt einen Forschungsauftrag. Für die beiden hier vorgeschlagenen Mehrpunktfits liegt daraus noch kein vollständiger Vergleichsnachweis vor.**