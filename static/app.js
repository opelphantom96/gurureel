// GuruReel frontend — upload -> extract -> lesson+quiz -> render -> play+quiz.
let photoBlob = null;      // File/Blob of the chosen page photo
let material = null;       // extraction JSON
let lesson = null;         // lesson+quiz JSON
let quizState = { idx: 0, score: 0, answered: false };

const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");

async function loadSamples() {
  const r = await fetch("/api/samples");
  const data = await r.json();
  $("samples").innerHTML = data.samples.map((s) =>
    `<div class="sample" data-id="${s.id}" data-title="${esc(s.judul)}">
       <img src="${s.image}" alt="${esc(s.judul)}" loading="lazy">
       <div>${esc(s.judul)} · ${esc(s.mapel)}</div>
     </div>`).join("");
  document.querySelectorAll(".sample").forEach((el) => {
    el.addEventListener("click", async () => {
      document.querySelectorAll(".sample").forEach((x) => x.classList.remove("sel"));
      el.classList.add("sel");
      const resp = await fetch(el.querySelector("img").src);
      photoBlob = await resp.blob();
      $("preview-img").src = el.querySelector("img").src;
      $("preview").hidden = false;
      $("preview-img").scrollIntoView({ behavior: "smooth", block: "center" });
    });
  });
}

async function loadLibrary() {
  const r = await fetch("/api/lessons");
  const data = await r.json();
  const list = $("library-list");
  if (!data.lessons || !data.lessons.length) {
    list.innerHTML = '<p class="hint">Belum ada pelajaran. Buat yang pertama di atas!</p>';
    return;
  }
  list.innerHTML = data.lessons.map((l) =>
    `<div class="lib-item"><div><div class="t">${esc(l.title)}</div>
     <div class="s">${esc(l.subtitle || "")} · ${esc(l.created || "")}</div></div>
     <a href="${l.video}" target="_blank" rel="noopener">▶ Tonton</a></div>`).join("");
}

$("photo").addEventListener("change", (e) => {
  const f = e.target.files[0];
  if (!f) return;
  photoBlob = f;
  $("preview-img").src = URL.createObjectURL(f);
  $("preview").hidden = false;
});

$("extract-btn").addEventListener("click", async () => {
  if (!photoBlob) return;
  const btn = $("extract-btn");
  btn.disabled = true; btn.textContent = "Membaca halaman… (AI vision)";
  const fd = new FormData();
  fd.append("photo", photoBlob, "halaman.jpg");
  try {
    const r = await fetch("/api/extract", { method: "POST", body: fd });
    const data = await r.json();
    if (!r.ok) throw new Error(data.error || "Ekstraksi gagal");
    if (data.bukan_buku) {
      alert("Foto ini bukan halaman buku. Coba foto halaman buku paket yang teksnya jelas.");
      return;
    }
    material = data;
    renderMaterial(data);
    $("step2").hidden = false;
    $("step2").scrollIntoView({ behavior: "smooth" });
  } catch (err) {
    alert("Ekstraksi gagal: " + err.message);
  } finally {
    btn.disabled = false; btn.textContent = "Ekstrak materi dengan AI";
  }
});

function renderMaterial(d) {
  $("material").innerHTML =
    `<h3>${esc(d.judul)} <span class="chip">${esc(d.mata_pelajaran || "")}</span></h3>
     <p>${esc(d.ringkasan || "")}</p>
     <ul class="poin">${(d.poin_penting || []).map((p) => `<li>${esc(p)}</li>`).join("")}</ul>
     <div>${(d.istilah || []).map((t) => `<span class="chip"><b>${esc(t.istilah)}</b> — ${esc(t.arti)}</span>`).join("")}</div>
     ${(d.rumus_atau_contoh || []).map((x) => `<div class="formula">${esc(x)}</div>`).join("")}`;
  const u = d.usage || {};
  $("extract-meta").textContent =
    `Dibaca oleh ${d.model || "AI vision"}${u.total_tokens ? ` · ${u.total_tokens} token` : ""}` +
    (d.attempts > 1 ? ` · ${d.attempts} percobaan` : "") +
    ` · Hanya memakai isi foto — tidak ada fakta tambahan dari luar.`;
}

$("lesson-btn").addEventListener("click", async () => {
  if (!material) return;
  const btn = $("lesson-btn");
  btn.disabled = true; btn.textContent = "Menyusun naskah & kuis…";
  try {
    const r = await fetch("/api/lesson", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ material }),
    });
    const data = await r.json();
    if (!r.ok) throw new Error(data.error || "Gagal menyusun pelajaran");
    lesson = data;
    renderLesson(data);
    $("step3").hidden = false;
    $("step3").scrollIntoView({ behavior: "smooth" });
  } catch (err) {
    alert("Gagal menyusun pelajaran: " + err.message);
  } finally {
    btn.disabled = false; btn.textContent = "Susun pelajaran & kuis";
  }
});

function renderLesson(d) {
  $("lesson-view").innerHTML =
    `<h3>${esc(d.title)} <span class="chip">${esc(d.subtitle || "")}</span></h3>` +
    (d.scenes || []).map((sc, i) =>
      `<div class="scene"><h4>Bagian ${i + 1} — ${esc(sc.heading)}</h4>
       <p>${esc(sc.narration || "")}</p>
       ${(sc.bullets || []).map((b) => `<p>• ${b}</p>`).join("")}
       ${sc.formula ? `<div class="formula">${esc(sc.formula)}</div>` : ""}
       ${sc.term ? `<p><b>${esc(sc.term.name)}</b> — ${esc(sc.term.meaning)}</p>` : ""}
      </div>`).join("") +
    `<p><b>Kuis:</b> ${(d.quiz || []).length} soal pilihan ganda dari materi yang sama.</p>`;
  const probs = d._validation_problems || [];
  const w = $("lesson-warn");
  if (probs.length) {
    w.hidden = false;
    w.textContent = "⚠ Perlu ditinjau: " + probs.join("; ") +
      " — periksa soal itu sebelum dipakai di kelas.";
  } else {
    w.hidden = true;
  }
}

$("render-btn").addEventListener("click", async () => {
  if (!lesson) return;
  const btn = $("render-btn");
  btn.disabled = true; btn.textContent = "Mengirim ke render…";
  $("step4").hidden = false;
  $("render-status").innerHTML = '<p class="hint">Render dimulai… (animasi + narasi, ±1–2 menit)</p>';
  try {
    const r = await fetch("/api/render", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ lesson, material }),
    });
    const data = await r.json();
    if (!r.ok) throw new Error(data.error || "Render gagal dimulai");
    pollRender(data.job_id);
  } catch (err) {
    $("render-status").innerHTML = `<p class="warn">Render gagal: ${esc(err.message)}</p>`;
    btn.disabled = false; btn.textContent = "🎥 Render video pelajaran";
  }
});

async function pollRender(jobId) {
  for (let i = 0; i < 90; i++) {   // up to ~15 min, 10s interval
    await new Promise((res) => setTimeout(res, 10000));
    const r = await fetch("/api/render/" + jobId);
    const job = await r.json();
    if (job.status === "done") {
      $("render-status").innerHTML = '<p class="score">✅ Video selesai!</p>';
      const player = $("player");
      player.src = job.video; player.hidden = false;
      $("download-link").href = job.video;
      $("download-row").hidden = false;
      $("quiz-box").hidden = false;
      quizState = { idx: 0, score: 0, answered: false };
      renderQuiz();
      loadLibrary();
      $("render-btn").disabled = false;
      $("render-btn").textContent = "🎥 Render video pelajaran";
      $("step4").scrollIntoView({ behavior: "smooth" });
      return;
    }
    if (job.status === "error") {
      $("render-status").innerHTML = `<p class="warn">Render gagal: ${esc(job.error || "")}</p>`;
      $("render-btn").disabled = false;
      $("render-btn").textContent = "🎥 Render video pelajaran";
      return;
    }
    $("render-status").innerHTML =
      `<p class="hint">Merender video… ${Math.floor((i + 1) * 10 / 60)} mnt ${((i + 1) * 10) % 60} dtk — jangan tutup halaman ini.</p>`;
  }
  $("render-status").innerHTML = '<p class="warn">Render terlalu lama. Coba lagi nanti.</p>';
  $("render-btn").disabled = false;
}

function renderQuiz() {
  const q = lesson.quiz[quizState.idx];
  if (!q) {
    $("quiz").innerHTML =
      `<p class="score">Skor akhir: ${quizState.score} / ${lesson.quiz.length} benar.</p>
       <p>${quizState.score === lesson.quiz.length ? "Sempurna! 🎉" :
         quizState.score >= 3 ? "Bagus — ulangi bagian yang masih salah." :
         "Coba tonton lagi videonya, lalu ulangi kuisnya."}</p>
       <button class="primary" onclick="quizState={idx:0,score:0,answered:false};renderQuiz();">Ulangi kuis</button>`;
    return;
  }
  $("quiz").innerHTML =
    `<div class="q"><p>Soal ${quizState.idx + 1} dari ${lesson.quiz.length}: ${esc(q.pertanyaan)}</p>
     ${q.pilihan.map((o, j) =>
       `<button class="opt" data-j="${j}">${esc(o)}</button>`).join("")}
     <div class="expl" hidden></div></div>`;
  document.querySelectorAll(".opt").forEach((btn) => {
    btn.addEventListener("click", () => {
      if (quizState.answered) return;
      quizState.answered = true;
      const picked = parseInt(btn.dataset.j, 10);
      const correct = picked === q.jawaban_benar;
      if (correct) quizState.score++;
      document.querySelectorAll(".opt").forEach((b, j) => {
        b.disabled = true;
        if (j === q.jawaban_benar) b.classList.add("correct");
        else if (j === picked) b.classList.add("wrong");
      });
      const expl = document.querySelector(".expl");
      expl.hidden = false;
      expl.textContent = (correct ? "✅ Benar! " : "❌ Belum tepat. ") + q.penjelasan;
      const next = document.createElement("button");
      next.className = "primary";
      next.textContent = quizState.idx + 1 < lesson.quiz.length ? "Soal berikutnya" : "Lihat skor";
      next.style.marginTop = "10px";
      next.addEventListener("click", () => {
        quizState.idx++; quizState.answered = false; renderQuiz();
      });
      document.querySelector(".q").appendChild(next);
    });
  });
}

loadSamples();
loadLibrary();
