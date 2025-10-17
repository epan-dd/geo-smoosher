#!/usr/bin/env python3
"""
Geo Smoosher - Convert geospatial data to GeoParquet format
Supports CSV (with WKT), GeoJSON, and other formats
"""

import geopandas as gpd
import pandas as pd
import sys
from pathlib import Path
from datetime import datetime
import pytz


def convert_timezone(gdf, from_tz='UTC', to_tz='America/Los_Angeles'):
    """Convert datetime columns from one timezone to another."""
    # Look for datetime columns
    datetime_cols = []
    for col in gdf.columns:
        if 'datetime' in col.lower() or 'time' in col.lower():
            try:
                # Try to parse as datetime
                pd.to_datetime(gdf[col], errors='raise')
                datetime_cols.append(col)
            except:
                pass

    # Convert each datetime column
    for col in datetime_cols:
        try:
            # Parse as UTC
            dt_series = pd.to_datetime(gdf[col], utc=True)
            # Convert to target timezone
            gdf[f'{col}_local'] = dt_series.dt.tz_convert(to_tz)
            print(f"   Converted {col} to {to_tz}")
        except Exception as e:
            print(f"   Warning: Could not convert {col}: {e}")

    return gdf


def convert_to_parquet(input_file, output_file=None, convert_tz=False):
    """
    Convert geospatial data to GeoParquet format.

    Args:
        input_file: Path to input file (CSV, GeoJSON, etc.)
        output_file: Path to output Parquet file (optional)
        convert_tz: Whether to convert UTC timestamps to Pacific time
    """

    # Auto-generate output filename if not provided
    if output_file is None:
        output_file = Path(input_file).stem + '.parquet'

    print(f"📖 Reading {input_file}...")
    start_time = datetime.now()

    # Read the input file
    if input_file.endswith('.csv'):
        # Read CSV and try to parse WKT geometry or lat/lon
        df = pd.read_csv(input_file)

        # Find geometry column (contains WKT)
        geom_col = None
        for col in df.columns:
            if 'geom' in col.lower() or 'wkt' in col.lower():
                # Check if first non-null value looks like WKT
                sample = df[col].dropna().iloc[0] if len(df[col].dropna()) > 0 else None
                if sample and isinstance(sample, str) and (
                    'POINT' in sample or
                    'POLYGON' in sample or
                    'MULTIPOLYGON' in sample or
                    'LINESTRING' in sample
                ):
                    geom_col = col
                    break

        if geom_col:
            print(f"   Found WKT geometry column: {geom_col}")
            gdf = gpd.GeoDataFrame(
                df,
                geometry=gpd.GeoSeries.from_wkt(df[geom_col]),
                crs='EPSG:4326'
            )
            # Drop the original WKT column
            gdf = gdf.drop(columns=[geom_col])
        else:
            # Try to find lat/lon columns
            lat_col = None
            lon_col = None

            for col in df.columns:
                col_lower = col.lower()
                if 'lat' in col_lower and not 'lon' in col_lower:
                    lat_col = col
                if 'lon' in col_lower or 'lng' in col_lower:
                    lon_col = col

            if lat_col and lon_col:
                print(f"   Found coordinate columns: {lat_col}, {lon_col}")
                gdf = gpd.GeoDataFrame(
                    df,
                    geometry=gpd.points_from_xy(df[lon_col], df[lat_col]),
                    crs='EPSG:4326'
                )
            else:
                raise ValueError(
                    "Could not find geometry column (WKT) or coordinate columns (lat/lon). "
                    "Please ensure your CSV has either:\n"
                    "  1. A column with WKT geometry (e.g., 'geometry', 'wkt', 'geom')\n"
                    "  2. Latitude and longitude columns"
                )
    else:
        # GeoJSON or other formats supported by GeoPandas
        gdf = gpd.read_file(input_file)

    print(f"   Loaded {len(gdf):,} features")

    # Convert timezones if requested
    if convert_tz:
        print(f"🕐 Converting timestamps UTC → America/Los_Angeles...")
        gdf = convert_timezone(gdf)

    print(f"💾 Writing {output_file}...")

    # Write as GeoParquet
    gdf.to_parquet(output_file, compression='snappy')

    end_time = datetime.now()
    duration = (end_time - start_time).total_seconds()

    # Show stats
    input_size = Path(input_file).stat().st_size / 1024 / 1024
    output_size = Path(output_file).stat().st_size / 1024 / 1024
    compression_ratio = (1 - output_size / input_size) * 100

    print(f"\n✅ Done in {duration:.2f} seconds!")
    print(f"   Input:  {input_size:.2f} MB")
    print(f"   Output: {output_size:.2f} MB")
    print(f"   Saved:  {compression_ratio:.1f}% smaller")
    print(f"\n🚀 Ready for Kepler.gl! Drag {output_file} into kepler.gl")


def main():
    """CLI entry point."""
    if len(sys.argv) < 2:
        print("🗜️  Geo Smoosher - Convert geospatial data to GeoParquet")
        print("\nUsage:")
        print("  python convert_to_parquet.py <input_file> [output_file] [--tz]")
        print("\nExamples:")
        print("  # Auto-generate output filename")
        print("  python convert_to_parquet.py data.csv")
        print("")
        print("  # Specify output filename")
        print("  python convert_to_parquet.py data.csv output.parquet")
        print("")
        print("  # Convert UTC timestamps to Pacific time")
        print("  python convert_to_parquet.py data.csv --tz")
        print("")
        print("  # GeoJSON input")
        print("  python convert_to_parquet.py data.geojson")
        print("\nSupported formats: CSV (with WKT or lat/lon), GeoJSON, Shapefile, etc.")
        sys.exit(1)

    input_file = sys.argv[1]
    output_file = None
    convert_tz = '--tz' in sys.argv

    # Check if output file specified
    if len(sys.argv) >= 3 and not sys.argv[2].startswith('--'):
        output_file = sys.argv[2]

    # Validate input file exists
    if not Path(input_file).exists():
        print(f"❌ Error: File not found: {input_file}")
        sys.exit(1)

    try:
        convert_to_parquet(input_file, output_file, convert_tz)
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == '__main__':
    main()
