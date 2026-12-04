/* Braille Learning Centre: Alphabet/Numbers/Punctuation Charts, Lessons, Typing Practice & Quizzes */
document.addEventListener("DOMContentLoaded", async () => {
  if (!window.BrailleApp.requireAuth()) return;
  window.BrailleApp.renderAppShell("learning", "Braille Learning Centre");

  const lessonsContainer = document.getElementById("lessons-container");
  const alphabetChart = document.getElementById("learning-alphabet-chart");
  const numbersChart = document.getElementById("learning-numbers-chart");
  const punctChart = document.getElementById("learning-punct-chart");
  const progressBar = document.getElementById("learning-progress-fill");
  const progressText = document.getElementById("learning-progress-text");
  const quizForm = document.getElementById("learning-quiz-form");
  const quizResultBox = document.getElementById("learning-quiz-result");
  const attemptsBox = document.getElementById("learning-attempts-list");

  const practiceTargetEl = document.getElementById("practice-target-char");
  const practiceBrailleEl = document.getElementById("practice-target-braille");
  const practiceInputEl = document.getElementById("practice-typing-input");
  const practiceFeedbackEl = document.getElementById("practice-feedback");

  let alphabetData = [];
  let currentPracticeItem = null;

  function pickPracticeWord() {
    if (!alphabetData.length) return;
    const words = ["cat", "dog", "sun", "braille", "help", "book", "code", "2026"];
    const w = words[Math.floor(Math.random() * words.length)];
    currentPracticeItem = { word: w, braille: window.OfflineBraille.encode(w).braille };
    practiceTargetEl.textContent = w;
    practiceBrailleEl.textContent = currentPracticeItem.braille;
    practiceInputEl.value = "";
    practiceFeedbackEl.textContent = "";
  }

  document.getElementById("btn-practice-next").addEventListener("click", pickPracticeWord);
  document.getElementById("btn-practice-check").addEventListener("click", () => {
    if (!currentPracticeItem) return;
    const ans = practiceInputEl.value.trim();
    if (ans.toLowerCase() === currentPracticeItem.word.toLowerCase()) {
      practiceFeedbackEl.textContent = `Correct! "${currentPracticeItem.word}" matches ${currentPracticeItem.braille}.`;
      practiceFeedbackEl.className = "badge badge-success";
      window.BrailleApp.speakText(`Correct! ${currentPracticeItem.word}`);
    } else {
      practiceFeedbackEl.textContent = `Not quite. Expected "${currentPracticeItem.word}".`;
      practiceFeedbackEl.className = "badge badge-danger";
    }
  });

  async function loadLessons(category = "all") {
    const res = await window.BrailleAPI.request(`/api/learning/lessons?category=${encodeURIComponent(category)}`);
    progressBar.style.width = `${res.summary.percent}%`;
    progressText.textContent = `${res.summary.completed} of ${res.summary.total} lessons completed (${res.summary.percent}%)`;

    lessonsContainer.innerHTML = res.lessons.map((l) => `
      <article class="card">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:0.5rem;flex-wrap:wrap;">
          <span class="badge">${l.category.toUpperCase()}</span>
          <span class="badge ${l.completed ? "badge-success" : "badge-warning"}">${l.completed ? "Completed" : "In Progress"}</span>
        </div>
        <h3 style="margin:0.6rem 0 0.4rem;">${escapeHtml(l.title)}</h3>
        <p style="color:var(--text-secondary);margin-top:0;">${escapeHtml(l.description)}</p>
        <div style="white-space:pre-line;background:var(--bg-elevated);padding:0.85rem;border-radius:8px;font-size:0.93rem;">${escapeHtml(l.content_markdown)}</div>
        <div style="display:flex;gap:0.5rem;flex-wrap:wrap;margin-top:0.85rem;">
          ${(l.examples || []).map((ex) => `
            <span class="cell-chip" style="cursor:default;">
              <span class="braille-lg">${ex.braille}</span>
              <small>${escapeHtml(ex.label)}</small>
            </span>
          `).join("")}
        </div>
        <div style="display:flex;gap:0.6rem;margin-top:1rem;">
          <button type="button" class="btn btn-primary btn-sm" data-complete-lesson="${l.id}">Mark Completed</button>
          <button type="button" class="btn btn-secondary btn-sm" data-speak-lesson="${escapeHtml(l.title + ". " + l.content_markdown)}">Listen</button>
        </div>
      </article>
    `).join("");

    lessonsContainer.querySelectorAll("[data-complete-lesson]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const lid = Number(btn.getAttribute("data-complete-lesson"));
        await window.BrailleAPI.request("/api/learning/progress", {
          method: "POST",
          body: JSON.stringify({ lesson_id: lid, completed: true, mastery_score: 100 })
        });
        window.BrailleApp.toast("Lesson marked completed!", "success");
        loadLessons(document.getElementById("lesson-category-filter").value);
      });
    });
    lessonsContainer.querySelectorAll("[data-speak-lesson]").forEach((btn) => {
      btn.addEventListener("click", () => window.BrailleApp.speakText(btn.getAttribute("data-speak-lesson")));
    });
  }

  async function loadQuizzes(category = "all") {
    const res = await window.BrailleAPI.request(`/api/learning/quizzes?category=${encodeURIComponent(category)}`);
    const questionsHtml = res.questions.map((q, idx) => {
      const inputHtml = q.question_type === "multiple_choice"
        ? q.options.map((opt) => `
            <label style="display:flex;align-items:center;gap:0.5rem;font-weight:400;margin:0.35rem 0;">
              <input type="radio" name="q_${q.id}" value="${escapeHtml(opt)}" required>
              <span>${escapeHtml(opt)}</span>
            </label>
          `).join("")
        : `<input type="text" class="form-control" name="q_${q.id}" placeholder="Type your answer..." required>`;

      return `
        <div class="card" style="margin-bottom:0.85rem;">
          <div><strong>Q${idx + 1} (${q.category}):</strong> ${escapeHtml(q.prompt)}</div>
          ${q.braille_pattern ? `<div style="font-size:2rem;margin:0.4rem 0;">${q.braille_pattern}</div>` : ""}
          <div>${inputHtml}</div>
        </div>
      `;
    }).join("");

    quizForm.innerHTML = `${questionsHtml}<button type="submit" class="btn btn-primary">Submit Quiz</button>`;

    attemptsBox.innerHTML = res.recent_attempts.length
      ? res.recent_attempts.map((a) => `<li>${a.category}: <strong>${a.score}/${a.total_questions}</strong> (${a.percentage}%) — ${new Date(a.created_at).toLocaleString()}</li>`).join("")
      : "<li>No quiz attempts yet.</li>";
  }

  quizForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const formData = new FormData(quizForm);
    const answers = {};
    for (const [k, v] of formData.entries()) {
      if (k.startsWith("q_")) answers[k.slice(2)] = v;
    }
    try {
      const cat = document.getElementById("lesson-category-filter").value;
      const res = await window.BrailleAPI.request("/api/learning/quiz/submit", {
        method: "POST",
        body: JSON.stringify({ category: cat, answers })
      });
      quizResultBox.innerHTML = `
        <div class="card" style="border-left:4px solid var(--brand-primary);margin-top:1rem;">
          <strong>Score: ${res.score} / ${res.total_questions} (${res.percentage}%)</strong>
          <ul>
            ${res.breakdown.map((b) => `<li>${b.is_correct ? "✅" : "❌"} ${escapeHtml(b.prompt)} — Correct: <strong>${escapeHtml(b.correct_answer)}</strong> (${escapeHtml(b.explanation)})</li>`).join("")}
          </ul>
        </div>
      `;
      window.BrailleApp.toast(`Quiz scored: ${res.percentage}%`, "success");
      loadQuizzes(cat);
    } catch (err) {
      window.BrailleApp.toast(err.message, "error");
    }
  });

  document.getElementById("lesson-category-filter").addEventListener("change", (e) => {
    loadLessons(e.target.value);
    loadQuizzes(e.target.value);
  });

  try {
    const [alpha, nums, punct] = await Promise.all([
      window.BrailleAPI.request("/api/learning/alphabet"),
      window.BrailleAPI.request("/api/learning/numbers"),
      window.BrailleAPI.request("/api/learning/punctuation")
    ]);
    alphabetData = alpha.alphabet;
    alphabetChart.innerHTML = alpha.alphabet.map((a) => `
      <button type="button" class="cell-chip" data-pronounce="Letter ${a.character}, dots ${a.dots.join(" ")}">
        <span class="braille-lg">${a.braille}</span>
        <strong>${a.character}</strong>
        <small>${a.dots_label}</small>
      </button>
    `).join("");
    numbersChart.innerHTML = nums.numbers.map((n) => `
      <button type="button" class="cell-chip" data-pronounce="Number ${n.digit}, number sign plus dots ${n.dots.join(" ")}">
        <span class="braille-lg">${n.braille_with_indicator}</span>
        <strong>${n.digit}</strong>
        <small>${n.dots_label}</small>
      </button>
    `).join("");
    punctChart.innerHTML = punct.punctuation.map((p) => `
      <button type="button" class="cell-chip" data-pronounce="Punctuation ${p.symbol}, dots ${p.dots.join(" ")}">
        <span class="braille-lg">${p.braille}</span>
        <strong>${escapeHtml(p.symbol)}</strong>
        <small>${p.dots_label}</small>
      </button>
    `).join("");

    document.querySelectorAll("[data-pronounce]").forEach((b) => {
      b.addEventListener("click", () => window.BrailleApp.speakText(b.getAttribute("data-pronounce")));
    });

    await Promise.all([loadLessons("all"), loadQuizzes("all")]);
    pickPracticeWord();
  } catch (err) {
    window.BrailleApp.toast(err.message, "error");
  }

  function escapeHtml(s) {
    return String(s || "").replace(/[&<>"']/g, (m) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[m]));
  }
});
