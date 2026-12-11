"""Anbindung an die TMDB-API (https://developer.themoviedb.org/).

Dieses Tool zeigt ausschliesslich ANGEKUENDIGTE Starts in der Zukunft, nicht
den laufenden Katalog. Was TMDB dafuer wirklich hergibt - per Stichprobe
geprueft, bevor hier etwas gebaut wurde:

* Kommende Serien und Staffelstarts je Anbieter: ueber die TV-Netzwerke
  (discover/tv mit with_networks). Der sonst naheliegende Anbieterfilter
  with_watch_providers taugt dafuer NICHT - er kennt nur, was bereits
  abrufbar ist, und eine Serie, die erst naechsten Monat startet, steht dort
  noch nicht drin.
* Deutsche Kinostarts: echte Termine ueber with_release_type=2|3 + region=DE.
* Digitale Filmstarts (VOD): with_release_type=4 + region=DE liefert das
  Datum. Die PLATTFORM liefert TMDB dazu nicht - fuer acht kommende Titel
  stichprobenartig geprueft, die Anbieterangabe war durchgehend leer. Solche
  Filme laufen deshalb unter dem Sammel-Schluessel "digital" statt unter
  einem Dienst, der nur geraten waere.
"""
from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor
from datetime import date

import requests

from scraper.base import StartEintrag, TitelEintrag, TmdbFehler, get_json

logger = logging.getLogger("tmdb")

# TMDB-interne release_type-Werte: 1=Premiere, 2=Limitiert, 3=Kino, 4=Digital,
# 5=Physisch, 6=TV. 2|3 deckt normale und limitierte Kinostarts ab.
KINOSTART_RELEASE_TYPES = "2|3"
DIGITAL_RELEASE_TYPE = 4

MAX_SEITEN_KINO = 25  # 25 x 20 = 500 Titel, nach Popularitaet sortiert
MAX_SEITEN_DIGITAL = 15
MAX_SEITEN_SERIEN = 10
# Staffelstarts kosten eine Detailabfrage pro Kandidat, deshalb ein Deckel.
# 150 statt 120 seit v1.9.0: das Fenster reicht jetzt zwei Wochen zurueck.
MAX_STAFFEL_KANDIDATEN = 150

# --- Rauschfilter --------------------------------------------------------
# Frueher stand hier vote_count>=5. Fuer eine Vorschau ist das untauglich, und
# zwar systematisch: angekuendigte Titel haben noch keine Bewertungen. Gemessen
# an einem 4-Wochen-Fenster kamen ganze 2 Kinostarts ueber diese Schwelle -
# durchgefallen waeren ausgerechnet "Street Fighter", "Clayface" oder "Verity",
# also genau das, was man sehen will. Brauchbar ist stattdessen popularity, das
# TMDB auch fuer Unveroeffentlichtes fuehrt (Seitenaufrufe, Merklisten).
#
# Schwellen an echten Daten abgelesen (8-Wochen-Fenster, 160 Kinostarts):
# >=20 nur 4 Titel (zu streng), >=10 noch 15, >=5 schon 63 samt vieler
# Titel ohne deutschen Bezug (Bollywood-, China-, Thailand-Starts, die TMDB
# unter region=DE fuehrt). 8 trifft die Mitte: die grossen Starts bleiben,
# der lange Schwanz faellt weg.
MIN_POPULARITAET_KINO = 8.0
# Serien liegen auf einer deutlich niedrigeren Skala als Filme - dort trennt
# 2.0 die erkennbaren Produktionen (Carrie, East of Eden, Die Falle,
# Cyberpunk: Edgerunners 2) von Nischenware einzelner Laendermaerkte.
MIN_POPULARITAET_SERIE = 2.0
MIN_POPULARITAET_DIGITAL = 3.0

# --- Neu im Abo -----------------------------------------------------------
# Wann ein Film ins Abo eines Anbieters wandert (z.B. "Michael" am 06.11.2026
# zu WOW), kuendigt TMDB fuer Deutschland nicht an - geprueft: unter DE stehen
# nur Kino-, Kauf-/Leih- und Blu-ray-Termin, das Pay-TV-Fenster fehlt (fuer die
# USA ist es eingetragen). Auch JustWatchs "Demnaechst"-Seite fuehrt dafuer
# nichts. Erkennbar ist es erst, wenn der Film im Abo-Katalog liegt - deshalb
# wird dieser je Anbieter abgefragt und mit dem Vorlauf verglichen.
# Nur Filme der letzten 18 Monate: Abo-Fenster folgen dem Kinostart meist
# nach 6-12 Monaten, und der Katalog bleibt so klein genug, um ihn VOLLSTAENDIG
# zu lesen (31.10.2026: Netflix 630, Prime 328, Disney 145, WOW 88 Titel) -
# ein abgeschnittener Katalog wuerde beim naechsten Lauf falsche "Neu"-Treffer
# liefern.
ABO_RUECKBLICK_MONATE = 18
MAX_SEITEN_ABO = 40
# Gilt erst bei der Anzeige, nicht beim Einlesen: sonst wuerde ein Titel, dessen
# Popularitaet um die Schwelle pendelt, beim Ueberschreiten als "neu" gelten.
MIN_POPULARITAET_ABO = 3.0


def hole_genres(session: requests.Session, api_key: str) -> dict[int, str]:
    """Liefert eine gemeinsame Genre-Zuordnung (id -> Name) ueber Filme und Serien hinweg."""
    genres: dict[int, str] = {}
    for pfad in ("/genre/movie/list", "/genre/tv/list"):
        daten = get_json(session, pfad, api_key)
        for genre in daten.get("genres", []):
            genres[genre["id"]] = genre["name"]
    return genres


def _zu_titel_eintrag(rohdaten: dict, medientyp: str) -> TitelEintrag:
    return TitelEintrag(
        tmdb_id=rohdaten["id"],
        medientyp=medientyp,
        titel=rohdaten.get("title") or rohdaten.get("name") or "(ohne Titel)",
        overview=rohdaten.get("overview") or None,
        poster_pfad=rohdaten.get("poster_path"),
        erscheinungsdatum=rohdaten.get("release_date") or rohdaten.get("first_air_date") or None,
        genre_ids=rohdaten.get("genre_ids", []),
        originalsprache=rohdaten.get("original_language") or None,
        popularitaet=rohdaten.get("popularity"),
        backdrop_pfad=rohdaten.get("backdrop_path") or None,
    )


def _ist_relevant(rohdaten: dict, min_popularitaet: float) -> bool:
    """Rauschfilter fuer Angekuendigtes: genug Popularitaet und ein Poster.

    Das Poster ist die zweite Huerde, weil TMDB-Eintraege ganz ohne
    Bildmaterial in aller Regel Platzhalter oder Datenmuell sind - und die
    Kachel in der Uebersicht waere ohnehin leer. Zu den Schwellen siehe oben.
    """
    if not rohdaten.get("poster_path"):
        return False
    return (rohdaten.get("popularity") or 0) >= min_popularitaet


def suche_titel(session: requests.Session, api_key: str, suchtext: str) -> list[TitelEintrag]:
    """Volltextsuche fuer die Merkliste in den Einstellungen (TMDB /search/multi,
    auf Filme und Serien eingeschraenkt)."""
    daten = get_json(session, "/search/multi", api_key, query=suchtext, include_adult="false")
    ergebnisse = []
    for rohdaten in daten.get("results", []):
        if rohdaten.get("media_type") == "movie":
            ergebnisse.append(_zu_titel_eintrag(rohdaten, "film"))
        elif rohdaten.get("media_type") == "tv":
            ergebnisse.append(_zu_titel_eintrag(rohdaten, "serie"))
    return ergebnisse


# Reihenfolge und Beschriftung der Bezugsarten, wie TMDB sie unter
# watch/providers fuehrt (die Daten stammen von JustWatch).
BEZUGSARTEN = (
    ("flatrate", "Im Abo"),
    ("free", "Kostenlos"),
    ("ads", "Gratis mit Werbung"),
    ("rent", "Leihen"),
    ("buy", "Kaufen"),
)
MAX_SUCHTREFFER = 8


def hole_anbieter_fuer_titel(
    session: requests.Session, api_key: str, medientyp: str, tmdb_id: int
) -> list[dict] | None:
    """Bei welchem Anbieter (DE) ein einzelner Titel gerade abrufbar ist.

    None bedeutet "Abruf fehlgeschlagen" - bewusst unterschieden von einer
    leeren Liste ("TMDB kennt fuer DE keinen Anbieter"), sonst wuerde ein
    Netzwerkhaenger wie "nirgends verfuegbar" aussehen.
    """
    pfad = f"/{'movie' if medientyp == 'film' else 'tv'}/{tmdb_id}/watch/providers"
    try:
        de = get_json(session, pfad, api_key).get("results", {}).get("DE", {})
    except TmdbFehler as exc:
        logger.warning("Anbieterabfrage fuer %s/%s fehlgeschlagen: %s", medientyp, tmdb_id, exc)
        return None
    bezug = []
    for schluessel, beschriftung in BEZUGSARTEN:
        namen = sorted({a["provider_name"] for a in de.get(schluessel, [])})
        if namen:
            bezug.append({"art": schluessel, "beschriftung": beschriftung, "anbieter": namen})
    return bezug


def suche_verfuegbarkeit(session: requests.Session, api_key: str, suchtext: str) -> list[dict]:
    """Sucht einen Film oder eine Serie und liefert je Treffer, wo er in
    Deutschland abrufbar ist - bei JEDEM Anbieter, den TMDB kennt, nicht nur bei
    den sieben aus den Einstellungen.

    Das ist die Gegenrichtung zum Rest des Tools: dort ist der Anbieter der
    Ausgangspunkt ("was kommt bei Netflix"), hier der Titel ("wo laeuft X").
    TMDB liefert dafuer pro Titel einen eigenen Abruf, deshalb parallel.
    """
    treffer = suche_titel(session, api_key, suchtext)[:MAX_SUCHTREFFER]
    if not treffer:
        return []

    def _einzeln(titel: TitelEintrag) -> dict:
        return {"titel": titel, "bezug": hole_anbieter_fuer_titel(session, api_key, titel.medientyp, titel.tmdb_id)}

    with ThreadPoolExecutor(max_workers=len(treffer)) as pool:
        return list(pool.map(_einzeln, treffer))


def hole_verfuegbarkeit_mehrere(
    session: requests.Session, api_key: str, eintraege: list[dict]
) -> dict[tuple[int, str], list[dict] | None]:
    """Wie hole_anbieter_fuer_titel, aber fuer mehrere Titel parallel - fuer
    die Merkliste, wenn gleichzeitig mehrere gemerkte Titel schon gestartet
    sind. 'eintraege' braucht nur tmdb_id und medientyp je Dict."""
    if not eintraege:
        return {}

    def _einzeln(eintrag: dict) -> tuple[tuple[int, str], list[dict] | None]:
        schluessel = (eintrag["tmdb_id"], eintrag["medientyp"])
        return schluessel, hole_anbieter_fuer_titel(session, api_key, eintrag["medientyp"], eintrag["tmdb_id"])

    # Gedeckelt: seit v1.9.0 kommen hier auch alle gestarteten Kino- und
    # Digitalfilme der letzten zwei Wochen durch, das sind schnell 50 Titel.
    with ThreadPoolExecutor(max_workers=min(len(eintraege), 10)) as pool:
        return dict(pool.map(_einzeln, eintraege))


MAX_DARSTELLER = 8


def hole_details(session: requests.Session, api_key: str, medientyp: str, tmdb_id: int) -> dict:
    """Detailangaben fuer die Detailansicht - frisch von TMDB geholt, nichts
    davon wird in der Datenbank gespeichert (anders als die Basisangaben aus
    dem regulaeren Scan): Darsteller, FSK und Laufzeit werden sonst nirgends
    gebraucht, ein staendiges Mitfuehren waere unnoetiger Aufwand."""
    ist_film = medientyp == "film"
    pfad = f"/{'movie' if ist_film else 'tv'}/{tmdb_id}"
    anhang = "credits,release_dates" if ist_film else "credits,content_ratings"
    daten = get_json(session, pfad, api_key, append_to_response=anhang)

    cast = [
        {"name": c["name"], "rolle": c.get("character", "")}
        for c in daten.get("credits", {}).get("cast", [])[:MAX_DARSTELLER]
    ]

    fsk = None
    if ist_film:
        laufzeit = daten.get("runtime")
        for eintrag in daten.get("release_dates", {}).get("results", []):
            if eintrag.get("iso_3166_1") != "DE":
                continue
            for freigabe in eintrag.get("release_dates", []):
                if freigabe.get("certification"):
                    fsk = freigabe["certification"]
                    break
    else:
        zeiten = daten.get("episode_run_time") or []
        laufzeit = zeiten[0] if zeiten else None
        for eintrag in daten.get("content_ratings", {}).get("results", []):
            if eintrag.get("iso_3166_1") == "DE" and eintrag.get("rating"):
                fsk = eintrag["rating"]
                break

    return {
        "titel": daten.get("title") if ist_film else daten.get("name"),
        "overview": daten.get("overview") or None,
        "poster_pfad": daten.get("poster_path"),
        "laufzeit": laufzeit,
        "fsk": fsk,
        "genres": [g["name"] for g in daten.get("genres", [])],
        "cast": cast,
    }


def _blaettere(session, api_key: str, pfad: str, max_seiten: int, **params):
    """Laeuft die Seiten einer Discover-Abfrage ab und liefert die Rohtreffer."""
    seite = 1
    gesamtseiten = 1
    while seite <= gesamtseiten and seite <= max_seiten:
        try:
            daten = get_json(session, pfad, api_key, page=seite, **params)
        except TmdbFehler as exc:
            logger.error("Abruf %s Seite %d fehlgeschlagen: %s", pfad, seite, exc)
            return
        for rohdaten in daten.get("results", []):
            yield rohdaten
        gesamtseiten = min(daten.get("total_pages", 1), max_seiten)
        seite += 1


def hole_kinostarts(session: requests.Session, api_key: str, ab: date, bis: date) -> list[TitelEintrag]:
    """Deutsche Kinostarts im Zeitraum [ab, bis].

    Mit vote_count-Mindestfilter: TMDB meldet fuer die Region DE mehrere
    Tausend "Kinostarts" pro Monat, ganz ueberwiegend Ein-Kino-/Festival-/
    Nischentitel. Per Stichprobe geprueft (2-Monats-Fenster, 4113 Roh-Treffer):
    vote_count>=1 half kaum (229 Treffer voller Nischentitel), vote_count>=5
    druecke auf 37 plausible, erkennbare Titel. Bei weit im Voraus
    angekuendigten Filmen ist die Schwelle allerdings hart - sie haben noch
    keine Stimmen -, deshalb zaehlt hier zusaetzlich ein vorhandenes Poster
    als Beleg dafuer, dass es den Film wirklich gibt.
    """
    ergebnisse: list[TitelEintrag] = []
    for rohdaten in _blaettere(
        session, api_key, "/discover/movie", MAX_SEITEN_KINO,
        region="DE",
        with_release_type=KINOSTART_RELEASE_TYPES,
        sort_by="popularity.desc",
        include_adult="false",
        **{"primary_release_date.gte": ab.isoformat(), "primary_release_date.lte": bis.isoformat()},
    ):
        if not _ist_relevant(rohdaten, MIN_POPULARITAET_KINO):
            continue
        eintrag = _zu_titel_eintrag(rohdaten, "film")
        eintrag.kinostart_de = rohdaten.get("release_date")
        ergebnisse.append(eintrag)
    return ergebnisse


def hole_digital_starts(
    session: requests.Session, api_key: str, ab: date, bis: date
) -> list[tuple[TitelEintrag, StartEintrag]]:
    """Filme mit angekuendigtem digitalen Start (VOD) in der Region DE.

    Ohne Plattformangabe - siehe Modulkopf. Deshalb bekommt jeder Treffer den
    Sammel-Anbieter "digital".
    """
    ergebnisse: list[tuple[TitelEintrag, StartEintrag]] = []
    for rohdaten in _blaettere(
        session, api_key, "/discover/movie", MAX_SEITEN_DIGITAL,
        region="DE",
        with_release_type=DIGITAL_RELEASE_TYPE,
        sort_by="primary_release_date.asc",
        include_adult="false",
        **{"release_date.gte": ab.isoformat(), "release_date.lte": bis.isoformat()},
    ):
        if not _ist_relevant(rohdaten, MIN_POPULARITAET_DIGITAL):
            continue
        datum = rohdaten.get("release_date")
        if not datum:
            continue
        titel = _zu_titel_eintrag(rohdaten, "film")
        start = StartEintrag(
            tmdb_id=titel.tmdb_id,
            medientyp="film",
            anbieter="digital",
            startdatum=datum,
            art="digital",
        )
        ergebnisse.append((titel, start))
    return ergebnisse


def hole_abo_filme(
    session: requests.Session, api_key: str, provider_id: int, ab_erscheinung: date
) -> list[TitelEintrag]:
    """Alle Filme ab 'ab_erscheinung', die beim Anbieter gerade im Abo
    (flatrate) liegen - fuer den Abgleich "Neu im Abo".

    Anders als _blaettere bricht hier ein Seitenfehler den ganzen Abruf ab
    (TmdbFehler): ein nur halb gelesener Katalog darf nicht als vollstaendig
    gelten, sonst kaemen die fehlenden Titel beim naechsten Lauf als "neu".
    """
    ergebnisse: list[TitelEintrag] = []
    seite, gesamtseiten = 1, 1
    while seite <= gesamtseiten:
        daten = get_json(
            session, "/discover/movie", api_key,
            page=seite,
            watch_region="DE",
            with_watch_providers=provider_id,
            with_watch_monetization_types="flatrate",
            sort_by="popularity.desc",
            include_adult="false",
            **{"primary_release_date.gte": ab_erscheinung.isoformat()},
        )
        ergebnisse.extend(_zu_titel_eintrag(r, "film") for r in daten.get("results", []))
        gesamtseiten = daten.get("total_pages", 1)
        if gesamtseiten > MAX_SEITEN_ABO:
            raise TmdbFehler(
                f"Abo-Katalog von Anbieter {provider_id} hat {gesamtseiten} Seiten, mehr als {MAX_SEITEN_ABO} - "
                "unvollstaendig waere er fuer den Abgleich unbrauchbar"
            )
        seite += 1
    return ergebnisse


def hole_merkliste_termine(
    session: requests.Session, api_key: str, merkliste: list[dict], ab: date
) -> list[tuple[TitelEintrag, StartEintrag | None]]:
    """Fragt fuer jeden gemerkten Titel gezielt nach, ob ein Start ansteht.

    Das ist bewusst ein eigener Weg und nicht Teil der Anbieter-Abfragen: Ein
    gemerkter Titel soll auch dann auftauchen, wenn er zu unbekannt fuer den
    Popularitaetsfilter ist, bei einem abgewaehlten Anbieter laeuft oder erst
    weit nach dem Vorschau-Zeitraum startet. Wer einen Titel merkt, will ihn
    sehen - nicht erklaert bekommen, warum er herausgefiltert wurde.

    Der zweite Rueckgabewert ist None, wenn TMDB (noch) keinen Termin kennt.
    Das ist der haeufige Fall und keine Stoerung: fuer viele bekannte Serien
    steht schlicht noch kein Datum fest. Die Oberflaeche sagt das dann auch so,
    statt den Titel wortlos wegzulassen.
    """
    ergebnisse: list[tuple[TitelEintrag, StartEintrag | None]] = []
    for eintrag in merkliste:
        tmdb_id = eintrag.get("tmdb_id")
        medientyp = eintrag.get("medientyp")
        if not tmdb_id or medientyp not in ("film", "serie"):
            continue
        try:
            if medientyp == "serie":
                detail = get_json(session, f"/tv/{tmdb_id}", api_key)
            else:
                detail = get_json(session, f"/movie/{tmdb_id}", api_key, append_to_response="release_dates")
        except TmdbFehler as exc:
            logger.error("Merkliste: Abruf fuer %s (%s) fehlgeschlagen: %s", tmdb_id, medientyp, exc)
            continue

        titel = _zu_titel_eintrag(detail, medientyp)
        # /tv/{id} und /movie/{id} liefern genres als Objekte statt genre_ids.
        titel.genre_ids = [g["id"] for g in detail.get("genres", []) if "id" in g]

        start: StartEintrag | None = None
        if medientyp == "serie":
            naechste = detail.get("next_episode_to_air") or {}
            datum = naechste.get("air_date")
            if datum and datum >= ab.isoformat():
                staffel = naechste.get("season_number")
                start = StartEintrag(
                    tmdb_id=titel.tmdb_id,
                    medientyp="serie",
                    anbieter="merkliste",
                    startdatum=datum,
                    art="merkliste",
                    # Nur eine erste Folge ist wirklich ein Staffelstart; laeuft
                    # die Staffel schon, ist es die naechste Folge.
                    staffel=staffel if naechste.get("episode_number") == 1 else None,
                )
        else:
            # Ist der Film schon erschienen, gilt der letzte vergangene Termin:
            # Mit einem Datum in der Vergangenheit zeigt die Startseite
            # "gestartet" samt Anbietern. Ohne ihn fiele ein gestern
            # erschienener Film auf "Noch kein Termin bekannt" zurueck.
            datum = _fruehester_filmtermin(detail, ab) or _letzter_filmtermin(detail, ab)
            if datum:
                start = StartEintrag(
                    tmdb_id=titel.tmdb_id,
                    medientyp="film",
                    anbieter="merkliste",
                    startdatum=datum,
                    art="merkliste",
                )
        ergebnisse.append((titel, start))
    return ergebnisse


def _letzter_filmtermin(detail: dict, ab: date) -> str | None:
    """Gegenstueck zu _fruehester_filmtermin fuer bereits erschienene Filme:
    der juengste deutsche Kino- oder Digitaltermin vor 'ab', ersatzweise das
    allgemeine Erscheinungsdatum."""
    kandidaten: list[str] = []
    for land in (detail.get("release_dates") or {}).get("results", []):
        if land.get("iso_3166_1") != "DE":
            continue
        for rd in land.get("release_dates", []):
            if rd.get("type") in (2, 3, DIGITAL_RELEASE_TYPE):
                datum = (rd.get("release_date") or "")[:10]
                if datum and datum < ab.isoformat():
                    kandidaten.append(datum)
    allgemein = detail.get("release_date")
    if not kandidaten and allgemein and allgemein < ab.isoformat():
        kandidaten.append(allgemein)
    return max(kandidaten) if kandidaten else None


def _fruehester_filmtermin(detail: dict, ab: date) -> str | None:
    """Fruehester noch bevorstehender deutscher Kino- oder Digitaltermin eines
    Films. Faellt auf das allgemeine Erscheinungsdatum zurueck, wenn TMDB fuer
    Deutschland nichts Passendes fuehrt."""
    kandidaten: list[str] = []
    for land in (detail.get("release_dates") or {}).get("results", []):
        if land.get("iso_3166_1") != "DE":
            continue
        for rd in land.get("release_dates", []):
            if rd.get("type") in (2, 3, DIGITAL_RELEASE_TYPE):
                datum = (rd.get("release_date") or "")[:10]
                if datum >= ab.isoformat():
                    kandidaten.append(datum)
    allgemein = detail.get("release_date")
    if not kandidaten and allgemein and allgemein >= ab.isoformat():
        kandidaten.append(allgemein)
    return min(kandidaten) if kandidaten else None


def hole_kommende_serien(
    session: requests.Session,
    api_key: str,
    network_ids: list[int],
    anbieter_schluessel: str,
    ab: date,
    bis: date,
) -> list[tuple[TitelEintrag, StartEintrag]]:
    """Serien, die beim Anbieter im Zeitraum erstmals anlaufen (erste Staffel)."""
    if not network_ids:
        return []
    ergebnisse: list[tuple[TitelEintrag, StartEintrag]] = []
    for rohdaten in _blaettere(
        session, api_key, "/discover/tv", MAX_SEITEN_SERIEN,
        with_networks="|".join(str(n) for n in network_ids),
        sort_by="first_air_date.asc",
        include_adult="false",
        **{"first_air_date.gte": ab.isoformat(), "first_air_date.lte": bis.isoformat()},
    ):
        if not _ist_relevant(rohdaten, MIN_POPULARITAET_SERIE):
            continue
        datum = rohdaten.get("first_air_date")
        if not datum:
            continue
        titel = _zu_titel_eintrag(rohdaten, "serie")
        start = StartEintrag(
            tmdb_id=titel.tmdb_id,
            medientyp="serie",
            anbieter=anbieter_schluessel,
            startdatum=datum,
            art="serie",
            staffel=1,
        )
        ergebnisse.append((titel, start))
    return ergebnisse


def _staffelstart(detail: dict) -> tuple[str | None, int | None]:
    """Datum und Nummer des Staffelstarts, um den es bei einer Serie gerade
    geht - oder (None, None), wenn sie einfach weiterlaeuft.

    Kommend: die naechste Folge ist die ERSTE einer Staffel. Schon gestartet
    (ab v1.9.0, fuer den Rueckblick): dann fuehrt TMDB als naechste Folge
    bereits Folge 2 oder gar keine mehr (ganze Staffel an einem Tag). Das
    Startdatum steht in dem Fall an der Staffel der zuletzt gelaufenen Folge;
    ob es in den Rueckblick faellt, entscheidet der Aufrufer per Zeitfenster.
    Bei einem Dauerlaeufer liegt dieses Datum Monate zurueck und faellt raus.
    """
    naechste = detail.get("next_episode_to_air") or {}
    if naechste.get("episode_number") == 1:
        return naechste.get("air_date"), naechste.get("season_number")
    nummer = (detail.get("last_episode_to_air") or {}).get("season_number")
    if nummer is None:
        return None, None
    staffel = next((s for s in detail.get("seasons") or [] if s.get("season_number") == nummer), None)
    if not staffel or not staffel.get("air_date"):
        return None, None
    return staffel["air_date"], nummer


def hole_kommende_staffeln(
    session: requests.Session,
    api_key: str,
    network_ids: list[int],
    anbieter_schluessel: str,
    ab: date,
    bis: date,
) -> list[tuple[TitelEintrag, StartEintrag]]:
    """Neue Staffeln laufender Serien beim Anbieter.

    TMDB hat dafuer keine eigene Abfrage. Der Weg in zwei Schritten: erst per
    air_date-Fenster alle Serien einsammeln, die im Zeitraum ueberhaupt eine
    Folge ausstrahlen, dann je Kandidat die Detailangabe next_episode_to_air
    holen. Nur wenn die naechste Folge die ERSTE einer Staffel ist
    (episode_number == 1), ist es ein Staffelstart - sonst laeuft die Staffel
    schon und die Serie gehoert nicht in eine Startliste (so fallen z.B.
    woechentliche Dauerlaeufer wie Talk- oder Animeserien heraus). Fuer schon
    gestartete Staffeln im Rueckblick siehe _staffelstart.
    """
    if not network_ids:
        return []
    kandidaten: list[dict] = []
    for rohdaten in _blaettere(
        session, api_key, "/discover/tv", MAX_SEITEN_SERIEN,
        with_networks="|".join(str(n) for n in network_ids),
        sort_by="popularity.desc",
        include_adult="false",
        **{"air_date.gte": ab.isoformat(), "air_date.lte": bis.isoformat()},
    ):
        if _ist_relevant(rohdaten, MIN_POPULARITAET_SERIE):
            kandidaten.append(rohdaten)
        if len(kandidaten) >= MAX_STAFFEL_KANDIDATEN:
            break

    ergebnisse: list[tuple[TitelEintrag, StartEintrag]] = []
    for rohdaten in kandidaten:
        try:
            detail = get_json(session, f"/tv/{rohdaten['id']}", api_key)
        except TmdbFehler as exc:
            logger.error("Detailabruf Serie %s fehlgeschlagen: %s", rohdaten.get("id"), exc)
            continue
        datum, staffel = _staffelstart(detail)
        if not datum or not (ab.isoformat() <= datum <= bis.isoformat()):
            continue
        # Staffel 1 kommt bereits ueber hole_kommende_serien herein.
        if staffel is not None and staffel <= 1:
            continue
        titel = _zu_titel_eintrag(rohdaten, "serie")
        start = StartEintrag(
            tmdb_id=titel.tmdb_id,
            medientyp="serie",
            anbieter=anbieter_schluessel,
            startdatum=datum,
            art="staffel",
            staffel=staffel,
        )
        ergebnisse.append((titel, start))
    return ergebnisse
