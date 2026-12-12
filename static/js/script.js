"use strict";

const THEME_KEY = "jobMatcherTheme";
const RESULT_KEY = "jobMatcherLatestAnalysis";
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

const fileInput = document.getElementById("resume-file");
const dropzone = document.getElementById("dropzone");
const fileStatus = document.getElementById("file-status");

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
}

fileInput?.addEventListener("change", () => selectFile(fileInput.files[0]));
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
  if (!jobDescription.value.trim()) {
    error.textContent = "Paste a job description so we can compare your experience.";
    jobDescription.focus();
    return;
  }
  button.disabled = true;
  button.innerHTML = 'Analysing your resume <span class="spinner"></span>';
  try {
    const response = await fetch("/api/analyze", { method: "POST", body: new FormData(form) });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "The analysis could not be completed.");
    sessionStorage.setItem(RESULT_KEY, JSON.stringify(data));
    window.location.href = "/results";
  } catch (err) {
    error.textContent = err.message || "Could not reach Job Matcher. Check that the Flask server is running.";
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
  document.getElementById("results-subtitle").textContent = `Target role: ${result.target_role}. Compared against your resume.`;
  document.getElementById("overall-score").textContent = `${result.overall_score}%`;
  document.getElementById("score-ring").style.setProperty("--score", result.overall_score);
  const scoreLabel = result.overall_score >= 75 ? "Strong match" : result.overall_score >= 50 ? "Good potential" : "Room to grow";
  document.getElementById("match-label").textContent = scoreLabel;
  document.getElementById("metric-list").innerHTML = [
    ["Skills", result.scores.skills], ["Experience", result.scores.experience], ["Keywords", result.scores.keywords],
  ].map(([name, score]) => `<div><div class="metric-top"><span>${name}</span><b>${score}%</b></div><div class="bar"><i style="width:${score}%"></i></div></div>`).join("");
  document.getElementById("matches-list").innerHTML = result.recommended_roles.map((role, index) => `
    <div class="match-row">
      <div class="match-title"><span>${safeText(role.name)}${index === 0 ? " · Target role" : ""}</span><strong>${role.score}%</strong></div>
      <div class="match-meta"><span>Skills match</span><span>${role.score}%</span></div>
      <div class="bar"><i style="width:${role.score}%"></i></div>
      <div class="match-note">${role.shared_skills.length ? role.shared_skills.map(safeText).join(" · ") : "A role to explore based on your experience"}</div>
    </div>`).join("");
  document.getElementById("score-explanation").textContent = result.score_explanation;
}

function renderSkillGap(result) {
  const empty = document.getElementById("no-results");
  const content = document.getElementById("gaps-content");
  if (!empty || !content) return;
  if (!result) { empty.hidden = false; content.hidden = true; return; }
  empty.hidden = true;
  content.hidden = false;
  document.getElementById("gaps-subtitle").textContent = `What you already have, what to add, and a learning path for ${result.target_role}.`;
  const chips = (skills, missing) => skills.length
    ? skills.map((skill) => `<span class="chip ${missing ? "missing" : ""}">${safeText(skill)}</span>`).join("")
    : `<p class="empty-state">${missing ? "No listed skill gaps found for this role." : "No overlapping skills found yet. Try adding more detail to your resume."}</p>`;
  document.getElementById("have-skills").innerHTML = chips(result.skills_you_have, false);
  document.getElementById("need-skills").innerHTML = chips(result.skills_to_add, true);
  document.getElementById("learning-list").innerHTML = result.learning_path.length
    ? result.learning_path.map((item) => `<li><span><b>${safeText(item.skill)}</b><small><strong>Why:</strong> ${safeText(item.why)}<br><strong>Learn:</strong> ${safeText(item.resource)}<br><strong>Try:</strong> ${safeText(item.project)}</small></span></li>`).join("")
    : '<li><span><b>Build on your foundation</b><small>No missing listed skills were detected. Pick a project that demonstrates the skills you already have.</small></span></li>';
}

const latestResult = readResult();
renderResults(latestResult);
renderSkillGap(latestResult);
