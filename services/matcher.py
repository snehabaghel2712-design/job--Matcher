"""Resume/job matching calculations using TF-IDF, cosine similarity, and skills."""
import json
import re
import urllib.parse
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

MODEL_FILE = Path(__file__).resolve().parents[1] / "models" / "job_data.json"
with MODEL_FILE.open(encoding="utf-8") as model_file:
    JOB_DATA = json.load(model_file)

# Include common spelling and acronym variants used in real resumes.
SKILL_ALIASES = {
    "Node.js": ["node.js", "nodejs"], "C++": ["c++"], "C#": ["c#", "c sharp"],
    "scikit-learn": ["scikit-learn", "sklearn"], "Machine learning": ["machine learning", "ml"],
    "Data analysis": ["data analysis", "data analytics"], "REST APIs": ["rest api", "rest apis", "restful api", "restful apis"],
    "Unit testing": ["unit testing", "unit tests", "pytest", "junit"], "CI/CD": ["ci/cd", "continuous integration", "continuous delivery"],
    "HTML": ["html", "html5"], "CSS": ["css", "css3"], "SQL": ["sql"],
}
ALL_SKILLS = list(dict.fromkeys(
    skill for role in JOB_DATA["roles"] for skill in role["skills"]
))
ALL_SKILLS += [
    "JavaScript", "TypeScript", "Java", "C++", "C#", "NoSQL", "MongoDB", "MySQL", "PostgreSQL",
    "Angular", "Vue", "Express", "FastAPI", "GraphQL", "NumPy", "Power BI", "Excel", "Kubernetes",
    "Azure", "GCP", "Linux", "Jest", "TensorFlow", "ETL", "Spark", "Agile", "Problem solving",
    "Statistics", "Leadership", "Project management", "Communication", "PyTorch", "Tableau", "scikit-learn",
]
ALL_SKILLS = list(dict.fromkeys(ALL_SKILLS))
STOP_WORDS = {
    "with", "have", "will", "this", "that", "your", "from", "role", "work", "team", "years", "experience",
    "skills", "ability", "strong", "using", "into", "about", "such", "their", "what", "which", "they",
    "must", "plus", "good", "looking", "required", "responsibilities", "preferred", "including", "across",
}


def _contains_phrase(text, phrase):
    """Match a skill as a phrase instead of as a partial word (C++ and C# included)."""
    escaped = re.escape(phrase.strip())
    return re.search(r"(?<![\w])" + escaped + r"(?![\w])", text, flags=re.IGNORECASE) is not None


def detect_skills(text):
    found = []
    for skill in ALL_SKILLS:
        phrases = SKILL_ALIASES.get(skill, [skill])
        if any(_contains_phrase(text, phrase) for phrase in phrases):
            found.append(skill)
    return found


def _cosine_score(resume_text, job_text):
    vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), sublinear_tf=True)
    try:
        matrix = vectorizer.fit_transform([resume_text, job_text])
    except ValueError:
        return 0
    return round(float(cosine_similarity(matrix[0:1], matrix[1:2])[0][0]) * 100)


def _keyword_score(resume_text, job_text):
    job_terms = set(re.findall(r"\b[a-zA-Z][a-zA-Z0-9+#.\-]{2,}\b", job_text.lower())) - STOP_WORDS
    resume_terms = set(re.findall(r"\b[a-zA-Z][a-zA-Z0-9+#.\-]{2,}\b", resume_text.lower()))
    if not job_terms:
        return 0
    return round(100 * len(job_terms & resume_terms) / len(job_terms))


def _experience_score(resume_text, job_text):
    """Compare stated years of experience when the job gives a year requirement."""
    requirement = re.search(r"(\d{1,2})\s*\+?\s*(?:years?|yrs?)\s+(?:of\s+)?(?:relevant\s+)?experience", job_text, re.I)
    candidate_years = re.search(r"(\d{1,2})\s*\+?\s*(?:years?|yrs?)\s+(?:of\s+)?(?:professional\s+)?experience", resume_text, re.I)
    if requirement and candidate_years:
        needed = int(requirement.group(1))
        stated = int(candidate_years.group(1))
        return min(100, round(stated / max(needed, 1) * 100))
    if requirement:
        return 35 if re.search(r"\b(intern|internship|entry.level|graduate|junior)\b", resume_text, re.I) else 55
    if candidate_years:
        return 80
    return 60


def _target_role(job_text):
    # Prefer a known role title, even when it appears in a longer first line.
    for role in JOB_DATA["roles"]:
        if role["name"].lower() in job_text.lower():
            return role["name"]
    first_line = next((line.strip(" •\t-:") for line in job_text.splitlines() if line.strip()), "")
    role_terms = ("developer", "engineer", "analyst", "manager", "designer", "scientist", "consultant", "specialist", "architect")
    if first_line and len(first_line) <= 60 and any(term in first_line.lower() for term in role_terms):
        return first_line
    return "Target role"


def _role_recommendations(resume_skills, target_role, target_score):
    recommendations = []
    for role in JOB_DATA["roles"]:
        role_skills = role["skills"]
        overlap = len(set(resume_skills) & set(role_skills))
        score = round(100 * overlap / len(role_skills)) if role_skills else 0
        if role["name"].lower() == target_role.lower():
            score = target_score
        recommendations.append({
            "name": role["name"], "score": score,
            "shared_skills": [skill for skill in role_skills if skill in resume_skills][:4],
        })
    # Keep the user's selected target visible alongside adjacent role suggestions.
    if not any(item["name"].lower() == target_role.lower() for item in recommendations):
        recommendations.append({"name": target_role, "score": target_score, "shared_skills": resume_skills[:4]})
    recommendations.sort(key=lambda item: (item["name"].lower() == target_role.lower(), item["score"]), reverse=True)
    return recommendations[:5]


def _learning_items(missing_skills):
    learning = JOB_DATA["skill_learning"]
    items = []
    for index, skill in enumerate(missing_skills[:8]):
        info = learning.get(skill, learning["default"])
        priority = "high" if index < 2 else "medium" if index < 5 else "low"
        items.append({"skill": skill, "priority": priority, "hours": 4 if priority == "high" else 3 if priority == "medium" else 2,
                      "resource_url": "https://www.google.com/search?q=" + urllib.parse.quote(skill + " official learning tutorial"), **info})
    return items


def _ats_report(resume_text, job_text, resume_skills, job_skills):
    lower = resume_text.lower()
    contact = {"email": bool(re.search(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}", resume_text)),
               "phone": bool(re.search(r"(?:\+?\d[\d ().-]{7,}\d)", resume_text))}
    sections = {"Experience": bool(re.search(r"\b(experience|employment|work history)\b", lower)),
                "Education": bool(re.search(r"\b(education|university|college|degree)\b", lower)),
                "Skills": bool(re.search(r"\b(skills|technologies|technical)\b", lower))}
    missing = [name for name, present in sections.items() if not present]
    weak = []
    for line in resume_text.splitlines():
        line = line.strip(" •-\t")
        if len(line) > 20 and re.search(r"\b(knowledge of|good communication|responsible for|worked on|helped with)\b", line, re.I):
            rewrite = re.sub(r"(?i)knowledge of", "Familiar with", line)
            rewrite = re.sub(r"(?i)good communication", "Clear communication", rewrite)
            rewrite = re.sub(r"(?i)responsible for", "Handled", rewrite)
            rewrite = re.sub(r"(?i)worked on", "Contributed to", rewrite)
            rewrite = re.sub(r"(?i)helped with", "Supported", rewrite)
            weak.append({"current": line, "suggestion": rewrite})
    job_terms = list(dict.fromkeys(re.findall(r"\b[a-zA-Z][a-zA-Z0-9+#.\-]{2,}\b", job_text.lower())))
    resume_terms = set(re.findall(r"\b[a-zA-Z][a-zA-Z0-9+#.\-]{2,}\b", lower))
    keywords_missing = [term for term in job_terms if term not in resume_terms and term not in STOP_WORDS][:8]
    ats_points = sum(contact.values()) + sum(sections.values())
    ats_score = round(100 * (ats_points + ((len(job_skills) - len([s for s in job_skills if s not in resume_skills])) / max(len(job_skills), 1) if job_text and job_skills else 0)) / (6 if job_text and job_skills else 5))
    proficiency = {}
    for skill in resume_skills:
        mentions = sum(1 for _ in re.finditer(re.escape(skill), resume_text, re.I))
        years = re.search(r"(\d+)\s*\+?\s*(?:years?|yrs?)", resume_text, re.I)
        proficiency[skill] = "Advanced" if years and int(years.group(1)) >= 5 and mentions >= 2 else "Intermediate" if mentions >= 2 or years else "Beginner"
    has_summary = bool(re.search(r"\b(summary|profile|objective|about me|professional statement)\b", lower))
    has_projects = bool(re.search(r"\b(projects?|portfolio)\b", lower))
    section_checks = {
        "Personal information": {"present": any(contact.values()), "good": "Contact details are present." if all(contact.values()) else "Some contact details are present." if any(contact.values()) else "No email or phone number was detected.", "missing": "Email address" + (" and phone number" if not contact["phone"] else "") if not contact["email"] else "Phone number" if not contact["phone"] else "No key contact fields detected as missing.", "improve": "Use a professional email and a clearly labelled phone number."},
        "Professional summary": {"present": has_summary, "good": "A summary/profile section is present." if has_summary else "No summary section was detected.", "missing": "A concise role-focused introduction" if not has_summary else "Role-specific focus and evidence may need review.", "improve": "Write 2–3 lines naming your focus, strongest relevant skills, and one verified achievement."},
        "Education": {"present": sections["Education"], "good": "Education information is present." if sections["Education"] else "No education section was detected.", "missing": "Education heading or qualification details" if not sections["Education"] else "Dates or qualification details may need review.", "improve": "List qualification, institution, location, and dates; include coursework only when relevant."},
        "Skills": {"present": bool(resume_skills) or sections["Skills"], "good": f"Detected {len(resume_skills)} relevant skills." if resume_skills else "A distinct skill list or recognised skills were not detected.", "missing": ", ".join([s for s in job_skills if s not in resume_skills][:6]) if job_text else "Add skills that you can support with evidence.", "improve": "Group verified skills by type and include job terms only when they accurately describe your experience."},
        "Projects": {"present": has_projects, "good": "A projects section is present." if has_projects else "No projects section was detected.", "missing": "Project names, tools, and outcomes" if not has_projects else "Specific contribution, tools, or outcomes may need more detail.", "improve": "For each project, state what you built, your contribution, tools used, and a result you can verify."},
        "Experience": {"present": sections["Experience"], "good": "An experience section is present." if sections["Experience"] else "No experience section was detected.", "missing": "Role, organisation, dates, or achievement details" if not sections["Experience"] else "Specific achievements and measurable outcomes may need review.", "improve": "Start bullets with action verbs and add verified scope or results; do not estimate numbers."},
    }
    categories = {
        "Resume formatting": min(100, 35 + (20 if len(resume_text.splitlines()) >= 8 else 0) + (20 if re.search(r"(?m)^\s*(?:[-•*]|\d+[.)])\s+", resume_text) else 0) + (25 if len(resume_text) >= 400 else 10)),
        "Skills section": min(100, len(resume_skills) * 12 + (15 if sections["Skills"] else 0)),
        "Work experience": min(100, (35 if sections["Experience"] else 10) + (30 if re.search(r"\b(built|led|improved|delivered|created|managed|achieved|increased|reduced)\b", lower) else 10) + (25 if re.search(r"\b\d+\s*(%|users|clients|projects|years|months|hours)\b", lower) else 0)),
        "Education": 85 if sections["Education"] and re.search(r"\b(bachelor|master|b\.s\.|b\.tech|bca|mca|diploma|degree)\b", lower) else 60 if sections["Education"] else 20,
        "Projects": min(100, (45 if has_projects else 10) + (25 if has_projects and re.search(r"\b(built|developed|created|designed|implemented)\b", lower) else 0) + (25 if has_projects and resume_skills else 0)),
        "Keywords": _keyword_score(resume_text, job_text) if job_text else None,
    }
    section_checks["Experience"]["improve"] = ("Rewrite vague bullets with action + task + evidence; add measurable results only when verified." if weak else section_checks["Experience"]["improve"])
    rewrites = []
    for item in weak:
        rewrites.append({"section": "Experience", "original": item["current"], "suggestion": item["suggestion"]})
    for line in resume_text.splitlines():
        line = line.strip(" •-\t")
        if len(line) > 20 and re.search(r"\b(knowledge of|worked on|helped with|good communication)\b", line, re.I) and not any(r["original"] == line for r in rewrites):
            rewrites.append({"section": "Resume content", "original": line, "suggestion": re.sub(r"(?i)knowledge of", "Familiar with", re.sub(r"(?i)worked on", "Contributed to", re.sub(r"(?i)helped with", "Supported", re.sub(r"(?i)good communication", "Clear communication", line))))})
    return {"score": ats_score, "categories": categories, "section_analysis": section_checks, "has_job_description": bool(job_text), "proficiency": proficiency, "contact": contact, "sections": sections, "missing_sections": missing,
            "formatting": "Text was extracted successfully. Use clear section headings, consistent dates, and simple formatting for ATS readability.",
            "keywords_missing": keywords_missing, "weak_descriptions": weak[:5],
            "skills_found": resume_skills, "job_skills": job_skills,
            "rewrites": rewrites[:8],
            "suggestions": ["Add measurable outcomes to experience bullets (for example, time saved, users supported, or accuracy improved).",
                            "Use action verbs such as built, analysed, improved, and delivered."]}


def analyze_resume(resume_text, job_description):
    resume_skills = detect_skills(resume_text)
    job_skills = detect_skills(job_description)
    shared = [skill for skill in job_skills if skill in resume_skills]
    missing = [skill for skill in job_skills if skill not in resume_skills]
    has_job = bool(job_description.strip())
    skills_score = round(100 * len(shared) / len(job_skills)) if job_skills else (None if not has_job else 0)
    keywords_score = _keyword_score(resume_text, job_description) if has_job else None
    experience_score = _experience_score(resume_text, job_description) if has_job else None
    tfidf_score = _cosine_score(resume_text, job_description) if has_job else None
    overall_score = round(tfidf_score * 0.45 + skills_score * 0.35 + keywords_score * 0.10 + experience_score * 0.10) if has_job else None
    target_role = _target_role(job_description) if has_job else "General resume review"

    return {
        "target_role": target_role,
        "overall_score": overall_score,
        "scores": {
            "skills": skills_score,
            "experience": experience_score,
            "keywords": keywords_score,
            "content_similarity": tfidf_score,
        },
        "skills_you_have": shared,
        "resume_skills": resume_skills,
        "job_skills": job_skills,
        "skills_to_add": missing,
        "recommended_roles": _role_recommendations(resume_skills, target_role, overall_score or 0) if has_job else [],
        "learning_path": _learning_items(missing) if has_job else [],
        "ats_report": _ats_report(resume_text, job_description, resume_skills, job_skills),
        "resume_text": resume_text,
        "score_explanation": ((f"Your resume matches {len(shared)} of {len(job_skills)} detected role skills; {len(missing)} listed skills were not found. "
                              f"Skills scored {skills_score}%, experience {experience_score}%, and keyword overlap {keywords_score}%. "
                              "The overall estimate weights text similarity (45%), skill coverage (35%), keywords (10%), and stated experience (10%).") if has_job else "No job description was provided. This is a general resume review; job-specific match and keyword scores are not calculated."),
    }
