"use strict";

const THEME_KEY = "jobMatcherTheme";
const RESULT_KEY = "jobMatcherLatestAnalysis";
const PROGRESS_KEY = "jobMatcherCompletedSkills";
const HISTORY_KEY = "jobMatcherReportHistory";
const DRAFT_KEY = "jobMatcherResumeDraft";
const form = document.getElementById("analysis-form");

function setTheme(theme) {
  document.documentElement.dataset.theme = theme;
  localStorage.setItem(THEME_KEY, theme);
  const button = document.getElementById("theme-toggle");
  if (button) {
    const isDark = theme === "dark";
    button.setAttribute("aria-label", `Switch to ${isDark ? "light" : "dark"} mode`);
    button.title = `Switch to ${isDark ? "light" : "dark"} mode`;
    button.querySelector(".theme-icon").textContent = isDark ? "☀" : "☾";
    button.querySelector(".theme-label").textContent = isDark ? "Light mode" : "Dark mode";
  }
}

setTheme(localStorage.getItem(THEME_KEY) || "light");
document.getElementById("theme-toggle")?.addEventListener("click", () => {
  setTheme(document.documentElement.dataset.theme === "dark" ? "light" : "dark");
});

const navLinks = [...document.querySelectorAll(".tabs .tab")];
function activateNav(name) {
  if (!name) return;
  navLinks.forEach(link => link.classList.toggle("active", link.dataset.nav === name));
}
navLinks.forEach(link => link.addEventListener("click", () => {
  if (link.dataset.nav) activateNav(link.dataset.nav);
  else { navLinks.forEach(item => item.classList.remove("active")); link.classList.add("active"); }
}));
const navSections = ["home", "features", "how-it-works"].map(id => document.getElementById(id)).filter(Boolean);
if ("IntersectionObserver" in window && navSections.length) {
  const navObserver = new IntersectionObserver(entries => {
    const visible = entries.filter(entry => entry.isIntersecting).sort((a,b) => b.intersectionRatio-a.intersectionRatio)[0];
    if (visible) activateNav(visible.target.id);
  }, {rootMargin:"-110px 0px -62% 0px", threshold:[0.05,0.2,0.45]});
  navSections.forEach(section => navObserver.observe(section));
}

const stepScroller = document.getElementById("steps-scroller");
const stepCards = stepScroller ? [...stepScroller.querySelectorAll(".how-step")] : [];
const stepDots = [...document.querySelectorAll(".step-dots [data-step]")];
function updateStepControls() {
  if (!stepScroller || !stepCards.length) return;
  const index = Math.max(0, Math.min(stepCards.length-1, Math.round(stepScroller.scrollLeft/stepScroller.clientWidth)));
  document.getElementById("step-count").textContent = `Step ${index+1} of ${stepCards.length}`;
  document.getElementById("step-previous").disabled = index === 0;
  document.getElementById("step-next").disabled = index === stepCards.length-1;
  stepDots.forEach((dot, dotIndex) => { dot.classList.toggle("active", dotIndex === index); dot.setAttribute("aria-current", dotIndex === index ? "step" : "false"); });
}
document.getElementById("step-previous")?.addEventListener("click", () => stepScroller?.scrollBy({left:-stepScroller.clientWidth, behavior:"smooth"}));
document.getElementById("step-next")?.addEventListener("click", () => stepScroller?.scrollBy({left:stepScroller.clientWidth, behavior:"smooth"}));
stepDots.forEach(dot => dot.addEventListener("click", () => stepCards[Number(dot.dataset.step)]?.scrollIntoView({behavior:"smooth", inline:"start", block:"nearest"})));
stepScroller?.addEventListener("scroll", updateStepControls, {passive:true});
window.addEventListener("resize", updateStepControls);
updateStepControls();
document.getElementById("score-details-link")?.addEventListener("click", () => { const details=document.getElementById("detailed-scores"); if (details) details.open=true; });

const fileInput = document.getElementById("resume-file");
const dropzone = document.getElementById("dropzone");
const fileStatus = document.getElementById("file-status");
const reviewSteps = [...document.querySelectorAll(".analysis-steps > div")];
function setReviewStep(activeIndex) {
  reviewSteps.forEach((step, index) => {
    step.classList.toggle("current", index === activeIndex);
    step.classList.toggle("complete", index < activeIndex);
  });
}

function selectFile(file) {
  if (!file) return;
  const extension = file.name.split(".").pop().toLowerCase();
  if (!["pdf", "docx"].includes(extension)) {
    fileInput.value = "";
    fileStatus.textContent = "Choose a PDF or DOCX file.";
    return;
  }
  if (file.size > 5 * 1024 * 1024) {
    fileInput.value = "";
    fileStatus.textContent = "The file is larger than 5 MB. Choose a smaller resume.";
    return;
  }
  document.getElementById("upload-title").textContent = file.name;
  fileStatus.textContent = "Ready to analyse. Your resume is processed in memory.";
  setReviewStep(1);
}

fileInput?.addEventListener("change", () => selectFile(fileInput.files[0]));
document.getElementById("resume-text")?.addEventListener("input", event => setReviewStep(event.currentTarget.value.trim() ? 1 : 0));
dropzone?.addEventListener("dragover", (event) => {
  event.preventDefault();
  dropzone.classList.add("dragging");
});
dropzone?.addEventListener("dragleave", () => dropzone.classList.remove("dragging"));
dropzone?.addEventListener("drop", (event) => {
  event.preventDefault();
  dropzone.classList.remove("dragging");
  const file = event.dataTransfer.files[0];
  if (!file) return;
  const transfer = new DataTransfer();
  transfer.items.add(file);
  fileInput.files = transfer.files;
  selectFile(file);
});

const jobDescription = document.getElementById("job-description");
jobDescription?.addEventListener("input", () => {
  document.getElementById("job-count").textContent = `${jobDescription.value.length.toLocaleString()} characters`;
});
document.getElementById("sample-button")?.addEventListener("click", () => {
  jobDescription.value = `Python Developer\n\nWe are looking for a Python Developer to help build reliable data products and REST APIs. You will work with product and engineering teams to design, test, and maintain backend services.\n\nRequirements:\n• 3+ years of experience building software with Python\n• Strong knowledge of SQL, PostgreSQL, and data modelling\n• Experience with Django or Flask and REST APIs\n• Familiarity with Git, Docker, and unit testing\n• Clear communication and problem solving skills\n\nNice to have: AWS, Pandas, and experience working in an Agile team.`;
  jobDescription.dispatchEvent(new Event("input"));
  jobDescription.focus();
});

form?.addEventListener("submit", async (event) => {
  event.preventDefault();
  const error = document.getElementById("error-message");
  const button = document.getElementById("analyse-button");
  error.textContent = "";
  if (!fileInput.files.length && !document.getElementById("resume-text").value.trim()) {
    error.textContent = "Upload a PDF or DOCX resume, or paste your resume text.";
    return;
  }
  if (jobDescription.value.trim() && jobDescription.value.trim().length < 40) {
    error.textContent = "For a targeted comparison, add at least 40 characters of job description. Or leave it blank for general feedback.";
    jobDescription.focus();
    return;
  }
  button.disabled = true;
  button.innerHTML = 'Analysing your resume <span class="spinner"></span>';
  try {
    const response = await fetch("/api/analyze", { method: "POST", body: new FormData(form) });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "The analysis could not be completed.");
    const history = JSON.parse(localStorage.getItem(HISTORY_KEY) || "[]");
    const sectionSummary = Object.fromEntries(Object.entries(data.ats_report?.section_analysis || {}).map(([name, section]) => [name, {present:section.present, good:section.good, missing:section.missing, improve:section.improve}]));
    history.unshift({date:new Date().toISOString(), role:data.target_role, overall_score:data.overall_score, categories:data.ats_report?.categories || {}, has_job_description:data.ats_report?.has_job_description, report:{ats_score:data.ats_report?.score, section_analysis:sectionSummary, keywords_missing:data.ats_report?.keywords_missing, keywords_present:data.ats_report?.keywords_present, missing_skills:data.ats_report?.missing_skills, missing_qualifications:data.ats_report?.missing_qualifications, score_explanation:data.score_explanation, tfidf_insights:data.ats_report?.tfidf_insights}});
    localStorage.setItem(HISTORY_KEY, JSON.stringify(history.slice(0, 10)));
    sessionStorage.removeItem(DRAFT_KEY);
    sessionStorage.setItem(RESULT_KEY, JSON.stringify(data));
    window.location.href = "/results";
  } catch (err) {
    error.textContent = err.message || "Could not reach Resumate. Check that the Flask server is running.";
  } finally {
    button.disabled = false;
    button.innerHTML = 'Analyse my resume <span>→</span>';
  }
});

function readResult() {
  try { return JSON.parse(sessionStorage.getItem(RESULT_KEY) || "null"); }
  catch (_error) { return null; }
}

function safeText(value) {
  return String(value ?? "").replace(/[&<>"']/g, (character) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  })[character]);
}

function renderResults(result) {
  const empty = document.getElementById("no-results");
  const content = document.getElementById("results-content");
  if (!empty || !content) return;
  if (!result) { empty.hidden = false; content.hidden = true; return; }
  empty.hidden = true;
  content.hidden = false;
  const hasJob = Boolean(result.ats_report?.has_job_description);
  const mainScore = hasJob ? result.overall_score : result.ats_report?.score;
  document.getElementById("results-subtitle").textContent = result.ats_report?.has_job_description ? `Target role: ${result.target_role}. Compared against your resume.` : "General resume review. Add a job description for targeted match scores.";
  document.getElementById("overall-score").textContent = `${mainScore ?? 0}%`;
  document.getElementById("score-subtitle").textContent = hasJob ? "role match" : "resume readiness";
  document.getElementById("score-kicker").textContent = hasJob ? "TARGET ROLE MATCH" : "GENERAL RESUME REVIEW";
  document.getElementById("score-title").textContent = hasJob ? `${result.overall_score}% match for ${result.target_role}` : "Resume readiness estimate";
  document.getElementById("score-quick-summary").textContent = hasJob
    ? `We found ${result.skills_you_have.length} of ${result.job_skills.length} listed skills in your resume. Open the detailed breakdown to see what influenced the score and what to improve.`
    : `This general score reflects detected contact details, resume sections, and recognised skills. It is not a job match; add a job description for a targeted comparison.`;
  document.getElementById("score-ring").style.setProperty("--score", mainScore || 0);
  const scoreLabel = !hasJob ? "General estimate" : result.overall_score >= 75 ? "Strong match" : result.overall_score >= 50 ? "Moderate match" : "Low match";
  document.getElementById("match-label").textContent = scoreLabel;
  document.querySelector(".matches-panel").hidden = !hasJob;
  const categoryIntro = document.querySelector("#detailed-scores .category-section-heading p");
  if (categoryIntro) categoryIntro.textContent = hasJob
    ? "These are estimates based on visible resume details and the role you provided. Open a card for a plain-language explanation."
    : "These are general resume checks. Role match and job keyword scores need a job description.";
  const level = !hasJob ? "general" : result.overall_score >= 75 ? "strong" : result.overall_score >= 50 ? "moderate" : "low";
  document.getElementById("score-ring").dataset.level = level;
  document.getElementById("match-label").className = `match-pill ${level}`;
  document.getElementById("metric-list").innerHTML = [
    ["✦", "Skills", result.scores.skills], ["◷", "Experience", result.scores.experience], ["⌕", "Keywords", result.scores.keywords], ["∿", "AI text similarity", result.scores.content_similarity],
  ].filter(([, , score]) => score != null).map(([icon, name, score]) => `<div><div class="metric-top"><span><i class="metric-icon">${icon}</i>${name}</span><b>${score}%</b></div><div class="bar"><i style="width:${score}%"></i></div></div>`).join("");
  document.getElementById("matches-list").innerHTML = result.recommended_roles.map((role, index) => `
    <div class="match-row">
      <div class="match-title"><a href="#role-${index}" class="role-link">${safeText(role.name)}${index === 0 ? " · Target role" : ""}</a><strong>${role.score}%</strong></div>
      <div class="match-meta"><span>Skills match</span><span>${role.score}%</span></div>
      <div class="bar"><i style="width:${role.score}%"></i></div>
      <div class="match-note">${role.shared_skills.length ? `Your overlap: ${role.shared_skills.map(safeText).join(" · ")}` : "A role to explore based on your experience"}</div>
      <details class="role-details" id="role-${index}"><summary>View details</summary><p>Matched ${role.shared_skills.length} relevant skills in your resume: ${role.shared_skills.length ? role.shared_skills.map(safeText).join(", ") : "Add role relevant skills to improve this fit."}.</p><a class="text-button" href="${safeText(`https://www.google.com/search?q=${encodeURIComponent(role.name + " jobs")}`)}" target="_blank" rel="noopener">Explore ${safeText(role.name)} roles ↗</a></details>
    </div>`).join("");
  const explanation = result.score_explanation || "Your scores are estimates based on the information detected in your resume.";
  document.getElementById("score-method-detail").textContent = explanation;
  const foundSkills = result.skills_you_have || [];
  const listedSkills = result.job_skills || [];
  const missingSkills = result.ats_report?.missing_skills || result.missing_skills || [];
  document.getElementById("score-explanation").textContent = hasJob
    ? `We found ${foundSkills.length} of ${listedSkills.length} role skills in your resume. Open a category below to see what influenced its score.`
    : "This review checks resume content and structure. Add a job description to see role-specific skill and keyword results.";
  document.getElementById("score-highlights").innerHTML = hasJob
    ? `<article><strong>${foundSkills.length}<span> / ${listedSkills.length}</span></strong><b>Role skills found</b><small>Skills detected in both texts</small></article><article><strong>${missingSkills.length}</strong><b>Skills to consider</b><small>${missingSkills.length ? "Not detected in your resume" : "No missing skills detected"}</small></article><article><strong>${result.scores?.keywords ?? "—"}${result.scores?.keywords == null ? "" : "%"}</strong><b>Keyword overlap</b><small>Based on the job description</small></article>`
    : `<article><strong>${result.ats_report?.score ?? "—"}${result.ats_report?.score == null ? "" : "/100"}</strong><b>Resume readiness</b><small>General structure and content signals</small></article><article><strong>${(result.resume_skills || []).length}</strong><b>Skills detected</b><small>Recognised from your resume text</small></article><article><strong>—</strong><b>Role match</b><small>Add a job description to calculate</small></article>`;
  renderAts(result);
  renderDetailedReview(result);
  renderMlExplanation(result);
}

function renderMlExplanation(result) {
  const target = document.getElementById("ml-explanation");
  const insight = result.ats_report?.tfidf_insights;
  if (!target) return;
  if (!insight) { target.innerHTML = '<p>No target description was supplied, so the model did not calculate a job match.</p><p>For a targeted review, the project uses scikit-learn TF-IDF to weight informative words and phrases, then cosine similarity to compare the two texts.</p>'; return; }
  const termList = (items, empty) => items?.length ? items.map(item => `<span class="term-chip">${safeText(item)}</span>`).join("") : `<small>${empty}</small>`;
  target.innerHTML = `<div class="ml-score"><strong>${insight.similarity}%</strong><span>TF-IDF cosine similarity</span></div><p>Resume and job text are transformed into weighted word and phrase vectors. Cosine similarity measures how closely those vectors point in the same direction. This is a beginner NLP baseline; it does not understand meaning like a language model.</p><div class="ml-two-col"><div><b>High-weight terms found in both</b><div class="term-list">${termList(insight.matched_terms,"No weighted overlap detected.")}</div></div><div><b>High-weight terms missing from resume</b><div class="term-list">${termList(insight.important_missing_terms,"No prominent missing terms detected.")}</div></div></div><small>Model: ${safeText(insight.model)}. ${safeText(insight.method)}</small>`;
}

function renderDetailedReview(result) {
  const report = result.ats_report || {};
  const categories = {...(report.categories || {}), "ATS readiness": report.score, ...(report.has_job_description ? {"Overall role match": result.overall_score} : {})};
  const categoryNotes = {"Resume formatting":"Structure and readable-text signals", "Skills section":"Recognised skills and a skills heading", "Work experience":"Experience section, action verbs, and measurable details", "Education":"Education heading and qualification terms", "Projects":"Project section, action verbs, and related skills", "Keywords":"Job description terms also found in resume", "ATS readiness":"Contact details, section headings, and optional job-skill coverage", "Overall role match":"TF-IDF similarity, skills, keywords, and experience"};
  const nextSteps = {
    "Resume formatting":"Use standard section headings and a simple, readable layout.",
    "Skills section":"Add relevant skills you can demonstrate, grouped by type.",
    "Work experience":"Describe your actions, responsibilities, and measurable outcomes.",
    "Education":"Include your qualification, institution, and completion date.",
    "Projects":"Explain what you built, the tools you used, and the result.",
    "Keywords":"Use relevant wording from the job description where it truthfully matches your experience.",
    "ATS readiness":"Check that contact details and clear section headings are present.",
    "Overall role match":"Review the matched and missing skills, then tailor your resume with accurate evidence."
  };
  document.getElementById("category-scores").innerHTML = Object.entries(categories).map(([name, score]) => {
    const value = score == null ? null : Math.max(0, Math.min(100, Number(score)));
    const note = categoryNotes[name] || "Resume content signal";
    const advice = value == null ? "Add a job description to calculate this score." : value >= 75 ? "This is a strong area. Keep it clear and relevant." : value >= 50 ? "This area is developing. A focused edit may improve it." : "This area may need attention in your next edit.";
    return `<details class="panel category-card"><summary><span class="category-top"><b>${safeText(name)}</b><strong>${value == null ? "—" : `${value}/100`}</strong></span><span class="bar"><i style="width:${value ?? 0}%"></i></span><span class="category-prompt">${value == null ? "Not calculated" : "Why this score?"}<span aria-hidden="true">＋</span></span></summary><div class="category-detail"><p><b>What we checked</b>${safeText(note)}.</p><p><b>What it suggests</b>${safeText(advice)}</p><p><b>Try next</b>${safeText(nextSteps[name] || "Review this part of your resume and add clear, relevant details.")}</p></div></details>`;
  }).join("");
  const sections = report.section_analysis || {};
  document.getElementById("section-analysis").innerHTML = Object.entries(sections).map(([name, item]) => `<article class="panel section-card"><div class="section-card-title"><h3>${safeText(name)}</h3><span class="ats-check ${item.present ? "found" : "missing"}">${item.present ? "Detected" : "Needs attention"}</span></div>${item.evidence ? `<details class="evidence-details"><summary>Show detected resume text</summary><pre>${safeText(item.evidence)}</pre></details>` : ""}<dl><dt>What is good</dt><dd>${safeText(item.good)}</dd><dt>What is missing</dt><dd>${safeText(item.missing)}</dd><dt>What needs improvement</dt><dd>${safeText(item.present ? item.missing : "This section is absent or could not be detected.")}</dd><dt>How to improve</dt><dd>${safeText(item.improve)}</dd></dl></article>`).join("");
  const skills = result.resume_skills || [];
  const strengths = [];
  if (report.contact?.email && report.contact?.phone) strengths.push("Clear contact information includes email and phone."); else if (report.contact?.email || report.contact?.phone) strengths.push("Some contact information is present.");
  if (report.sections?.Education) strengths.push("Education information is included.");
  if (skills.length) strengths.push(`Relevant skills detected: ${skills.slice(0, 8).join(", ")}.`);
  if (/\b(projects?|portfolio)\b/i.test(result.resume_text || "")) strengths.push("Projects or portfolio content is included.");
  if (report.has_job_description && result.skills_you_have?.length) strengths.push(`Your resume shows ${result.skills_you_have.length} skills from the target description.`);
  const opportunities = [];
  Object.values(sections).filter(item => !item.present).forEach(item => opportunities.push(item.missing));
  if (!/\b\d+\s*(%|users|clients|projects|years|months|hours)\b/i.test(result.resume_text || "")) opportunities.push("Add measurable achievements where you have evidence.");
  if (report.has_job_description && report.keywords_missing?.length) opportunities.push(`Consider relevant missing terms: ${report.keywords_missing.slice(0, 6).join(", ")}.`);
  document.getElementById("strengths-list").innerHTML = (strengths.length ? strengths : ["Add clear section headings so your skills and experience are easier to identify."]).map(item => `<li>${safeText(item)}</li>`).join("");
  document.getElementById("opportunities-list").innerHTML = (opportunities.length ? opportunities : ["Keep tailoring this resume to each role and support claims with examples."]).map(item => `<li>${safeText(item)}</li>`).join("");
  const rewrites = report.rewrites || [];
  const knownSkills = skills.slice(0, 6).join(", ");
  const guided = [
    {section:"Resume headline", original:"", suggestion:knownSkills ? `Skills focus: ${knownSkills}.` : "[Add a concise target title that accurately reflects your experience.]"},
    {section:"Professional summary", original:"", suggestion:knownSkills ? `Professional Summary\nProfessional focus: ${knownSkills}.\n[Add your experience level and one achievement you can verify.]` : "Professional Summary\n[Add your focus, strengths, and one achievement you can verify.]"},
    {section:"Project description template", original:"", suggestion:"Project: [Name]\n[Describe what you built or contributed, tools you actually used, and a result you can verify.]"},
    {section:"Experience description template", original:"", suggestion:"[Role] · [Organisation] · [Dates]\n[Action verb] [responsibility] using [verified tools]; [add a result only if you can substantiate it]."},
    {section:"Skills presentation", original:"", suggestion:knownSkills ? `Skills\n${knownSkills}` : "Skills\n[Add skills you can demonstrate.]"},
  ];
  const entries = [...guided, ...rewrites];
  document.getElementById("rewrite-suggestions").innerHTML = entries.map((item, index) => `<article class="rewrite-card panel"><label><input type="checkbox" class="rewrite-select" data-index="${index}" ${item.original ? "checked" : ""}><span><b>${safeText(item.section)} suggestion</b>${item.original ? `<small class="rewrite-original">Original: ${safeText(item.original)}</small>` : ""}</span></label><label class="rewrite-edit-label">Edit suggestion<textarea class="rewrite-edit" data-index="${index}">${safeText(item.suggestion)}</textarea></label></article>`).join("");
  const editor = document.getElementById("resume-builder-content");
  editor.value = sessionStorage.getItem(DRAFT_KEY) || result.resume_text || "";
  renderHistory();
}

function getGuidedSuggestions(result) {
  const report = result?.ats_report || {};
  const skills = (result?.resume_skills || []).slice(0, 6).join(", ");
  return [
    {section:"Resume headline", original:"", suggestion:skills ? `Skills focus: ${skills}.` : "[Add a concise target title that accurately reflects your experience.]"},
    {section:"Professional summary", original:"", suggestion:skills ? `Professional Summary\nProfessional focus: ${skills}.\n[Add your experience level and one achievement you can verify.]` : "Professional Summary\n[Add your focus, strengths, and one achievement you can verify.]"},
    {section:"Project description template", original:"", suggestion:"Project: [Name]\n[Describe what you built or contributed, tools you actually used, and a result you can verify.]"},
    {section:"Experience description template", original:"", suggestion:"[Role] · [Organisation] · [Dates]\n[Action verb] [responsibility] using [verified tools]; [add a result only if you can substantiate it]."},
    {section:"Skills presentation", original:"", suggestion:skills ? `Skills\n${skills}` : "Skills\n[Add skills you can demonstrate.]"},
    ...(report.rewrites || []),
  ];
}

function renderHistory() {
  const box = document.getElementById("analysis-history");
  if (!box) return;
  const history = JSON.parse(localStorage.getItem(HISTORY_KEY) || "[]");
  const current = readResult();
  const prior = history.slice(1).find(entry => entry.has_job_description === Boolean(current?.ats_report?.has_job_description));
  let comparison = "Your next analysis will appear here for comparison.";
  if (prior && current) {
    const deltas=Object.entries(current.ats_report?.categories||{}).filter(([key,value])=>value!=null&&prior.categories?.[key]!=null).slice(0,4).map(([key,value])=>`${key} ${value-prior.categories[key]>=0?"+":""}${value-prior.categories[key]}`).join(" · ");
    if (current.overall_score != null) comparison = `Match ${current.overall_score - prior.overall_score >= 0 ? "+" : ""}${current.overall_score - prior.overall_score} points${deltas?` · ${deltas}`:""}`;
    else comparison=deltas?`Changes from your last review: ${deltas}`:"Compared with your previous general resume review.";
  }
  document.getElementById("comparison-summary").textContent = comparison;
  box.innerHTML = history.length ? history.map((item, index) => `<article class="history-entry"><div class="history-row"><span><b>${safeText(item.role || "Resume review")}</b><small>${new Date(item.date).toLocaleString()}</small></span><strong>${item.overall_score == null ? "General review" : `${item.overall_score}% match`}</strong>${index === 0 ? "<em>Latest</em>" : ""}</div>${item.report ? `<details class="history-details"><summary>Open saved report summary</summary><p>ATS readiness: ${item.report.ats_score ?? "—"}/100</p><p>${safeText(item.report.score_explanation || "General resume analysis report.")}</p><div class="history-category-grid">${Object.entries(item.categories||{}).map(([name,value])=>`<span>${safeText(name)}: ${value==null?"—":`${value}/100`}</span>`).join("")}</div><p>Keywords found: ${(item.report.keywords_present || []).map(safeText).join(" · ") || "No matched terms saved"}</p><p>Missing skills: ${(item.report.missing_skills || []).map(safeText).join(" · ") || "None detected"}</p><p>Missing qualifications: ${(item.report.missing_qualifications || []).map(safeText).join(" · ") || "None detected"}</p><ul>${Object.entries(item.report.section_analysis||{}).map(([name,section])=>`<li><b>${safeText(name)}:</b> ${safeText(section.good)} ${safeText(section.missing)}</li>`).join("")}</ul></details>` : ""}</article>`).join("") : "<p>No saved reports yet.</p>";
}

document.getElementById("apply-suggestions")?.addEventListener("click", () => {
  const result = readResult();
  const suggestions = getGuidedSuggestions(result);
  const selected = [...document.querySelectorAll(".rewrite-select:checked")].map(box => Number(box.dataset.index));
  const textarea = document.getElementById("resume-builder-content");
  let content = textarea.value;
  selected.forEach(index => { const item = suggestions[index]; if (!item) return; const edit = document.querySelector(`.rewrite-edit[data-index="${index}"]`)?.value ?? item.suggestion; if (item.original && content.includes(item.original)) content = content.replace(item.original, edit); else content = `${content.trim()}\n\n${edit}`; });
  textarea.value = content;
  sessionStorage.setItem(DRAFT_KEY, content);
});
document.getElementById("resume-builder-content")?.addEventListener("input", event => sessionStorage.setItem(DRAFT_KEY, event.currentTarget.value));
document.getElementById("preview-resume")?.addEventListener("click", () => { const preview=document.getElementById("resume-preview"); preview.textContent=document.getElementById("resume-builder-content").value; preview.dataset.template=document.getElementById("resume-template").value; preview.hidden=false; });
document.getElementById("download-resume")?.addEventListener("click", async event => {
  const button=event.currentTarget; button.disabled=true;
  try { const response=await fetch("/api/resume.pdf",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({content:document.getElementById("resume-builder-content").value,template:document.getElementById("resume-template").value})}); const data=await response.json().catch(()=>({})); if(!response.ok) throw new Error(data.error||"Could not create PDF."); const url=URL.createObjectURL(await response.blob()); const link=document.createElement("a"); link.href=url; link.download="improved-resume.pdf"; link.click(); URL.revokeObjectURL(url); }
  catch(error){button.textContent=error.message;} finally{button.disabled=false;}
});

function renderAts(result) {
  const box = document.getElementById("ats-report");
  if (!box) return;
  const report = result.ats_report || {};
  const checks = Object.entries(report.sections || {}).map(([name, found]) => `<span class="ats-check ${found ? "found" : "missing"}">${found ? "✓" : "!"} ${safeText(name)} ${found ? "found" : "not detected"}</span>`).join("");
  const descriptions = (report.weak_descriptions || []).map(item => `<div class="suggestion"><small>Current: ${safeText(item.current)}</small><b>Try: ${safeText(item.suggestion)}</b></div>`).join("");
  const keywordBlock = report.has_job_description ? `<div class="keyword-review"><div><b>Keywords already present</b><div class="term-list">${(report.keywords_present||[]).map(term=>`<span class="term-chip">${safeText(term)}</span>`).join("")||"<small>No strong keyword overlap detected.</small>"}</div></div><div><b>Missing technical skills</b><div class="term-list">${(report.missing_skills||[]).map(term=>`<span class="term-chip missing-term">${safeText(term)}</span>`).join("")||"<small>No catalogued skill gaps detected.</small>"}</div></div><div><b>Qualifications to review</b><div class="term-list">${(report.missing_qualifications||[]).map(term=>`<span class="term-chip missing-term">${safeText(term)}</span>`).join("")||"<small>No qualification phrases detected.</small>"}</div></div><div><b>Important terms to consider</b><div class="term-list">${(report.important_missing||[]).map(term=>`<span class="term-chip missing-term">${safeText(term)}</span>`).join("")||"<small>No prominent gaps detected.</small>"}</div></div></div>` : '<p class="match-note">Add a job description for job-specific keywords, skills, and qualifications.</p>';
  box.innerHTML = `<div class="ats-score-line"><strong>${Number(report.score || 0)}%</strong><span>ATS readiness estimate</span></div><div class="ats-checks">${checks}<span class="ats-check ${(report.contact || {}).email ? "found" : "missing"}">${(report.contact || {}).email ? "✓" : "!"} Email ${(report.contact || {}).email ? "detected" : "not detected"}</span><span class="ats-check ${(report.contact || {}).phone ? "found" : "missing"}">${(report.contact || {}).phone ? "✓" : "!"} Phone ${(report.contact || {}).phone ? "detected" : "not detected"}</span></div><p class="match-note">${safeText(report.formatting || "Formatting review unavailable.")}</p>${keywordBlock}${descriptions || ""}<ul>${(report.suggestions || []).map(s => `<li>${safeText(s)}</li>`).join("")}</ul>`;
}

document.getElementById("download-report")?.addEventListener("click", async event => {
  const button = event.currentTarget;
  button.disabled = true;
  try {
    const response = await fetch("/api/report.pdf", {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(readResult())});
    if (!response.ok) throw new Error("PDF report could not be created.");
    const url = URL.createObjectURL(await response.blob());
    const link = document.createElement("a"); link.href = url; link.download = "resume-analysis-report.pdf"; link.click(); URL.revokeObjectURL(url);
  } catch (error) { button.textContent = error.message; }
  finally { button.disabled = false; }
});

function renderSkillGap(result) {
  const empty = document.getElementById("no-results");
  const content = document.getElementById("gaps-content");
  if (!empty || !content) return;
  if (!result) { empty.hidden = false; content.hidden = true; return; }
  empty.hidden = true;
  content.hidden = false;
  const hasJob = Boolean(result.ats_report?.has_job_description);
  document.getElementById("gaps-subtitle").textContent = hasJob ? `What you already have, what to add, and a learning path for ${result.target_role}.` : "Skills detected in your resume. Add a job description on the home page to see targeted gaps and learning steps.";
  document.querySelector("#gaps-content .skills-panel h2").textContent = hasJob ? "Skills you have" : "Skills found in your resume";
  document.querySelector("#gaps-content .skills-panel .panel-description").textContent = hasJob ? "Skills that appear in both your resume and the job description." : "Recognised skills mentioned in the resume text you provided.";
  const chips = (skills, missing) => skills.length
    ? skills.map((skill) => `<span class="chip ${missing ? "missing" : ""}"><span aria-hidden="true">${missing ? "◷" : "✓"}</span> ${safeText(skill)}${!missing ? `<small>${safeText((result.ats_report || {}).proficiency?.[skill] || "Beginner")}</small>` : ""}</span>`).join("")
    : `<p class="empty-state">${missing ? "No listed skill gaps found for this role." : "No overlapping skills found yet. Try adding more detail to your resume."}</p>`;
  document.getElementById("have-skills").innerHTML = chips(hasJob ? result.skills_you_have : result.resume_skills, false);
  const learning = result.learning_path || [];
  const grouped = ["high", "medium", "low"].map(priority => {
    const group = learning.filter(item => item.priority === priority);
    return group.length ? `<section class="priority-group"><h3>${priority[0].toUpperCase()+priority.slice(1)} priority <span>${group.length}</span></h3><div class="chips">${group.map(item => `<span class="chip missing">◷ ${safeText(item.skill)} <small>${item.hours} hrs</small></span>`).join("")}</div></section>` : "";
  }).join("");
  document.getElementById("need-skills").innerHTML = !hasJob ? '<p class="empty-state">Add a job description to detect high, medium, and low priority skill gaps.</p>' : grouped || chips(result.skills_to_add, true);
  document.getElementById("learning-list").innerHTML = result.learning_path.length
    ? result.learning_path.map((item) => `<li><span><b><label><input class="skill-complete" type="checkbox" data-skill="${safeText(item.skill)}"> ${safeText(item.skill)}</label> <em>${item.hours} hrs · ${safeText(item.priority)} priority</em></b><small><strong>Why:</strong> ${safeText(item.why)}<br><strong>Learn:</strong> <a href="${safeText(item.resource_url || "#")}" target="_blank" rel="noopener">${safeText(item.resource)} ↗</a><br><strong>Try:</strong> ${safeText(item.project)}</small></span></li>`).join("")
    : `<li><span><b>${hasJob ? "Build on your foundation" : "Add a target role"}</b><small>${hasJob ? "No missing listed skills were detected. Pick a project that demonstrates the skills you already have." : "A job description lets us suggest relevant skills, learning resources and priorities."}</small></span></li>`;
  const done = new Set(JSON.parse(localStorage.getItem(PROGRESS_KEY) || "[]"));
  document.querySelectorAll(".skill-complete").forEach(box => { box.checked = done.has(box.dataset.skill); });
  updateProgress();
}

function updateProgress() {
  const boxes = [...document.querySelectorAll(".skill-complete")];
  if (!boxes.length) return;
  const done = boxes.filter(box => box.checked).length;
  document.getElementById("progress-label").textContent = `${done} of ${boxes.length} completed`;
  document.getElementById("progress-bar").style.width = `${Math.round(done / boxes.length * 100)}%`;
  localStorage.setItem(PROGRESS_KEY, JSON.stringify(boxes.filter(box => box.checked).map(box => box.dataset.skill)));
}
document.addEventListener("change", event => { if (event.target.matches(".skill-complete")) updateProgress(); });

const latestResult = readResult();
renderResults(latestResult);
renderSkillGap(latestResult);
