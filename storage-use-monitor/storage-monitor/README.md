# Storage Use Monitor

## Overview
A local dashboard that shows where disk space goes and estimates when a drive will be full.

## Features
- Drive capacity bar with an adjustable warning level
- Folder scan: space by file type, largest files, old files, duplicates (SHA-256), CSV export
- Forecast of days until full (Theil-Sen regression)
- Detection of unusual usage jumps (Isolation Forest)
- Daily readings you can record, or upload as CSV
- Read-only scanning: your files are never changed or deleted

## Tech Stack
Python 3.9+, Streamlit, pandas, NumPy, scikit-learn, Plotly

## Project Structure
    app.py              Streamlit interface
    monitor.py          Scanning, duplicates, forecast, anomalies
    generate_data.py    Sample history and demo folder generator
    data/               Sample CSV and demo files
    requirements.txt

## Setup and Run
    python -m venv venv
    source venv/bin/activate        # Windows: venv\Scripts\activate
    pip install -r requirements.txt
    streamlit run app.py

Open http://localhost:8501. To rebuild the sample data: `python generate_data.py`.

## Notes
- Sample history is synthetic (a 512 GB drive). The capacity bar shows your real drive.
- Readings are saved only when you click "Record today's reading". Use one drive per history.
- The forecast assumes recent growth continues.
