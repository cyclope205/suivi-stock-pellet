"""CSV history importer for the Excel-style French pellet sheet."""
from __future__ import annotations
import csv
import io
import math
import re
import unicodedata
from datetime import date, datetime
from typing import Any

MONTHS={"janvier":1,"jan":1,"fevrier":2,"février":2,"fev":2,"fév":2,"mars":3,"avril":4,"avr":4,"mai":5,"juin":6,"juillet":7,"juil":7,"aout":8,"août":8,"septembre":9,"sept":9,"octobre":10,"oct":10,"novembre":11,"nov":11,"decembre":12,"décembre":12,"dec":12,"déc":12}
_FRENCH_TEXT_DATE_RE=re.compile(r"^(\d{1,2})\s+([^\d]+?)\.?\s+(\d{4})$")

class CsvImportError(ValueError):
    """User-correctable CSV import error."""

def _repair_mojibake(value: Any) -> str:
    """Repair common UTF-8/Windows-1252 mojibake without altering normal text."""
    text = str(value or "").replace("﻿", "")
    if any(marker in text for marker in ("Ã", "Â", "â")):
        try:
            repaired = text.encode("latin1").decode("utf-8")
            if repaired != text:
                text = repaired
        except (UnicodeEncodeError, UnicodeDecodeError):
            pass
    return text

def _norm(value: Any) -> str:
    text=unicodedata.normalize("NFKD",_repair_mojibake(value).strip())
    return "".join(c for c in text if not unicodedata.combining(c)).lower()

def _number(value: Any) -> float|None:
    text=str(value or "").strip().replace("\xa0"," ").replace("€","").replace("EUR","").strip()
    if not text: return None
    text=re.sub(r"\s+","",text)
    if "," in text and "." in text:
        text=text.replace(".","").replace(",",".") if text.rfind(",")>text.rfind(".") else text.replace(",","")
    else: text=text.replace(",",".")
    try:
        number = float(text)
    except ValueError as err:
        raise CsvImportError(f"Valeur numérique invalide : {value!r}") from err
    if not math.isfinite(number):
        raise CsvImportError(f"Valeur numérique invalide : {value!r}")
    return number

def _date(value: Any) -> str:
    text=str(value or "").strip()
    for fmt in ("%d/%m/%Y","%d-%m-%Y","%Y-%m-%d","%d.%m.%Y"):
        try: return datetime.strptime(text,fmt).date().isoformat()
        except ValueError: pass
    m=_FRENCH_TEXT_DATE_RE.match(text)
    if m:
        day,month_text,year=m.groups()
        month=_month_number(month_text)
        if month is not None:
            try: return date(int(year),month,int(day)).isoformat()
            except ValueError as err: raise CsvImportError(f"Date invalide : {value!r}") from err
    raise CsvImportError(f"Date invalide : {value!r}")

def _season(value: str) -> str:
    m=re.fullmatch(r"(\d{4})-(\d{4})",value.strip())
    if not m or int(m.group(2))!=int(m.group(1))+1: raise CsvImportError(f"Saison invalide : {value!r}")
    return value.strip()

def _rows(text: str) -> list[list[str]]:
    raw_lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    non_empty = [line for line in raw_lines if line.strip()]
    pipe_table = bool(non_empty) and sum(
        line.lstrip().startswith("|") and line.rstrip().endswith("|")
        for line in non_empty[:50]
    ) >= max(1, len(non_empty[:50]) // 2)
    if pipe_table:
        raw_lines = [
            line.strip()[1:-1] if line.strip().startswith("|") and line.strip().endswith("|") else line
            for line in raw_lines
        ]
        text = "\n".join(raw_lines)
    sample=text[:8192]
    try: delimiter=csv.Sniffer().sniff(sample,delimiters=";,\t,").delimiter
    except csv.Error:
        delimiter=max((";","\t",","),key=sample.count)
    return list(csv.reader(io.StringIO(text),delimiter=delimiter))

def _month_number(value: Any) -> int | None:
    normalized = _norm(value)
    if normalized in MONTHS:
        return MONTHS[normalized]
    for name, month in MONTHS.items():
        if re.fullmatch(rf"{re.escape(name)}(?:\s+\d{{4}})?", normalized):
            return month
    return None

def _find_header(rows):
    for i,row in enumerate(rows):
        months={c:month for c,v in enumerate(row) if (month := _month_number(v)) is not None}
        if len(months)>=2:
            return i,months
        expanded=[]
        for cell in row:
            expanded.extend(re.split(r"[;,|]", str(cell or "")))
        found=[(idx,_month_number(value)) for idx,value in enumerate(expanded)]
        found=[item for item in found if item[1] is not None]
        if len(found)>=2:
            return i,{idx:month for idx,month in found}
    raise CsvImportError("En-tête des mois introuvable.")

def _find_event_log_header(rows):
    for i, row in enumerate(rows):
        keys = {_norm(value): col for col, value in enumerate(row)}
        if ("date" in keys and any("type" in key for key in keys) and any("quantite" in key for key in keys)):
            return i, keys
    return None

def _parse_event_log(rows, header_idx, keys, season_start_month):
    date_col = keys["date"]
    type_col = next(col for key, col in keys.items() if "type" in key)
    qty_col = next(col for key, col in keys.items() if "quantite" in key)
    price_col = next((col for key, col in keys.items() if "prix total" in key or key in {"prix","cout","coût"}), None)
    note_col = next((col for key, col in keys.items() if key == "note"), None)
    season_col = keys.get("saison")
    # Optional "Poele" column (device association, written by the
    # service's own CSV export since it added one): absent from every
    # pre-existing export/legacy file, so its absence here must never
    # block or alter the import - only consumption/maintenance/entretien
    # rows can carry it (never purchase/nettoyage), matching the same
    # restriction async_add_entry enforces when an entry is logged by
    # hand (see journal.py).
    poele_col = keys.get("poele")
    # Colonne "Unite" optionnelle : absente ou vide, la quantite est en sacs
    # (comportement historique).
    unit_col = keys.get("unite")
    entries = []
    for row in rows[header_idx + 1:]:
        if len(row) <= max(date_col, type_col, qty_col): continue
        raw_date = str(row[date_col] or "").strip()
        if not raw_date or not (re.fullmatch(r"\d{4}-\d{2}-\d{2}", raw_date) or _FRENCH_TEXT_DATE_RE.match(raw_date)): continue
        event_type = _norm(row[type_col])
        if "consommation" in event_type: kind = "consumption"
        elif "achat" in event_type: kind = "purchase"
        elif "nettoyage" in event_type: kind = "nettoyage"
        elif "entretien" in event_type: kind = "entretien"
        elif "maintenance" in event_type: kind = "maintenance"
        else: continue
        entry_date = _date(raw_date)
        parsed_date = date.fromisoformat(entry_date)
        raw_season = str(row[season_col]).strip() if season_col is not None and season_col < len(row) else ""
        if re.fullmatch(r"\d{4}-\d{4}", raw_season):
            # Trust the file's own Saison column when present and well
            # formed: an advance purchase is routinely dated outside the
            # season it is meant for (e.g. bought in Feb for next
            # winter's heating season), so recomputing purely from the
            # date would silently misfile it.
            season = raw_season
        else:
            season = f"{parsed_date.year}-{parsed_date.year + 1}" if parsed_date.month >= season_start_month else f"{parsed_date.year - 1}-{parsed_date.year}"
        if kind == "nettoyage":
            # Evenement pur : aucune colonne cout a lire ni a exiger,
            # contrairement a entretien/maintenance.
            note = None
            if note_col is not None and note_col < len(row):
                note_text = str(row[note_col] or "").strip()
                note = note_text or None
            entries.append({"type": kind, "date": entry_date, "note": note, "season": season})
            continue
        if kind in ("entretien", "maintenance"):
            cost = _number(row[price_col]) if price_col is not None and price_col < len(row) else None
            if cost is None: raise CsvImportError(f"Coût manquant pour {raw_date}.")
            if cost < 0: raise CsvImportError(f"Coût invalide pour {raw_date}.")
            note = None
            if note_col is not None and note_col < len(row):
                note_text = str(row[note_col] or "").strip()
                note = note_text or None
            entry = {"type": kind, "date": entry_date, "price_eur": cost, "note": note, "season": season}
            if poele_col is not None and poele_col < len(row):
                poele_text = str(row[poele_col] or "").strip()
                if poele_text:
                    entry["poele"] = poele_text
            entries.append(entry)
            continue
        qty = _number(row[qty_col])
        if qty is None or qty <= 0: continue
        price = None
        if kind == "purchase":
            if price_col is not None and price_col < len(row): price = _number(row[price_col])
            if price is None: raise CsvImportError(f"Prix d'achat manquant pour {raw_date}.")
            if price < 0: raise CsvImportError(f"Prix d'achat invalide pour {raw_date}.")
        entry = {"type": kind,"qty_bags": qty,"date": entry_date,"price_eur": price,"note": None,"bag_weight_kg": None,"calorific_value": None,"season": season}
        raw_unit = _norm(row[unit_col]) if unit_col is not None and unit_col < len(row) else ""
        if raw_unit == "kg":
            del entry["qty_bags"]
            entry.update(unit="kg", qty_kg=qty)
        elif raw_unit not in ("", "sac", "sacs"):
            raise CsvImportError(f"Unité inconnue pour {raw_date} : kg ou sac attendu.")
        if kind == "consumption" and poele_col is not None and poele_col < len(row):
            # Never for "purchase": the stock stays a single shared
            # quantity, never split by poele (same rule as async_add_entry).
            poele_text = str(row[poele_col] or "").strip()
            if poele_text:
                entry["poele"] = poele_text
        entries.append(entry)
    if not entries: raise CsvImportError("Aucune consommation ou aucun achat exploitable.")
    # Group by season first (chronological order, which plain string
    # comparison gives since every key is a zero-padded "YYYY-YYYY"), then
    # by date within each season. A flat sort by date alone would
    # interleave seasons whenever an advance purchase is dated earlier
    # than the season it belongs to. A combined multi-season file is
    # rejected below in parse_csv_history anyway, but this grouping keeps
    # a single season's own entries correctly ordered regardless.
    entries.sort(key=lambda e: (e["season"], e["date"], 0 if e["type"] == "purchase" else 1))
    return entries

def _find_season(rows,header_idx):
    for row in rows[:header_idx+2]:
        for value in row:
            m=re.search(r"(\d{4}-\d{4})",str(value or ""))
            if m: return _season(m.group(1))
    raise CsvImportError("Saison AAAA-AAAA introuvable.")

def _find_section_marker(rows, label):
    """Return the row index of a standalone section title cell (e.g. a
    row whose only populated cell reads exactly "Maintenance" or
    "Entretien"), or None if not present. Matched on the normalized
    (accent/case-insensitive) cell value to tolerate mojibake and casing
    differences, same as the existing "Achats granules" marker lookup.
    """
    for i, row in enumerate(rows):
        if any(_norm(v) == label for v in row):
            return i
    return None

def _find_cost_block_header(rows, marker, limit=6):
    """Find the "Type / Description | Date | Coût | Note" header row that
    follows a Maintenance/Entretien section marker."""
    for i in range(marker + 1, min(marker + 1 + limit, len(rows))):
        keys = {_norm(v): c for c, v in enumerate(rows[i])}
        if "date" in keys and any(k in keys for k in ("cout", "coût")):
            return i, keys
    return None

def _find_event_only_block_header(rows, marker, limit=6):
    """Like _find_cost_block_header but for a block with no cost column
    at all (Nettoyage): only a "Date" header cell is required."""
    for i in range(marker + 1, min(marker + 1 + limit, len(rows))):
        keys = {_norm(v): c for c, v in enumerate(rows[i])}
        if "date" in keys:
            return i, keys
    return None


def _parse_event_only_block(rows, header_idx, keys, end, entry_type, season):
    """Parse the rows of a pure dated-event block (Nettoyage): date and an
    optional free-text note, no cost and no pellet quantity involved."""
    date_col = keys["date"]
    note_col = next((keys[k] for k in ("note",) if k in keys), None)
    entries = []
    for row in rows[header_idx + 1:end]:
        if len(row) <= date_col:
            break
        raw_date = str(row[date_col] or "").strip()
        note = None
        if note_col is not None and note_col < len(row):
            note_text = str(row[note_col] or "").strip()
            note = note_text or None
        if not raw_date and not note:
            break
        if not raw_date:
            continue
        entries.append(
            {
                "type": entry_type,
                "date": _date(raw_date),
                "note": note,
                "season": season,
            }
        )
    return entries


def _parse_cost_block(rows, header_idx, keys, end, entry_type, season):
    """Parse the rows of a Maintenance/Entretien block: date, cost and an
    optional free-text note, no pellet quantity involved."""
    date_col = keys["date"]
    cost_col = next(keys[k] for k in ("cout", "coût") if k in keys)
    note_col = next((keys[k] for k in ("note",) if k in keys), None)
    entries = []
    for row in rows[header_idx + 1:end]:
        if len(row) <= max(date_col, cost_col):
            continue
        raw_date = str(row[date_col] or "").strip()
        raw_cost = str(row[cost_col] or "").strip()
        if not raw_date or not raw_cost:
            continue
        cost = _number(raw_cost)
        if cost is None or cost < 0:
            raise CsvImportError(f"Coût invalide pour {raw_date}.")
        note = None
        if note_col is not None and note_col < len(row):
            note_text = str(row[note_col] or "").strip()
            note = note_text or None
        entries.append(
            {
                "type": entry_type,
                "date": _date(raw_date),
                "price_eur": cost,
                "note": note,
                "season": season,
            }
        )
    return entries

def parse_csv_history(text: str, *, default_season: str | None = None, season_start_month: int = 9) -> dict[str,Any]:
    if not text.strip(): raise CsvImportError("Le fichier CSV est vide.")
    if not 1 <= int(season_start_month) <= 12: raise CsvImportError("Mois de début de saison invalide.")
    rows=_rows(text)
    event_header = _find_event_log_header(rows)
    if event_header is not None:
        header_idx, keys = event_header
        entries = _parse_event_log(rows, header_idx, keys, int(season_start_month))
        seasons = sorted({entry["season"] for entry in entries})
        if len(seasons) > 1:
            # A season created by an import always starts at a stock of 0
            # (no carry-over from a previous season, see
            # PelletJournal._import_carry_over_values) so that importing a
            # given season always produces the same result whether it is
            # imported alone or as part of a larger combined export - see
            # the regression this guards against: a real user's continuous,
            # never-empty stock history was previously imported by carrying
            # stock across season boundaries, which made a season's final
            # stock depend on what else was imported alongside it. Rather
            # than let a multi-season file fail deep into the import with a
            # confusing "stock passerait sous 0" error (or silently import
            # with a wrong, zeroed-out starting stock for every season past
            # the first), refuse it upfront with a clear, actionable message.
            raise CsvImportError(
                "Ce fichier contient plusieurs saisons (" + ", ".join(seasons) + "). "
                "L'import ne peut traiter qu'une seule saison à la fois : "
                "importez chaque saison séparément, un fichier CSV par saison."
            )
        return {"season": entries[0]["season"],"seasons": seasons,"entries": entries,"consumption_count": sum(e["type"] == "consumption" for e in entries),"purchase_count": sum(e["type"] == "purchase" for e in entries),"maintenance_count": sum(e["type"] == "maintenance" for e in entries),"entretien_count": sum(e["type"] == "entretien" for e in entries),"nettoyage_count": sum(e["type"] == "nettoyage" for e in entries),"consumption_bags": sum(e.get("qty_bags", 0) for e in entries if e["type"] == "consumption"),"consumption_kg": sum(e.get("qty_kg", 0) for e in entries if e["type"] == "consumption"),"purchase_bags": sum(e.get("qty_bags", 0) for e in entries if e["type"] == "purchase"),"purchase_kg": sum(e.get("qty_kg", 0) for e in entries if e["type"] == "purchase")}
    header_idx,months=_find_header(rows)
    season=_season(default_season) if default_season else _find_season(rows,header_idx)
    start_year=int(season[:4])
    marker=None
    for i,row in enumerate(rows):
        if any("achat" in _norm(v) and "granul" in _norm(v) for v in row): marker=i; break
    maintenance_marker = _find_section_marker(rows, "maintenance")
    entretien_marker = _find_section_marker(rows, "entretien")
    # Section "Nettoyage" optionnelle : absente de tout fichier existant,
    # donc un ancien export/fichier legacy sans cette section s'importe à
    # l'identique (nettoyage_marker reste None, la boucle plus bas n'a
    # simplement rien à lire).
    nettoyage_marker = _find_section_marker(rows, "nettoyage")
    # Bound each cost block's data range at the next known section marker
    # (whichever comes first after its own header), so a block with no
    # rows of its own (e.g. an empty "Maintenance" section) never spills
    # into reading the following section's header/title rows as data.
    all_markers = sorted(
        m for m in (marker, maintenance_marker, entretien_marker, nettoyage_marker)
        if m is not None
    )

    def _end_bound(start_row: int) -> int:
        for m in all_markers:
            if m > start_row:
                return m
        return len(rows)

    entries=[]
    for row_index, row in enumerate(rows[header_idx + 1:], start=header_idx + 1):
        first = str(row[0] if row else "").strip()
        if not re.fullmatch(r"\d{1,2}", first):
            continue
        day = int(first)
        if not 1 <= day <= 31:
            continue

        # In the Excel sheet, "Achats granules" can sit in a right-hand cell
        # on a valid day row. Do not stop the consumption grid at that label.
        # After the marker, accept only rows whose populated month cells are
        # numeric, so purchase-table rows cannot be mistaken for daily rows.
        if marker is not None and row_index > marker:
            valid_grid_row = True
            for col in months:
                if col >= len(row) or not str(row[col] or "").strip():
                    continue
                try:
                    _number(row[col])
                except CsvImportError:
                    valid_grid_row = False
                    break
            if not valid_grid_row:
                continue

        for col, month in months.items():
            if col >= len(row):
                continue
            qty = _number(row[col])
            if qty is None or qty <= 0:
                continue
            year = start_year if month >= int(season_start_month) else start_year + 1
            try:
                d = date(year, month, day).isoformat()
            except ValueError as err:
                raise CsvImportError(f"Date impossible : {day:02d}/{month:02d}") from err
            entries.append({"type":"consumption","qty_bags":qty,"date":d,"price_eur":None,"note":None,"bag_weight_kg":None,"calorific_value":None,"season":season})
    if marker is not None:
        header=None
        for i in range(marker+1,min(marker+6,len(rows))):
            keys={_norm(v):c for c,v in enumerate(rows[i])}
            if ("date" in keys and any(k in keys for k in ("qte","qté","quantite","quantité"))): header=(i,keys); break
        if header:
            i,keys=header
            qc=next(keys[k] for k in ("qte","qté","quantite","quantité") if k in keys)
            pc=next((keys[k] for k in ("prix","cout","coût") if k in keys),None)
            end = _end_bound(i)
            for row in rows[i+1:end]:
                if len(row)<=max(qc,keys["date"],pc or 0): continue
                qty=_number(row[qc])
                if qty is None or qty<=0 or not str(row[keys["date"]]).strip(): continue
                price=_number(row[pc]) if pc is not None else None
                if price is None: raise CsvImportError(f"Prix d'achat manquant pour {row[keys['date']]}." )
                if price<0: raise CsvImportError(f"Prix d'achat invalide pour {row[keys['date']]}." )
                entries.append({"type":"purchase","qty_bags":qty,"date":_date(row[keys["date"]]),"price_eur":price,"note":None,"bag_weight_kg":None,"calorific_value":None,"season":season})
    for section_marker, entry_type in ((maintenance_marker, "maintenance"), (entretien_marker, "entretien")):
        if section_marker is None:
            continue
        header = _find_cost_block_header(rows, section_marker)
        if header is None:
            continue
        hi, keys = header
        end = _end_bound(hi)
        entries.extend(_parse_cost_block(rows, hi, keys, end, entry_type, season))
    if nettoyage_marker is not None:
        header = _find_event_only_block_header(rows, nettoyage_marker)
        if header is not None:
            hi, keys = header
            end = len(rows)
            entries.extend(
                _parse_event_only_block(rows, hi, keys, end, "nettoyage", season)
            )
    if not entries: raise CsvImportError("Aucune consommation ou aucun achat exploitable.")
    entries.sort(key=lambda e:(e["date"],0 if e["type"]=="purchase" else 1))
    return {"season":season,"entries":entries,"consumption_count":sum(e["type"]=="consumption" for e in entries),"purchase_count":sum(e["type"]=="purchase" for e in entries),"maintenance_count":sum(e["type"]=="maintenance" for e in entries),"entretien_count":sum(e["type"]=="entretien" for e in entries),"nettoyage_count":sum(e["type"]=="nettoyage" for e in entries),"consumption_bags": sum(e.get("qty_bags", 0) for e in entries if e["type"] == "consumption"),"consumption_kg": sum(e.get("qty_kg", 0) for e in entries if e["type"] == "consumption"),"purchase_bags": sum(e.get("qty_bags", 0) for e in entries if e["type"] == "purchase"),"purchase_kg": sum(e.get("qty_kg", 0) for e in entries if e["type"] == "purchase")}
