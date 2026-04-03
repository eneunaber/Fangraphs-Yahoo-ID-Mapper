import argparse
import csv
from importlib.metadata import PackageNotFoundError, version
import json
from datetime import datetime
from pathlib import Path
import sys
from typing import Sequence

# Column name constants
FG_MLBAMID_COL = "MLBAMID"
FG_NAME_COL = "NameASCII"
FG_DOLLARS_COL = "Dollars"
FG_TEAM_COL = "Team"
FG_POS_COL = "POS"
ID_MLBID_COL = "MLBID"
ID_MLBAMID_COL = "MLBAMID"
ID_YAHOOID_COL = "YAHOOID"
ID_YAHOONAME_COL = "YAHOONAME"
DEFAULT_OUTPUT_DIR = "export"
PACKAGE_NAME = "fangraphs-yahoo-id-mapper"


def get_timestamp():
    return datetime.now().strftime("%Y%m%d%H%M%S")


def get_version():
    try:
        return version(PACKAGE_NAME)
    except PackageNotFoundError:
        return "0+local"


def print_verbose(args, message):
    if args.verbose:
        print(message, file=sys.stderr)


def parse_args(argv: Sequence[str] | None = None):
    parser = argparse.ArgumentParser(
        description="Merge Fangraphs CSV files and Player ID Map into JSON output."
    )

    parser.add_argument(
        "--fangraphs",
        nargs="+",
        required=True,
        help="One or more Fangraphs CSV filenames to merge (Dollars, MLBAMID, Team, POS).",
    )
    parser.add_argument(
        "--idmap",
        required=True,
        help="Path to the Player ID Map CSV (MLBAMID, YAHOOID, YAHOONAME).",
    )
    parser.add_argument(
        "--outname",
        default=None,
        help="Output JSON filename (no path). Default: facIdMapper-{timestamp}.json.",
    )
    parser.add_argument(
        "--outdir",
        default=None,
        help="Output folder path. Default: ./export relative to the current working directory.",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Enable verbose output for progress and details.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate inputs and show counts without writing output file.",
    )
    parser.add_argument(
        "--output-issues",
        choices=["nomatch", "incomplete", "all"],
        help="Write unmatched/incomplete records to CSV: nomatch, incomplete, or both (all).",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {get_version()}",
    )

    return parser.parse_args(argv)


def normalize_mlbamid(value):
    if value is None:
        return ""
    return str(value).strip()


def parse_dollars(value):
    if value is None:
        return None
    value = str(value).strip().replace("$", "").replace(",", "")
    if value == "":
        return None
    try:
        return round(float(value))
    except ValueError:
        raise ValueError(f"Invalid Dollars value: {value}")


def load_id_map(path, args):
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"Player ID map file not found: {path}")

    id_map = {}
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        headers = [h.strip() for h in reader.fieldnames or []]

        required = {ID_YAHOOID_COL, ID_YAHOONAME_COL}
        if not required.issubset(set(headers)):
            missing = required - set(headers)
            raise ValueError(f"Player ID map missing required columns: {', '.join(sorted(missing))}")

        # support both MLBAMID and MLBID input column names
        id_key = ID_MLBAMID_COL if ID_MLBAMID_COL in headers else ID_MLBID_COL if ID_MLBID_COL in headers else None
        if id_key is None:
            raise ValueError(f"Player ID map missing required columns: {ID_MLBAMID_COL} or {ID_MLBID_COL}")

        for i, row in enumerate(reader, start=2):
            mlbam = normalize_mlbamid(row.get(id_key))
            if mlbam == "":
                print_verbose(args, f"Skipping Player ID map row {i} with empty {id_key}.")
                continue

            id_map[mlbam] = {
                ID_YAHOOID_COL: row.get(ID_YAHOOID_COL, "").strip(),
                ID_YAHOONAME_COL: row.get(ID_YAHOONAME_COL, "").strip(),
            }

    return id_map


def load_fangraphs_rows(files, args):
    rows = []

    for csv_path in files:
        path = Path(csv_path)
        if not path.exists():
            raise FileNotFoundError(f"Fangraphs CSV file not found: {path}")

        with path.open("r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            headers = [h.strip() for h in reader.fieldnames or []]

            required = {FG_MLBAMID_COL, FG_DOLLARS_COL, FG_TEAM_COL, FG_POS_COL, FG_NAME_COL}
            if not required.issubset(set(headers)):
                missing = required - set(headers)
                raise ValueError(f"Fangraphs CSV '{path.name}' missing required columns: {', '.join(sorted(missing))}")

            for i, row in enumerate(reader, start=2):
                mlbam = normalize_mlbamid(row.get(FG_MLBAMID_COL))
                if mlbam == "":
                    print_verbose(args, f"Skipping {path.name} row {i} with empty {FG_MLBAMID_COL}.")
                    continue

                try:
                    dollars = parse_dollars(row.get(FG_DOLLARS_COL))
                except ValueError as ex:
                    raise ValueError(f"{path.name} row {i}: {ex}")

                sg = {
                    FG_MLBAMID_COL: mlbam,
                    FG_DOLLARS_COL: dollars,
                    FG_TEAM_COL: row.get(FG_TEAM_COL, "").strip(),
                    FG_POS_COL: row.get(FG_POS_COL, "").strip(),
                    FG_NAME_COL: row.get(FG_NAME_COL, "").strip(),
                }
                rows.append(sg)

    return rows


def merge_rows(fg_rows, id_map, args):
    merged = []
    seen = set()
    no_match_rows = []
    incomplete_rows = []
    stats = {"total_fg_rows": len(fg_rows), "no_match": 0, "incomplete_match": 0, "duplicates": 0, "success": 0}

    for row in fg_rows:
        key = row[FG_MLBAMID_COL]
        match = id_map.get(key)
        if not match:
            stats["no_match"] += 1
            print_verbose(args, f"No player map entry for {FG_MLBAMID_COL} '{key}'.")
            no_match_rows.append(row)
            continue

        yahooid = match.get(ID_YAHOOID_COL, "").strip()
        yahooname = match.get(ID_YAHOONAME_COL, "").strip()
        if yahooid == "" or yahooname == "":
            stats["incomplete_match"] += 1
            print_verbose(args, f"Incomplete Player ID map entry for {FG_MLBAMID_COL} '{key}'.")
            incomplete_rows.append(row)
            continue

        output_row = {
            ID_YAHOOID_COL: yahooid,
            FG_DOLLARS_COL: row[FG_DOLLARS_COL],
            ID_YAHOONAME_COL: yahooname,
            FG_TEAM_COL: row[FG_TEAM_COL],
            "Position": row[FG_POS_COL],
        }

        # Optional de-dup by YAHOOID + Dollars + Team + Position + Name
        uniq = (yahooid, row[FG_DOLLARS_COL], yahooname, row[FG_TEAM_COL], row[FG_POS_COL])
        if uniq in seen:
            stats["duplicates"] += 1
            continue
        seen.add(uniq)

        stats["success"] += 1
        merged.append(output_row)

    return merged, stats, {"no_match": no_match_rows, "incomplete": incomplete_rows}


def write_rejection_csv(rejected_rows, issue_type, outdir):
    """Write rejected rows to CSV file with debugging info.
    
    Args:
        rejected_rows: List of rejected row dicts from Fangraphs
        issue_type: 'nomatch' or 'incomplete'
        outdir: Path to output directory
    """
    if not rejected_rows:
        return
    
    timestamp = get_timestamp()
    filename = f"{issue_type}-{timestamp}.csv"
    filepath = outdir / filename
    
    # Extract subset of fields: Name (if available), MLBAMID, Team, POS
    output_rows = []
    for row in rejected_rows:
        output_rows.append({
            FG_NAME_COL: row.get(FG_NAME_COL, ""),
            FG_MLBAMID_COL: row.get(FG_MLBAMID_COL, ""),
            FG_TEAM_COL: row.get(FG_TEAM_COL, ""),
            FG_POS_COL: row.get(FG_POS_COL, ""),
        })
    
    with filepath.open("w", encoding="utf-8", newline="") as f:
        if output_rows:
            writer = csv.DictWriter(f, fieldnames=[FG_NAME_COL, FG_MLBAMID_COL, FG_TEAM_COL, FG_POS_COL])
            writer.writeheader()
            writer.writerows(output_rows)
    
    print(f"Wrote {len(output_rows)} {issue_type} records to {filepath}")


def resolve_output_settings(args):
    # Generate output filename
    outname = (args.outname or "").strip()
    if outname == "":
        outname = f"facIdMapper-{get_timestamp()}.json"

    # Validate filename has no path components
    if "/" in outname or "\\" in outname:
        raise ValueError("Output filename must not contain path separators; provide only the filename.")

    if not outname.lower().endswith(".json"):
        outname += ".json"

    # Determine output directory
    if args.outdir:
        outdir = Path(args.outdir)
    else:
        outdir = Path.cwd() / DEFAULT_OUTPUT_DIR

    return outdir, outname


def main(argv: Sequence[str] | None = None):
    args = parse_args(argv)
    outdir, outname = resolve_output_settings(args)

    print_verbose(args, f"Loading Player ID map from {args.idmap}...")
    id_map = load_id_map(args.idmap, args)
    print_verbose(args, f"Loaded {len(id_map)} entries from Player ID map.")

    print_verbose(args, f"Loading {len(args.fangraphs)} Fangraphs CSV file(s)...")
    fg_rows = load_fangraphs_rows(args.fangraphs, args)
    print_verbose(args, f"Loaded {len(fg_rows)} rows from Fangraphs CSVs.")

    print_verbose(args, "Merging rows...")
    merged, stats, rejections = merge_rows(fg_rows, id_map, args)

    if args.verbose:
        print(f"Merge summary: {stats['success']} success, {stats['no_match']} no match, {stats['incomplete_match']} incomplete, {stats['duplicates']} duplicates.", file=sys.stderr)

    # Handle --output-issues flag
    if args.output_issues and not args.dry_run:
        outdir.mkdir(parents=True, exist_ok=True)
        if args.output_issues in ["nomatch", "all"]:
            write_rejection_csv(rejections["no_match"], "nomatch", outdir)
        if args.output_issues in ["incomplete", "all"]:
            write_rejection_csv(rejections["incomplete"], "incomplete", outdir)

    if args.dry_run:
        print(f"Dry run: Would write {len(merged)} rows to {outdir / outname}")
        return 0

    # Create output directory and write file
    outdir.mkdir(parents=True, exist_ok=True)
    output_path = outdir / outname
    with output_path.open("w", encoding="utf-8") as f:
        json.dump(merged, f, ensure_ascii=False, indent=2)

    print(f"Wrote {len(merged)} rows to {output_path}")
    return 0


def run(argv: Sequence[str] | None = None):
    try:
        return main(argv)
    except (FileNotFoundError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(run())
