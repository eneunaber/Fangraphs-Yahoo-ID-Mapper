# Fangraphs Auction Calculator to Yahoo ID Mapper

Small command-line tool that merges Fangraphs auction calculator CSV exports with a player ID map and writes the result to JSON for downstream Yahoo-focused workflows.

## What It Does

- Reads one or more Fangraphs CSV files.
- Reads a player ID map CSV containing Yahoo identifiers.
- Matches records by `MLBAMID` or `MLBID`.
- Writes a merged JSON file.
- Optionally writes CSVs for unmatched or incomplete records.

## Quick Start

Install locally:

```bash
python -m pip install .
```

Run the CLI:

```bash
fac-mapper \
  --fangraphs hitters.csv pitchers.csv \
  --idmap PlayerIdMap.csv \
  --outdir export \
  --output-issues all
```

You can also run it directly without installing:

```bash
python fac_mapper.py \
  --fangraphs hitters.csv pitchers.csv \
  --idmap PlayerIdMap.csv
```

## Expected Input Columns

Fangraphs CSV files must contain:

- `MLBAMID`
- `NameASCII`
- `Dollars`
- `Team`
- `POS`

Player ID map CSV must contain:

- `YAHOOID`
- `YAHOONAME`
- `MLBAMID` or `MLBID`

## Output

The tool writes:

- A merged JSON file in `./export` by default
- Optional rejection CSVs when `--output-issues` is used

## Development

Install development tools:

```bash
python -m pip install -e .[dev]
```

Run tests:

```bash
python -m unittest discover -s tests -v
```

Run lint checks:

```bash
ruff check .
```

## Example Available Data Sources

I used the [FanGraphs Auction Calculator](https://www.fangraphs.com/fantasy-tools/auction-calculator) to generate custom player values based on your league settings.  
Then in turn used the [Smartfantasybaseball - Player ID Map](https://www.smartfantasybaseball.com/tools/) to provide the YahooID for each player.



## Nice Next Steps

- Publish tagged releases so GitHub can serve as the main distribution point.
