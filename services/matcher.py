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
SKILL_ALIASES.update({
    "Python": ["python", "python3", "python 3"], "JavaScript": ["javascript", "js"],
    "PostgreSQL": ["postgresql", "postgres"], "AWS": ["aws", "amazon web services"],
    "React": ["react", "react.js", "reactjs"], "UX research": ["ux research", "user experience research"],
    "Excel": ["excel", "microsoft excel"], "Communication": ["communication", "communicated", "communicate"],
    "Git": ["git", "github", "gitlab"], "Docker": ["docker", "containerization", "containerisation"],
})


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


def _tfidf_insights(resume_text, job_text):
    """Explain the beginner NLP model with the terms it weighted most highly."""
    vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), sublinear_tf=True)
    try:
        matrix = vectorizer.fit_transform([resume_text, job_text])
    except ValueError:
        return {"similarity": 0, "matched_terms": [], "important_missing_terms": [], "model": "TF-IDF + cosine similarity"}
    similarity = round(float(cosine_similarity(matrix[0:1], matrix[1:2])[0][0]) * 100)
    features = vectorizer.get_feature_names_out()
    job_weights = matrix[1].toarray()[0]
    resume_weights = matrix[0].toarray()[0]
    ranked = sorted(range(len(features)), key=lambda index: job_weights[index], reverse=True)
    ranked = [index for index in ranked if job_weights[index] > 0 and len(features[index]) > 2]
    matched = [str(features[index]) for index in ranked if resume_weights[index] > 0][:8]
    missing = [str(features[index]) for index in ranked if resume_weights[index] == 0][:8]
    return {"similarity": similarity, "matched_terms": matched, "important_missing_terms": missing,
            "model": "TF-IDF + cosine similarity", "method": "Unsupervised NLP baseline; it compares informative word and phrase weights. No model training or generated text is used."}


SECTION_HEADINGS = {
    "Personal information": ("contact", "contact information", "personal information", "personal details"),
    "Professional summary": ("summary", "professional summary", "profile", "professional profile", "objective", "career objective"),
    "Education": ("education", "educational background", "academic background", "academics"),
    "Skills": ("skills", "technical skills", "core skills", "technical competencies", "competencies"),
    "Projects": ("projects", "academic projects", "personal projects", "portfolio"),
    "Experience": ("experience", "work experience", "professional experience", "employment", "employment history", "work history"),
}


def _extract_sections(text):
    """Group lines by common resume headings, while tolerating heading variants."""
    sections = {name: [] for name in SECTION_HEADINGS}
    active = None
    for raw_line in text.splitlines():
        line = raw_line.strip(" \t|•")
        candidate = re.sub(r"^[\W\d]+|[\W\d]+$", "", line.lower()).strip()
        heading, remainder = None, ""
        for name, variants in SECTION_HEADINGS.items():
            matched_variant = next((variant for variant in sorted(variants, key=len, reverse=True)
                                    if re.match(r"^" + re.escape(variant) + r"(?:\s*[:|–—-]\s*(.*))?$", candidate)), None)
            if matched_variant:
                heading = name
                start = line.lower().find(matched_variant)
                remainder = line[start + len(matched_variant):].lstrip(" :|–—-").strip()
                break
        if heading:
            active = heading
            if remainder:
                sections[active].append(remainder)
        elif active and line:
            sections[active].append(line)
    return {name: "\n".join(lines).strip() for name, lines in sections.items()}


def _keyword_analysis(resume_text, job_text, resume_skills, job_skills):
    if not job_text:
        return {"present": [], "missing": [], "missing_skills": [], "missing_qualifications": [], "important_missing": []}
    job_terms = list(dict.fromkeys(re.findall(r"\b[a-zA-Z][a-zA-Z0-9+#.\-]{2,}\b", job_text.lower())))
    resume_terms = set(re.findall(r"\b[a-zA-Z][a-zA-Z0-9+#.\-]{2,}\b", resume_text.lower()))
    terms = [term for term in job_terms if term not in STOP_WORDS]
    missing = [term for term in terms if term not in resume_terms][:12]
    qualifications = list(dict.fromkeys(re.findall(r"\b(?:bachelor'?s?|master'?s?|degree|diploma|certification|certified|\d+\+?\s+years?)(?:\s+[a-zA-Z]+){0,3}", job_text, re.I)))
    def qualification_present(item):
        years_required = re.search(r"(\d+)\+?\s+years?", item, re.I)
        if years_required:
            years_stated = re.search(r"(\d+)\+?\s+years?", resume_text, re.I)
            return bool(years_stated and int(years_stated.group(1)) >= int(years_required.group(1)))
        requirement = item.lower()
        education_matches = {
            "bachelor": r"\b(bachelor'?s?|b\.?s\.?|b\.?sc\.?|b\.?tech\.?|bca|beng)\b",
            "master": r"\b(master'?s?|m\.?s\.?|m\.?sc\.?|m\.?tech\.?|mca|mba|meng)\b",
            "degree": r"\b(degree|bachelor|master|b\.?s\.?|b\.?sc\.?|b\.?tech\.?|m\.?s\.?|m\.?sc\.?|m\.?tech\.?|bca|mca|mba)\b",
            "diploma": r"\bdiploma\b", "certification": r"\b(certification|certificate|certified)\b",
        }
        for key, pattern in education_matches.items():
            if key in requirement and re.search(pattern, resume_text, re.I):
                return True
        return requirement in resume_text.lower()
    missing_qualifications = [item for item in qualifications if not qualification_present(item)]
    skill_missing = [skill for skill in job_skills if skill not in resume_skills]
    return {"present": [term for term in terms if term in resume_terms][:12], "missing": missing,
            "missing_skills": skill_missing, "missing_qualifications": missing_qualifications[:8],
            "important_missing": list(dict.fromkeys(skill_missing + missing_qualifications + missing))[:12]}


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
    extracted = _extract_sections(resume_text)
    section_present = {name: bool(content) for name, content in extracted.items()}
    def line_section(candidate):
        for section_name, section_text in extracted.items():
            if any(candidate == line.strip() for line in section_text.splitlines()):
                return section_name
        return "Resume content"
    contact = {"email": bool(re.search(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}", resume_text)),
               "phone": bool(re.search(r"(?:\+?\d[\d ().-]{7,}\d)", resume_text))}
    sections = {"Experience": section_present["Experience"] or bool(re.search(r"\b(experience|employment|work history)\b", lower)),
                "Education": section_present["Education"] or bool(re.search(r"\b(education|university|college|degree)\b", lower)),
                "Skills": section_present["Skills"] or bool(re.search(r"\b(skills|technologies|technical)\b", lower))}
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
            weak.append({"current": line, "suggestion": rewrite, "section": line_section(line)})
    keyword_data = _keyword_analysis(resume_text, job_text, resume_skills, job_skills)
    keywords_missing = keyword_data["missing"][:8]
    ats_points = sum(contact.values()) + sum(sections.values())
    ats_score = round(100 * (ats_points + ((len(job_skills) - len([s for s in job_skills if s not in resume_skills])) / max(len(job_skills), 1) if job_text and job_skills else 0)) / (6 if job_text and job_skills else 5))
    proficiency = {}
    for skill in resume_skills:
        mentions = sum(1 for _ in re.finditer(re.escape(skill), resume_text, re.I))
        years = re.search(r"(\d+)\s*\+?\s*(?:years?|yrs?)", resume_text, re.I)
        proficiency[skill] = "Advanced" if years and int(years.group(1)) >= 5 and mentions >= 2 else "Intermediate" if mentions >= 2 or years else "Beginner"
    has_summary = section_present["Professional summary"] or bool(re.search(r"(?m)^\s*(?:professional\s+)?(?:summary|profile|objective|career objective)\s*:?\s*$", resume_text, re.I))
    has_projects = section_present["Projects"] or bool(re.search(r"(?m)^\s*(?:academic\s+|personal\s+)?projects?\s*:?\s*$", resume_text, re.I))
    has_personal = any(contact.values())
    section_checks = {
        "Personal information": {"present": has_personal, "good": "Email and phone are present." if all(contact.values()) else "Email is present." if contact["email"] else "Phone is present." if contact["phone"] else "No email or phone was detected.", "missing": "Email address" + (" and phone number" if not contact["phone"] else "") if not contact["email"] else "Phone number" if not contact["phone"] else "No key contact fields detected as missing.", "improve": "Use a professional email address and a clearly labelled phone number; add location or portfolio link if relevant."},
        "Professional summary": {"present": has_summary, "good": f"A summary section is present ({len(extracted['Professional summary'].split())} words detected)." if has_summary and extracted["Professional summary"] else "A summary/profile heading is present." if has_summary else "No summary section was detected.", "missing": "A concise role-focused introduction" if not has_summary else "Focus, relevant evidence, and concise wording may need review.", "improve": "Write 2–3 lines naming your focus, strongest relevant skills, and one verified achievement."},
        "Education": {"present": sections["Education"], "good": "Education details are present." if extracted["Education"] else "An education heading or education keyword is present." if sections["Education"] else "No education section was detected.", "missing": "Education heading, qualification, or institution details" if not sections["Education"] else "Dates, qualification, or institution details may need review.", "improve": "List qualification, institution, location, and dates; include coursework only when relevant."},
        "Skills": {"present": bool(resume_skills) or sections["Skills"], "good": f"Detected {len(resume_skills)} relevant skills." if resume_skills else "A skills heading is present, but recognised skills were not detected." if sections["Skills"] else "A distinct skills section was not detected.", "missing": ", ".join(keyword_data["missing_skills"][:6]) if job_text else "Add skills that you can support with evidence.", "improve": "Group verified skills by type and include job terms only when they accurately describe your experience."},
        "Projects": {"present": has_projects, "good": f"A project section is present ({len(extracted['Projects'].split())} words detected)." if has_projects and extracted["Projects"] else "A projects heading is present." if has_projects else "No projects section was detected.", "missing": "Project names, tools, your contribution, and outcomes" if not has_projects or len(extracted["Projects"].split()) < 12 else "Specific contribution, tools, or outcomes may need more detail.", "improve": "For each project, state what you built, your contribution, tools used, and a result you can verify."},
        "Experience": {"present": sections["Experience"], "good": f"Experience details are present ({len(extracted['Experience'].split())} words detected)." if extracted["Experience"] else "An experience heading or keyword is present." if sections["Experience"] else "No experience section was detected.", "missing": "Role, organisation, dates, or achievement details" if not sections["Experience"] else "Specific achievements and measurable outcomes may need review.", "improve": "Start bullets with action verbs and add verified scope or results; do not estimate numbers."},
    }
    evidence_map = {"Personal information": "\n".join(line.strip() for line in resume_text.splitlines() if re.search(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}|(?:\+?\d[\d ().-]{7,}\d)", line)), **extracted}
    experience_body = extracted["Experience"]
    project_body = extracted["Projects"]
    for name, detail in section_checks.items():
        detail["evidence"] = evidence_map.get(name, "").strip()[:260]
    if experience_body:
        action_present = bool(re.search(r"\b(built|led|improved|delivered|created|managed|achieved|increased|reduced|designed|implemented|analysed|analyzed|developed)\b", experience_body, re.I))
        measurable = bool(re.search(r"\b\d+\s*(%|users|clients|projects|years|months|hours|teams|records)\b", experience_body, re.I))
        if action_present:
            section_checks["Experience"]["good"] += " Action-led wording was detected."
        if not measurable:
            section_checks["Experience"]["missing"] = "No measurable result was detected; add one only if you can verify it."
    categories = {
        "Resume formatting": min(100, 35 + (20 if len(resume_text.splitlines()) >= 8 else 0) + (20 if re.search(r"(?m)^\s*(?:[-•*]|\d+[.)])\s+", resume_text) else 0) + (25 if len(resume_text) >= 400 else 10)),
        "Skills section": min(100, len(resume_skills) * 12 + (15 if sections["Skills"] else 0)),
        "Work experience": min(100, (35 if sections["Experience"] else 10) + (30 if re.search(r"\b(built|led|improved|delivered|created|managed|achieved|increased|reduced)\b", experience_body, re.I) else 10) + (25 if re.search(r"\b\d+\s*(%|users|clients|projects|years|months|hours)\b", experience_body, re.I) else 0)),
        "Education": 85 if sections["Education"] and re.search(r"\b(bachelor|master|b\.s\.|b\.tech|bca|mca|diploma|degree)\b", lower) else 60 if sections["Education"] else 20,
        "Projects": min(100, (45 if has_projects else 10) + (25 if has_projects and re.search(r"\b(built|developed|created|designed|implemented)\b", project_body, re.I) else 0) + (25 if has_projects and resume_skills else 0)),
        "Keywords": _keyword_score(resume_text, job_text) if job_text else None,
    }
    section_checks["Experience"]["improve"] = ("Rewrite vague bullets with action + task + evidence; add measurable results only when verified." if weak else section_checks["Experience"]["improve"])
    rewrites = []
    for item in weak:
        rewrites.append({"section": item.get("section", "Resume content"), "original": item["current"], "suggestion": item["suggestion"]})
    for line in resume_text.splitlines():
        line = line.strip(" •-\t")
        if len(line) > 20 and re.search(r"\b(knowledge of|worked on|helped with|good communication)\b", line, re.I) and not any(r["original"] == line for r in rewrites):
            rewrites.append({"section": line_section(line), "original": line, "suggestion": re.sub(r"(?i)knowledge of", "Familiar with", re.sub(r"(?i)worked on", "Contributed to", re.sub(r"(?i)helped with", "Supported", re.sub(r"(?i)good communication", "Clear communication", line))))})
    tfidf = _tfidf_insights(resume_text, job_text) if job_text else None
    return {"score": ats_score, "categories": categories, "section_analysis": section_checks, "has_job_description": bool(job_text), "proficiency": proficiency, "contact": contact, "sections": sections, "missing_sections": missing,
            "formatting": "Text was extracted successfully. Use clear section headings, consistent dates, and simple formatting for ATS readability.",
            "keywords_missing": keywords_missing, "keywords_present": keyword_data["present"],
            "missing_skills": keyword_data["missing_skills"], "missing_qualifications": keyword_data["missing_qualifications"],
            "important_missing": keyword_data["important_missing"], "tfidf_insights": tfidf, "extracted_sections": extracted,
            "weak_descriptions": weak[:5],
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
                              f"AI text similarity scored {tfidf_score}%; skills scored {skills_score}%, experience {experience_score}%, and keyword overlap {keywords_score}%. "
                              "The overall estimate weights text similarity (45%), skill coverage (35%), keywords (10%), and stated experience (10%).") if has_job else "No job description was provided. This is a general resume review; job-specific match and keyword scores are not calculated."),
    }
