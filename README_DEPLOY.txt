SEO Auditor — GitHub & Desktop Run Guide
======================================

Note: This app uses Python Tkinter for its desktop UI, so GitHub alone does not
host it as a live browser website. Anyone can download/clone this repo to their
computer and run it locally, or build a Windows .exe from it.

Run Locally (Windows / macOS / Linux)
-------------------------------------
1. Install Python 3 (with Tkinter included) if not already installed.
2. Open a terminal/command prompt inside the project folder.
3. Install dependencies:
   pip install -r requirements.txt
4. Start the app:
   python app.py

Build a Windows .exe (Optional)
-------------------------------
1. Install PyInstaller:
   pip install pyinstaller
2. Build standalone executable:
   python -m PyInstaller --onefile --windowed --name "SEO_Auditor" app.py
3. Find SEO_Auditor.exe inside the dist folder.
