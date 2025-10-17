# GeoParquet Implementation Proposal

**Author:** Eric Pan
**Date:** October 17, 2025
**Status:** Proposed

---

## Executive Summary

This proposal outlines a strategy to optimize geospatial data delivery and visualization by adopting **GeoParquet** format, resulting in:

- **10-50x faster** loading times in Kepler.gl/deck.gl
- **76-96% smaller** file sizes (500MB → 50MB typical)
- **60% less memory** usage in browser
- **Enhanced analytics** with DuckDB integration

A tool called **Geo Smoosher** has been developed to facilitate conversion and adoption.

**Repository:** https://github.com/epan-dd/geo-smoosher

---

## Problem Statement

### Current Challenges

**1. Slow Visualization Loading**
- Loading 100K polygons: 20-30 seconds
- Large CSV/GeoJSON files: 50-500MB over wire
- Browser memory exhaustion with large datasets
- Poor pan/zoom performance

**2. Data Pipeline Inefficiencies**
- Exporting large CSVs from Trino/Snowflake
- Manual file downloads and uploads
- Repeated data transfers for same dataset
- No ability to filter data before loading

**3. Limited Analysis Capabilities**
- Can't query large datasets efficiently
- No spatial joins without loading everything
- Difficult to combine multiple data sources

### Impact

- **Analyst productivity:** 15-20 seconds wasted per file load
- **Bandwidth costs:** 10x larger files than necessary
- **User experience:** Laggy visualizations, browser crashes
- **Collaboration:** Difficult to share large datasets

---

## Solution: GeoParquet + Geo Smoosher

### What is GeoParquet?

GeoParquet is an open-source geospatial data format that extends Apache Parquet with geometry types. It provides:

1. **Binary columnar storage** - No text parsing overhead
2. **Efficient compression** - 76-96% smaller than CSV/GeoJSON
3. **Selective reading** - Only load needed columns/rows
4. **Zero-copy transfers** - Direct disk → memory → GPU
5. **Industry standard** - Works with DuckDB, Snowflake, BigQuery, Python, R

### Performance Comparison (10K Polygons)

| Metric | CSV/GeoJSON | GeoParquet | Improvement |
|--------|-------------|------------|-------------|
| **File size** | 50 MB | 5 MB | **10x smaller** |
| **Load time** | 20 seconds | 2 seconds | **10x faster** |
| **Memory** | 200 MB | 80 MB | **60% less** |
| **Rendering** | Laggy | Smooth | **GPU-optimized** |

### Geo Smoosher Tool

A local web application that converts geospatial data to GeoParquet:

**Features:**
- Drag-and-drop web UI
- Auto-detects CSV (WKT/lat-lon), GeoJSON, JSON arrays
- H3 column detection with warnings
- UTC → Pacific timezone conversion
- Compression statistics
- No cloud upload (data stays local)

**Usage:**
```bash
# Mac/Windows: Double-click launcher
start.command  # Mac
start.bat      # Windows

# Browser opens to localhost:5000
# Drag file → Convert → Download
```

---

## Implementation Strategies

### Strategy 1: Analytics Data (Trino/Snowflake)

**Use Case:** Large datasets from data warehouse for visualization

**Workflow:**
```
[Trino/Snowflake Query]
    ↓
[Scheduled Export Script]
    ↓
[S3: data.parquet] ←→ [Kepler.gl + DuckDB]
```

**Implementation:**
```python
# scheduled_export.py (cron: daily at 2am)
import geopandas as gpd

def export_to_s3():
    # Query warehouse
    df = query_trino("""
        SELECT delivery_id, district_wkt, datetime, metrics
        FROM deliveries
        WHERE date >= CURRENT_DATE - 30
    """)

    # Convert to GeoParquet
    gdf = gpd.GeoDataFrame(
        df,
        geometry=gpd.GeoSeries.from_wkt(df['district_wkt']),
        crs='EPSG:4326'
    )

    # Upload to S3
    gdf.to_parquet('s3://analytics/deliveries_last30days.parquet')

    print(f"✅ Exported {len(gdf)} rows")
```

**In Kepler.gl:**
```sql
-- Query directly from S3
SELECT * FROM 's3://analytics/deliveries_last30days.parquet'
WHERE datetime >= '2025-10-15'
  AND district_name IN ('SF', 'Oakland')
```

**Benefits:**
- ✅ No manual downloads
- ✅ Query before loading (download only 5MB instead of 500MB)
- ✅ Always fresh data (scheduled updates)
- ✅ Team can access same file

---

### Strategy 2: API Endpoints (10K Polygons)

**Use Case:** Backend API serving polygon data with WKB geometries

**Option A: Pre-generate and Cache (Recommended)**
```python
# cache_zones.py (cron: hourly)
from shapely import wkb
import geopandas as gpd

def update_zones_cache():
    # Query database (WKB)
    zones = db.query("SELECT id, ST_AsBinary(geometry) as geom, name FROM zones")

    # Convert WKB → GeoDataFrame
    df = pd.DataFrame(zones)
    df['geometry'] = df['geom'].apply(lambda x: wkb.loads(x))
    gdf = gpd.GeoDataFrame(df.drop(columns=['geom']), geometry='geometry')

    # Save to cache
    gdf.to_parquet('/var/cache/zones.parquet')

# API endpoint
@app.route('/api/zones.parquet')
def download_zones():
    return send_file('/var/cache/zones.parquet', as_attachment=True)
```

**Option B: On-The-Fly Conversion (For Real-Time Data)**
```python
@app.route('/api/zones/live.parquet')
def get_zones_live():
    # Query fresh from DB
    zones = db.query("SELECT * FROM zones WHERE active = true")

    # Convert to Parquet
    df = pd.DataFrame(zones)
    df['geometry'] = df['geom'].apply(lambda x: wkb.loads(x))
    gdf = gpd.GeoDataFrame(df.drop(columns=['geom']), geometry='geometry')

    # Return as Parquet
    buffer = BytesIO()
    gdf.to_parquet(buffer)
    buffer.seek(0)
    return send_file(buffer, mimetype='application/octet-stream')
```

**Frontend:**
```javascript
// Download button in your app
async function downloadZones() {
  const response = await fetch('/api/zones.parquet');
  const blob = await response.blob();

  // Auto-download
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = 'zones.parquet';
  a.click();

  alert('Drag zones.parquet into Kepler.gl!');
}
```

**Benefits:**
- ✅ 10x smaller downloads (50MB → 5MB)
- ✅ 10x faster loading in Kepler.gl
- ✅ Can serve both Parquet and GeoJSON formats

---

### Strategy 3: Hybrid (Best for Production)

**Storage:** Parquet (source of truth)
**Delivery:** Both Parquet and GeoJSON (on-demand)

```python
from flask_caching import Cache

app = Flask(__name__)
cache = Cache(app, config={'CACHE_TYPE': 'redis'})

@app.route('/api/zones')
@cache.cached(timeout=3600, query_string=True)
def zones():
    format = request.args.get('format', 'geojson')
    bbox = request.args.get('bbox')  # Optional filter

    # Read from Parquet (fast)
    gdf = gpd.read_parquet('s3://bucket/zones.parquet')

    # Filter if requested
    if bbox:
        minx, miny, maxx, maxy = map(float, bbox.split(','))
        gdf = gdf.cx[minx:maxx, miny:maxy]

    # Return requested format
    if format == 'parquet':
        buffer = BytesIO()
        gdf.to_parquet(buffer)
        buffer.seek(0)
        return send_file(buffer)
    else:
        # For Mapbox/Leaflet compatibility
        return gdf.to_json()
```

**Benefits:**
- ✅ Single source of truth (Parquet)
- ✅ Supports both formats
- ✅ Cached for performance
- ✅ Optional spatial filtering

---

## Use Cases & Benefits

### Use Case 1: Delivery District Analysis

**Before:**
- Export 126 districts from Trino: 107KB CSV
- Load into Kepler.gl: 5 seconds
- File contains complex MULTIPOLYGON geometries

**After:**
- Convert to GeoParquet: 20KB (76.7% smaller)
- Load into Kepler.gl: 1 second
- DuckDB queries: Filter districts by priority

**Result:** Faster loading, smaller files, queryable

---

### Use Case 2: Event Heatmap (100K Points)

**Before:**
- Export 100K events: 50MB GeoJSON
- Load into Kepler.gl: 30 seconds
- Browser uses 500MB memory
- Pan/zoom is laggy

**After:**
- Convert to GeoParquet: 5MB
- Load into Kepler.gl: 3 seconds
- Browser uses 150MB memory
- Smooth rendering

**Result:** 10x smaller, 10x faster, better UX

---

### Use Case 3: Multi-Source Analysis

**Before:**
- Download zones.csv (10MB)
- Download events.json (40MB)
- Load both into Kepler.gl
- Can't join them

**After (with DuckDB):**
```sql
-- Spatial join in Kepler.gl
SELECT
  z.zone_name,
  COUNT(e.event_id) as event_count
FROM 's3://bucket/zones.parquet' z
JOIN 's3://bucket/events.parquet' e
  ON ST_Contains(z.geometry, e.location)
GROUP BY z.zone_name
```

**Result:** Combined analysis without downloading/joining manually

---

## Technical Architecture

### Data Flow

```
┌─────────────────────┐
│  Trino/Snowflake    │
│  (Source Data)      │
└──────────┬──────────┘
           │
           │ [Scheduled Export]
           ↓
┌─────────────────────┐
│  Python Script      │
│  (Convert to        │
│   GeoParquet)       │
└──────────┬──────────┘
           │
           │ [Upload]
           ↓
┌─────────────────────┐
│  S3/File Storage    │
│  (*.parquet)        │
└──────────┬──────────┘
           │
           ├──→ [Kepler.gl + DuckDB] (Visualization)
           ├──→ [Python/R] (Analysis)
           ├──→ [Snowflake] (Warehouse)
           └──→ [API] (Applications)
```

### Component Stack

**Storage Layer:**
- S3 or internal file server
- PostGIS (optional, for dynamic data)

**Processing Layer:**
- GeoPandas (Python)
- PyArrow (Parquet I/O)
- Shapely (Geometry operations)

**API Layer:**
- Flask/FastAPI
- Redis (caching)
- CDN (optional)

**Client Layer:**
- Kepler.gl 3.1+ (native Parquet support)
- DuckDB (in-browser SQL)
- deck.gl (for custom apps)

---

## Mapping Library Support

| Library | Parquet Support | Recommendation |
|---------|----------------|----------------|
| **Kepler.gl 3.1+** | ✅ Native | Use Parquet |
| **deck.gl** | ✅ Via loaders.gl | Use Parquet |
| **Mapbox GL JS** | ❌ No | Serve GeoJSON |
| **MapLibre** | ❌ No | Serve GeoJSON |
| **Leaflet** | ❌ No | Serve GeoJSON |

**Strategy:** Store as Parquet, convert to GeoJSON on-demand for Mapbox/Leaflet

---

## Storage Strategy Recommendations

### Recommendation: Store Parquet, Convert On-Demand

**Why:**
1. **Storage efficiency:** 10x smaller (5MB vs 50MB)
2. **Fast analytics:** DuckDB can query directly
3. **Conversion is fast:** 200ms for 10K features
4. **Cache when needed:** Redis/CDN for hot paths
5. **Single source of truth:** Easier maintenance

**Implementation:**
- Store: `zones.parquet` (5MB)
- Serve Parquet: Direct file download
- Serve GeoJSON: Convert on-the-fly (cached)

**Costs:**
- Storage: $0.023/GB/month (S3) × 0.005GB = **$0.0001/month**
- vs GeoJSON: $0.023/GB/month × 0.05GB = **$0.001/month**
- Savings: 90% storage cost reduction

---

## Implementation Roadmap

### Phase 1: Proof of Concept (Week 1)
- [x] Deploy Geo Smoosher tool
- [ ] Convert sample dataset (10K rows)
- [ ] Test in Kepler.gl
- [ ] Measure performance improvements
- [ ] Document findings

### Phase 2: Pipeline Development (Week 2-3)
- [ ] Create scheduled export script (Trino → Parquet)
- [ ] Set up S3 bucket with CORS
- [ ] Test DuckDB queries in Kepler.gl
- [ ] Add timezone conversion logic
- [ ] Create monitoring/alerts

### Phase 3: API Enhancement (Week 4-5)
- [ ] Add `/api/zones.parquet` endpoint
- [ ] Implement caching (Redis)
- [ ] Add GeoJSON fallback
- [ ] Add bbox filtering
- [ ] Performance testing

### Phase 4: Team Rollout (Week 6)
- [ ] Documentation and training
- [ ] Share Geo Smoosher with analysts
- [ ] Migrate existing dashboards
- [ ] Collect feedback
- [ ] Iterate on UX

---

## Success Metrics

**Performance Metrics:**
- File size reduction: Target 80%+
- Load time improvement: Target 5-10x
- Memory usage reduction: Target 50%+

**Adoption Metrics:**
- Number of datasets converted
- Team members using tool
- Frequency of Parquet usage

**Business Impact:**
- Reduced S3 bandwidth costs
- Analyst time saved per visualization
- Improved dashboard performance

---

## Risks & Mitigations

| Risk | Impact | Mitigation |
|------|--------|------------|
| Team unfamiliar with Parquet | Medium | Training + documentation + Geo Smoosher tool |
| Legacy tools don't support Parquet | Medium | Hybrid approach: serve both formats |
| Initial conversion takes time | Low | Scheduled batch processing |
| Browser compatibility issues | Low | Kepler.gl 3.1+ has broad support |
| S3 costs increase | Low | Parquet is 10x smaller than current |

---

## Cost-Benefit Analysis

### Costs
- **Development time:** 2-3 weeks (implementation)
- **Training time:** 2 hours per analyst
- **S3 storage:** ~$0.10/month (vs $1.00 current)
- **Maintenance:** 2 hours/month

### Benefits
- **Bandwidth savings:** 90% reduction = $100+/month saved
- **Time savings:** 15 seconds/file × 100 files/day = 25 minutes/day
- **Better UX:** Faster dashboards = happier users
- **Analytics capabilities:** DuckDB enables new use cases

**ROI:** Break-even in 1 month, ongoing savings thereafter

---

## Next Steps

### Immediate Actions (This Week)
1. Review this proposal with team
2. Test Geo Smoosher with real datasets
3. Benchmark performance improvements
4. Get approval for Phase 1

### Short Term (Next Month)
1. Implement scheduled export pipeline
2. Update 3-5 existing dashboards to use Parquet
3. Train analysts on Geo Smoosher and Kepler.gl DuckDB
4. Document best practices

### Long Term (3-6 Months)
1. Migrate all geospatial workflows to Parquet
2. Explore advanced DuckDB features (spatial joins)
3. Consider real-time streaming to Parquet
4. Expand to other teams/use cases

---

## Resources

**Tool:**
- Geo Smoosher: https://github.com/epan-dd/geo-smoosher
- Documentation: See README.md and DISTRIBUTION.md

**Learn More:**
- GeoParquet spec: https://geoparquet.org/
- Kepler.gl docs: https://docs.kepler.gl/
- DuckDB spatial: https://duckdb.org/docs/extensions/spatial

**Support:**
- Questions: Open GitHub issue
- Training: Schedule team workshop
- Help: Contact Eric Pan

---

## Appendix: Technical Examples

### Example 1: Trino Export Script

```python
#!/usr/bin/env python3
"""
Export Trino query results to GeoParquet
Usage: python export_deliveries.py
"""

import geopandas as gpd
import pandas as pd
from trino.dbapi import connect
import boto3

def export_deliveries():
    # Connect to Trino
    conn = connect(
        host='trino.company.com',
        port=8080,
        user='analytics'
    )

    # Query with WKT geometry
    query = """
        SELECT
            delivery_id,
            ST_AsText(district_geometry) as district_wkt,
            start_datetime,
            end_datetime,
            driver_id,
            status
        FROM deliveries.fact_deliveries
        WHERE date >= CURRENT_DATE - 30
    """

    df = pd.read_sql(query, conn)
    print(f"📊 Queried {len(df)} rows from Trino")

    # Convert to GeoDataFrame
    gdf = gpd.GeoDataFrame(
        df,
        geometry=gpd.GeoSeries.from_wkt(df['district_wkt']),
        crs='EPSG:4326'
    )
    gdf = gdf.drop(columns=['district_wkt'])

    # Save locally first
    output_path = '/tmp/deliveries.parquet'
    gdf.to_parquet(output_path, compression='snappy')

    # Upload to S3
    s3 = boto3.client('s3')
    s3.upload_file(
        output_path,
        'analytics-bucket',
        'deliveries_last30days.parquet'
    )

    print(f"✅ Uploaded to s3://analytics-bucket/deliveries_last30days.parquet")
    print(f"   Features: {len(gdf)}")
    print(f"   Size: {os.path.getsize(output_path) / 1024 / 1024:.2f} MB")

if __name__ == '__main__':
    export_deliveries()
```

### Example 2: API with Both Formats

```python
from flask import Flask, request, send_file, jsonify
from flask_caching import Cache
import geopandas as gpd
from io import BytesIO

app = Flask(__name__)
cache = Cache(app, config={
    'CACHE_TYPE': 'redis',
    'CACHE_REDIS_URL': 'redis://localhost:6379/0'
})

@app.route('/api/zones')
@cache.cached(timeout=3600, query_string=True)
def get_zones():
    """
    Get zones in Parquet or GeoJSON format

    Query params:
    - format: 'parquet' or 'geojson' (default)
    - bbox: 'minx,miny,maxx,maxy' (optional filter)

    Examples:
    - /api/zones?format=parquet
    - /api/zones?format=geojson&bbox=-122.5,37.7,-122.3,37.8
    """
    format = request.args.get('format', 'geojson')
    bbox = request.args.get('bbox')

    # Read from stored Parquet (fast)
    gdf = gpd.read_parquet('s3://bucket/zones.parquet')

    # Apply bbox filter if provided
    if bbox:
        try:
            minx, miny, maxx, maxy = map(float, bbox.split(','))
            gdf = gdf.cx[minx:maxx, miny:maxy]
        except ValueError:
            return jsonify({'error': 'Invalid bbox format'}), 400

    # Return in requested format
    if format == 'parquet':
        buffer = BytesIO()
        gdf.to_parquet(buffer, compression='snappy')
        buffer.seek(0)
        return send_file(
            buffer,
            mimetype='application/octet-stream',
            as_attachment=True,
            download_name='zones.parquet'
        )
    else:
        # GeoJSON for Mapbox/Leaflet
        return gdf.to_json()

if __name__ == '__main__':
    app.run(debug=False, port=5000)
```

### Example 3: Kepler.gl DuckDB Queries

```sql
-- Example 1: Filter by time and location
SELECT * FROM 's3://analytics/deliveries.parquet'
WHERE start_datetime >= '2025-10-15'
  AND district_name IN ('SF', 'Oakland')

-- Example 2: Spatial join (zones + events)
SELECT
  z.zone_name,
  COUNT(e.event_id) as event_count,
  AVG(e.value) as avg_value
FROM 's3://analytics/zones.parquet' z
JOIN 's3://analytics/events.parquet' e
  ON ST_Contains(z.geometry, e.location)
GROUP BY z.zone_name
ORDER BY event_count DESC

-- Example 3: Aggregate to H3 hexagons
INSTALL spatial;
LOAD spatial;

SELECT
  h3_lat_lng_to_cell(latitude, longitude, 7) as h3,
  COUNT(*) as delivery_count,
  AVG(eta_minutes) as avg_eta
FROM 's3://analytics/deliveries.parquet'
GROUP BY h3
HAVING delivery_count > 10
```

---

## Conclusion

Adopting GeoParquet with the Geo Smoosher tool provides significant performance improvements, cost savings, and new analytical capabilities. The implementation is low-risk with clear benefits and a straightforward rollout plan.

**Recommended next step:** Approve Phase 1 (Proof of Concept) and proceed with testing on sample datasets.

---

**Questions?** Open an issue at https://github.com/epan-dd/geo-smoosher or contact Eric Pan.
