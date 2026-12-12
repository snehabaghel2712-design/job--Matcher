"""Resume/job matching calculations using TF-IDF, cosine similarity, and skills."""
import json
import re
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
    return [
        {"skill": skill, **learning.get(skill, learning["default"])}
        for skill in missing_skills[:6]
    ]


def analyze_resume(resume_text, job_description):
    resume_skills = detect_skills(resume_text)
    job_skills = detect_skills(job_description)
    shared = [skill for skill in job_skills if skill in resume_skills]
    missing = [skill for skill in job_skills if skill not in resume_skills]
    skills_score = round(100 * len(shared) / len(job_skills)) if job_skills else 0
    keywords_score = _keyword_score(resume_text, job_description)
    experience_score = _experience_score(resume_text, job_description)
    tfidf_score = _cosine_score(resume_text, job_description)
    overall_score = round(tfidf_score * 0.45 + skills_score * 0.35 + keywords_score * 0.10 + experience_score * 0.10)
    target_role = _target_role(job_description)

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
        "recommended_roles": _role_recommendations(resume_skills, target_role, overall_score),
        "learning_path": _learning_items(missing),
        "score_explanation": "The overall score combines TF-IDF text similarity (45%), required-skill coverage (35%), keyword overlap (10%), and stated experience (10%).",
    }
