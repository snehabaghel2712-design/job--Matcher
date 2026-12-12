# Job Matcher

**AI-Powered Resume Analysis, Job Matching and Skill Gap Detection System**

Job Matcher compares resume text with a target job description. It calculates a match score from the actual text, identifies skills shared with or missing from the role, recommends related job titles, and suggests a learning path.

## Project layout

| File or folder | Purpose |
| --- | --- |
| `app.py` | Starts Flask, serves the pages, and provides the analysis API. |
| `services/resume_parser.py` | Extracts selectable text from PDF and DOCX files in memory. |
| `services/matcher.py` | Calculates TF-IDF/cosine similarity, skill coverage, keyword overlap, and role suggestions. |
| `database/history.py` | Creates SQLite automatically and stores score summaries (not resume text). |
| `database/` | Holds the SQLite database created when Flask starts. |
| `models/job_data.json` | Editable role skill lists and learning suggestions. |
| `templates/` | The analysis form, results dashboard, and skill gap pages. |
| `static/css/style.css` | Responsive light/dark visual styles based on the supplied mockups. |
| `static/js/script.js` | File picker and drop handling, API connection, theme, and result rendering. |
| `static/uploads/` | Reserved upload folder; resumes are processed in memory and not saved here. |
| `requirements.txt` | Python packages needed to run the application. |

## Run on Windows PowerShell

Use Python 3.10 or newer. From the project folder, run:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
python app.py
```

Then open [http://127.0.0.1:5000](http://127.0.0.1:5000). The database is created automatically at `database/job_matcher.db` when the application starts.

If PowerShell blocks virtual environment activation, you can run the environment's Python directly instead:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

## Try a sample analysis

1. Open the app and click **Use sample role** to fill a Python Developer description.
2. Paste the resume text below, or upload a text-based PDF/DOCX resume under 5 MB.
3. Click **Analyse my resume**. Review the score and recommended roles, then open **Skill gap**.
4. Toggle **Dark mode**, refresh, and confirm the selected theme is remembered.

```text
Python developer with 4 years of experience building backend services with Python, Django, REST APIs, PostgreSQL and SQL.
Used Git and Docker for team projects. Comfortable analysing datasets with Pandas and writing unit tests.
Collaborated in an Agile team and communicated project updates to product stakeholders.
```

## API

- `POST /api/analyze` accepts multipart form fields `resume` (PDF/DOCX file) or `resume_text`, plus `job_description`. It returns score details, skills, role suggestions, and learning steps as JSON.
- `GET /api/history` returns the latest 10 saved analysis summaries. It never returns resume content.

Example PowerShell API request with a file:

```powershell
curl.exe -F "resume=@C:\path\to\resume.pdf" -F "job_description=Paste a full job description with requirements here..." http://127.0.0.1:5000/api/analyze
```

## How the score is calculated

- **Content similarity (45%)** uses scikit-learn TF-IDF vectors and cosine similarity on the resume and job description text.
- **Skills (35%)** is the share of skills detected in the job description that also appear in the resume.
- **Keywords (10%)** is the overlap of meaningful job-description words with the resume.
- **Experience (10%)** compares stated years when both the job and resume give a number. When the job has no numeric experience requirement, the score reflects whether years are stated.

Recommendations and skill learning items come from the editable `models/job_data.json` catalog. Expand that catalog to cover more occupations. Scores are explainable estimates for a college portfolio project, not a hiring decision.

## Privacy and limitations

Uploaded documents are read into memory and are not saved as files. The database stores only the analysis date, target role, score, and skill counts. Scanned/image-only PDFs need OCR, which is outside this first version; paste text from those resumes instead. The app uses a curated skill vocabulary, so add vocabulary terms and aliases in `services/matcher.py` as you expand it.
