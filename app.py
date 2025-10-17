#!/usr/bin/env python3
"""
Geo Smoosher Web Server
Local web app for converting geospatial data to GeoParquet
"""

from flask import Flask, render_template, request, send_file, jsonify
import geopandas as gpd
import pandas as pd
from pathlib import Path
import tempfile
import os
import webbrowser
from threading import Timer
import pytz
from datetime import datetime

app = Flask(__name__)

# Configure upload folder
UPLOAD_FOLDER = tempfile.gettempdir()
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 500 * 1024 * 1024  # 500MB max


def convert_timezone(gdf, from_tz='UTC', to_tz='America/Los_Angeles'):
    """Convert datetime columns from one timezone to another."""
    datetime_cols = []
    for col in gdf.columns:
        if 'datetime' in col.lower() or 'time' in col.lower():
            try:
                pd.to_datetime(gdf[col], errors='raise')
                datetime_cols.append(col)
            except:
                pass

    for col in datetime_cols:
        try:
            dt_series = pd.to_datetime(gdf[col], utc=True)
            gdf[f'{col}_local'] = dt_series.dt.tz_convert(to_tz)
        except Exception as e:
            print(f"Warning: Could not convert {col}: {e}")

    return gdf


@app.route('/')
def index():
    """Serve the main page."""
    return render_template('index.html')


@app.route('/convert', methods=['POST'])
def convert():
    """Handle file upload and conversion."""
    try:
        if 'file' not in request.files:
            return jsonify({'error': 'No file provided'}), 400

        file = request.files['file']
        if file.filename == '':
            return jsonify({'error': 'No file selected'}), 400

        # Get conversion options
        convert_tz = request.form.get('convert_tz') == 'true'
        geom_col = request.form.get('geom_column')
        lat_col = request.form.get('lat_column')
        lon_col = request.form.get('lon_column')

        # Save uploaded file
        input_path = os.path.join(app.config['UPLOAD_FOLDER'], file.filename)
        file.save(input_path)

        # Read and convert the file
        if file.filename.endswith('.csv'):
            df = pd.read_csv(input_path)

            # Check for H3 columns first
            h3_cols = []
            for col in df.columns:
                if 'h3' in col.lower():
                    # Check if values look like H3 indices
                    sample = df[col].dropna().iloc[0] if len(df[col].dropna()) > 0 else None
                    if sample and isinstance(sample, str) and len(sample) == 15:
                        h3_cols.append(col)

            if h3_cols:
                return jsonify({
                    'error': f'⬡ H3 index column detected: {", ".join(h3_cols)}\n\n'
                            f'💡 Good news: You don\'t need to convert H3 data!\n\n'
                            f'H3 indices are already optimized for visualization.\n'
                            f'Just load your CSV directly into Kepler.gl and:\n'
                            f'  1. Select "H3" as the layer type\n'
                            f'  2. Choose your H3 column\n'
                            f'  3. Done! Renders hexagons automatically\n\n'
                            f'Converting to polygons would:\n'
                            f'  ❌ Make file 10-50x larger\n'
                            f'  ❌ Lose H3\'s spatial indexing benefits\n'
                            f'  ❌ Slow down rendering\n\n'
                            f'Keep using H3! 🚀'
                }), 400

            # Find geometry column or use provided one
            if not geom_col or geom_col == '':
                for col in df.columns:
                    if 'geom' in col.lower() or 'wkt' in col.lower():
                        sample = df[col].dropna().iloc[0] if len(df[col].dropna()) > 0 else None
                        if sample and isinstance(sample, str) and (
                            'POINT' in sample or 'POLYGON' in sample or
                            'MULTIPOLYGON' in sample or 'LINESTRING' in sample
                        ):
                            geom_col = col
                            break

            if geom_col and geom_col in df.columns:
                # WKT geometry
                gdf = gpd.GeoDataFrame(
                    df,
                    geometry=gpd.GeoSeries.from_wkt(df[geom_col]),
                    crs='EPSG:4326'
                )
                gdf = gdf.drop(columns=[geom_col])
            else:
                # Try lat/lon
                if not lat_col or lat_col == '':
                    for col in df.columns:
                        if 'lat' in col.lower() and 'lon' not in col.lower():
                            lat_col = col
                if not lon_col or lon_col == '':
                    for col in df.columns:
                        if 'lon' in col.lower() or 'lng' in col.lower():
                            lon_col = col

                if lat_col and lon_col and lat_col in df.columns and lon_col in df.columns:
                    gdf = gpd.GeoDataFrame(
                        df,
                        geometry=gpd.points_from_xy(df[lon_col], df[lat_col]),
                        crs='EPSG:4326'
                    )
                else:
                    return jsonify({
                        'error': 'Could not find geometry column (WKT) or coordinate columns (lat/lon)'
                    }), 400
        else:
            # GeoJSON or other formats
            try:
                gdf = gpd.read_file(input_path)
            except Exception as e:
                # Check if it's a JSON array (not GeoJSON)
                if file.filename.endswith('.json'):
                    try:
                        import json
                        with open(input_path, 'r') as f:
                            data = json.load(f)

                        if isinstance(data, list):
                            # It's a JSON array with lat/lon, not GeoJSON
                            df = pd.DataFrame(data)

                            # Try to find lat/lon columns
                            lat_col = None
                            lon_col = None
                            for col in df.columns:
                                col_lower = col.lower()
                                if 'lat' in col_lower and 'lon' not in col_lower:
                                    lat_col = col
                                if 'lon' in col_lower or 'lng' in col_lower:
                                    lon_col = col

                            if lat_col and lon_col:
                                print(f"   Detected JSON array with {lat_col}, {lon_col}")
                                gdf = gpd.GeoDataFrame(
                                    df,
                                    geometry=gpd.points_from_xy(df[lon_col], df[lat_col]),
                                    crs='EPSG:4326'
                                )
                            else:
                                return jsonify({
                                    'error': f'❌ JSON array detected, but missing lat/lon columns.\n\n'
                                            f'Found columns: {", ".join(df.columns)}\n\n'
                                            f'Expected: columns named "latitude" and "longitude" (or similar)\n\n'
                                            f'💡 Tip: This file is only {len(df)} rows - you can load it directly into Kepler.gl!'
                                }), 400
                        else:
                            # Not an array, show original error with helpful context
                            return jsonify({
                                'error': f'❌ Unsupported JSON format.\n\n'
                                        f'Expected:\n'
                                        f'• GeoJSON (with "type": "FeatureCollection")\n'
                                        f'• JSON array with lat/lon: [{{"latitude": 37.7, "longitude": -122.4, ...}}]\n\n'
                                        f'Got: {type(data).__name__}\n\n'
                                        f'Original error: {str(e)}'
                            }), 400
                    except json.JSONDecodeError as json_err:
                        return jsonify({
                            'error': f'❌ Invalid JSON file: {str(json_err)}'
                        }), 400
                else:
                    # Non-JSON file, show helpful error
                    return jsonify({
                        'error': f'❌ Unsupported file format.\n\n'
                                f'Supported formats:\n'
                                f'• CSV with WKT geometry or lat/lon columns\n'
                                f'• GeoJSON (.json, .geojson)\n'
                                f'• JSON arrays with lat/lon\n\n'
                                f'Your file: {file.filename}\n\n'
                                f'Original error: {str(e)}'
                    }), 400

        # Convert timezones if requested
        if convert_tz:
            gdf = convert_timezone(gdf)

        # Write as GeoParquet
        output_filename = Path(file.filename).stem + '.parquet'
        output_path = os.path.join(app.config['UPLOAD_FOLDER'], output_filename)
        gdf.to_parquet(output_path, compression='snappy')

        # Get file stats
        input_size = os.path.getsize(input_path) / 1024 / 1024
        output_size = os.path.getsize(output_path) / 1024 / 1024
        compression_ratio = (1 - output_size / input_size) * 100

        # Clean up input file
        os.remove(input_path)

        # Determine if file got larger or smaller
        is_larger = compression_ratio < 0

        return jsonify({
            'success': True,
            'filename': output_filename,
            'input_size': round(input_size, 2),
            'output_size': round(output_size, 2),
            'compression': round(compression_ratio, 1),
            'is_larger': is_larger,
            'features': len(gdf)
        })

    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


@app.route('/download/<filename>')
def download(filename):
    """Download the converted file."""
    try:
        file_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        response = send_file(
            file_path,
            as_attachment=True,
            download_name=filename
        )

        # Clean up file after sending
        @response.call_on_close
        def cleanup():
            try:
                if os.path.exists(file_path):
                    os.remove(file_path)
            except:
                pass

        return response
    except Exception as e:
        return jsonify({'error': str(e)}), 500


def open_browser():
    """Open browser after a short delay."""
    webbrowser.open('http://localhost:5000')


if __name__ == '__main__':
    print("🗜️  Starting Geo Smoosher...")
    print("📍 Server running at: http://localhost:5000")
    print("🌐 Opening browser...")
    print("\n💡 Press Ctrl+C to stop the server\n")

    # Open browser after 1 second
    Timer(1, open_browser).start()

    # Run the Flask app
    app.run(debug=False, port=5000, threaded=True)
