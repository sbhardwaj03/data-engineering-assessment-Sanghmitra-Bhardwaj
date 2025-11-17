# src/etl.py
"""
Robust ETL loader for the assignment.
- Safe JSON loading (whole file -> fallback brace matcher)
- Defensive SQL: check placeholder count vs params
- Logs skipped/failed objects into ./bad_objects.log for inspection
"""

import json
import mysql.connector
from pathlib import Path
import re
import sys
import traceback

DATA_FILE = Path(__file__).parent.parent / "data" / "fake_property_data_new.json"
BAD_LOG = Path(__file__).parent.parent / "bad_objects.log"
BATCH_COMMIT = 500

def clean_sqft(value):
    if value is None:
        return None
    try:
        digits = re.sub(r"[^0-9]", "", str(value))
        return int(digits) if digits else None
    except:
        return None

def clean_int(value):
    try:
        return int(value)
    except:
        return None

def extract_objects_by_brace_matching(text: str):
    objs = []
    buf = []
    depth = 0
    in_string = False
    esc = False

    for ch in text:
        buf.append(ch)

        if ch == '"' and not esc:
            in_string = not in_string
        if ch == "\\" and not esc:
            esc = True
        else:
            esc = False

        if in_string:
            continue

        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1

        if depth == 0 and buf:
            candidate = "".join(buf).strip()
            candidate = candidate.strip(", \n\r\t")
            if candidate.startswith("{") and candidate.endswith("}"):
                objs.append(candidate)
            buf = []

    return objs

def load_json_safely(path: Path):
    raw_text = path.read_text(encoding="utf-8")

    # Try parse whole file first
    try:
        parsed = json.loads(raw_text)
        if isinstance(parsed, list):
            return [o for o in parsed if isinstance(o, dict)]
        elif isinstance(parsed, dict):
            return [parsed]
        else:
            return []
    except Exception:
        pass

    # attempt to fix trailing commas and then brace-extract
    cleaned = re.sub(r",\s*}", "}", raw_text)
    cleaned = re.sub(r",\s*]", "]", cleaned)

    objs = extract_objects_by_brace_matching(cleaned)
    valid = []
    bad_count = 0
    for i, s in enumerate(objs, start=1):
        try:
            o = json.loads(s)
            if isinstance(o, dict):
                valid.append(o)
            else:
                bad_count += 1
        except Exception:
            bad_count += 1
    print(f"⚠️ Skipped {bad_count} corrupted objects while extracting.")
    return valid

def placeholder_count(sql: str):
    return sql.count("%s")

def write_bad(obj, reason):
    try:
        with BAD_LOG.open("a", encoding="utf-8") as f:
            f.write("----\n")
            f.write("REASON: " + str(reason) + "\n")
            f.write(json.dumps(obj, default=str)[:1000] + "\n")  # first 1k chars
    except Exception:
        pass

def main():
    if not DATA_FILE.exists():
        print("❌ Data file not found:", DATA_FILE)
        return

    print("📥 Loading JSON...")
    rows = load_json_safely(DATA_FILE)
    print(f"✨ Valid JSON objects loaded: {len(rows)}")

    if len(rows) == 0:
        print("❗ No objects to insert. Exiting.")
        return

    # connect to mysql
    try:
        conn = mysql.connector.connect(
            host="localhost",
            port=3307,
            user="root",
            password="admin",
            database="raw",
            autocommit=False
        )
    except Exception as e:
        print("❌ Could not connect to MySQL:", e)
        return

    cur = conn.cursor()
    print("🔌 Connected to MySQL, starting inserts...")

    # main insert SQL
    properties_sql = """
        INSERT INTO properties
        (Property_Title, Address, Reviewed_Status, Most_Recent_Status, Source, Market,
         Occupancy, Flood, Street_Address, City, State, Zip, Property_Type, Highway,
         Train, Tax_Rate, SQFT_Basement, HTW, Pool, Commercial, Water, Sewage,
         Year_Built, SQFT_MU, SQFT_Total, Parking, Bed, Bath, BasementYesNo,
         Layout, Net_Yield, IRR, Rent_Restricted, Neighborhood_Rating, Latitude,
         Longitude, Subdivision, Taxes, Selling_Reason, Seller_Retained_Broker,
         Final_Reviewer, School_Average)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,
                %s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
    """
    prop_placeholders = placeholder_count(properties_sql)

    inserted = 0
    failed = 0

    for idx, row in enumerate(rows, start=1):
        if not isinstance(row, dict):
            write_bad(row, "row not dict")
            failed += 1
            continue

        try:
            sqft_total = clean_sqft(row.get("SQFT_Total"))
            bed = clean_int(row.get("Bed"))
            bath = clean_int(row.get("Bath"))

            params = [
                row.get("Property_Title"),
                row.get("Address"),
                row.get("Reviewed_Status"),
                row.get("Most_Recent_Status"),
                row.get("Source"),
                row.get("Market"),
                row.get("Occupancy"),
                row.get("Flood"),
                row.get("Street_Address"),
                row.get("City"),
                row.get("State"),
                row.get("Zip"),
                row.get("Property_Type"),
                row.get("Highway"),
                row.get("Train"),
                row.get("Tax_Rate"),
                row.get("SQFT_Basement"),
                row.get("HTW"),
                row.get("Pool"),
                row.get("Commercial"),
                row.get("Water"),
                row.get("Sewage"),
                row.get("Year_Built"),
                row.get("SQFT_MU"),
                sqft_total,
                row.get("Parking"),
                bed,
                bath,
                row.get("BasementYesNo"),
                row.get("Layout"),
                row.get("Net_Yield"),
                row.get("IRR"),
                row.get("Rent_Restricted"),
                row.get("Neighborhood_Rating"),
                row.get("Latitude"),
                row.get("Longitude"),
                row.get("Subdivision"),
                row.get("Taxes"),
                row.get("Selling_Reason"),
                row.get("Seller_Retained_Broker"),
                row.get("Final_Reviewer"),
                row.get("School_Average")
            ]

            # Defensive check: number of placeholders must equal len(params)
            if len(params) != prop_placeholders:
                write_bad(row, f"placeholder mismatch: {len(params)} params vs {prop_placeholders} placeholders")
                failed += 1
                continue

            # execute properties insert
            try:
                cur.execute(properties_sql, tuple(params))
            except Exception as ex:
                # log and skip this row (but keep running)
                write_bad(row, f"properties insert error: {ex}")
                failed += 1
                continue

            property_id = cur.lastrowid

            # valuations
            for v in row.get("Valuation", []) or []:
                try:
                    cur.execute("""
                        INSERT INTO valuations
                        (property_id, List_Price, Previous_Rent, ARV, Zestimate,
                         Expected_Rent, Rent_Zestimate, Low_FMR, High_FMR, Redfin_Value)
                        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                    """, (
                        property_id,
                        v.get("List_Price"),
                        v.get("Previous_Rent"),
                        v.get("ARV"),
                        v.get("Zestimate"),
                        v.get("Expected_Rent"),
                        v.get("Rent_Zestimate"),
                        v.get("Low_FMR"),
                        v.get("High_FMR"),
                        v.get("Redfin_Value")
                    ))
                except Exception:
                    # skip bad valuation
                    continue

            # hoa entries
            for h in row.get("HOA", []) or []:
                try:
                    cur.execute("""
                        INSERT INTO hoa_entries (property_id, HOA, HOA_Flag)
                        VALUES (%s,%s,%s)
                    """, (property_id, h.get("HOA"), h.get("HOA_Flag")))
                except Exception:
                    continue

            # rehab entries
            for r in row.get("Rehab", []) or []:
                try:
                    cur.execute("""
                        INSERT INTO rehab_entries
                        (property_id, Underwriting_Rehab, Rehab_Calculation, Paint,
                         Flooring_Flag, Foundation_Flag, Roof_Flag, HVAC_Flag,
                         Kitchen_Flag, Bathroom_Flag, Appliances_Flag, Windows_Flag,
                         Landscaping_Flag, Trashout_Flag)
                        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                    """, (
                        property_id,
                        r.get("Underwriting_Rehab"),
                        r.get("Rehab_Calculation"),
                        r.get("Paint"),
                        r.get("Flooring_Flag"),
                        r.get("Foundation_Flag"),
                        r.get("Roof_Flag"),
                        r.get("HVAC_Flag"),
                        r.get("Kitchen_Flag"),
                        r.get("Bathroom_Flag"),
                        r.get("Appliances_Flag"),
                        r.get("Windows_Flag"),
                        r.get("Landscaping_Flag"),
                        r.get("Trashout_Flag")
                    ))
                except Exception:
                    continue

            inserted += 1
            if inserted % BATCH_COMMIT == 0:
                conn.commit()
                print(f"Inserted {inserted} rows so far...")

        except Exception as e:
            # unexpected top-level failure for this row
            write_bad(row, "unexpected top-level: " + str(e) + "\n" + traceback.format_exc()[:1000])
            failed += 1
            continue

    # final commit
    conn.commit()
    print(f"🎉 Done. Inserted: {inserted}, Failed/skipped: {failed}")
    cur.close()
    conn.close()

if __name__ == "__main__":
    main()
