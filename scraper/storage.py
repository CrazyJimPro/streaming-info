"""SQLite-Speicherung der Titel und ihrer angekuendigten Starts.

Gespeichert wird, WANN etwas anlaeuft - nicht, was gerade im Katalog liegt.
Die Tabelle 'starts' haelt je Titel und Anbieter ein Startereignis mit Datum
und Art (neue Serie, neue Staffel, Kinostart, digitaler Filmstart). Ein
erneuter Lauf aktualisiert ein bereits bekanntes Ereignis, damit verschobene
Termine nachziehen; 'gesehen_am' verraet, wann die Angabe zuletzt bestaetigt
wurde.

Vorgeschichte: Bis v0.1.1 stand hier eine Tabelle 'verfuegbarkeit', die sich
ueber wiederholte Laeufe selbst zusammenreimte, wann ein Titel neu in einem
Katalog auftauchte ("neu dazugekommen"). Das beantwortete aber die falsche
Frage - interessant ist, was noch kommt, nicht was schon da ist. Die alte
Tabelle wird nicht mehr beschrieben oder gelesen.
"""
from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from datetime import date, datetime
from pathlib import Path

from scraper.base import StartEintrag, TitelEintrag

PROJEKT_ROOT = Path(__file__).resolve().parent.parent
DB_PFAD = PROJEKT_ROOT / "data" / "streaming.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS titel (
    tmdb_id INTEGER NOT NULL,
    medientyp TEXT NOT NULL,
    titel TEXT NOT NULL,
    overview TEXT,
    poster_pfad TEXT,
    erscheinungsdatum TEXT,
    genre_ids TEXT NOT NULL DEFAULT '',
    kinostart_de TEXT,
    originalsprache TEXT,
    aktualisiert_am TEXT NOT NULL,
    popularitaet REAL,
    backdrop_pfad TEXT,
    bezug_json TEXT,
    bezug_am TEXT,
    PRIMARY KEY (tmdb_id, medientyp)
);

CREATE TABLE IF NOT EXISTS starts (
    tmdb_id INTEGER NOT NULL,
    medientyp TEXT NOT NULL,
    anbieter TEXT NOT NULL,
    startdatum TEXT NOT NULL,
    art TEXT NOT NULL,
    staffel INTEGER,
    gesehen_am TEXT NOT NULL,
    erstmals_gesehen_am TEXT,
    PRIMARY KEY (tmdb_id, medientyp, anbieter, art)
);

CREATE INDEX IF NOT EXISTS starts_datum ON starts (startdatum);

-- Fuer "Neu im Abo" (ab v1.7.0): welcher Film wann zuerst im Abo-Katalog
-- eines Anbieters auftauchte. erstmals_gesehen_am NULL = schon beim ersten
-- Abgleich da (Vergleichsbasis), also nicht "neu".
CREATE TABLE IF NOT EXISTS abo_katalog (
    tmdb_id INTEGER NOT NULL,
    anbieter TEXT NOT NULL,
    erstmals_gesehen_am TEXT,
    zuletzt_gesehen_am TEXT NOT NULL,
    PRIMARY KEY (tmdb_id, anbieter)
);

CREATE TABLE IF NOT EXISTS quellen_status (
    quelle TEXT PRIMARY KEY,
    letzter_erfolg_am TEXT,
    letzter_fehler TEXT,
    letzter_fehler_am TEXT
);
"""


def _verbindung(db_pfad: Path = DB_PFAD) -> sqlite3.Connection:
    db_pfad.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_pfad)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(db_pfad: Path = DB_PFAD) -> None:
    with closing(_verbindung(db_pfad)) as conn, conn:
        conn.executescript(SCHEMA)
        # CREATE TABLE IF NOT EXISTS zieht in einer schon vorhandenen Tabelle
        # keine neuen Spalten nach - Datenbanken von vor v0.8.0 bekommen die
        # Originalsprache deshalb hier nachgereicht. Bis zum naechsten Scan
        # bleibt sie leer; der Sprachfilter zeigt solche Titel dann an.
        spalten = {row["name"] for row in conn.execute("PRAGMA table_info(titel)")}
        if "originalsprache" not in spalten:
            conn.execute("ALTER TABLE titel ADD COLUMN originalsprache TEXT")
        # Fuer "Highlights der Woche" (ab v1.6.0). Bis zum naechsten Scan leer -
        # solche Titel kommen dann einfach nicht ins Highlight-Banner.
        if "popularitaet" not in spalten:
            conn.execute("ALTER TABLE titel ADD COLUMN popularitaet REAL")
        if "backdrop_pfad" not in spalten:
            conn.execute("ALTER TABLE titel ADD COLUMN backdrop_pfad TEXT")
        # Wo ein gestarteter Kino-/Digitalfilm inzwischen laeuft (ab v1.9.0),
        # beim Abruf geholt statt bei jedem Seitenaufruf.
        if "bezug_json" not in spalten:
            conn.execute("ALTER TABLE titel ADD COLUMN bezug_json TEXT")
        if "bezug_am" not in spalten:
            conn.execute("ALTER TABLE titel ADD COLUMN bezug_am TEXT")
        # Fuer "Neu seit letztem Besuch" (ab v0.13.0): Zeilen von vor diesem
        # Feld bekommen gesehen_am als Ersatzwert, statt beim naechsten Besuch
        # geschlossen als "neu" aufzuleuchten.
        start_spalten = {row["name"] for row in conn.execute("PRAGMA table_info(starts)")}
        if "erstmals_gesehen_am" not in start_spalten:
            conn.execute("ALTER TABLE starts ADD COLUMN erstmals_gesehen_am TEXT")
            conn.execute("UPDATE starts SET erstmals_gesehen_am = gesehen_am WHERE erstmals_gesehen_am IS NULL")


def speichere_titel(eintraege: list[TitelEintrag], db_pfad: Path = DB_PFAD) -> None:
    jetzt = datetime.now().isoformat(timespec="seconds")
    with closing(_verbindung(db_pfad)) as conn, conn:
        conn.executemany(
            """
            INSERT INTO titel (tmdb_id, medientyp, titel, overview, poster_pfad, erscheinungsdatum, genre_ids, kinostart_de, originalsprache, aktualisiert_am, popularitaet, backdrop_pfad)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(tmdb_id, medientyp) DO UPDATE SET
                titel = excluded.titel,
                overview = excluded.overview,
                poster_pfad = excluded.poster_pfad,
                erscheinungsdatum = excluded.erscheinungsdatum,
                genre_ids = excluded.genre_ids,
                kinostart_de = COALESCE(excluded.kinostart_de, kinostart_de),
                originalsprache = COALESCE(excluded.originalsprache, originalsprache),
                aktualisiert_am = excluded.aktualisiert_am,
                popularitaet = COALESCE(excluded.popularitaet, popularitaet),
                backdrop_pfad = COALESCE(excluded.backdrop_pfad, backdrop_pfad)
            """,
            [
                (
                    e.tmdb_id,
                    e.medientyp,
                    e.titel,
                    e.overview,
                    e.poster_pfad,
                    e.erscheinungsdatum,
                    ",".join(str(g) for g in e.genre_ids),
                    e.kinostart_de,
                    e.originalsprache,
                    jetzt,
                    e.popularitaet,
                    e.backdrop_pfad,
                )
                for e in eintraege
            ],
        )


def speichere_starts(eintraege: list[StartEintrag], heute: date, db_pfad: Path = DB_PFAD) -> None:
    """Schreibt Startereignisse. Ein schon bekanntes Ereignis wird
    aktualisiert - so ziehen verschobene Termine beim naechsten Lauf nach."""
    heute_iso = heute.isoformat()
    with closing(_verbindung(db_pfad)) as conn, conn:
        conn.executemany(
            """
            INSERT INTO starts (tmdb_id, medientyp, anbieter, startdatum, art, staffel, gesehen_am, erstmals_gesehen_am)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(tmdb_id, medientyp, anbieter, art) DO UPDATE SET
                startdatum = excluded.startdatum,
                staffel = excluded.staffel,
                gesehen_am = excluded.gesehen_am
            """,
            [
                (e.tmdb_id, e.medientyp, e.anbieter, e.startdatum, e.art, e.staffel, heute_iso, heute_iso)
                for e in eintraege
            ],
        )


def hole_merkliste_eintraege(merkliste: list[dict], db_pfad: Path = DB_PFAD) -> list[dict]:
    """Liefert je gemerktem Titel die bekannten Angaben - mit Starttermin,
    falls einer vorliegt, sonst ohne.

    Anders als bei den uebrigen Abschnitten wird hier NICHT gefiltert: Ein
    gemerkter Titel erscheint auch ohne Termin, damit sichtbar bleibt, dass er
    beobachtet wird. Titel, die noch nie abgerufen wurden (frisch gemerkt, vor
    dem naechsten Scan), kommen mit dem in der Merkliste gespeicherten Namen.
    """
    ergebnis: list[dict] = []
    with closing(_verbindung(db_pfad)) as conn:
        for eintrag in merkliste:
            tmdb_id, medientyp = eintrag.get("tmdb_id"), eintrag.get("medientyp")
            row = conn.execute(
                """
                SELECT t.*, s.startdatum, s.art, s.staffel
                FROM titel t
                LEFT JOIN starts s
                  ON s.tmdb_id = t.tmdb_id AND s.medientyp = t.medientyp AND s.art = 'merkliste'
                WHERE t.tmdb_id = ? AND t.medientyp = ?
                """,
                (tmdb_id, medientyp),
            ).fetchone()
            if row:
                ergebnis.append(dict(row))
            else:
                ergebnis.append(
                    {
                        "tmdb_id": tmdb_id,
                        "medientyp": medientyp,
                        "titel": eintrag.get("titel") or "(unbekannt)",
                        "poster_pfad": None,
                        "genre_ids": "",
                        "startdatum": None,
                        "art": "merkliste",
                        "staffel": None,
                    }
                )
    # Titel mit Termin zuerst, das Naechste oben; alles Weitere dahinter.
    ergebnis.sort(key=lambda e: (e.get("startdatum") is None, e.get("startdatum") or ""))
    return ergebnis


def entferne_unbestaetigte_starts(
    anbieter: str, stand: date, nur_ab: date | None = None, db_pfad: Path = DB_PFAD
) -> int:
    """Entfernt Startereignisse eines Anbieters, die im Lauf vom 'stand' nicht
    mehr gemeldet wurden.

    Ohne das bliebe ein einmal gespeicherter Termin ewig stehen, auch wenn
    TMDB ihn gar nicht mehr fuehrt - ein abgesagter oder weit verschobener
    Start wuerde also weiter als bevorstehend angezeigt. Verglichen wird
    'gesehen_am': was der aktuelle Lauf angefasst hat, traegt sein Datum.

    'nur_ab' beschraenkt das auf Termine ab diesem Tag (ab v1.9.0 fuer alle
    Quellen ausser der Merkliste: heute). Ein schon gestarteter Titel ist
    keine Ankuendigung mehr, die abgesagt werden koennte - meldet ihn ein Lauf
    nicht mehr (etwa weil sein Staffelstart nicht mehr als "naechste Folge"
    gefuehrt wird), soll er trotzdem noch RUECKBLICK_TAGE lang zu sehen sein.
    Weg kommt er dann ueber raeume_starts_auf.

    Wichtig: Das darf nur je Anbieter geschehen und nur nach einem
    ERFOLGREICHEN Abruf - sonst wuerde ein Netzwerkfehler die vorhandenen
    Termine dieses Anbieters mit loeschen.
    """
    sql = "DELETE FROM starts WHERE anbieter = ? AND gesehen_am < ?"
    parameter: list = [anbieter, stand.isoformat()]
    if nur_ab is not None:
        sql += " AND startdatum >= ?"
        parameter.append(nur_ab.isoformat())
    with closing(_verbindung(db_pfad)) as conn, conn:
        return conn.execute(sql, parameter).rowcount


def vergiss_neu_fuer_nachgeholte(heute: date, db_pfad: Path = DB_PFAD) -> int:
    """Einmalig beim ersten Abruf mit Rueckblick (Update auf v1.9.0): Bis
    dahin wurde ein Start am Tag nach dem Termin geloescht. Der erste
    Rueckblick holt diese Titel zurueck - mit heutigem Erstmals-Datum, sie
    leuchteten also alle als "Neu" auf, obwohl sie nur wieder auftauchen. NULL
    heisst wie beim Abo-Abgleich "gehoert zur Vergleichsbasis"."""
    with closing(_verbindung(db_pfad)) as conn, conn:
        return conn.execute(
            """
            UPDATE starts SET erstmals_gesehen_am = NULL
            WHERE erstmals_gesehen_am = ? AND startdatum < ? AND art != 'merkliste'
            """,
            (heute.isoformat(), heute.isoformat()),
        ).rowcount


def hole_gestartete_filme(ab: date, bis: date, db_pfad: Path = DB_PFAD) -> list[dict]:
    """Kino- und Digitalstarts im Zeitraum [ab, bis] - die Filme, fuer die der
    Abruf nachsieht, wo sie inzwischen laufen (je Titel einmal)."""
    with closing(_verbindung(db_pfad)) as conn:
        rows = conn.execute(
            """
            SELECT DISTINCT tmdb_id, medientyp FROM starts
            WHERE art IN ('kino', 'digital') AND startdatum >= ? AND startdatum <= ?
            """,
            (ab.isoformat(), bis.isoformat()),
        ).fetchall()
        return [dict(row) for row in rows]


def speichere_bezug(bezug: dict[tuple[int, str], list[dict]], db_pfad: Path = DB_PFAD) -> None:
    """Merkt sich je Titel, wo er gerade abrufbar ist (watch/providers, als
    JSON). Nur erfolgreiche Abfragen kommen hier an - ein fehlgeschlagener
    Abruf laesst den alten Stand stehen."""
    jetzt = datetime.now().isoformat(timespec="seconds")
    with closing(_verbindung(db_pfad)) as conn, conn:
        conn.executemany(
            "UPDATE titel SET bezug_json = ?, bezug_am = ? WHERE tmdb_id = ? AND medientyp = ?",
            [
                (json.dumps(gruppen, ensure_ascii=False), jetzt, tmdb_id, medientyp)
                for (tmdb_id, medientyp), gruppen in bezug.items()
            ],
        )


def raeume_starts_auf(vor_datum: date, db_pfad: Path = DB_PFAD) -> int:
    """Entfernt Startereignisse, die laengst vorbei sind. Ohne das wuechse die
    Tabelle mit jedem Lauf weiter, obwohl nur Zukuenftiges angezeigt wird.

    Die Merkliste bleibt ausgenommen: Ein gemerkter, laengst erschienener Film
    traegt bewusst seinen vergangenen Termin (Anzeige "gestartet"), und ihre
    Zeilen raeumt ohnehin entferne_unbestaetigte_starts bei jedem Lauf auf."""
    with closing(_verbindung(db_pfad)) as conn, conn:
        cur = conn.execute(
            "DELETE FROM starts WHERE startdatum < ? AND art != 'merkliste'",
            (vor_datum.isoformat(),),
        )
        return cur.rowcount


def speichere_abo_katalog(
    anbieter: str, tmdb_ids: list[int], heute: date, ist_basis: bool, db_pfad: Path = DB_PFAD
) -> int:
    """Gleicht den gerade gelesenen Abo-Katalog eines Anbieters ab und liefert,
    wie viele Filme neu hinzugekommen sind.

    Beim allerersten Abgleich (ist_basis) gibt es keinen Vorlauf - dann wird
    alles ohne Erstmals-Datum eingetragen, sonst stuende nach dem Update der
    komplette Katalog auf einmal als "neu" da. Ein schon bekannter Film behaelt
    sein Erstmals-Datum, auch wenn er zwischenzeitlich aus den Daten fiel.
    """
    heute_iso = heute.isoformat()
    erstmals = None if ist_basis else heute_iso
    with closing(_verbindung(db_pfad)) as conn, conn:
        vorher = conn.total_changes
        conn.executemany(
            """
            INSERT INTO abo_katalog (tmdb_id, anbieter, erstmals_gesehen_am, zuletzt_gesehen_am)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(tmdb_id, anbieter) DO NOTHING
            """,
            [(tmdb_id, anbieter, erstmals, heute_iso) for tmdb_id in tmdb_ids],
        )
        neu = conn.total_changes - vorher
        conn.executemany(
            "UPDATE abo_katalog SET zuletzt_gesehen_am = ? WHERE tmdb_id = ? AND anbieter = ?",
            [(heute_iso, tmdb_id, anbieter) for tmdb_id in tmdb_ids],
        )
    return 0 if ist_basis else neu


def raeume_abo_katalog_auf(vor_datum: date, db_pfad: Path = DB_PFAD) -> int:
    """Entfernt Filme, die schon lange nicht mehr im Abo lagen. Erst nach einer
    langen Frist: faellt ein Titel nur ein paar Tage aus den Daten, soll er bei
    seiner Rueckkehr nicht noch einmal als "neu" erscheinen."""
    with closing(_verbindung(db_pfad)) as conn, conn:
        cur = conn.execute("DELETE FROM abo_katalog WHERE zuletzt_gesehen_am < ?", (vor_datum.isoformat(),))
        return cur.rowcount


def hole_neu_im_abo(seit: date, db_pfad: Path = DB_PFAD) -> list[dict]:
    """Filme, die seit 'seit' neu in einem Abo-Katalog auftauchten und beim
    letzten Abgleich dieses Anbieters noch drin lagen - je Anbieter eine Zeile,
    im Format von hole_starts_im_zeitraum (startdatum = Erstmals-Datum)."""
    with closing(_verbindung(db_pfad)) as conn:
        rows = conn.execute(
            """
            SELECT t.*, a.anbieter, a.erstmals_gesehen_am AS startdatum, 'abo' AS art, NULL AS staffel,
                   a.erstmals_gesehen_am
            FROM abo_katalog a
            JOIN titel t ON t.tmdb_id = a.tmdb_id AND t.medientyp = 'film'
            WHERE a.erstmals_gesehen_am >= ?
              AND a.zuletzt_gesehen_am = (
                  SELECT MAX(b.zuletzt_gesehen_am) FROM abo_katalog b WHERE b.anbieter = a.anbieter
              )
            ORDER BY a.erstmals_gesehen_am DESC
            """,
            (seit.isoformat(),),
        ).fetchall()
        return [dict(row) for row in rows]


def quelle_schon_erfolgreich(quelle: str, db_pfad: Path = DB_PFAD) -> bool:
    with closing(_verbindung(db_pfad)) as conn:
        row = conn.execute("SELECT letzter_erfolg_am FROM quellen_status WHERE quelle = ?", (quelle,)).fetchone()
        return bool(row and row["letzter_erfolg_am"])


def markiere_quelle_erfolg(quelle: str, db_pfad: Path = DB_PFAD) -> None:
    jetzt = datetime.now().isoformat(timespec="seconds")
    with closing(_verbindung(db_pfad)) as conn, conn:
        conn.execute(
            """
            INSERT INTO quellen_status (quelle, letzter_erfolg_am, letzter_fehler, letzter_fehler_am)
            VALUES (?, ?, NULL, NULL)
            ON CONFLICT(quelle) DO UPDATE SET letzter_erfolg_am = excluded.letzter_erfolg_am
            """,
            (quelle, jetzt),
        )


def markiere_quelle_fehler(quelle: str, fehlertext: str, db_pfad: Path = DB_PFAD) -> None:
    jetzt = datetime.now().isoformat(timespec="seconds")
    with closing(_verbindung(db_pfad)) as conn, conn:
        conn.execute(
            """
            INSERT INTO quellen_status (quelle, letzter_erfolg_am, letzter_fehler, letzter_fehler_am)
            VALUES (?, NULL, ?, ?)
            ON CONFLICT(quelle) DO UPDATE SET letzter_fehler = excluded.letzter_fehler, letzter_fehler_am = excluded.letzter_fehler_am
            """,
            (quelle, fehlertext, jetzt),
        )


def hole_quellen_status(db_pfad: Path = DB_PFAD) -> list[dict]:
    with closing(_verbindung(db_pfad)) as conn:
        rows = conn.execute("SELECT * FROM quellen_status ORDER BY quelle").fetchall()
        return [dict(row) for row in rows]


def hole_vorkommende_sprachen(ab_datum: date, db_pfad: Path = DB_PFAD) -> dict[str, int]:
    """Originalsprachen der noch bevorstehenden Starts samt Anzahl Titel - fuer
    die Auswahl in den Einstellungen, damit auch seltene Sprachen anwaehlbar
    sind, die in keiner festen Liste stehen."""
    with closing(_verbindung(db_pfad)) as conn:
        rows = conn.execute(
            """
            SELECT t.originalsprache AS sprache, COUNT(DISTINCT t.tmdb_id || t.medientyp) AS anzahl
            FROM starts s
            JOIN titel t ON t.tmdb_id = s.tmdb_id AND t.medientyp = s.medientyp
            WHERE s.startdatum >= ? AND t.originalsprache IS NOT NULL
            GROUP BY t.originalsprache
            """,
            (ab_datum.isoformat(),),
        ).fetchall()
        return {row["sprache"]: row["anzahl"] for row in rows}


def hole_starts_im_zeitraum(
    ab_datum: date, bis_datum: date, arten: tuple[str, ...], db_pfad: Path = DB_PFAD
) -> list[dict]:
    """Angekuendigte Starts der gewuenschten Arten im Zeitraum, das frueheste
    zuerst. 'arten' waehlt die Sektion aus: ("serie", "staffel") fuer die
    Streaming-Starts, ("digital",) fuer digitale Filmstarts."""
    platzhalter = ",".join("?" for _ in arten)
    with closing(_verbindung(db_pfad)) as conn:
        rows = conn.execute(
            f"""
            SELECT t.*, s.anbieter, s.startdatum, s.art, s.staffel, s.erstmals_gesehen_am
            FROM starts s
            JOIN titel t ON t.tmdb_id = s.tmdb_id AND t.medientyp = s.medientyp
            WHERE s.startdatum >= ? AND s.startdatum <= ? AND s.art IN ({platzhalter})
            ORDER BY s.startdatum ASC
            """,
            (ab_datum.isoformat(), bis_datum.isoformat(), *arten),
        ).fetchall()
        return [dict(row) for row in rows]


