# Streaming-Info

Ein privates, lokales Tool. Es zeigt in einer kleinen Web-App im Browser,
**was demnächst anläuft** — mit Startdatum und Countdown:

- **Merkliste** — deine selbst gemerkten Titel, ganz oben und ohne jeden Filter
- **Streaming** — Serien und neue Staffeln bei Netflix, Amazon Prime Video,
  Disney+, Apple TV+, Paramount+, WOW (Sky) und HBO Max, farbig nach Anbieter
- **Kino** — deutsche Kinostarttermine
- **Digital** — Filme mit angekündigtem Termin für die digitale Auswertung
- **Neu im Abo** — neuere Kinofilme, die gerade ins Abo eines deiner Anbieter
  gekommen sind (z. B. ein Film, der jetzt bei WOW läuft)
- **Suche** — „Wo läuft das?“: Titel eingeben, die App zeigt, bei welchem Anbieter
  er in Deutschland abrufbar ist

Was **schon länger läuft**, steht bewusst nicht drin. Die Übersicht beantwortet
„worauf kann ich mich freuen", nicht „was liegt gerade im Katalog". Was **in den
letzten 14 Tagen gestartet** ist, bleibt aber noch stehen — siehe
[Bereits gestartet](#bereits-gestartet-die-letzten-14-tage). „Neu im Abo“ ist
ohnehin rückblickend: Abo-Starts von Filmen kündigt TMDB nicht an, sie lassen
sich erst am Starttag erkennen.

Es läuft **nichts im Hintergrund**: Daten werden geholt, wenn du die App
startest — und mit dem Knopf **„Beenden"** ist alles wieder aus. Kein Dienst,
keine geplante Aufgabe, kein Cronjob.

## Inhalt

| Ich möchte … | Abschnitt |
|---|---|
| das Tool zum ersten Mal einrichten | [Einrichtung in 3 Schritten](#einrichtung-in-3-schritten) |
| es täglich benutzen | [Starten und beenden](#starten-und-beenden) |
| auf der Startseite nur Netflix, nur Filme o. Ä. sehen | [Schnellfilter](#schnellfilter-nur-bestimmte-anbieter-oder-nur-filme) |
| sehen, was diese und nächste Woche startet – egal wo | [Ansicht nach Woche](#ansicht-nach-woche) |
| sehen, was gestartet ist, während ich die App nicht offen hatte | [Bereits gestartet](#bereits-gestartet-die-letzten-14-tage) |
| auf einen Blick die großen Starts der Woche sehen | [Highlights der Woche](#highlights-der-woche) |
| mir vorab einen Trailer ansehen | [Trailer ansehen](#trailer-ansehen) |
| mehr zu einem Titel erfahren (Beschreibung, Darsteller, FSK) | [Detailansicht](#detailansicht) |
| sehen, ob ein gemerkter Titel schon läuft | ["Jetzt verfügbar" in der Merkliste](#jetzt-verfügbar-in-der-merkliste) |
| auf einen Blick sehen, was neu dazugekommen ist | ["Neu" seit dem letzten Besuch](#neu-seit-dem-letzten-besuch) |
| die Starts in meinem eigenen Kalender sehen | [Kalender-Export (.ics)](#kalender-export-ics) |
| wissen, wo ein Film oder eine Serie läuft | [Suche](#suche-wo-läuft-das) |
| bestimmte Serien im Blick behalten | [Merkliste](#merkliste-bestimmte-titel-im-blick-behalten) |
| einen Termin eintragen, den die App nicht kennt (z. B. „Michael ab 6.11. bei WOW“) | [Eigener Termin](#eigener-termin) |
| sehen, welche Kinofilme gerade ins Abo gekommen sind | [Neu im Abo](#neu-im-abo) |
| meine Liste sichern | [Sicherung erstellen](#sicherung-erstellen) |
| meine Liste auf einen anderen Rechner holen | [Sicherung einspielen](#sicherung-einspielen) |
| dass weniger Unbekanntes angezeigt wird | [Weitere Einstellungen](#weitere-einstellungen) |
| nur deutsche und englische Titel sehen | [Sprachfilter](#fremdsprachige-titel-ausblenden-sprachfilter) |
| ein Problem lösen | [Wenn etwas nicht klappt](#wenn-etwas-nicht-klappt) |

---

# Einrichtung in 3 Schritten

## Schritt 1: Kostenlosen TMDB-Schlüssel holen

Die Daten kommen von [TMDB](https://www.themoviedb.org) (The Movie Database).
Dafür braucht jede Person einen eigenen Schlüssel — kostenlos, in ein paar
Minuten erledigt:

1. Auf [themoviedb.org](https://www.themoviedb.org) oben rechts einen
   **kostenlosen Account** anlegen und die Bestätigungsmail bestätigen.
2. Oben rechts auf das Profilbild → **Einstellungen** → links im Menü **API**.
3. Einen Schlüssel anfordern und dabei die Variante für **private,
   nicht-kommerzielle Nutzung** wählen (TMDB nennt sie je nach Fassung
   „Developer" oder „Persönlich/privat") und die Nutzungsbedingungen
   bestätigen.
4. Das Formular ausfüllen. Es darf schlicht bleiben — als Name z.B. „Privat",
   als *Application URL* irgendeine eigene Adresse (etwa dein GitHub-Profil),
   als Beschreibung „private Nutzung".
5. Fertig. Du bekommst einen **API-Schlüssel (v3 auth)** — eine lange Zeichen-
   und Zahlenfolge. Lass die Seite offen oder kopiere den Schlüssel
   zwischendurch irgendwohin, du brauchst ihn in Schritt 3.

## Schritt 2: Installieren

Du lädst **eine einzige Datei** herunter — nicht das ganze Projekt. Alles
Weitere (Programmcode, Python, Zubehör, Desktop-Verknüpfung) richtet diese
Datei selbst ein.

### Windows

1. **Datei herunterladen:** Rechtsklick auf
   [start.bat](https://github.com/CrazyJimPro/streaming-info/raw/main/start.bat)
   → *Ziel speichern unter …* → z.B. in `Downloads`. Wo genau, ist egal.
2. **Doppelklick auf `start.bat`.**
3. Erscheint das blaue Fenster **„Der Computer wurde durch Windows
   geschützt"**: auf *Weitere Informationen* klicken, dann auf *Trotzdem
   ausführen*. (Die Datei kommt aus dem Internet und ist nicht signiert —
   deshalb fragt Windows nach.)
4. **Warten.** Beim allerersten Mal dauert es etwa 2–5 Minuten. Fehlt Python
   auf dem Rechner, wird es automatisch mitinstalliert. Das schwarze Fenster
   zeigt, was gerade passiert, und **schließt sich am Ende von selbst**.
5. **Fertig.** Der Browser öffnet sich mit der Übersicht, und auf dem Desktop
   liegt jetzt die Verknüpfung **„Streaming-Info"**.

Das Programm liegt danach unter `%USERPROFILE%\streaming-info`. Die
heruntergeladene `start.bat` in `Downloads` brauchst du nicht mehr.

### Linux

1. **Terminal öffnen** und diese drei Zeilen nacheinander ausführen:

```bash
curl -fsSL -O https://github.com/CrazyJimPro/streaming-info/raw/main/start.sh
chmod +x start.sh
./start.sh
```

2. **Warten.** Fehlt Python oder ein Zubehörpaket, installiert das Skript es
   nach und **fragt dabei nach deinem Passwort** (`sudo`). Beim allerersten
   Mal dauert alles zusammen etwa 2–5 Minuten.
3. **Fertig.** Der Browser öffnet sich mit der Übersicht, und auf dem Desktop
   liegt die Verknüpfung **„Streaming-Info"**.

Das Programm liegt danach unter `~/streaming-info`. Die heruntergeladene
`start.sh` brauchst du nicht mehr.

> **Wichtig beim allerersten Mal unter Linux:** Führe `start.sh` einmal im
> **Terminal** aus, nicht per Doppelklick. Nur dort kann die Passwortabfrage
> erscheinen, falls noch etwas nachinstalliert werden muss. Ab dem zweiten Mal
> geht die Desktop-Verknüpfung.

## Schritt 3: Schlüssel eintragen

Jetzt ist die App offen, zeigt aber noch keine Titel — ihr fehlt der
Schlüssel aus Schritt 1.

1. Oben rechts auf **„Einstellungen"** klicken.
2. Ganz oben im Feld **TMDB-API-Schlüssel** den Schlüssel einfügen.
3. Auf **„Speichern"** klicken (in der Leiste, die unten im Bild erscheint).
   Danach wandert der Schlüssel-Block ans Ende der Seite, weil er nur noch
   zum Ändern gebraucht wird.

Die Daten werden danach automatisch im Hintergrund geholt (ein paar
Sekunden), und die Übersicht füllt sich von selbst. **Fertig eingerichtet.**

---

# Starten und beenden

**Starten:** Doppelklick auf die Desktop-Verknüpfung **„Streaming-Info"** —
unter Windows wie unter Linux. Es öffnet sich **kein** schwarzes Fenster; nach
ein paar Sekunden geht der Browser auf.

Bei jedem Start passiert automatisch:

1. Es wird geprüft, ob es eine **neuere Version** gibt, und falls ja, wird sie
   installiert. Deine Einstellungen und deine Merkliste bleiben dabei
   unangetastet.
2. Die **Termine werden frisch geholt** (wenige Sekunden).
3. Der Browser öffnet die Übersicht.

Läuft die App schon, startet ein erneuter Klick nichts doppelt — er frischt
nur die Daten auf und holt das Browserfenster zurück.

**Beenden:** Oben auf der Seite den Knopf **„Beenden"** anklicken und
bestätigen. Erst dann läuft nichts mehr im Hintergrund. Nur das
Browserfenster zu schließen genügt **nicht** — die App läuft dann weiter.

Danach versucht die App, ihren Tab selbst zu schließen. Das erlauben Browser
aber nur, wenn im Tab vorher noch nichts angeklickt wurde. Hast du dir schon
Details angesehen oder etwas gemerkt, bleibt der Tab offen und zeigt
**„Streaming-Info ist beendet"**. Dann schließt du ihn mit **Strg + W**.
Den ganzen Browser kann keine Webseite schließen. Das ist eine
Sicherheitsregel der Browser, keine Einschränkung der App.

**Welche Version läuft?** Oben in der Kopfzeile steht ein kleines Abzeichen,
z.B. `v0.4.1`.

**Wie aktuell sind die Daten?** Unter dem Titel steht z.B. **„Stand: vor 3
Stunden"**. Gemeint ist der älteste Abruf aller eingeschalteten Quellen, die
genaue Uhrzeit zeigt der Tooltip. Der Knopf **↻** daneben holt alles neu. Ist
ein Abruf schiefgegangen, steht dort zusätzlich **„⚠ Fehler bei …"** mit den
betroffenen Anbietern.

**Schnell wieder nach oben:** Sobald du auf der Startseite ein Stück
heruntergescrollt hast, erscheint unten rechts ein runder Pfeil **↑**. Ein
Klick darauf springt direkt an den Seitenanfang.

**Zugriff von einem anderen Rechner im Netzwerk:** Läuft die App z.B. in einer
VM, erreichst du sie auch über `http://<IP-der-VM>:5100` von einem anderen
Gerät im selben Netzwerk — nicht nur über `localhost` auf der VM selbst. Ohne
Login-Schutz: nur in einem vertrauenswürdigen (Heim-)Netzwerk nutzen.

---

# Schnellfilter: nur bestimmte Anbieter oder nur Filme

Unter dem Suchfeld auf der Startseite steht eine Leiste mit Knöpfen. Damit
grenzt du die Übersicht mit einem Klick ein, ohne die Einstellungen
anzufassen.

### So geht's

1. **Serien oder Filme:** auf **„Serien"** klicken, dann bleibt nur der
   Streaming-Abschnitt. Bei **„Filme"** bleiben Kino und Digital.
   **„Alle"** zeigt wieder alles.
2. **Anbieter:** auf einen oder mehrere farbige Knöpfe klicken, z. B.
   **Netflix** und **Kino**. Es bleiben nur Titel dieser Anbieter. Nochmal
   klicken nimmt den Anbieter wieder heraus.
3. **Zurück zu allem:** auf **„Filter zurücksetzen"**.

Gut zu wissen:

- Die Zahl im Knopf zeigt, wie viele Titel der Anbieter gerade hat. Ein
  ausgegrauter Knopf hat im Moment keine.
- Die **Merkliste** reagiert nur auf Serien/Filme, nicht auf die
  Anbieter-Knöpfe.
- Der Schnellfilter ist nur eine Ansicht: Er holt nichts neu und ändert keine
  Einstellungen. Beim nächsten Öffnen der App ist wieder alles zu sehen.
- Welche Anbieter **überhaupt** abgefragt werden, legst du weiterhin unter
  *Einstellungen → Streaming-Anbieter* fest. Nur diese erscheinen als Knopf.

---

# Ansicht nach Woche

Ganz links in der Filterleiste sitzt der Umschalter
**„Nach Bereich | Nach Woche"**.

- **Nach Bereich** (wie bisher): getrennte Abschnitte für Streaming, Kino und
  Digital.
- **Nach Woche:** alles gemischt und nach Kalenderwochen sortiert — **„Diese
  Woche"**, **„Nächste Woche"**, danach **„KW 47 · 16.11.–22.11."** usw.
  Frühere Wochen stehen ganz unten im eingeklappten Block **„Bereits
  gestartet"** (siehe unten).
  Woher ein Titel kommt, zeigt weiterhin sein farbiges Abzeichen (Netflix,
  Kino, digital …).

Die Merkliste steht in beiden Ansichten oben. Der Schnellfilter wirkt in
beiden genauso.

Anders als der Schnellfilter **merkt sich die App die gewählte Ansicht**:
Wer einmal „Nach Woche" gewählt hat, bekommt sie auch beim nächsten Öffnen.
Gespeichert wird das im Browser. Auf einem anderen Rechner oder in einem
anderen Browser beginnt die Seite wieder mit „Nach Bereich".

---

# Bereits gestartet: die letzten 14 Tage

Wer die App ein paar Tage nicht öffnet, verpasst trotzdem nichts: Was in den
**letzten 14 Tagen gestartet** ist, bleibt auf der Startseite stehen — nicht nur
gemerkte Titel, sondern alles aus Streaming, Kino und Digital.

- **Nach Bereich:** In jedem Abschnitt steht zuerst das Kommende. Darunter folgt
  **„Bereits gestartet"**, das zuletzt Gestartete vorn.
- **Nach Woche:** Ganz unten steht der Block **„Bereits gestartet"** mit
  **„Letzte Woche"** und **„Vorletzte Woche"**. Er ist zuerst eingeklappt; die
  Zahl daneben sagt, wie viele Titel drinstecken. Ein Klick auf **„Ausklappen"**
  öffnet ihn. Die App merkt sich das: Wer ihn offen lässt, findet ihn beim
  nächsten Öffnen wieder offen. Was in **dieser** Woche schon gestartet ist,
  steht weiter oben bei „Diese Woche".
- Gestartete Karten sind **etwas blasser** und tragen statt des Countdowns
  **„gestern"** bzw. **„vor 5 Tagen"**. Fährst du mit der Maus darüber, sind sie
  wieder voll da. Merken (☆), Ausblenden (✕) und die Detailansicht funktionieren
  wie gewohnt.
- **Kino- und Digitalfilme zeigen nach dem Start, wo sie jetzt laufen:**
  „Jetzt · Im Abo: Netflix" oder „Jetzt · Leihen/Kaufen: Amazon Video, Apple TV
  Store +3". Vor dem Start kennt TMDB dafür keinen Anbieter, danach meistens
  schon. Steht da „Noch bei keinem Anbieter gelistet", hat TMDB noch nichts
  eingetragen — das ändert sich oft nach ein paar Tagen. Den vollen Text zeigt
  der Tooltip, wenn du mit der Maus auf die Zeile zeigst.
- Auch Titel, die erst **angekündigt wurden und gestartet sind, während die App
  geschlossen war**, tauchen hier auf und tragen dann das rote Band „Neu".

Der Schnellfilter wirkt auch auf diese Karten. Das Banner „Highlights der
Woche" zeigt weiterhin nur Kommendes.

**Direkt nach dem Update** holt der erste Abruf die Starts der letzten 14 Tage
nach. Sie erscheinen ohne „Neu"-Band, weil du sie vorher schon als
Ankündigung gesehen hattest.

---

# Highlights der Woche

Oben auf der Startseite, unter dem Suchfeld, zeigt ein großes Banner mit
Szenenbild die **meisterwarteten Starts der nächsten 7 Tage**, bis zu fünf
Stück. Gemessen wird an der Beliebtheit bei TMDB. Serien und Filme werden
dabei getrennt gewichtet, weil TMDB sie unterschiedlich zählt.

- **Blättern:** mit den Pfeilen **‹ ›** links und rechts, mit den Punkten
  unten rechts oder mit den Pfeiltasten der Tastatur. Auf dem Handy einfach
  **wischen**.
- **Klick aufs Bild** öffnet die [Detailansicht](#detailansicht).
- Es gelten dieselben Einstellungen wie für die Übersicht (Anbieter, Genres,
  Sprachen, ausgeblendete Titel). Der Schnellfilter und die Ansicht spielen
  keine Rolle.
- Startet in den nächsten 7 Tagen nichts, gibt es auch kein Banner.

**Direkt nach dem Update auf v1.6.0** fehlt das Banner einen Moment: Die
App muss sich Beliebtheit und Szenenbild erst beim nächsten Abruf holen. Der
läuft beim Start automatisch und dauert nur ein paar Sekunden. Danach einmal
die Seite neu laden.

---

# Trailer ansehen

Auf der [Detailseite](#detailansicht) jedes Titels (Klick auf Poster oder
Titel einer Karte) und bei jedem Suchtreffer steht ein Knopf
**„▶ Trailer"**. Ein Klick öffnet in einem neuen Tab die Suche des deutschen
YouTube-Kanals **KinoCheck** nach genau diesem Titel. Den passenden Treffer
wählst du dort noch selbst per Klick aus — die App rät nicht, welches Video
das richtige ist.

Findet sich dort kein Treffer, zeigt YouTube ganz normal „Keine Ergebnisse" —
das ist dann eine Lücke bei KinoCheck selbst, kein Fehler der App.

---

# Detailansicht

Ein Klick auf **Poster oder Titel** einer Karte (in der Suche: **„ℹ Details"**)
öffnet eine eigene Seite mit allem, was TMDB zu dem Titel führt:

- Laufzeit (Filme) bzw. Episodenlänge (Serien)
- deutsche FSK-Freigabe
- Genres
- Beschreibung
- die ersten acht Darsteller mit Rolle

Die Angaben werden **bei jedem Klick frisch von TMDB geholt**, nicht beim
Scan gespeichert — Darsteller und FSK ändern sich nicht, würden aber unnötig
Platz in der Datenbank belegen. Fehlt eine Angabe (z.B. Laufzeit bei manchen
Serien, FSK bei noch nicht freigegebenen Titeln), steht das offen so da,
statt die Karte leer zu lassen.

Oben auf der Detailseite stehen außerdem **▶ Trailer**, **☆ Merken** bzw.
**★ Nicht mehr merken** und **✕ Ausblenden**. **Zurück** führt danach wieder
dorthin, wo du hergekommen bist (Übersicht oder Suche) — auf der Übersicht
sogar an genau die Stelle, an der die Karte stand, statt an den Seitenanfang.
Dasselbe gilt nach einem Klick auf ☆/★ oder ✕ direkt an einer Karte.

---

# "Jetzt verfügbar" in der Merkliste

Ist der Starttermin eines gemerkten Titels schon vorbei, zeigt die Karte in
der Merkliste statt eines veralteten Countdowns **„gestartet"** und darunter,
**wo er gerade läuft** — live bei TMDB nachgefragt, genau wie bei der Suche
„Wo läuft das?". Getrennt nach Im Abo, Kostenlos, Gratis mit Werbung, Leihen
und Kaufen.

„Anbieter gerade nicht abrufbar" heißt: der Abruf ist fehlgeschlagen, bitte
die Seite neu laden. „Derzeit bei keinem Anbieter in Deutschland geführt"
heißt: TMDB kennt aktuell wirklich keinen — das kann sich in den nächsten
Tagen noch ändern.

---

# "Neu" seit dem letzten Besuch

Karten in der Übersicht (Streaming, Kino, Digital), die seit deinem letzten
**App-Start** neu dazugekommen sind, tragen oben links ein rotes **„Neu"**.

- Die Markierung bezieht sich auf den **App-Start**, nicht auf das Neuladen
  der Seite: Innerhalb einer laufenden Sitzung bleibt sie gleich, auch bei
  einem Klick auf ↻ (Aktualisieren) oder mehreren Seitenaufrufen. Erst der nächste Start
  setzt sie zurück.
- Die Merkliste hat keine „Neu"-Markierung — dort zeigt ein bereits
  gestarteter Titel stattdessen ["Jetzt verfügbar"](#jetzt-verfügbar-in-der-merkliste).
- Beim allerersten Start nach der Installation (oder nach diesem Update) ist
  noch nichts als „neu" markiert — erst ab dem zweiten Besuch gibt es eine
  Vergleichsbasis.

---

# Kalender-Export (.ics)

Unter *Einstellungen → Kalender* lädt der Knopf **„📅 Als .ics-Datei
herunterladen"** eine Datei mit genau dem, was die Übersicht gerade zeigt:
Streaming-, Kino- und Digital-Starts im eingestellten Zeitraum, nach
Anbieter/Genre/Sprache gefiltert. Jeder Termin ist ein ganztägiger Eintrag mit
Titel und Anbieter.

Die Datei lässt sich in jeden Kalender importieren (Outlook, Google
Kalender, Apple Kalender, Thunderbird, …).

**Als Abo** aktualisiert sich der Kalender von selbst:

1. *Einstellungen → Kalender*, dort bei der Adresse auf **Kopieren** klicken.
2. Im Kalenderprogramm ein Abo per Adresse anlegen und die Adresse einfügen —
   z.B. Thunderbird: „Neuer Kalender → Im Netzwerk", Outlook: „Kalender
   hinzufügen → Aus dem Internet", Apple Kalender: „Ablage → Neues
   Kalenderabonnement".

Der Kalender holt sich dann von selbst den aktuellen Stand — **aber nur,
solange die App läuft** (kein Dienst im Hintergrund, siehe oben).
**Google Kalender geht als Abo nicht:** Google ruft die Adresse von seinen
Servern im Internet ab und erreicht dein Heimnetz nicht. Dort nur die Datei
importieren.

Die Merkliste ist **nicht** enthalten — sie hat mit
["Jetzt verfügbar"](#jetzt-verfügbar-in-der-merkliste) schon eine eigene
Behandlung, und viele ihrer Einträge haben noch gar kein Datum.

---

# Suche: Wo läuft das?

Du suchst einen Film oder eine Serie und weißt nicht, wo sie läuft — oder ob
überhaupt?

1. Oben auf der Startseite in das Suchfeld den Titel eintippen.
2. **Suchen** klicken (oder Enter).
3. Zu jedem Treffer steht, wo er in Deutschland abrufbar ist, getrennt nach
   **Im Abo**, **Kostenlos**, **Gratis mit Werbung**, **Leihen** und **Kaufen**.

Gefällt dir ein Treffer, setzt **⭐ Merken** ihn direkt auf die Merkliste — 
ohne Umweg über die Einstellungen. Danach steht er ganz oben auf der Startseite, 
sobald TMDB einen Starttermin kennt (sonst mit „Noch kein Termin bekannt“). 
Wieder entfernen geht mit **Nicht mehr merken** — an dieser Stelle in der Suche
genauso wie direkt an der Karte in der Merkliste auf der Startseite (und weiterhin
in den Einstellungen).

Gesucht wird bei **allen** Anbietern, die TMDB kennt — nicht nur bei den
sieben aus den Einstellungen. Deine eigenen sieben sind farbig, alle anderen
(Google Play, maxdome, Videoload …) grau. Die Auswahl in den Einstellungen
spielt hier keine Rolle.

**„Derzeit bei keinem Anbieter in Deutschland geführt"** heißt: TMDB kennt
dafür aktuell keinen Anbieter. Der Titel kann trotzdem bald starten — dann ist
die [Merkliste](#merkliste-bestimmte-titel-im-blick-behalten) der richtige Ort.
Die Verfügbarkeit kommt von JustWatch über TMDB und kann ein paar Tage
hinterherhinken.

---

# Merkliste: bestimmte Titel im Blick behalten

Die Merkliste ist für Serien und Filme, die du auf keinen Fall verpassen
willst. Gemerkte Titel bekommen **einen eigenen Abschnitt ganz oben** und
werden einzeln bei TMDB abgefragt — ohne jeden Filter.

### So trägst du etwas ein

1. Oben rechts auf **„Einstellungen"**.
2. Zum Abschnitt **„Merkliste"** herunterscrollen.
3. In das Suchfeld den Titel tippen, z.B. `Reacher`. Während des Tippens
   erscheinen Vorschläge mit Poster und Jahr.
4. Den richtigen Treffer **anklicken** — er wandert in die Liste darunter.
   Steht ein Titel schon auf der Merkliste, ist er in den Vorschlägen mit
   **„✓ gemerkt"** markiert.
5. Auf **„Speichern"** klicken. Sobald etwas geändert ist, schwebt unten im
   Bild eine Leiste **„Ungespeicherte Änderungen · Verwerfen · Speichern"**;
   der Knopf ganz unten auf der Seite tut dasselbe. **Ohne diesen Klick ist
   nichts gespeichert.** Willst du die Seite mit offenen Änderungen verlassen,
   fragt der Browser vorher nach.

Die Liste ist zunächst **eingeklappt**; neben der Überschrift steht, wie viele
Titel drin sind. **„Ausklappen ▾"** zeigt sie, **„Einklappen ▴"** blendet sie
wieder aus. Der Browser merkt sich, wie du es zuletzt hattest (bei
„Ausgeblendete Titel" genauso). Fügst du über die Suche etwas hinzu, klappt
die Liste von selbst auf.

Jede Zeile der Liste zeigt ein kleines Poster, Art und Jahr. Hat der Titel
einen [eigenen Termin](#eigener-termin), steht er als farbiges Schild darunter
(z. B. „📅 06.11.2026 · WOW (Sky)"). Ein Klick auf den Titel öffnet seine
Detailseite.

Zum Entfernen: in der Liste beim Titel auf *entfernen* klicken, dann wieder
*Speichern*. Ein eigener Termin des Titels wird dabei mit gelöscht. Schneller geht es direkt auf der Startseite: Oben rechts auf
jedem Poster sitzt ein **Stern**. **☆** (leer) setzt den Titel auf die
Merkliste, **★** (gelb) nimmt ihn wieder herunter. So wanderst du eine Serie,
die dir beim Start auffällt, mit einem Klick auf die Merkliste.

### Was du erwarten kannst

Ein gemerkter Titel wird **immer** angezeigt — auch wenn sein Genre oder
seine Sprache abgewählt ist, sein Anbieter nicht ausgewählt wurde oder der Start weit hinter
deinem Vorschau-Zeitraum liegt. Startet eine gemerkte Serie erst in einem
halben Jahr, steht sie trotzdem da.

**Wichtig, damit du nicht unnötig suchst:** Für viele bekannte Serien führt
TMDB schlicht **noch gar kein Startdatum**. Solche Titel erscheinen dann mit
dem Vermerk *„Noch kein Termin bekannt"*. Das ist kein Fehler — sobald der
Sender einen Termin nennt, taucht er von selbst auf. Geprüft wurde das unter
anderem bei Stranger Things, Wednesday, The Boys und Bridgerton: alle ohne
Termin in der TMDB-Datenbank.

Dieselbe Erklärung steht auch in der App: ein Klick auf das kleine **ⓘ**
neben der Überschrift „Deine Merkliste" klappt sie auf (beim Abschnitt
„Filme mit digitalem Start" erklärt das ⓘ, warum dort kein Anbieter steht).

### Titel ausblenden

Das Gegenstück: Neben dem Stern sitzt auf jeder Karte in der Übersicht ein
**✕** (auch auf der Detailseite als **„✕ Ausblenden"**).
Damit verschwindet ein Titel dauerhaft aus der Liste.

Rückgängig machen geht auf drei Wegen:

- **Gleich danach:** Unten im Bild erscheint
  „„Titel" ausgeblendet." mit dem Knopf **Rückgängig** — ein Klick, und die
  Karte ist wieder da, an derselben Stelle. Die Leiste verschwindet, sobald du etwas anderes
  anklickst.
- **Später, auf der Detailseite** des Titels (z.B. über die Suche gefunden):
  dort steht „Ausgeblendet" mit dem Knopf **Wieder einblenden**.
- **In den Einstellungen:** *Ausgeblendete Titel → entfernen → Speichern*.
  Das Poster in jeder Zeile hilft bei Titeln, die nur in fremder Schrift
  dastehen; ein Klick auf den Titel öffnet seine Detailseite.

---

# Eigener Termin

Manche Starttermine kennt TMDB nicht, vor allem **wann ein Kinofilm ins Abo
eines Anbieters kommt**. Ein Beispiel: „Michael“ startet am 06.11.2026 bei WOW,
aber bei TMDB stehen für Deutschland nur der Kinostart, der Kauf-/Leihstart und
die Blu-ray. Liest du so einen Termin irgendwo (Presse, Anbieter-Newsletter),
trag ihn selbst ein.

**WOW-Termine findest du im TV-Programm:** Neue Filme laufen bei Sky Cinema am
selben Tag an wie bei WOW, und das Fernsehprogramm steht 1–3 Wochen vorher fest.
Auf jeder Detailseite öffnet der Knopf **„📺 Im TV-Programm“** die Suche nach
den nächsten TV-Terminen des Titels bei prisma.de. „Michael“ steht dort z. B.
mit „06.11.2026, 20:15“ auf Sky Cinema. Die App selbst liest prisma.de nicht
aus, das untersagt die Seite – der Knopf ist nur eine Abkürzung für dich.

### So geht's

1. Den Titel **merken** (Stern ☆ auf der Karte, über die Suche oder in den
   Einstellungen). Ein eigener Termin geht nur bei gemerkten Titeln.
2. Auf das Poster oder den Titel klicken. Die **Detailseite** öffnet sich.
3. Im Kasten **„Eigener Termin“** das Datum wählen und den Anbieter aussuchen
   (alle sieben, dazu „Kino“ und „Sonstiges“).
4. Auf **„Speichern“** klicken.

Der Titel steht danach mit Countdown und Anbieter-Logo in der Merkliste.
Liegt der Termin im Vorschau-Zeitraum, erscheint er außerdem im Streaming-Bereich
(bzw. bei „Kino“ unter den Kinostarts), in der Wochenansicht und im Kalender.
Dein Termin gilt dabei **statt** dem von TMDB. Ist er vorbei, zeigt die Karte
wie gewohnt „gestartet“ und darunter, wo der Titel jetzt läuft.

Zum Löschen auf der Detailseite **„Entfernen“** klicken. Nimmst du den Titel
von der Merkliste, verschwindet sein eigener Termin mit. Eigene Termine stecken
auch in der [Sicherung](#sicherung-erstellen).

---

# Neu im Abo

Dieser Abschnitt steht auf der Startseite unter der Merkliste. Er zeigt
**Kinofilme der letzten 18 Monate, die in den letzten 14 Tagen neu ins Abo**
eines deiner Anbieter gekommen sind, mit dem Logo des Anbieters und „seit …“.

Warum erst ab dem Starttag und nicht vorher: Solche Abo-Starts kündigt TMDB für
Deutschland nicht an (auch JustWatchs „Demnächst“-Liste führt sie nicht). Die
App liest deshalb bei jedem Abruf die Abo-Kataloge deiner Anbieter und vergleicht
sie mit dem letzten Stand. Was neu dazugekommen ist, landet hier. Wer den Termin
schon vorher kennt, trägt ihn als [eigenen Termin](#eigener-termin) ein.

**Direkt nach dem Update auf Version 1.7.0 ist der Abschnitt leer.** Der erste
Abruf merkt sich nur, was schon im Abo liegt. Neues taucht ab dem nächsten Tag
auf, an dem sich in einem Katalog etwas ändert. Die Angaben kommen von JustWatch
über TMDB und können ein, zwei Tage hinterherhinken.

---

# Sicherung erstellen

Deine Merkliste und die ausgeblendeten Titel sind Handarbeit — das Einzige am
ganzen Tool, was sich nicht von selbst wiederbeschafft. Dafür gibt es die
Sicherung.

**In der Sicherung steckt:** Merkliste samt eigenen Terminen, ausgeblendete Titel, Vorschau-Zeitraum,
Anbieter-, Genre- und Sprachauswahl sowie dein TMDB-Schlüssel.
**Nicht drin:** die Termine selbst — die holt der nächste Abruf in Sekunden neu.

### So geht's

1. Oben rechts auf **„Einstellungen"**.
2. Falls du gerade etwas geändert hast: erst auf **„Speichern"**. Gesichert
   wird immer der *gespeicherte* Stand.
3. Ganz nach unten scrollen zum Abschnitt **„Sicherung"**.
4. Auf **„Sicherung erstellen"** klicken.

Der Browser lädt eine Datei namens `streaming-info-2026-09-28.json`
herunter — normalerweise in deinen Ordner *Downloads*. Das ist die
komplette Sicherung, mehr braucht es nicht.

> **Eine Warnung dazu:** In der Datei steht auch dein TMDB-Schlüssel. Sie ist
> zum Mitnehmen auf deine eigenen Geräte gedacht — gib sie niemandem weiter.

**Wann sichern?** Immer dann, wenn du deine Merkliste spürbar erweitert hast.
Für ein Update brauchst du **keine** Sicherung: Einstellungen und Schlüssel
werden beim Aktualisieren nicht angefasst.

---

# Sicherung einspielen

Damit holst du deine Liste zurück — auf denselben Rechner nach einem
Missgeschick oder auf einen neuen.

### So geht's

1. Oben rechts auf **„Einstellungen"**.
2. Ganz nach unten zum Abschnitt **„Sicherung einspielen"**.
3. Auf **„Datei auswählen"** klicken und deine `streaming-info-….json`
   heraussuchen. Sie darf überall liegen: *Downloads*, USB-Stick,
   Netzlaufwerk — es öffnet sich der normale Dateidialog deines Systems.
4. Auf **„Sicherung einspielen"** klicken und die Rückfrage bestätigen.

Oben erscheint eine grüne Meldung, was übernommen wurde, zum Beispiel:
*„7 gemerkte Titel, 3 ausgeblendet, TMDB-Schlüssel übernommen"*.

### Das Sicherheitsnetz

Bevor etwas ersetzt wird, legt das Tool deinen **bisherigen** Stand
automatisch als `config/vor-wiederherstellung-<Zeit>.json` ab — in demselben
Format. Hast du also aus Versehen die falsche Datei erwischt, kannst du diese
Kopie genauso wieder einspielen und bist zurück, wo du warst. Die letzten zehn
dieser Kopien bleiben liegen.

Eine Datei, die gar keine Streaming-Info-Sicherung ist oder aus einer
**neueren** Programmversion stammt, wird abgelehnt — deine Einstellungen
bleiben dann unberührt.

### Umzug auf einen neuen Rechner

1. Auf dem alten Rechner eine [Sicherung erstellen](#sicherung-erstellen).
2. Die Datei auf einen USB-Stick kopieren (oder ins Netzlaufwerk, per Mail an
   dich selbst, wie du magst).
3. Auf dem neuen Rechner die [Einrichtung](#schritt-2-installieren) machen.
4. Die Startseite weist dort von sich aus darauf hin, dass sich eine Sicherung
   einspielen lässt — dem Link folgen oder direkt in die Einstellungen gehen
   und die Datei einspielen.

Den TMDB-Schlüssel musst du dann **nicht** neu eintragen, er kommt aus der
Sicherung mit.

---

# Weitere Einstellungen

Alles unter **„Einstellungen"**; nach jeder Änderung auf **„Speichern"**
klicken, entweder in der Leiste, die dann unten im Bild erscheint, oder ganz
unten auf der Seite. **„Verwerfen"** in der Leiste nimmt alle offenen
Änderungen zurück. Jede Speicherung holt die Daten sofort neu.

Oben auf der Seite führt eine **Sprungleiste** direkt zu den Abschnitten
(Anzeige · Merkliste · Ausgeblendet · Kalender · Sicherung · TMDB-Schlüssel).
Anbieter, Genres und Sprachen stehen als kleine Schilder („Chips") da: einmal
antippen wählt an (✓, farbig hinterlegt), noch einmal antippen wählt ab.
Angewählte Anbieter leuchten in ihrer Farbe.

- **Vorschau-Zeitraum** — wie viele Wochen im Voraus angezeigt werden.
  Je weiter, desto mehr steht drin; sehr weit im Voraus wird allerdings nur
  noch wenig angekündigt.
- **Streaming-Anbieter** — welche der sieben Anbieter überhaupt abgefragt
  werden. Wer kein Paramount+ hat, tippt dessen Chip einfach an, bis er grau ist.
- **Genres** — Einschränkung auf bestimmte Genres. **Nichts angewählt = alle
  Genres.** Neben der Überschrift steht, wie viele angewählt sind; **„Alle"**
  und **„Keine"** wählen alles auf einmal an oder ab.
- **Originalsprachen** — nur Titel zeigen, die in bestimmten Sprachen gedreht
  sind. **Nichts angewählt = alle Sprachen.** Zähler, „Alle" und „Keine" wie bei
  den Genres. Siehe nächster Abschnitt.
- **TMDB-API-Schlüssel** — steht ganz unten auf der Seite, sobald einer
  hinterlegt ist (ohne Schlüssel ganz oben). Zum Ändern einen neuen eintragen
  und speichern. Lässt du das Feld leer, bleibt der bisherige erhalten.

### Fremdsprachige Titel ausblenden (Sprachfilter)

TMDB führt unter „Deutschland" auch viele Starts ohne deutschen Bezug —
etwa tamilische, koreanische oder philippinische Titel. Statt sie einzeln
auszublenden, kannst du die Übersicht auf bestimmte Sprachen beschränken:

1. Oben rechts auf **„Einstellungen"**.
2. Zum Block **„Originalsprachen"** scrollen.
3. Die Sprachen antippen, die du sehen willst — meist **Deutsch** und
   **Englisch**. Die kleine Zahl im Chip zeigt, wie viele bevorstehende Titel
   gerade in dieser Sprache gedreht sind.
4. Auf **„Speichern"**. Die Übersicht zeigt danach nur noch Titel in den
   gewählten Sprachen.

Gut zu wissen:

- Es zählt die **Originalsprache**, nicht die Synchronisation. Eine
  koreanische Netflix-Serie mit deutscher Tonspur ist „Koreanisch".
- **Gemerkte Titel** erscheinen immer, egal in welcher Sprache.
- Zum Zurücknehmen auf **„Keine"** tippen und speichern.
- Direkt nach dem Update auf v0.8.0 kennt das Tool die Sprachen erst nach dem
  ersten Abruf. Der läuft beim Start ohnehin, bis dahin wird nichts
  weggefiltert.

### Warum nicht *alles* angezeigt wird

TMDB meldet für Deutschland weit mehr Starts, als für einen Menschen
interessant sind — überwiegend Festival-Einzelvorführungen und Titel einzelner
Ländermärkte. Gefiltert wird deshalb nach **Popularität** plus dem
Vorhandensein eines Posters.

Der naheliegendere Filter über die Zahl der Bewertungen funktioniert hier
prinzipbedingt nicht: Angekündigtes ist noch von niemandem bewertet worden. In
einem Vier-Wochen-Fenster kamen ganze zwei Kinostarts über diese Schwelle —
durchgefallen wären ausgerechnet Titel wie *Street Fighter* oder *Clayface*.

Fehlen dir Titel, die dort hingehören, oder steht zu viel Unbekanntes drin:
Die Schwellen stehen als `MIN_POPULARITAET_*` oben in
[`scraper/tmdb.py`](scraper/tmdb.py), mit den gemessenen Werten dokumentiert.

### Eine bekannte Einschränkung

Bei kommenden **Filmen** nennt TMDB zwar den Termin, aber **keine Plattform**.
Deshalb stehen sie im eigenen Abschnitt „Digital" ohne Anbieter-Logo — geraten
wird nichts. Dasselbe gilt, wenn ein schon erschienener Film ins Abo eines
Anbieters wandert: Das erkennt die App erst am Starttag ([Neu im Abo](#neu-im-abo)),
vorher hilft ein [eigener Termin](#eigener-termin). Bei **Serien** ist die Zuordnung dagegen sauber, weil sie über die
TV-Netzwerke des jeweiligen Anbieters läuft. Für WOW/Sky bleibt die Ausbeute
dünn, dort führt TMDB nur das Netzwerk Sky Deutschland.

Deutsche **Fernseh-Sendetermine** (Sat.1, RTL, ZDF …) kann das Tool nicht
anzeigen: TMDB führt pro Serienfolge nur ein einziges Ausstrahlungsdatum,
meist das des US-Originalsenders. Über die Merkliste bekommst du diesen
Originaltermin — als Vorwarnung brauchbar, das deutsche Fernsehen zieht später
nach.

---

# Wenn etwas nicht klappt

### Der Browser zeigt „Verbindung fehlgeschlagen"

Dann ist die App nicht gestartet. Seit Version 0.4.1 bekommst du in dem Fall
ein Hinweisfenster mit dem tatsächlichen Grund. Kommt keins, schau selbst ins
Protokoll:

- **Windows:** `%USERPROFILE%\streaming-info\logs\webapp.log`
- **Linux:** `~/streaming-info/logs/webapp.log`

Dort steht die letzte Fehlermeldung im Klartext. In `logs/start.log` steht
ergänzend, wie weit das Startskript gekommen ist.

### Linux: Es passiert nichts oder es fehlt etwas

Starte einmal **im Terminal** statt per Doppelklick:

```bash
~/streaming-info/start.sh
```

Nur dort siehst du alle Meldungen, und nur dort kann die Passwortabfrage
erscheinen, falls noch ein Paket nachinstalliert werden muss. Wird ein
`sudo apt-get install …`-Befehl vorgeschlagen: einmal ausführen und
`start.sh` erneut starten. Danach funktioniert die Desktop-Verknüpfung wieder.

### Die Übersicht bleibt leer

- Ist der **TMDB-Schlüssel** eingetragen? Fehlt er, steht oben ein Hinweis.
- Ist der **Vorschau-Zeitraum** sehr kurz? Probiere 8 oder 10 Wochen.
- Sind alle **Genres** abgewählt bis auf wenige? Nichts angewählt = alle.
- Sind nur wenige **Originalsprachen** angewählt? Nichts angewählt = alle.
- Steht oben unter dem Titel **„⚠ Fehler bei …"**? Dann kam der Abruf bei
  diesen Anbietern nicht durch — meist ein Netzwerkproblem. Einmal auf **↻**
  daneben klicken. Den genauen Fehler zeigt der Tooltip, wenn du mit der Maus
  auf die Meldung zeigst.

### Ein gemerkter Titel taucht nicht auf

Steht bei ihm *„Noch kein Termin bekannt"*, kennt TMDB schlicht kein Datum —
siehe [Merkliste](#merkliste-bestimmte-titel-im-blick-behalten). Fehlt er ganz,
ist er vermutlich nicht gespeichert: nach dem Hinzufügen muss
**„Speichern"** geklickt werden (Leiste unten im Bild oder Knopf am Seitenende).

### Ein Film startet bei einem Anbieter, steht aber nirgends

Kommt ein schon erschienener Kinofilm ins Abo (z. B. „Michael“ am 06.11.2026 zu
WOW), kennt TMDB diesen Termin für Deutschland in aller Regel nicht. Vorab hilft
nur ein [eigener Termin](#eigener-termin); den WOW-Termin zeigt der Knopf
„📺 Im TV-Programm“ auf der Detailseite (Sky-Cinema-Ausstrahlung). Ab dem Starttag erscheint der Film
von selbst unter [Neu im Abo](#neu-im-abo), sofern er nicht älter als 18 Monate
ist und WOW in den Einstellungen angehakt ist.

---

# Technisches

## Wo liegt was?

Alles unterhalb von `%USERPROFILE%\streaming-info` bzw. `~/streaming-info`:

| Pfad | Inhalt |
|---|---|
| `config/config.json` | der TMDB-API-Schlüssel (bleibt bei Updates erhalten) |
| `config/einstellungen.json` | Zeitraum, Anbieter-/Genre-/Sprachauswahl, Merkliste, ausgeblendete Titel (bleibt bei Updates erhalten) |
| `config/vor-wiederherstellung-*.json` | der Stand vor dem letzten Einspielen einer Sicherung (die letzten zehn) |
| `data/streaming.db` | die geholten Titel und ihre angekündigten Starttermine |
| `logs/start.log` | Meldungen des Startskripts |
| `logs/webapp.log` | Meldungen der Web-App — **hier stehen Abstürze** |
| `logs/scraper.log` | Protokoll der Datenabrufe |
| `VERSION` | installierte Versionsnummer |

## Was das Startskript automatisch erledigt

- lädt beim allerersten Mal den Rest des Projekts von GitHub nach
- prüft, ob Python samt Zubehör vorhanden ist — falls nicht, installiert es
  nach (Windows: `winget`, Linux: `apt-get`, dort mit `sudo`)
- legt eine virtuelle Umgebung an und installiert die Abhängigkeiten;
  ist eine frühere Einrichtung abgebrochen, wird das erkannt und nachgeholt
- legt die Desktop-Verknüpfung an, falls noch keine da ist
- startet die Web-App ohne Fenster und öffnet den Browser, sobald sie
  antwortet — und zeigt einen Hinweis, falls sie es nicht tut

## Updates

Bei jedem Start wird die Datei `VERSION` mit der auf GitHub verglichen.
Ist die dort **wirklich neuer**, wird der komplette Code aufgefrischt und die
App neu gestartet. Nicht angefasst werden dabei `config/config.json` und
`config/einstellungen.json` — Schlüssel, Merkliste und Einstellungen überleben
jedes Update.

Die App läuft auf **Port 5100**. Datenquelle ist durchgehend
[TMDB](https://www.themoviedb.org); der Schlüssel bleibt lokal und wird
nirgendwo hochgeladen.

*(Wer lieber das ganze Repository klont oder als ZIP lädt, kann das tun —
`start.bat`/`start.sh` erkennen dann, dass der Rest schon da ist, und
überspringen den Download.)*
