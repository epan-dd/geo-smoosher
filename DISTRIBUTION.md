# 📦 How to Share Geo Smoosher with Your Team

## Quick Share Method

### Option 1: Zip and Share (Easiest)

1. **Create a zip file:**
   ```bash
   cd ~/Projects
   zip -r geo-smoosher.zip geo-smoosher -x "*.pyc" -x "__pycache__/*"
   ```

2. **Share via:**
   - Slack/Email
   - Company file share
   - Internal wiki/docs

3. **Tell teammates to:**
   ```
   1. Unzip geo-smoosher.zip
   2. Mac users: Double-click start.command
   3. Windows users: Double-click start.bat
   4. Browser opens automatically!
   ```

### Option 2: Git Repository (Best for Teams)

1. **Create internal git repo:**
   ```bash
   cd /Users/ericpan/Projects/geo-smoosher
   git init
   git add .
   git commit -m "Initial commit: Geo Smoosher v1.0"
   ```

2. **Push to company GitHub/GitLab:**
   ```bash
   git remote add origin https://github.com/yourcompany/geo-smoosher.git
   git push -u origin main
   ```

3. **Share repo URL** - teammates can:
   ```bash
   git clone https://github.com/yourcompany/geo-smoosher.git
   cd geo-smoosher
   # Mac: ./start.command
   # Windows: start.bat
   ```

---

## User Instructions (Copy/Paste for Teammates)

```
🗜️ GEO SMOOSHER - QUICK START

What it does:
Convert large geospatial CSV/JSON files to GeoParquet format for 10x faster loading in Kepler.gl

Setup (ONE TIME):
1. Make sure Python 3 is installed (check: python3 --version)
   - Mac: brew install python3  OR  download from python.org
   - Windows: download from python.org

2. Unzip geo-smoosher.zip to your Desktop

Usage:
Mac:    Double-click "start.command"
Windows: Double-click "start.bat"

→ Browser opens automatically
→ Drag your CSV/JSON file
→ Click "Convert to GeoParquet"
→ Download .parquet file
→ Drag into kepler.gl

Benefits:
✓ 76-96% smaller file sizes
✓ 10-50x faster loading in Kepler
✓ All data stays on your machine (no cloud/upload)
✓ Works offline

Troubleshooting:
- "Python not found": Install Python 3 first
- "Permission denied" (Mac): Run: chmod +x start.command
- Port already in use: Close other instances
```

---

## Advanced: Company Network Hosting

Want one central server instead of everyone running locally?

1. **Deploy on internal server:**
   ```bash
   # On company server
   cd /var/www/geo-smoosher
   git clone <your-repo>
   pip install -r requirements.txt

   # Run with production server
   gunicorn -w 4 -b 0.0.0.0:5000 app:app
   ```

2. **Access from anywhere:**
   - Team accesses: `http://internal-server:5000`
   - Same UI, shared server
   - IT can manage/monitor

---

## File Structure

```
geo-smoosher/
├── app.py                  # Flask web server
├── templates/
│   └── index.html         # Web UI
├── start.command          # Mac launcher
├── start.bat              # Windows launcher
├── convert_to_parquet.py  # CLI version (bonus)
├── requirements.txt       # Python dependencies
├── README.md             # Full documentation
└── DISTRIBUTION.md       # This file
```

---

## Version Updates

When you update the tool:

### If using Zip method:
1. Make changes
2. Create new zip
3. Send updated version to team

### If using Git:
```bash
# You make changes
git add .
git commit -m "Added feature X"
git push

# Teammates update
cd geo-smoosher
git pull
# Restart the server
```

---

## Security Notes

✅ **Safe for company data:**
- All processing happens locally on user's machine
- No data sent to cloud/external services
- Network traffic only: localhost (127.0.0.1)

✅ **IT-friendly:**
- Open source dependencies (Flask, GeoPandas)
- No executables or binaries
- Runs in Python sandbox

---

## Support

**Common Issues:**

Q: "Dependencies take forever to install"
A: Normal! GeoPandas has many dependencies. First run takes 3-5 minutes.

Q: "Mac says 'cannot be opened'"
A: Right-click start.command → Open → Confirm. (Mac security)

Q: "Windows blocked start.bat"
A: Right-click → Properties → Unblock → Apply

Q: "Port 5000 already in use"
A: Another instance running. Close it or edit app.py to use different port.

---

## Feedback

Found a bug? Want a feature? Open an issue in the repo or message the team!

**Current Version:** 1.0
**Last Updated:** 2025-10-16
