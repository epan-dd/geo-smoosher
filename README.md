# 🗜️ Geo Smoosher

Convert geospatial data to GeoParquet for **10-50x faster** Kepler.gl loading.

## What is this?

A local web tool that converts CSV/GeoJSON/JSON files to GeoParquet format. Load 1M polygons in 2 seconds instead of 20 seconds. Files are 76-96% smaller.

**Performance:**
- 🚀 10-50x faster loading in Kepler.gl
- 📦 26x smaller file sizes
- 💻 All data stays on your machine

## Quick Start

### Get the tool:

**Option A: Clone from GitHub**
```bash
git clone https://github.com/epan-dd/geo-smoosher.git
cd geo-smoosher
```

**Option B: Download Zip**
1. Click "Code" → "Download ZIP" on GitHub
2. Unzip to your Desktop

### Run it:

**Mac:**
```bash
double-click start.command
```

**Windows:**
```bash
double-click start.bat
```

Browser opens automatically to `http://localhost:5000` 🎉

### Use it:

1. Drag your CSV/JSON file into the browser
2. Click "Convert to GeoParquet"
3. Download `.parquet` file
4. Drag into [kepler.gl](https://kepler.gl)

**That's it!** No Python knowledge needed.

## Supported Formats

**Auto-detects:**
- CSV with WKT geometry (`MULTIPOLYGON`, `POLYGON`, `POINT`)
- CSV with lat/lon columns
- GeoJSON (`.json`, `.geojson`)
- JSON arrays with lat/lon

**Features:**
- ⬡ H3 column detection (warns you not to convert)
- 🕐 UTC → Pacific timezone conversion
- 📊 Compression stats
- 🎯 Smart column detection

## CLI Script (For Automation)

If you need to script conversions, use the included CLI tool:

```bash
python3 convert_to_parquet.py input.csv output.parquet

# With timezone conversion
python3 convert_to_parquet.py input.csv output.parquet --tz
```

See `convert_to_parquet.py` in the repo for details.

## Why GeoParquet?

1. **Binary format** - No text parsing overhead
2. **Columnar storage** - Only load columns you need
3. **Compression** - 76-96% smaller files
4. **Zero-copy** - Data goes straight to GPU
5. **Industry standard** - Works with DuckDB, Apache Arrow, Pandas

## Troubleshooting

**Python not found?**
- Mac: `brew install python3` or download from python.org
- Windows: Download from python.org

**"Permission denied" on Mac?**
- Run: `chmod +x start.command`

**Port 5000 already in use?**
- Close other instances or edit `app.py` to use different port

**Geometry not detected?**
- Manually select columns from dropdowns in web UI

## Requirements

- Python 3.8+
- Modern browser (Chrome, Firefox, Safari, Edge)
- 5 minutes for first-time dependency install

## License

MIT - do whatever you want with it!

---

Made with ❤️ for faster Kepler.gl workflows

OH YEAHHH!
