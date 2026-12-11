"""Lokale Flask-Web-App: zeigt Kinostarts und neue Streaming-Titel an.

Start (aus dem Projektverzeichnis):
    python webapp/app.py
Danach im Browser: http://127.0.0.1:5000

Die Daten werden bei jedem Start der App einmal frisch geholt (im
Hintergrund, damit die Seite sofort da ist - ein TMDB-Scan dauert je nach
Anbindung 2-5 Minuten). Nach dem Vorbild von reality-tv-programm/webapp/app.py.
"""
from __future__ import annotations

import json
import logging
import os
import signal
import subprocess
import sys
import threading
import time
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import quote_plus, urlsplit

PROJEKT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJEKT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJEKT_ROOT))

from flask import Flask, Response, jsonify, redirect, render_template, request, url_for  # noqa: E402

from scraper.einstellungen import (  # noqa: E402
    EIGENER_TERMIN_SONSTIGES,
    lade_anbieter,
    lade_api_schluessel,
    lade_einstellungen,
    speichere_api_schluessel,
    speichere_einstellungen,
)
from scraper.base import RUECKBLICK_TAGE, TmdbFehler, neue_session  # noqa: E402
from scraper.filter import SPRACHNAMEN, filtere_zeilen  # noqa: E402
from scraper.kalender import baue_ics  # noqa: E402
from scraper.sicherung import (  # noqa: E402
    SicherungsFehler,
    erstelle_sicherung,
    sicherungs_dateiname,
    spiele_sicherung_ein,
)
from scraper.storage import (  # noqa: E402
    DB_PFAD,
    hole_merkliste_eintraege,
    hole_neu_im_abo,
    hole_quellen_status,
    hole_starts_im_zeitraum,
    hole_vorkommende_sprachen,
    init_db,
)
from scraper.tmdb import (  # noqa: E402
    MIN_POPULARITAET_ABO,
    MIN_POPULARITAET_DIGITAL,
    MIN_POPULARITAET_KINO,
    MIN_POPULARITAET_SERIE,
    hole_details,
    hole_verfuegbarkeit_mehrere,
    suche_titel,
    suche_verfuegbarkeit,
)

app = Flask(__name__)

# Eine Sicherung ist wenige Kilobyte gross. Das Limit faengt nur den Fall ab,
# dass versehentlich etwas ganz anderes hochgeladen wird - ohne es wuerde
# Flask die Datei erst komplett annehmen und dann verwerfen.
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024

TMDB_POSTER_BASIS = "https://image.tmdb.org/t/p/w300"

VERALTET_AB_STUNDEN = 24

VERSION_PFAD = PROJEKT_ROOT / "VERSION"
LOG_PFAD = PROJEKT_ROOT / "logs" / "webapp.log"
GENRES_CACHE_PFAD = PROJEKT_ROOT / "data" / "genres.json"


def _version() -> str:
    try:
        return VERSION_PFAD.read_text(encoding="utf-8").strip() or "unbekannt"
    except OSError:
        return "unbekannt"


_scan_sperre = threading.Lock()
_scan_status: dict[str, object] = {"laeuft": False, "fehler": None, "fertig_am": None}
_laufender_prozess: subprocess.Popen | None = None

# Fuer "Neu seit letztem Besuch": der Stand VOR diesem App-Start, eingefroren
# fuer die ganze laufende Sitzung (auch bei mehreren Seitenaufrufen/einem
# manuellen "Jetzt aktualisieren" bleibt die Markierung stabil - sie wechselt
# erst beim naechsten App-Start). Tagesgenau, nicht auf die Sekunde: passt zu
# erstmals_gesehen_am, das ebenfalls nur ein Datum ist.
_neu_seit: str | None = None


def _logging_einrichten() -> None:
    LOG_PFAD.parent.mkdir(parents=True, exist_ok=True)
    handler: list[logging.Handler] = [logging.FileHandler(LOG_PFAD, encoding="utf-8")]
    if sys.stderr is not None and getattr(sys.stderr, "isatty", lambda: False)():
        handler.append(logging.StreamHandler())
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s", handlers=handler)

    def _unbehandelt(typ, wert, spur):
        logging.getLogger("webapp").critical("Unbehandelter Fehler", exc_info=(typ, wert, spur))

    sys.excepthook = _unbehandelt


@app.context_processor
def _vorlagen_kontext() -> dict:
    return {"version": _version()}


def _scanner_ausfuehren() -> None:
    """Fuehrt einen TMDB-Scan aus (dauert ca. 2-5 Minuten) und haelt das
    Ergebnis in _scan_status fest. Nutzt denselben Interpreter wie die
    Web-App (venv), damit start.bat/start.sh und der In-App-Aufruf denselben
    Codepfad benutzen."""
    global _laufender_prozess
    if not _scan_sperre.acquire(blocking=False):
        return
    try:
        _scan_status["laeuft"] = True
        _scan_status["fehler"] = None
        extra = {} if os.name == "nt" else {"start_new_session": True}
        _laufender_prozess = subprocess.Popen(
            [sys.executable, "-m", "scraper.run"],
            cwd=PROJEKT_ROOT,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            **extra,
        )
        stdout, stderr = _laufender_prozess.communicate()
        if _laufender_prozess.returncode != 0:
            ausgabe = (stderr or stdout or "").strip()
            letzte_zeilen = " / ".join(ausgabe.splitlines()[-3:])
            _scan_status["fehler"] = letzte_zeilen or f"Scan endete mit Code {_laufender_prozess.returncode}"
    except Exception as exc:
        _scan_status["fehler"] = str(exc)
    finally:
        _laufender_prozess = None
        _scan_status["laeuft"] = False
        _scan_status["fertig_am"] = datetime.now().isoformat(timespec="seconds")
        _scan_sperre.release()


def _laufenden_scan_beenden() -> None:
    prozess = _laufender_prozess
    if prozess is None or prozess.poll() is not None:
        return
    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(prozess.pid)], capture_output=True, check=False)
        else:
            os.killpg(os.getpgid(prozess.pid), signal.SIGTERM)
    except Exception:
        try:
            prozess.kill()
        except Exception:
            pass


def _scan_im_hintergrund_starten() -> bool:
    if _scan_status["laeuft"]:
        return False
    threading.Thread(target=_scanner_ausfuehren, name="si-scan", daemon=True).start()
    return True


def _alter_text(alter: timedelta) -> str:
    tage = alter.days
    stunden = int(alter.total_seconds() // 3600)
    if tage >= 1:
        return f"vor {tage} Tag" + ("en" if tage != 1 else "")
    if stunden >= 1:
        return f"vor {stunden} Stunde" + ("n" if stunden != 1 else "")
    return "gerade eben"


def _stand_zusammenfassen(status: list[dict], aktive: list[str], anbieter_karte: dict[str, dict]) -> dict:
    """Eine Zeile "Stand: vor 3 Stunden" statt eines Chips je Quelle.

    Massgeblich ist der AELTESTE Erfolg der gerade aktiven Quellen - so
    behauptet die Zeile nie einen frischeren Stand, als die Daten haben.
    Abgewaehlte Anbieter bleiben mit ihrer alten Zeit in quellen_status
    liegen und zaehlen deshalb nicht mit.

    Ein Fehler gilt nur als aktuell, wenn er juenger ist als der letzte Erfolg:
    markiere_quelle_erfolg setzt den alten Fehlertext nicht zurueck."""
    namen = {s: a["name"] for s, a in anbieter_karte.items()}
    namen.update({"kino": "Kino", "digital": "Digital", "merkliste": "Merkliste"})
    # Der Abo-Abgleich je Anbieter ("Neu im Abo") ist eine eigene Quelle.
    namen.update({f"abo-{s}": f"{a['name']} (Abo)" for s, a in anbieter_karte.items()})
    relevant = set(aktive) | {f"abo-{s}" for s in aktive} | {"kino", "digital", "merkliste"}

    aeltester: datetime | None = None
    fehler: list[dict] = []
    for eintrag in status:
        if eintrag["quelle"] not in relevant:
            continue
        erfolg = _iso_oder_none(eintrag.get("letzter_erfolg_am"))
        fehler_am = _iso_oder_none(eintrag.get("letzter_fehler_am"))
        if eintrag.get("letzter_fehler") and fehler_am and (erfolg is None or fehler_am > erfolg):
            fehler.append({"name": namen.get(eintrag["quelle"], eintrag["quelle"]), "text": eintrag["letzter_fehler"]})
        if erfolg and (aeltester is None or erfolg < aeltester):
            aeltester = erfolg

    stand = {"alter_text": None, "zeitpunkt": None, "veraltet": False, "fehler": fehler}
    if aeltester:
        alter = datetime.now() - aeltester
        stand["alter_text"] = _alter_text(alter)
        stand["zeitpunkt"] = aeltester.strftime("%d.%m.%Y, %H:%M")
        stand["veraltet"] = alter > timedelta(hours=VERALTET_AB_STUNDEN)
    return stand


def _iso_oder_none(roh) -> datetime | None:
    try:
        return datetime.fromisoformat(str(roh)) if roh else None
    except ValueError:
        return None


def _anbieter_karte() -> dict[str, dict]:
    return {a["schluessel"]: a for a in lade_anbieter()}


def _poster_url(poster_pfad: str | None) -> str | None:
    return f"{TMDB_POSTER_BASIS}{poster_pfad}" if poster_pfad else None


def _datum_lesbar(iso: str | None) -> str:
    if not iso:
        return ""
    try:
        return datetime.strptime(iso, "%Y-%m-%d").strftime("%d.%m.%Y")
    except ValueError:
        return iso


def _tage_bis(iso: str | None, heute: date) -> int | None:
    if not iso:
        return None
    try:
        return (datetime.strptime(iso, "%Y-%m-%d").date() - heute).days
    except ValueError:
        return None


def _countdown_text(tage: int | None) -> str:
    """Kurze Angabe, wie weit der Start noch weg ist - das ist bei einer
    Vorschau die eigentlich interessante Information."""
    if tage is None:
        return ""
    if tage == 0:
        return "heute"
    # Ab v1.9.0 bleiben gestartete Titel RUECKBLICK_TAGE lang stehen.
    if tage == -1:
        return "gestern"
    if tage < 0:
        return f"vor {-tage} Tagen"
    if tage == 1:
        return "morgen"
    if tage < 7:
        return f"in {tage} Tagen"
    if tage < 14:
        return "nächste Woche"
    return f"in {tage // 7} Wochen"


BEZUG_MAX_BADGES = 3


def _bezug_kurz(roh: str | None, farben: dict[str, str]) -> list[dict] | None:
    """Wo ein gestarteter Kino-/Digitalfilm laeuft, knapp genug fuer eine
    Karte: Abo/kostenlos je eigene Zeile, Leihen und Kaufen zusammengefasst
    (dort stehen oft dieselben acht Shops doppelt), je hoechstens drei Namen
    plus "+N". Die eigenen Anbieter zuerst und in ihrer Farbe.

    None = noch nie abgefragt (Abruf seit dem Update noch nicht gelaufen),
    [] = TMDB kennt fuer Deutschland keinen Anbieter."""
    if not roh:
        return None
    try:
        gruppen = json.loads(roh)
    except ValueError:
        return None
    zusammen: dict[str, list[str]] = {}
    for gruppe in gruppen:
        art = gruppe.get("art")
        beschriftung = "Leihen/Kaufen" if art in ("rent", "buy") else gruppe.get("beschriftung", "")
        namen = zusammen.setdefault(beschriftung, [])
        namen.extend(n for n in gruppe.get("anbieter", []) if n not in namen)
    ergebnis = []
    for beschriftung, namen in zusammen.items():
        # Spielarten desselben Dienstes ("Netflix Kids", "Netflix Standard
        # with Ads" neben "Netflix") wuerden die drei Plaetze belegen.
        namen = [n for n in namen if not any(n != m and n.startswith(m + " ") for m in namen)]
        namen.sort(key=lambda n: (n not in farben, n.lower()))
        ergebnis.append(
            {
                "beschriftung": beschriftung,
                "anbieter": [{"name": n, "farbe": farben.get(n, SONSTIGES_FARBE)} for n in namen[:BEZUG_MAX_BADGES]],
                "mehr": max(0, len(namen) - BEZUG_MAX_BADGES),
                "alle": ", ".join(namen),
            }
        )
    return ergebnis


def _starts_aufbereiten(zeilen: list[dict], anbieter_karte: dict[str, dict], heute: date) -> list[dict]:
    """Macht aus Start-Zeilen Anzeigeeintraege und fasst denselben Titel
    zusammen, wenn er am selben Tag bei mehreren Anbietern anlaeuft (dann eine
    Kachel mit mehreren Badges statt zwei fast gleichen Kacheln)."""
    gruppiert: dict[tuple, dict] = {}
    for zeile in zeilen:
        schluessel = (zeile["tmdb_id"], zeile["medientyp"], zeile["startdatum"])
        eintrag = gruppiert.setdefault(schluessel, {**zeile, "anbieter_liste": []})
        info = anbieter_karte.get(zeile["anbieter"])
        eintrag["anbieter_liste"].append(
            {
                "schluessel": zeile["anbieter"],
                "name": info["name"] if info else zeile["anbieter"],
                "farbe": info["farbe"] if info else "#888",
            }
        )
    ergebnis = list(gruppiert.values())
    farben = {a["tmdb_name"]: a["farbe"] for a in anbieter_karte.values() if a.get("tmdb_name")}
    for eintrag in ergebnis:
        tage = _tage_bis(eintrag.get("startdatum"), heute)
        eintrag["poster_url"] = _poster_url(eintrag.get("poster_pfad"))
        eintrag["start_lesbar"] = _datum_lesbar(eintrag.get("startdatum"))
        eintrag["countdown"] = _countdown_text(tage)
        # Schon gestartet (Rueckblick, ab v1.9.0): Karte etwas blasser, bei
        # Kino/Digital dazu, wo der Film inzwischen laeuft.
        eintrag["gestartet"] = tage is not None and tage < 0
        if eintrag["gestartet"] and eintrag.get("art") in ("kino", "digital"):
            eintrag["bezug_kurz"] = _bezug_kurz(eintrag.get("bezug_json"), farben)
        erstmals = eintrag.get("erstmals_gesehen_am")
        eintrag["neu"] = bool(_neu_seit and erstmals and erstmals > _neu_seit)
        # Staffelstarts brauchen den Zusatz, sonst sieht die Kachel aus wie
        # eine brandneue Serie.
        if eintrag.get("art") == "staffel" and eintrag.get("staffel"):
            eintrag["zusatz"] = f"Staffel {eintrag['staffel']}"
        elif eintrag.get("art") == "serie":
            eintrag["zusatz"] = "neue Serie"
        else:
            eintrag["zusatz"] = ""
    ergebnis.sort(key=lambda e: e["startdatum"])
    return ergebnis


DIGITAL_FARBE = "#6b7280"

# Kanal-Suchseite statt direktem Videolink (bewusste Nutzerentscheidung,
# v0.10.0): kein zusaetzlicher YouTube-API-Schluessel noetig, dafuer waehlt der
# Nutzer den Treffer noch per Klick. Immer der Hauptkanal: eine Stichprobe
# (Matchbox, Street Fighter) zeigte, dass die Themen-Kanaele "Heimkino" und
# "Action" nur eine unvollstaendige Zweitveroeffentlichung sind - der
# Hauptkanal fuehrte beide Titel zuverlaessig und mit mehr Aufrufen.
TRAILER_KANAL = "KinoCheck"


def _trailer_url(titel: str) -> str:
    query = quote_plus(f"{titel} Trailer")
    return f"https://www.youtube.com/@{TRAILER_KANAL}/search?query={query}"


# Abo-Starts bei WOW kennt weder TMDB noch JustWatch vorher (siehe
# hole_abo_filme) - Sky zeigt neue Filme aber am selben Tag auf Sky Cinema,
# und das TV-Programm steht 1-3 Wochen im Voraus fest. Die TV-Termin-Suche von
# prisma.de fand "Michael" (06.11.2026, Sky Cinema) als einzige der geprueften
# Suchen; TV Spielfilm fuehrt dort nur Mediatheken. Nur ein Link fuer den
# Nutzer: prisma untersagt automatisches Auslesen (robots.txt), die App ruft
# die Seite deshalb nie selbst ab.
def _tv_programm_url(titel: str) -> str:
    return f"https://www.prisma.de/suche/?q={quote_plus(titel)}&type=tvDisplay"


def _lokales_ziel(ziel: str | None) -> str | None:
    """Ein Ruecksprungziel aus Formular oder Referer, aber nur innerhalb der
    App: volle URLs werden auf Pfad+Query gekuerzt, wenn sie auf diese App
    zeigen, alles andere (fremder Host, "//host", "javascript:") wird
    verworfen - sonst liesse sich ein Knopf zur Weiterleitung nach aussen
    missbrauchen."""
    if not ziel:
        return None
    teile = urlsplit(ziel)
    if teile.scheme or teile.netloc:
        if teile.scheme not in ("http", "https") or teile.netloc != request.host:
            return None
    pfad = teile.path or "/"
    if not pfad.startswith("/") or pfad.startswith("//") or "\\" in pfad:
        return None
    return pfad + (f"?{teile.query}" if teile.query else "")


def _schnellfilter_quellen(
    aktive: list[str], anbieter_karte: dict[str, dict], abschnitte: list[list[dict]]
) -> list[dict]:
    """Knoepfe fuer den Schnellfilter auf der Startseite: die in den
    Einstellungen aktiven Anbieter in der Reihenfolge von anbieter.json, dann
    Kino und Digital - je mit der Zahl der Karten, die sie gerade tragen."""
    anzahl: dict[str, int] = defaultdict(int)
    for eintraege in abschnitte:
        for eintrag in eintraege:
            for schluessel in {a["schluessel"] for a in eintrag["anbieter_liste"]}:
                anzahl[schluessel] += 1
    quellen = [
        {"schluessel": s, "name": a["name"], "farbe": a["farbe"], "anzahl": anzahl[s]}
        for s, a in anbieter_karte.items()
        if s != "kino" and s in aktive
    ]
    kino = anbieter_karte.get("kino", {})
    quellen.append({"schluessel": "kino", "name": "Kino", "farbe": kino.get("farbe", "#e63946"), "anzahl": anzahl["kino"]})
    quellen.append({"schluessel": "digital", "name": "Digital", "farbe": DIGITAL_FARBE, "anzahl": anzahl["digital"]})
    return quellen


def _merkliste_aufbereiten(zeilen: list[dict], heute: date) -> list[dict]:
    """Wie _starts_aufbereiten, aber fuer Eintraege, die auch ganz ohne Termin
    angezeigt werden."""
    for eintrag in zeilen:
        eintrag["poster_url"] = _poster_url(eintrag.get("poster_pfad"))
        eintrag["anbieter_liste"] = []
        datum = eintrag.get("startdatum")
        if datum:
            eintrag["start_lesbar"] = _datum_lesbar(datum)
            eintrag["countdown"] = _countdown_text(_tage_bis(datum, heute))
            if eintrag.get("eigener_termin"):
                eintrag["zusatz"] = "eigener Termin"
            else:
                eintrag["zusatz"] = f"Staffel {eintrag['staffel']}" if eintrag.get("staffel") else ""
        else:
            eintrag["start_lesbar"] = "Noch kein Termin bekannt"
            eintrag["countdown"] = ""
            eintrag["zusatz"] = ""
    return zeilen


def _markiere_jetzt_verfuegbar(merkliste: list[dict], api_key: str, heute: date) -> None:
    """Fuer Merkliste-Titel, deren Starttermin schon vorbei ist: live
    nachsehen, wo sie gerade laufen, statt das veraltete Datum stehen zu
    lassen - sonst wirkt eine laengst gestartete Serie wie "startet heute".

    Setzt eintrag["jetzt_verfuegbar"] nur bei bereits gestarteten Titeln
    (Liste von Anbieter-Gruppen, leer = TMDB kennt keinen, None = Abruf
    fehlgeschlagen) - Titel ohne oder mit zukuenftigem Termin bleiben
    unangetastet, das Fehlen des Schluessels ist dort das Signal fuers
    Template."""
    gestartet = [
        e
        for e in merkliste
        if e.get("startdatum") and datetime.strptime(e["startdatum"], "%Y-%m-%d").date() <= heute
    ]
    if not gestartet or not api_key:
        return
    farben = {a["tmdb_name"]: a["farbe"] for a in lade_anbieter() if a.get("tmdb_name")}
    ergebnis = hole_verfuegbarkeit_mehrere(neue_session(), api_key, gestartet)
    for eintrag in gestartet:
        bezug = ergebnis.get((eintrag["tmdb_id"], eintrag["medientyp"]))
        if bezug is not None:
            for gruppe in bezug:
                gruppe["anbieter"] = [{"name": n, "farbe": farben.get(n, "#6b7280")} for n in gruppe["anbieter"]]
        eintrag["jetzt_verfuegbar"] = bezug


SONSTIGES_FARBE = "#6b7280"


def _termin_anbieter_karte(anbieter_karte: dict[str, dict]) -> dict[str, dict]:
    """Wofuer ein eigener Termin gelten kann: die Streaming-Anbieter in der
    Reihenfolge von anbieter.json, dann Kino, dann "Sonstiges"."""
    karte = {s: a for s, a in anbieter_karte.items() if s != "kino"}
    if "kino" in anbieter_karte:
        karte["kino"] = anbieter_karte["kino"]
    karte[EIGENER_TERMIN_SONSTIGES] = {"schluessel": EIGENER_TERMIN_SONSTIGES, "name": "Sonstiges", "farbe": SONSTIGES_FARBE}
    return karte


def _eigener_termin(einstellungen: dict, tmdb_id: int, medientyp: str) -> dict | None:
    return next(
        (
            t
            for t in einstellungen.get("eigene_termine", [])
            if t["tmdb_id"] == tmdb_id and t["medientyp"] == medientyp
        ),
        None,
    )


def _eigene_termine_anwenden(merkliste: list[dict], einstellungen: dict, anbieter_karte: dict) -> None:
    """Ein von Hand eingetragener Termin gilt auf der Merkliste-Karte vor dem
    TMDB-Termin - er ist ja genau dafuer da, wo TMDB nichts weiss (z.B. der
    Abo-Start eines Films). Statt "gemerkt" traegt die Karte dann den Anbieter.
    Muss vor _merkliste_aufbereiten laufen; ist der Termin vorbei, greift
    danach wie sonst auch "Jetzt verfuegbar"."""
    karte = _termin_anbieter_karte(anbieter_karte)
    for eintrag in merkliste:
        termin = _eigener_termin(einstellungen, eintrag["tmdb_id"], eintrag["medientyp"])
        if not termin:
            continue
        anbieter = karte.get(termin["anbieter"], karte[EIGENER_TERMIN_SONSTIGES])
        eintrag["startdatum"] = termin["datum"]
        eintrag["staffel"] = None
        eintrag["eigener_termin"] = True
        eintrag["feste_farbe"], eintrag["festes_label"] = anbieter["farbe"], anbieter["name"]


def _eigene_termine_im_zeitraum(
    einstellungen: dict, anbieter_karte: dict, heute: date, ab: date, bis: date
) -> list[dict]:
    """Eigene Termine im Vorschau-Zeitraum als Start-Zeilen, damit sie auch im
    Streaming-/Kino-Bereich, in der Wochenansicht und im Kalender stehen. Die
    Daten kommen aus den Einstellungen - nach dem Speichern stimmt die Anzeige
    sofort, ohne Scan."""
    merkliste = einstellungen.get("merkliste", [])
    zeilen = []
    for termin in einstellungen.get("eigene_termine", []):
        if not (ab.isoformat() <= termin["datum"] <= bis.isoformat()):
            continue
        gemerkt = [m for m in merkliste if m["tmdb_id"] == termin["tmdb_id"] and m["medientyp"] == termin["medientyp"]]
        if not gemerkt:
            continue
        for zeile in hole_merkliste_eintraege(gemerkt, db_pfad=DB_PFAD):
            zeilen.append(
                {
                    **zeile,
                    "anbieter": termin["anbieter"],
                    "startdatum": termin["datum"],
                    "art": "eigen",
                    "staffel": None,
                    "erstmals_gesehen_am": None,
                }
            )
    eintraege = _starts_aufbereiten(zeilen, _termin_anbieter_karte(anbieter_karte), heute)
    for eintrag in eintraege:
        eintrag["zusatz"] = "eigener Termin"
    return eintraege


def _abschnitte_laden(einstellungen: dict, anbieter_karte: dict, heute: date) -> tuple[list, list, list, date]:
    """Streaming/Kino/Digital gefiltert wie auf der Startseite - gemeinsam
    genutzt von index() und dem Kalender-Export, damit beide exakt denselben
    Stand zeigen."""
    zeitraum_wochen = einstellungen.get("zeitraum_wochen", 8)
    bis = heute + timedelta(weeks=zeitraum_wochen)
    # Gestartetes bleibt noch eine Weile stehen (ab v1.9.0) - wer ein paar
    # Tage nicht reinschaut, soll nicht verpassen, was inzwischen anlief.
    ab = heute - timedelta(days=RUECKBLICK_TAGE)

    # Nur aktive Anbieter zeigen - der Scan holt zwar nur diese, aber nach dem
    # Abwaehlen eines Anbieters lagen dessen Starts sonst noch in der Datenbank.
    aktive = set(einstellungen.get("aktive_anbieter", []))

    streaming_rows = [
        z
        for z in hole_starts_im_zeitraum(ab, bis, ("serie", "staffel"), db_pfad=DB_PFAD)
        if z["anbieter"] in aktive
    ]
    streaming = _starts_aufbereiten(filtere_zeilen(streaming_rows, einstellungen), anbieter_karte, heute)

    digital_rows = hole_starts_im_zeitraum(ab, bis, ("digital",), db_pfad=DB_PFAD)
    digital = _starts_aufbereiten(filtere_zeilen(digital_rows, einstellungen), anbieter_karte, heute)

    kino_rows = hole_starts_im_zeitraum(ab, bis, ("kino",), db_pfad=DB_PFAD)
    kino = _starts_aufbereiten(filtere_zeilen(kino_rows, einstellungen), anbieter_karte, heute)

    # Kino und Digital tragen statt der Anbieter-Badges ein festes Etikett. Es
    # haengt am Eintrag selbst (nicht am Abschnitt), damit die Wochenansicht,
    # die alle drei mischt, es ebenso zeigt.
    kino_farbe = anbieter_karte.get("kino", {}).get("farbe", "#e63946")
    for eintrag in kino:
        eintrag["feste_farbe"], eintrag["festes_label"] = kino_farbe, "Kino"
    for eintrag in digital:
        eintrag["feste_farbe"], eintrag["festes_label"] = DIGITAL_FARBE, "digital"

    # Eigene Termine: ein Kinotermin zu den Kinostarts, alles andere zum
    # Streaming - dort sortiert nach Datum mit hinein.
    for eintrag in _eigene_termine_im_zeitraum(einstellungen, anbieter_karte, heute, ab, bis):
        if eintrag["anbieter_liste"][0]["schluessel"] == "kino":
            eintrag["feste_farbe"], eintrag["festes_label"] = kino_farbe, "Kino"
            kino.append(eintrag)
        else:
            streaming.append(eintrag)
    streaming.sort(key=lambda e: e["startdatum"])
    kino.sort(key=lambda e: e["startdatum"])

    return streaming, kino, digital, bis


NEU_IM_ABO_TAGE = 14


def _neu_im_abo(einstellungen: dict, anbieter_karte: dict, heute: date) -> list[dict]:
    """Filme, die in den letzten 14 Tagen neu ins Abo eines aktiven Anbieters
    kamen - rueckblickend, weil TMDB solche Abo-Starts nicht vorher ankuendigt
    (siehe scraper/tmdb.py, Abschnitt "Neu im Abo"). Gefiltert wie die
    uebrigen Abschnitte, dazu die eigene Popularitaetsschwelle, die beim
    Einlesen bewusst noch nicht greift."""
    aktive = set(einstellungen.get("aktive_anbieter", []))
    zeilen = [
        z
        for z in hole_neu_im_abo(heute - timedelta(days=NEU_IM_ABO_TAGE), db_pfad=DB_PFAD)
        if z["anbieter"] in aktive and (z.get("popularitaet") or 0) >= MIN_POPULARITAET_ABO
    ]
    # Am selben Tag bei zwei Anbietern -> eine Karte mit zwei Badges, das
    # erledigt _starts_aufbereiten ueber (Titel, Datum).
    eintraege = _starts_aufbereiten(filtere_zeilen(zeilen, einstellungen), anbieter_karte, heute)
    for eintrag in eintraege:
        tage = (heute - datetime.strptime(eintrag["startdatum"], "%Y-%m-%d").date()).days
        eintrag["countdown"] = "seit heute" if tage <= 0 else "seit gestern" if tage == 1 else f"seit {tage} Tagen"
        eintrag["zusatz"] = "neu im Abo"
    eintraege.sort(key=lambda e: e["startdatum"], reverse=True)
    return eintraege


TMDB_BACKDROP_BASIS = "https://image.tmdb.org/t/p/w1280"
HIGHLIGHT_TAGE = 7
HIGHLIGHT_ANZAHL = 5

# TMDB fuehrt Serien und Filme auf verschiedenen Popularitaets-Skalen (siehe
# die Schwellen in scraper/tmdb.py) - verglichen wird deshalb das Vielfache der
# jeweiligen Schwelle, sonst gewaennen Kinofilme fast immer.
_HIGHLIGHT_SKALA = {
    "serie": MIN_POPULARITAET_SERIE,
    "staffel": MIN_POPULARITAET_SERIE,
    "kino": MIN_POPULARITAET_KINO,
    "digital": MIN_POPULARITAET_DIGITAL,
}


def _highlights(streaming: list[dict], kino: list[dict], digital: list[dict], heute: date) -> list[dict]:
    """Die meisterwarteten Starts der naechsten 7 Tage fuer das Banner oben.
    Gefiltert wie die Uebersicht (die Listen kommen aus _abschnitte_laden),
    ohne Popularitaet (alte DB vor dem ersten Scan) faellt ein Titel raus."""
    bis = (heute + timedelta(days=HIGHLIGHT_TAGE)).isoformat()
    kandidaten = []
    for eintrag in streaming + kino + digital:
        popularitaet = eintrag.get("popularitaet")
        skala = _HIGHLIGHT_SKALA.get(eintrag.get("art"))
        # Nur Kommendes: Gestartetes steht seit v1.9.0 zwar mit in den Listen,
        # gehoert aber nicht in ein Banner "was diese Woche kommt".
        if not popularitaet or not skala or eintrag.get("gestartet") or eintrag["startdatum"] > bis:
            continue
        kandidaten.append((popularitaet / skala, eintrag))
    kandidaten.sort(key=lambda paar: paar[0], reverse=True)

    ergebnis = []
    gesehen = set()
    for _, eintrag in kandidaten:
        # Derselbe Film kann als Kino- und Digitalstart in der Woche liegen.
        schluessel = (eintrag["tmdb_id"], eintrag["medientyp"])
        if schluessel in gesehen:
            continue
        gesehen.add(schluessel)
        pfad = eintrag.get("backdrop_pfad")
        ergebnis.append({**eintrag, "bild_url": f"{TMDB_BACKDROP_BASIS}{pfad}" if pfad else eintrag.get("poster_url")})
        if len(ergebnis) == HIGHLIGHT_ANZAHL:
            break
    return ergebnis


def _zeitleiste(streaming: list[dict], kino: list[dict], digital: list[dict], heute: date) -> list[dict]:
    """Alle drei Bereiche gemischt und nach Kalenderwoche (Mo-So) gruppiert -
    fuer die Ansicht "Nach Woche". Innerhalb einer Woche nach Datum, bei
    gleichem Tag nach Titel."""
    alle = sorted(streaming + kino + digital, key=lambda e: (e["startdatum"], e["titel"].lower()))
    diese_woche = heute - timedelta(days=heute.weekday())
    wochen: dict[date, list[dict]] = {}
    for eintrag in alle:
        try:
            tag = datetime.strptime(eintrag["startdatum"], "%Y-%m-%d").date()
        except (TypeError, ValueError):
            continue
        wochen.setdefault(tag - timedelta(days=tag.weekday()), []).append(eintrag)

    ergebnis = []
    for montag, eintraege in wochen.items():
        sonntag = montag + timedelta(days=6)
        abstand = (montag - diese_woche).days // 7
        if abstand == -1:
            titel = "Letzte Woche"
        elif abstand < -1:
            titel = "Vorletzte Woche" if abstand == -2 else f"KW {montag.isocalendar()[1]}"
        elif abstand == 0:
            titel = "Diese Woche"
        elif abstand == 1:
            titel = "Nächste Woche"
        else:
            titel = f"KW {montag.isocalendar()[1]}"
        ergebnis.append(
            {
                "titel": titel,
                "zeitraum": f"{montag:%d.%m.}–{sonntag:%d.%m.}",
                "kennung": f"woche-{montag.isoformat()}",
                "eintraege": eintraege,
                # Ganz vergangene Wochen (Rueckblick) stehen in der Ansicht
                # am Ende und eingeklappt - siehe index.html.
                "vergangen": abstand < 0,
            }
        )
    return ergebnis


def _gerade_ausgeblendet(kennung: str | None, einstellungen: dict) -> dict | None:
    """Fuer die Rueckgaengig-Leiste nach dem Ausblenden: 'serie-1234' aus dem
    Ruecksprung von /ausblenden wieder zum Eintrag der Ausblendliste. Ist der
    Titel inzwischen wieder eingeblendet (oder die Kennung Unsinn), gibt es
    keine Leiste - so verschwindet sie nach dem Rueckgaengig von selbst."""
    if not kennung or "-" not in kennung:
        return None
    medientyp, _, roh_id = kennung.partition("-")
    try:
        tmdb_id = int(roh_id)
    except ValueError:
        return None
    return next(
        (
            e
            for e in einstellungen.get("ausgeblendet", [])
            if e["tmdb_id"] == tmdb_id and e["medientyp"] == medientyp
        ),
        None,
    )


@app.route("/")
def index():
    einstellungen = lade_einstellungen()
    anbieter_karte = _anbieter_karte()
    heute = date.today()
    streaming, kino, digital, bis = _abschnitte_laden(einstellungen, anbieter_karte, heute)
    neu_im_abo = _neu_im_abo(einstellungen, anbieter_karte, heute)
    zeitraum_wochen = einstellungen.get("zeitraum_wochen", 8)

    # Merkliste bewusst ungefiltert und ohne Zeitraumgrenze: gemerkt ist
    # gemerkt. Auch Titel ohne bekannten Termin bleiben sichtbar, sonst wirkt
    # das Merken wie wirkungslos.
    merkliste = hole_merkliste_eintraege(einstellungen.get("merkliste", []), db_pfad=DB_PFAD)
    _eigene_termine_anwenden(merkliste, einstellungen, anbieter_karte)
    # Ein eigener Termin kann die Reihenfolge aendern (frueher oder neu datiert).
    merkliste.sort(key=lambda e: (e.get("startdatum") is None, e.get("startdatum") or ""))
    merkliste = _merkliste_aufbereiten(merkliste, heute)
    api_key = lade_api_schluessel()
    _markiere_jetzt_verfuegbar(merkliste, api_key, heute)

    stand = _stand_zusammenfassen(
        hole_quellen_status(db_pfad=DB_PFAD), einstellungen.get("aktive_anbieter", []), anbieter_karte
    )
    api_schluessel_fehlt = not api_key

    # Einmaliger Wegweiser nach einer frischen Installation - das Gegenstueck
    # zur Frage "Daten aus einer Sicherung uebernehmen?", die beim Abo-Tracker
    # das Installationsprogramm stellt. Hier gibt es keines: die App fragt
    # deshalb selbst, und zwar sichtbar auf der Startseite, weil der uebliche
    # Start ueber die Desktop-Verknuepfung gar kein Fenster zeigt, in dem eine
    # Konsolenfrage auffallen wuerde.
    # Der Merker steht in den Einstellungen selbst, nicht im Arbeitsspeicher:
    # sonst waere der Hinweis nach dem ersten Neustart weg, obwohl noch nichts
    # eingerichtet ist. Die Pruefung auf leere Listen faengt zusaetzlich
    # bestehende Installationen ab, die den Merker noch nicht kennen.
    einrichtung_offen = (
        not einstellungen.get("einrichtung_erledigt")
        and not einstellungen.get("merkliste")
        and not einstellungen.get("ausgeblendet")
    )

    return render_template(
        "index.html",
        rueckgaengig=_gerade_ausgeblendet(request.args.get("ausgeblendet"), einstellungen),
        streaming=streaming,
        digital=digital,
        kino=kino,
        merkliste=merkliste,
        neu_im_abo=neu_im_abo,
        neu_im_abo_tage=NEU_IM_ABO_TAGE,
        schnellfilter_quellen=_schnellfilter_quellen(
            einstellungen.get("aktive_anbieter", []), anbieter_karte, [streaming, kino, digital, neu_im_abo]
        ),
        gemerkt_ids={(m["tmdb_id"], m["medientyp"]) for m in einstellungen.get("merkliste", [])},
        stand=stand,
        heute=heute,
        bis=bis,
        zeitraum_wochen=zeitraum_wochen,
        rueckblick_tage=RUECKBLICK_TAGE,
        scan=_scan_status,
        api_schluessel_fehlt=api_schluessel_fehlt,
        einrichtung_offen=einrichtung_offen,
        zeitleiste=_zeitleiste(streaming, kino, digital, heute),
        highlights=_highlights(streaming, kino, digital, heute),
    )


@app.route("/kalender.ics")
def kalender():
    """Kalenderdatei mit genau dem, was die Startseite gerade zeigt (Zeitraum,
    Anbieter-/Genre-/Sprachfilter) - als Download oder, da die URL stabil
    ist, als Kalender-Abo in Google/Apple/Outlook (aktualisiert sich dann bei
    jedem Abruf, solange die App laeuft)."""
    einstellungen = lade_einstellungen()
    anbieter_karte = _anbieter_karte()
    heute = date.today()
    streaming, kino, digital, _ = _abschnitte_laden(einstellungen, anbieter_karte, heute)
    inhalt = baue_ics(streaming, kino, digital)
    return Response(
        inhalt,
        mimetype="text/calendar",
        headers={"Content-Disposition": "attachment; filename=streaming-info.ics"},
    )


@app.route("/einrichtung-erledigt", methods=["POST"])
def einrichtung_erledigt():
    """Blendet den Wegweiser fuer frische Installationen dauerhaft aus."""
    daten = lade_einstellungen()
    daten["einrichtung_erledigt"] = True
    speichere_einstellungen(daten)
    return redirect(url_for("index"))


@app.route("/scan-status")
def scan_status():
    return jsonify(laeuft=bool(_scan_status["laeuft"]), fehler=_scan_status["fehler"])


@app.route("/aktualisieren", methods=["POST"])
def aktualisieren():
    _scan_im_hintergrund_starten()
    return redirect(url_for("index"))


@app.route("/beenden", methods=["POST"])
def beenden():
    def _stoppen() -> None:
        time.sleep(0.5)
        _laufenden_scan_beenden()
        os._exit(0)

    threading.Thread(target=_stoppen, name="si-stop", daemon=True).start()
    return render_template("beendet.html")


def _liste_aus_formular(praefix: str) -> list[dict]:
    return [
        {"tmdb_id": int(tmdb_id), "medientyp": medientyp, "titel": titel}
        for tmdb_id, medientyp, titel in zip(
            request.form.getlist(f"{praefix}_tmdb_id"),
            request.form.getlist(f"{praefix}_medientyp"),
            request.form.getlist(f"{praefix}_titel"),
        )
    ]


def _sprachauswahl(gewaehlt: list[str]) -> list[dict]:
    """Feste Sprachliste plus alles, was in den bevorstehenden Starts oder in
    der eigenen Auswahl vorkommt - nach Anzeigename sortiert, Deutsch und
    Englisch vorneweg, weil die fast jeder anhaken wird."""
    anzahl = hole_vorkommende_sprachen(date.today(), db_pfad=DB_PFAD)
    codes = set(SPRACHNAMEN) | set(anzahl) | set(gewaehlt)
    auswahl = [
        {"code": code, "name": SPRACHNAMEN.get(code, code), "anzahl": anzahl.get(code, 0)}
        for code in codes
    ]
    return sorted(auswahl, key=lambda s: (s["code"] not in ("de", "en"), s["code"] != "de", s["name"].lower()))


def _listen_zeilen(eintraege: list[dict], einstellungen: dict, mit_termin: bool) -> list[dict]:
    """Merkliste/Ausgeblendet fuer die Einstellungsseite: je Eintrag Poster,
    Jahr und Link zur Detailseite, bei der Merkliste auch der eigene Termin -
    "entfernen" nimmt den ja mit. Poster und Jahr kommen aus der Tabelle
    titel; frisch gemerkte Titel ohne Scan stehen dort noch nicht und bleiben
    ohne. Die Reihenfolge bleibt die der Liste (hole_merkliste_eintraege
    sortiert nach Termin)."""
    bekannt = {(e["tmdb_id"], e["medientyp"]): e for e in hole_merkliste_eintraege(eintraege, db_pfad=DB_PFAD)}
    karte = _termin_anbieter_karte(_anbieter_karte()) if mit_termin else {}
    zurueck = url_for("einstellungen_seite")
    zeilen = []
    for eintrag in eintraege:
        info = bekannt.get((eintrag["tmdb_id"], eintrag["medientyp"]), {})
        termin = _eigener_termin(einstellungen, eintrag["tmdb_id"], eintrag["medientyp"]) if mit_termin else None
        if termin:
            anbieter = karte.get(termin["anbieter"], karte[EIGENER_TERMIN_SONSTIGES])
            termin = {"datum": _datum_lesbar(termin["datum"]), "name": anbieter["name"], "farbe": anbieter["farbe"]}
        zeilen.append(
            {
                **eintrag,
                "poster_url": _poster_url(info.get("poster_pfad")),
                "jahr": (info.get("erscheinungsdatum") or "")[:4],
                "details_url": url_for("details", medientyp=eintrag["medientyp"], tmdb_id=eintrag["tmdb_id"], zurueck=zurueck),
                "termin": termin,
            }
        )
    return zeilen


@app.route("/einstellungen", methods=["GET", "POST"])
def einstellungen_seite():
    daten = lade_einstellungen()
    alle_anbieter = lade_anbieter()
    genres: dict[int, str] = {}
    if GENRES_CACHE_PFAD.exists():
        roh = json.loads(GENRES_CACHE_PFAD.read_text(encoding="utf-8"))
        genres = {int(k): v for k, v in roh.items()}

    if request.method == "POST":
        # Ein geleertes Feld kam frueher als int("") an und endete im
        # Serverfehler - dann lieber den bisherigen Wert behalten.
        try:
            wochen = int(request.form.get("zeitraum_wochen", ""))
        except ValueError:
            wochen = int(daten.get("zeitraum_wochen", 8))
        daten["zeitraum_wochen"] = min(52, max(1, wochen))
        daten["aktive_anbieter"] = request.form.getlist("aktive_anbieter")
        daten["aktive_genres"] = [int(g) for g in request.form.getlist("aktive_genres")]
        daten["sprachen"] = request.form.getlist("sprachen")

        # Merkliste/Ausblendliste: Titel per tmdb_id+medientyp+titel aus dem
        # Formular uebernehmen (siehe webapp/static/einstellungen.js).
        daten["merkliste"] = _liste_aus_formular("merk")
        daten["ausgeblendet"] = _liste_aus_formular("ausblend")
        # Eigene Termine stehen bewusst nicht im Formular und bleiben - nur
        # die von hier entfernten gemerkten Titel nehmen ihren Termin mit.
        daten["eigene_termine"] = _termine_der_merkliste(daten)

        api_schluessel = request.form.get("tmdb_api_key", "").strip()
        if api_schluessel:
            speichere_api_schluessel(api_schluessel)

        # Wer hier speichert, hat sich eingerichtet - der Wegweiser auf der
        # Startseite hat sich damit erledigt.
        daten["einrichtung_erledigt"] = True

        speichere_einstellungen(daten)
        _scan_im_hintergrund_starten()
        return redirect(url_for("einstellungen_seite", gespeichert=1))

    return render_template(
        "einstellungen.html",
        kalender_url=url_for("kalender", _external=True),
        einstellungen=daten,
        merk_zeilen=_listen_zeilen(daten.get("merkliste", []), daten, mit_termin=True),
        ausblend_zeilen=_listen_zeilen(daten.get("ausgeblendet", []), daten, mit_termin=False),
        anbieter=alle_anbieter,
        genres=sorted(genres.items(), key=lambda kv: kv[1]),
        sprachen=_sprachauswahl(daten.get("sprachen", [])),
        api_schluessel_vorhanden=bool(lade_api_schluessel()),
        gespeichert=request.args.get("gespeichert") == "1",
        eingespielt=request.args.get("eingespielt"),
        fehler=request.args.get("fehler"),
    )


@app.route("/sicherung")
def sicherung_herunterladen():
    """Laedt die persoenlichen Einstellungen als JSON-Datei herunter.

    Bewusst ein Download statt einer Datei irgendwo im Projektordner: so
    landet die Sicherung dort, wo der Browser hinspeichert, und laesst sich
    von dort auf einen USB-Stick oder einen anderen Rechner mitnehmen.
    """
    inhalt = json.dumps(erstelle_sicherung(_version()), ensure_ascii=False, indent=2) + "\n"
    return app.response_class(
        inhalt,
        mimetype="application/json",
        headers={
            "Content-Disposition": f'attachment; filename="{sicherungs_dateiname()}"',
            "Cache-Control": "no-store",
        },
    )


@app.route("/sicherung-einspielen", methods=["POST"])
def sicherung_einspielen():
    """Spielt eine hochgeladene Sicherungsdatei ein.

    Der Weg ueber den Datei-Dialog des Browsers ist Absicht: so laesst sich
    eine Sicherung von ueberall holen - Downloads, USB-Stick, Netzlaufwerk -,
    ohne dass das Programm Suchpfade fest verdrahtet.
    """
    datei = request.files.get("datei")
    if datei is None or not datei.filename:
        return redirect(url_for("einstellungen_seite", fehler="Keine Datei ausgewählt."))

    try:
        bericht = spiele_sicherung_ein(
            datei.read(),
            bekannte_anbieter=[a["schluessel"] for a in lade_anbieter()],
            version=_version(),
        )
    except SicherungsFehler as fehler:
        return redirect(url_for("einstellungen_seite", fehler=str(fehler)))
    except OSError as fehler:
        logging.getLogger("webapp").exception("Sicherung konnte nicht eingespielt werden")
        return redirect(url_for("einstellungen_seite", fehler=f"Die Einstellungen ließen sich nicht schreiben: {fehler}"))

    meldung = f"{bericht['merkliste']} gemerkte Titel, {bericht['ausgeblendet']} ausgeblendet"
    if bericht["schluessel_uebernommen"]:
        meldung += ", TMDB-Schlüssel übernommen"
    if bericht["erstellt_am"]:
        meldung += f" (Sicherung vom {bericht['erstellt_am'][:10]})"
    if bericht["notizen"]:
        meldung += " – " + ", ".join(bericht["notizen"])
    if bericht["sicherheitskopie"]:
        meldung += f". Der bisherige Stand liegt als {bericht['sicherheitskopie']} im Ordner config."

    logging.getLogger("webapp").info("Sicherung eingespielt: %s", meldung)
    _scan_im_hintergrund_starten()
    return redirect(url_for("einstellungen_seite", eingespielt=meldung))


@app.errorhandler(413)
def _datei_zu_gross(_fehler):
    """Ohne diesen Handler bekaeme der Nutzer Flasks nackte Fehlerseite zu
    sehen und muesste selbst zurueckfinden."""
    return redirect(url_for("einstellungen_seite", fehler="Die Datei ist zu groß für eine Sicherung (über 5 MB)."))


@app.route("/titel-suche")
def titel_suche():
    """Fuer die Merkliste in den Einstellungen: Live-Suche per TMDB waehrend
    des Tippens (siehe webapp/static/einstellungen.js)."""
    suchtext = request.args.get("q", "").strip()
    api_key = lade_api_schluessel()
    if not suchtext or not api_key:
        return jsonify([])
    try:
        treffer = suche_titel(neue_session(), api_key, suchtext)
    except TmdbFehler:
        return jsonify([])
    return jsonify(
        [
            {
                "tmdb_id": t.tmdb_id,
                "medientyp": t.medientyp,
                "titel": t.titel,
                "jahr": (t.erscheinungsdatum or "")[:4],
                "poster_url": _poster_url(t.poster_pfad),
            }
            for t in treffer[:10]
        ]
    )


@app.route("/suche")
def suche():
    """Titelsuche mit Verfuegbarkeit: bei welchem Anbieter laeuft ein Film oder
    eine Serie in Deutschland. Anders als die Uebersicht ist das unabhaengig von
    der Anbieterauswahl in den Einstellungen - gesucht wird bei allen."""
    suchtext = request.args.get("q", "").strip()
    api_key = lade_api_schluessel()
    treffer: list[dict] = []
    fehler = None
    if suchtext and not api_key:
        fehler = "Ohne TMDB-Schlüssel ist keine Suche möglich. Er wird in den Einstellungen eingetragen."
    elif suchtext:
        try:
            roh = suche_verfuegbarkeit(neue_session(), api_key, suchtext)
        except TmdbFehler as exc:
            roh = []
            fehler = f"Die Suche bei TMDB ist fehlgeschlagen: {exc}"
        # Eigene Anbieter bekommen ihre Farbe aus der Uebersicht, alle anderen
        # (Maxdome, Videoload, Google Play ...) bleiben grau.
        farben = {a["tmdb_name"]: a["farbe"] for a in lade_anbieter() if a.get("tmdb_name")}
        gemerkt = {(m["tmdb_id"], m["medientyp"]) for m in lade_einstellungen().get("merkliste", [])}
        for eintrag in roh:
            titel = eintrag["titel"]
            bezug = eintrag["bezug"]
            if bezug is not None:
                for gruppe in bezug:
                    gruppe["anbieter"] = [
                        {"name": name, "farbe": farben.get(name, "#6b7280")} for name in gruppe["anbieter"]
                    ]
            treffer.append(
                {
                    "titel": titel.titel,
                    "jahr": (titel.erscheinungsdatum or "")[:4],
                    "art": "Film" if titel.medientyp == "film" else "Serie",
                    "tmdb_id": titel.tmdb_id,
                    "medientyp": titel.medientyp,
                    "gemerkt": (titel.tmdb_id, titel.medientyp) in gemerkt,
                    "poster_url": _poster_url(titel.poster_pfad),
                    "trailer_url": _trailer_url(titel.titel),
                    "bezug": bezug,
                }
            )
    return render_template("suche.html", suchtext=suchtext, treffer=treffer, fehler=fehler)


@app.route("/details/<medientyp>/<int:tmdb_id>")
def details(medientyp, tmdb_id):
    """Detailansicht zu einem einzelnen Titel - wie die Suche live von TMDB
    geholt, nichts davon landet in der Datenbank (siehe hole_details)."""
    if medientyp not in ("film", "serie"):
        return redirect(url_for("index"))
    api_key = lade_api_schluessel()
    daten = None
    fehler = None
    if not api_key:
        fehler = "Ohne TMDB-Schlüssel sind keine Details möglich. Er wird in den Einstellungen eingetragen."
    else:
        try:
            daten = hole_details(neue_session(), api_key, medientyp, tmdb_id)
            daten["poster_url"] = _poster_url(daten.get("poster_pfad"))
            daten["trailer_url"] = _trailer_url(daten["titel"] or "")
            daten["tv_programm_url"] = _tv_programm_url(daten["titel"] or "")
        except TmdbFehler as exc:
            fehler = f"Die Details ließen sich gerade nicht abrufen: {exc}"
    # Der Zurueck-Knopf soll auch nach Merken/Entmerken auf dieser Seite noch
    # zur Uebersicht bzw. Suche fuehren - ein Formular-Ruecksprung hierher
    # macht die Detailseite selbst zum Referer. Deshalb reist das urspruengliche
    # Ziel als ?zurueck= mit und hat Vorrang.
    zurueck = _lokales_ziel(request.args.get("zurueck")) or _lokales_ziel(request.referrer)
    if not zurueck or zurueck.startswith("/details/"):
        zurueck = url_for("index")
    einstellungen = lade_einstellungen()
    gemerkt = any(
        e["tmdb_id"] == tmdb_id and e["medientyp"] == medientyp for e in einstellungen.get("merkliste", [])
    )
    ausgeblendet = any(
        e["tmdb_id"] == tmdb_id and e["medientyp"] == medientyp for e in einstellungen.get("ausgeblendet", [])
    )
    return render_template(
        "details.html",
        daten=daten,
        fehler=fehler,
        zurueck=zurueck,
        medientyp=medientyp,
        tmdb_id=tmdb_id,
        gemerkt=gemerkt,
        ausgeblendet=ausgeblendet,
        eigener_termin=_eigener_termin(einstellungen, tmdb_id, medientyp) if gemerkt else None,
        termin_anbieter=list(_termin_anbieter_karte(_anbieter_karte()).values()),
        heute=date.today(),
        hier=url_for("details", medientyp=medientyp, tmdb_id=tmdb_id, zurueck=zurueck),
    )


@app.route("/merken", methods=["POST"])
def merken():
    """Setzt einen Titel auf die Merkliste - per Knopf in der Suche (mit 'q',
    dann geht es dorthin zurueck) oder an einer Karte der Uebersicht (ohne 'q',
    dann zurueck zur Startseite). Das Gegenstueck zur Live-Suche in den
    Einstellungen, ohne den Umweg dorthin."""
    try:
        tmdb_id = int(request.form["tmdb_id"])
    except (KeyError, ValueError):
        return redirect(url_for("index"))
    medientyp = request.form.get("medientyp")
    suchtext = request.form.get("q", "")
    zurueck = (
        _lokales_ziel(request.form.get("weiter"))
        or (url_for("suche", q=suchtext) if suchtext else url_for("index"))
    )
    if medientyp not in ("film", "serie"):
        return redirect(zurueck)
    daten = lade_einstellungen()
    merkliste = daten.setdefault("merkliste", [])
    if not any(e["tmdb_id"] == tmdb_id and e["medientyp"] == medientyp for e in merkliste):
        merkliste.append({"tmdb_id": tmdb_id, "medientyp": medientyp, "titel": request.form.get("titel", "")})
        speichere_einstellungen(daten)
        # Der Termin des neuen Titels wird erst beim Scan abgefragt; ohne ihn
        # stuende er auf der Startseite zunaechst als "Noch kein Termin bekannt".
        _scan_im_hintergrund_starten()
    return redirect(zurueck)


@app.route("/entmerken", methods=["POST"])
def entmerken():
    """Nimmt einen Titel von der Merkliste - in der Suche und direkt an der
    Karte in der Merkliste. Mit 'q' geht es zurueck zur Suche, sonst zur
    Startseite. Der zugehoerige Termin in der Datenbank bleibt liegen und wird
    nicht mehr angezeigt, denn die Merkliste richtet sich nach den
    Einstellungen."""
    try:
        tmdb_id = int(request.form["tmdb_id"])
    except (KeyError, ValueError):
        return redirect(url_for("index"))
    medientyp = request.form.get("medientyp")
    daten = lade_einstellungen()
    behalten = [
        e for e in daten.get("merkliste", []) if not (e["tmdb_id"] == tmdb_id and e["medientyp"] == medientyp)
    ]
    if len(behalten) != len(daten.get("merkliste", [])):
        daten["merkliste"] = behalten
        # Ein eigener Termin haengt am gemerkten Titel - ohne ihn waere er
        # unsichtbar und liesse sich nirgends mehr entfernen.
        daten["eigene_termine"] = _termine_der_merkliste(daten)
        speichere_einstellungen(daten)
    suchtext = request.form.get("q")
    weiter = _lokales_ziel(request.form.get("weiter"))
    return redirect(weiter or (url_for("suche", q=suchtext) if suchtext else url_for("index")))


def _termine_der_merkliste(daten: dict) -> list[dict]:
    """Die eigenen Termine, deren Titel noch auf der Merkliste steht."""
    gemerkt = {(m["tmdb_id"], m["medientyp"]) for m in daten.get("merkliste", [])}
    return [t for t in daten.get("eigene_termine", []) if (t["tmdb_id"], t["medientyp"]) in gemerkt]


@app.route("/eigener-termin", methods=["POST"])
def eigener_termin_setzen():
    """Traegt fuer einen gemerkten Titel einen Termin von Hand ein (Formular
    auf der Detailseite) - fuer Starts, die TMDB nicht kennt, etwa wenn ein
    Film ins Abo eines Anbieters kommt. Ein schon vorhandener Termin desselben
    Titels wird ersetzt. Nur fuer gemerkte Titel: dort wird er angezeigt und
    dort laesst er sich auch wieder entfernen."""
    weiter = _lokales_ziel(request.form.get("weiter")) or url_for("index")
    try:
        tmdb_id = int(request.form["tmdb_id"])
        datum = datetime.strptime(request.form.get("datum", ""), "%Y-%m-%d").date().isoformat()
    except (KeyError, ValueError):
        return redirect(weiter)
    medientyp = request.form.get("medientyp")
    anbieter = request.form.get("anbieter", "")
    if anbieter not in _termin_anbieter_karte(_anbieter_karte()):
        return redirect(weiter)
    daten = lade_einstellungen()
    if not any(m["tmdb_id"] == tmdb_id and m["medientyp"] == medientyp for m in daten.get("merkliste", [])):
        return redirect(weiter)
    termine = [
        t for t in daten.get("eigene_termine", []) if not (t["tmdb_id"] == tmdb_id and t["medientyp"] == medientyp)
    ]
    termine.append({"tmdb_id": tmdb_id, "medientyp": medientyp, "datum": datum, "anbieter": anbieter})
    daten["eigene_termine"] = termine
    speichere_einstellungen(daten)
    return redirect(weiter)


@app.route("/eigener-termin/entfernen", methods=["POST"])
def eigener_termin_entfernen():
    """Gegenstueck zu /eigener-termin - danach gilt wieder, was TMDB weiss.
    Idempotent: ohne Termin passiert einfach nichts."""
    weiter = _lokales_ziel(request.form.get("weiter")) or url_for("index")
    try:
        tmdb_id = int(request.form["tmdb_id"])
    except (KeyError, ValueError):
        return redirect(weiter)
    medientyp = request.form.get("medientyp")
    daten = lade_einstellungen()
    termine = daten.get("eigene_termine", [])
    behalten = [t for t in termine if not (t["tmdb_id"] == tmdb_id and t["medientyp"] == medientyp)]
    if len(behalten) != len(termine):
        daten["eigene_termine"] = behalten
        speichere_einstellungen(daten)
    return redirect(weiter)


@app.route("/ausblenden", methods=["POST"])
def ausblenden():
    """Blendet einen einzelnen Titel direkt aus der Uebersicht aus (Knopf an
    jeder Karte und auf der Detailseite) - ohne Umweg ueber die
    Einstellungsseite. Danach geht es immer zur Startseite, auch von der
    Detailseite aus: dort waere der Titel ja gerade verschwunden."""
    try:
        tmdb_id = int(request.form["tmdb_id"])
    except (KeyError, ValueError):
        return redirect(url_for("index"))
    medientyp = request.form.get("medientyp")
    if medientyp not in ("film", "serie"):
        return redirect(url_for("index"))
    daten = lade_einstellungen()
    eintrag = {"tmdb_id": tmdb_id, "medientyp": medientyp, "titel": request.form.get("titel", "")}
    if not any(e["tmdb_id"] == eintrag["tmdb_id"] and e["medientyp"] == eintrag["medientyp"] for e in daten.get("ausgeblendet", [])):
        daten.setdefault("ausgeblendet", []).append(eintrag)
        speichere_einstellungen(daten)
    # Die Startseite zeigt daraufhin oben "X ausgeblendet - Rueckgaengig".
    return redirect(url_for("index", ausgeblendet=f"{medientyp}-{tmdb_id}"))


@app.route("/einblenden", methods=["POST"])
def einblenden():
    """Gegenstueck zu /ausblenden (Rueckgaengig-Leiste auf der Startseite,
    Detailseite eines ausgeblendeten Titels) - ohne Umweg ueber die
    Einstellungen. Idempotent: ein schon sichtbarer Titel bleibt einfach
    sichtbar."""
    weiter = _lokales_ziel(request.form.get("weiter")) or url_for("index")
    try:
        tmdb_id = int(request.form["tmdb_id"])
    except (KeyError, ValueError):
        return redirect(weiter)
    medientyp = request.form.get("medientyp")
    daten = lade_einstellungen()
    behalten = [
        e for e in daten.get("ausgeblendet", []) if not (e["tmdb_id"] == tmdb_id and e["medientyp"] == medientyp)
    ]
    if len(behalten) != len(daten.get("ausgeblendet", [])):
        daten["ausgeblendet"] = behalten
        speichere_einstellungen(daten)
    return redirect(weiter)


def _sitzung_cutoff_setzen() -> None:
    """Liest den Besuchs-Stand von VOR diesem Start in _neu_seit ein (fuer die
    "Neu"-Markierung dieser Sitzung) und schreibt sofort den heutigen Tag als
    neuen Stand fest - jeder App-Start zaehlt als Besuch, unabhaengig davon,
    ob der Nutzer die Seite danach ueberhaupt oeffnet."""
    global _neu_seit
    einstellungen = lade_einstellungen()
    _neu_seit = einstellungen.get("letzter_besuch_am")
    einstellungen["letzter_besuch_am"] = date.today().isoformat()
    speichere_einstellungen(einstellungen)


if __name__ == "__main__":
    _logging_einrichten()
    logging.getLogger("webapp").info("Streaming-Info Version %s startet", _version())
    init_db(DB_PFAD)
    _sitzung_cutoff_setzen()
    _scan_im_hintergrund_starten()
    app.run(host="0.0.0.0", port=5100, debug=False, use_reloader=False)
