# Examples

These files provide a tiny end-to-end dataset for local testing and demo use.

Included files:

- `fangraphs-hitters.csv`
- `fangraphs-pitchers.csv`
- `player-id-map.csv`
- `expected-output.json`
- `expected-nomatch.csv`
- `expected-incomplete.csv`

Run the tool with:

```bash
python fac_mapper.py \
  --fangraphs examples/fangraphs-hitters.csv examples/fangraphs-pitchers.csv \
  --idmap examples/player-id-map.csv \
  --outdir export \
  --outname example-output.json \
  --output-issues all
```

Notes:

- `expected-output.json` shows the merged JSON payload.
- The real rejection CSV filenames written by the tool include timestamps.
- `expected-nomatch.csv` and `expected-incomplete.csv` show the expected row content, not the exact generated filenames.
