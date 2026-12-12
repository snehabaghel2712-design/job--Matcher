"""Flask application for Job Matcher."""
from pathlib import Path
from io import BytesIO

from flask import Flask, jsonify, render_template, request, send_file
import pymupdf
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
    if job_description and len(job_description) < 40:
        return jsonify({"error": "If you add a job description, paste at least 40 characters for a useful comparison."}), 400
    if len(resume_text) < 40:
        return jsonify({"error": "The resume text is too short to analyse. Add more detail and try again."}), 400
    result = analyze_resume(resume_text, job_description)
    if result["overall_score"] is not None:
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


@app.post("/api/report.pdf")
def report_pdf():
    """Create a downloadable ATS summary PDF from the latest browser analysis."""
    data = request.get_json(silent=True) or {}
    report = data.get("ats_report") or {}
    doc = pymupdf.open()
    page = doc.new_page()
    y = 54
    def write(text, size=11, color=(0.12, 0.12, 0.22)):
        nonlocal y, page
        words = str(text).split()
        lines, current = [], ""
        for word in words:
            candidate = (current + " " + word).strip()
            if len(candidate) > 88 and current:
                lines.append(current)
                current = word
            else:
                current = candidate
        if current: lines.append(current)
        for line in lines:
            if y > 745:
                page = doc.new_page()
                y = 48
            page.insert_text((48, y), line, fontsize=size, color=color)
            y += size + 7
    write("Resume ATS Analysis Report", 20, (0.29, 0.22, 0.78))
    if data.get("overall_score") is None:
        write("General resume review — no job specific match score calculated.", 13)
    else:
        write(f"Target role: {data.get('target_role', 'Target role')}    Match score: {data.get('overall_score')}%", 13)
        write(f"Skills {data.get('scores', {}).get('skills', 0)}%  |  Experience {data.get('scores', {}).get('experience', 0)}%  |  Keywords {data.get('scores', {}).get('keywords', 0)}%")
    write("ATS CHECKS", 14, (0.29, 0.22, 0.78))
    write(f"Contact: email {'found' if report.get('contact', {}).get('email') else 'not detected'}, phone {'found' if report.get('contact', {}).get('phone') else 'not detected'}")
    write("Sections: " + ", ".join(f"{k} {'found' if v else 'not detected'}" for k, v in report.get('sections', {}).items()))
    write(f"ATS readiness estimate: {report.get('score', 0)}/100")
    write("Category scores and section detection are heuristic estimates, not a formal ATS vendor test.", 9)
    write("CATEGORY SCORES", 14, (0.29, 0.22, 0.78))
    for name, score in report.get("categories", {}).items():
        write(f"{name}: {score if score is not None else 'Not scored'}/100")
    write("SECTION REVIEW", 14, (0.29, 0.22, 0.78))
    for name, detail in report.get("section_analysis", {}).items():
        write(f"{name} — {detail.get('good', '')}")
        write(f"Missing: {detail.get('missing', '')}")
        write(f"Improve: {detail.get('improve', '')}")
    write("Formatting: " + report.get("formatting", "Text based resume analysis"))
    write("Keywords present: " + (", ".join(report.get("keywords_present", [])) or "No strong overlap detected"))
    write("Missing job keywords: " + (", ".join(report.get("keywords_missing", [])) or "None detected"))
    write("Missing technical skills: " + (", ".join(report.get("missing_skills", [])) or "None detected"))
    write("Missing qualifications: " + (", ".join(report.get("missing_qualifications", [])) or "None detected"))
    if report.get("tfidf_insights"):
        write("AI/NLP method: " + report["tfidf_insights"].get("model", "TF-IDF + cosine similarity"))
        write("High-weight terms found: " + (", ".join(report["tfidf_insights"].get("matched_terms", [])) or "None detected"))
        write("High-weight terms missing: " + (", ".join(report["tfidf_insights"].get("important_missing_terms", [])) or "None detected"))
    write("SUGGESTED IMPROVEMENTS", 14, (0.29, 0.22, 0.78))
    for item in report.get("weak_descriptions", []):
        write(f"Current: {item.get('current', '')}")
        write(f"Try: {item.get('suggestion', '')}")
    for item in report.get("suggestions", []): write("- " + item)
    write("A role match score, when present, estimates text similarity, skill coverage, keyword overlap, and stated experience.", 9)
    output = BytesIO(doc.tobytes())
    doc.close()
    output.seek(0)
    return send_file(output, mimetype="application/pdf", as_attachment=True, download_name="resume-analysis-report.pdf")


@app.post("/api/resume.pdf")
def improved_resume_pdf():
    """Export the user's edited resume draft as a simple, ATS-readable PDF."""
    data = request.get_json(silent=True) or {}
    content = str(data.get("content", ""))[:30000]
    template = data.get("template", "modern")
    styles = {"modern": ("helv", "hebo", 10.5, (0.12, 0.15, 0.22), (0.29, 0.22, 0.78)),
              "classic": ("tiro", "tibo", 10.8, (0.12, 0.15, 0.22), (0.12, 0.2, 0.34)),
              "compact": ("helv", "hebo", 9.2, (0.12, 0.15, 0.22), (0.75, 0.38, 0.12))}
    font, bold_font, font_size, text_color, accent = styles.get(template, styles["modern"])
    if not content.strip():
        return jsonify({"error": "Add resume content before downloading."}), 400
    doc = pymupdf.open()
    source_lines = content.splitlines()
    title_index = next((index for index, line in enumerate(source_lines) if line.strip()), None)
    title = (source_lines[title_index].strip() if title_index is not None else "Resume")[:48]
    page_number = 0
    page = None
    y = 0
    def add_page(first=False):
        nonlocal page_number, page, y
        page_number += 1
        page = doc.new_page()
        if first and template == "modern":
            page.draw_rect(pymupdf.Rect(0, 0, 612, 82), color=accent, fill=accent)
            page.insert_text((48, 50), title, fontsize=20, fontname=bold_font, color=(1, 1, 1))
            y = 105
        else:
            page.insert_text((48, 48), title if first else f"{title}  ·  {page_number}", fontsize=17 if first else 9, fontname=bold_font, color=accent)
            page.draw_line((48, 60), (564, 60), color=accent, width=1.5 if first else 0.6)
            y = 82 if first else 76
    add_page(first=True)
    if title_index is not None:
        source_lines = source_lines[title_index + 1:]
    heading_names = {"summary", "professional summary", "profile", "education", "skills", "technical skills", "experience", "work experience", "projects", "certifications", "contact", "personal information", "achievements"}
    max_chars = 94 if template == "compact" else 78 if template == "classic" else 86
    for original_line in source_lines:
        line = original_line.strip()
        if not line:
            y += 6
            continue
        is_heading = line.rstrip(":").lower() in heading_names or (len(line) < 42 and line.isupper())
        wrapped = []
        while len(line) > max_chars:
            cut = line.rfind(" ", 0, max_chars)
            cut = cut if cut > 0 else max_chars
            wrapped.append(line[:cut])
            line = line[cut:].lstrip()
        wrapped.append(line)
        if y + font_size + 7 > 750:
            add_page()
        if is_heading:
            y += 5
            page.insert_text((48, y), original_line.strip().rstrip(":"), fontsize=font_size + 1.5, fontname=bold_font, color=accent)
            y += font_size + 7
            page.draw_line((48, y - 3), (564, y - 3), color=accent, width=0.35)
        else:
            for wrapped_line in wrapped:
                if y + font_size + 6 > 750:
                    add_page()
                page.insert_text((48, y), wrapped_line, fontsize=font_size, fontname=font, color=text_color)
                y += font_size + (3 if template == "compact" else 5)
    output = BytesIO(doc.tobytes())
    doc.close()
    output.seek(0)
    return send_file(output, mimetype="application/pdf", as_attachment=True, download_name="improved-resume.pdf")


@app.errorhandler(RequestEntityTooLarge)
def file_too_large(_error):
    return jsonify({"error": "The file is larger than 5 MB. Choose a smaller resume."}), 413


@app.errorhandler(500)
def server_error(_error):
    return jsonify({"error": "Something went wrong while analysing this resume. Please try again."}), 500


if __name__ == "__main__":
    app.run(debug=True)
