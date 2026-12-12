"""Flask application for Job Matcher."""
from pathlib import Path

from flask import Flask, jsonify, render_template, request
from flask_cors import CORS
from werkzeug.exceptions import RequestEntityTooLarge

from database.history import initialize_database, recent_analyses, save_analysis
from services.matcher import analyze_resume
from services.resume_parser import ResumeParseError, extract_resume_text

BASE_DIR = Path(__file__).resolve().parent
UPLOAD_FOLDER = BASE_DIR / "static" / "uploads"
MAX_FILE_SIZE = 5 * 1024 * 1024

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = MAX_FILE_SIZE
app.config["UPLOAD_FOLDER"] = str(UPLOAD_FOLDER)
CORS(app, resources={r"/api/*": {"origins": ["http://localhost:5000", "http://127.0.0.1:5000"]}})

UPLOAD_FOLDER.mkdir(parents=True, exist_ok=True)
initialize_database()


@app.get("/")
def index():
    return render_template("index.html")


@app.get("/results")
def results_page():
    return render_template("results.html")


@app.get("/skill-gap")
def skill_gap_page():
    return render_template("skill_gap.html")


@app.post("/api/analyze")
def analyze_api():
    """Read a resume and job description, score them, and save a summary."""
    uploaded_file = request.files.get("resume")
    resume_text = request.form.get("resume_text", "").strip()
    job_description = request.form.get("job_description", "").strip()

    if uploaded_file and uploaded_file.filename:
        try:
            resume_text = extract_resume_text(uploaded_file)
        except ResumeParseError as error:
            return jsonify({"error": str(error)}), 400

    if not resume_text:
        return jsonify({"error": "Upload a resume or paste your resume text."}), 400
    if not job_description:
        return jsonify({"error": "Paste the target job description."}), 400
    if len(resume_text) < 40:
        return jsonify({"error": "The resume text is too short to analyse. Add more detail and try again."}), 400
    if len(job_description) < 40:
        return jsonify({"error": "The job description is too short. Paste the full description and try again."}), 400

    result = analyze_resume(resume_text, job_description)
    save_analysis(
        role=result["target_role"],
        score=result["overall_score"],
        skill_count=len(result["skills_you_have"]),
        gap_count=len(result["skills_to_add"]),
    )
    return jsonify(result)


@app.get("/api/history")
def history_api():
    """Return recent score summaries without storing or returning resume text."""
    return jsonify({"analyses": recent_analyses()})


@app.errorhandler(RequestEntityTooLarge)
def file_too_large(_error):
    return jsonify({"error": "The file is larger than 5 MB. Choose a smaller resume."}), 413


@app.errorhandler(500)
def server_error(_error):
    return jsonify({"error": "Something went wrong while analysing this resume. Please try again."}), 500


if __name__ == "__main__":
    app.run(debug=True)
