/* 职点迷津 · 原型交互（原生 JS，无依赖） */
(function () {
  "use strict";

  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

  /* ---------- 入场揭示 ---------- */
  function initReveal() {
    const nodes = $$("[data-reveal]");
    if (!("IntersectionObserver" in window)) {
      nodes.forEach((n) => n.classList.add("in"));
      return;
    }
    const io = new IntersectionObserver(
      (entries) => {
        entries.forEach((e) => {
          if (e.isIntersecting) {
            e.target.classList.add("in");
            io.unobserve(e.target);
          }
        });
      },
      { threshold: 0.12 }
    );
    nodes.forEach((n) => io.observe(n));
  }

  /* ---------- 数字滚动 ---------- */
  function initCounters() {
    const nodes = $$("[data-count]");
    if (!nodes.length) return;
    const animate = (el) => {
      const target = parseFloat(el.dataset.count || "0");
      const decimals = (el.dataset.count.split(".")[1] || "").length;
      const suffix = el.dataset.suffix || "";
      const dur = 1400;
      const start = performance.now();
      const step = (now) => {
        const p = Math.min(1, (now - start) / dur);
        const eased = 1 - Math.pow(1 - p, 3);
        el.textContent = (target * eased).toFixed(decimals) + suffix;
        if (p < 1) requestAnimationFrame(step);
      };
      requestAnimationFrame(step);
    };
    const io = new IntersectionObserver(
      (entries) => {
        entries.forEach((e) => {
          if (e.isIntersecting) {
            animate(e.target);
            io.unobserve(e.target);
          }
        });
      },
      { threshold: 0.5 }
    );
    nodes.forEach((n) => io.observe(n));
  }

  /* ---------- 导航高亮 ---------- */
  function initNav() {
    const file = location.pathname.split("/").pop() || "index.html";
    $$(".nav-links a").forEach((a) => {
      const href = a.getAttribute("href");
      if (href === file) a.classList.add("active");
    });
  }

  /* ---------- 卡片光斑 ---------- */
  function initTilt() {
    $$(".job-card").forEach((card) => {
      card.addEventListener("pointermove", (e) => {
        const r = card.getBoundingClientRect();
        card.style.setProperty("--mx", ((e.clientX - r.left) / r.width) * 100 + "%");
        card.style.setProperty("--my", ((e.clientY - r.top) / r.height) * 100 + "%");
      });
    });
  }

  /* ---------- 登录页 ---------- */
  function initAuth() {
    const tabs = $$(".auth-tabs button");
    if (!tabs.length) return;
    const title = $("[data-auth-title]");
    const submit = $("[data-auth-submit]");
    const form = $("[data-auth-form]");
    const msg = $(".form-msg");
    let mode = "login";

    tabs.forEach((t) =>
      t.addEventListener("click", () => {
        tabs.forEach((x) => x.classList.remove("active"));
        t.classList.add("active");
        mode = t.dataset.tab;
        if (title) title.textContent = mode === "login" ? "欢迎回来" : "创建你的求职档案";
        if (submit) submit.textContent = mode === "login" ? "登 录" : "注册并开始";
        if (msg) msg.textContent = "";
      })
    );

    const eye = $("[data-eye]");
    if (eye) {
      eye.addEventListener("click", () => {
        const input = $("#password");
        if (!input) return;
        input.type = input.type === "password" ? "text" : "password";
        eye.setAttribute("aria-label", input.type === "password" ? "显示密码" : "隐藏密码");
      });
    }

    if (form) {
      form.addEventListener("submit", (e) => {
        e.preventDefault();
        const user = $("#username");
        const pass = $("#password");
        if (!user.value.trim() || !pass.value.trim()) {
          if (msg) {
            msg.className = "form-msg error";
            msg.textContent = "请填写账号和密码。";
          }
          return;
        }
        if (pass.value.length < 6) {
          if (msg) {
            msg.className = "form-msg error";
            msg.textContent = "密码至少 6 位（原型演示）。";
          }
          return;
        }
        if (msg) {
          msg.className = "form-msg ok";
          msg.textContent = mode === "login" ? "登录成功，正在进入工作台…" : "注册成功，正在初始化档案…";
        }
        localStorage.setItem("zdmj-user", user.value.trim());
        setTimeout(() => (location.href = "chat.html"), 800);
      });
    }
  }

  /* ---------- 对话页 ---------- */
  const CHAT_JOBS = [
    {
      title: "达人运营实习生 - 抖音电商运营",
      company: "抖音 · 民营企业 · 上海 / 杭州",
      verdict: "eligible",
      verdictText: "可报名",
      tags: ["本科在读", "市场营销", "实习"],
      evidence: "岗位原文：本科及以上学历在读, 电商, 市场营销, 数据分析, 新传",
      quote: "本科及以上学历在读, 电商, 市场营销, 数据分析, 新传",
    },
    {
      title: "项目经理",
      company: "杭州水处理技术研究开发中心 · 央企 · 杭州",
      verdict: "uncertain",
      verdictText: "需确认",
      tags: ["本科", "社招", "专业未明确"],
      evidence: "岗位未明确专业要求与是否接受应届，建议人工确认。",
      quote: "岗位详情需登录查看，专业要求未明确",
    },
  ];

  function jobCardHTML(job) {
    return `
      <div class="msg-job in">
        <div class="row">
          <div>
            <h4>${job.title}</h4>
            <div class="comp">${job.company}</div>
          </div>
          <span class="verdict ${job.verdict}"><span class="dot"></span>${job.verdictText}</span>
        </div>
        <div class="job-meta">${job.tags.map((t) => `<span class="chip">${t}</span>`).join("")}</div>
        <div class="evi">${job.evidence}</div>
        <div class="actions">
          <a class="btn btn-sm btn-ghost" href="job-detail.html">查看依据</a>
          <a class="btn btn-sm btn-primary" href="job-detail.html">岗位详情</a>
        </div>
      </div>`;
  }

  function typeText(el, text, speed = 18) {
    return new Promise((resolve) => {
      let i = 0;
      const caret = document.createElement("span");
      caret.className = "caret";
      el.appendChild(caret);
      const timer = setInterval(() => {
        i += 1;
        el.firstChild && caret.before(document.createTextNode(text[i - 1] || ""));
        if (i >= text.length) {
          clearInterval(timer);
          caret.remove();
          resolve();
        }
      }, speed);
    });
  }

  function initChat() {
    const messages = $("#chatMessages");
    if (!messages) return;
    const input = $("#chatInput");
    const send = $("#chatSend");
    const quick = $$(".quick button");
    const stream = $("[data-stream]");

    // 首次进入，把欢迎语逐字打出
    if (stream) {
      const text = stream.dataset.stream;
      stream.textContent = "";
      setTimeout(() => typeText(stream, text, 16), 450);
    }

    function addUser(text) {
      const wrap = document.createElement("div");
      wrap.className = "msg user";
      wrap.innerHTML = `<div class="avatar me">我</div><div class="bubble">${escapeHTML(text)}</div>`;
      messages.appendChild(wrap);
      messages.scrollTop = messages.scrollHeight;
    }

    function addTyping() {
      const wrap = document.createElement("div");
      wrap.className = "msg ai";
      wrap.innerHTML = `<div class="avatar ai">雁</div><div class="bubble"><span class="typing"><i></i><i></i><i></i></span></div>`;
      messages.appendChild(wrap);
      messages.scrollTop = messages.scrollHeight;
      return wrap;
    }

    async function reply(userText) {
      const typing = addTyping();
      await wait(800);
      typing.remove();

      const wrap = document.createElement("div");
      wrap.className = "msg ai";
      wrap.innerHTML = `<div class="avatar ai">雁</div><div class="bubble"><p class="reply-lead"></p><div class="reply-jobs"></div></div>`;
      messages.appendChild(wrap);
      const lead = $(".reply-lead", wrap);
      const isCity = /城市|上海|杭州|地点/.test(userText);
      const text = isCity
        ? "按你的意向城市（上海 / 杭州）和应届身份，我重新核对了一遍硬性条件。以下结论都附了岗位原文，点开可以核对。"
        : "我按你的档案逐条核对了学历、专业、招聘对象和城市。结论分为「可报名 / 需确认 / 不可报名」三态，没有把握的不会硬判。";
      await typeText(lead, text, 14);

      const box = $(".reply-jobs", wrap);
      const jobs = /城市|上海|杭州|地点/.test(userText) ? CHAT_JOBS : CHAT_JOBS;
      for (const job of jobs) {
        box.insertAdjacentHTML("beforeend", jobCardHTML(job));
        box.lastElementChild.classList.add("in");
        await wait(260);
      }
      messages.scrollTop = messages.scrollHeight;
    }

    function submit() {
      const text = input.value.trim();
      if (!text) return;
      addUser(text);
      input.value = "";
      input.focus();
      reply(text);
    }

    send && send.addEventListener("click", submit);
    input &&
      input.addEventListener("keydown", (e) => {
        if (e.key === "Enter" && !e.shiftKey) {
          e.preventDefault();
          submit();
        }
      });
    quick.forEach((b) =>
      b.addEventListener("click", () => {
        input.value = b.dataset.prompt || b.textContent;
        submit();
      })
    );
  }

  /* ---------- 简历页 ---------- */
  function initResume() {
    const zones = $$("[data-dropzone]");
    const zone = zones[0];
    if (!zone) return;
    const file = $("[data-file]");
    const fill = $("[data-progress]");
    const val = $("[data-progress-val]");
    const rows = $$(".parse-row");
    const hls = $$(".hl");

    // 进度环动画
    if (fill) {
      const len = fill.getTotalLength ? fill.getTotalLength() : 151;
      fill.style.strokeDasharray = len;
      fill.style.strokeDashoffset = len;
      requestAnimationFrame(() => {
        fill.style.transition = "stroke-dashoffset 1.2s cubic-bezier(.2,.7,.2,1)";
        fill.style.strokeDashoffset = len * (1 - 0.86);
      });
    }
    let n = 0;
    const t = setInterval(() => {
      n += 2;
      if (n >= 86) {
        n = 86;
        clearInterval(t);
      }
      if (val) val.textContent = n + "%";
    }, 28);

    // 逐行入场
    rows.forEach((r, i) => {
      r.style.opacity = "0";
      r.style.transform = "translateY(10px)";
      setTimeout(() => {
        r.style.transition = "opacity .5s, transform .5s";
        r.style.opacity = "1";
        r.style.transform = "none";
      }, 120 + i * 70);
    });

    // 点击 / 聚焦字段 -> 高亮简历原文
    const highlightSource = (row) => {
      const key = row.dataset.key;
      hls.forEach((h) => h.classList.remove("active"));
      const h = hls.find((x) => x.dataset.key === key);
      if (h) {
        h.classList.add("active");
        h.scrollIntoView({ behavior: "smooth", block: "center" });
      }
    };
    rows.forEach((r) => {
      r.addEventListener("click", (e) => {
        if (e.target.tagName !== "INPUT") highlightSource(r);
      });
      const input = r.querySelector("input");
      input && input.addEventListener("focus", () => highlightSource(r));
    });

    zones.forEach((z) => z.addEventListener("click", () => file && file.click()));
    ["dragover", "dragenter"].forEach((ev) =>
      zone.addEventListener(ev, (e) => {
        e.preventDefault();
        zone.classList.add("drag");
      })
    );
    ["dragleave", "drop"].forEach((ev) =>
      zone.addEventListener(ev, (e) => {
        e.preventDefault();
        zone.classList.remove("drag");
      })
    );
    zone.addEventListener("drop", (e) => {
      const f = e.dataTransfer.files[0];
      if (f) showFile(f.name);
    });
    file &&
      file.addEventListener("change", () => {
        if (file.files[0]) showFile(file.files[0].name);
      });
    function showFile(name) {
      $("[data-filename]").textContent = "已选择：" + name;
    }
  }

  /* ---------- 岗位列表 ---------- */
  function initJobs() {
    const grid = $("[data-job-grid]");
    if (!grid) return;
    const original = grid.innerHTML;
    const skeletons = Array.from({ length: 4 })
      .map(() => '<div class="skeleton"></div>')
      .join("");
    grid.innerHTML = skeletons;
    setTimeout(() => {
      grid.innerHTML = original;
      grid.classList.add("in");
      initTilt();
      $$(".stamp", grid).forEach((s, i) => {
        s.style.opacity = "0";
        setTimeout(() => s.classList.add("land"), 120 + i * 60);
      });
      revealAll(grid);
    }, 650);

    const search = $("[data-search]");
    const filters = $$("[data-filter]");
    let activeFilter = "all";

    function apply() {
      const q = (search ? search.value : "").trim().toLowerCase();
      let shown = 0;
      $$("[data-job]", grid).forEach((card) => {
        const text = card.textContent.toLowerCase();
        const verdict = card.dataset.verdict || "";
        const okQ = !q || text.includes(q);
        const okF = activeFilter === "all" || verdict === activeFilter;
        const ok = okQ && okF;
        card.style.display = ok ? "" : "none";
        if (ok) shown += 1;
      });
      const count = $("[data-shown]");
      if (count) count.textContent = shown;
    }
    search && search.addEventListener("input", apply);
    filters.forEach((f) =>
      f.addEventListener("click", () => {
        filters.forEach((x) => x.classList.remove("active"));
        f.classList.add("active");
        activeFilter = f.dataset.filter;
        apply();
      })
    );
  }

  /* ---------- 详情页 ---------- */
  function initDetail() {
    const copy = $("[data-copy]");
    copy &&
      copy.addEventListener("click", async () => {
        try {
          await navigator.clipboard.writeText(copy.dataset.copy);
          copy.textContent = "已复制链接";
          setTimeout(() => (copy.textContent = "复制原文链接"), 1600);
        } catch (e) {
          copy.textContent = "复制失败";
        }
      });
  }

  /* ---------- 工具 ---------- */
  function wait(ms) {
    return new Promise((r) => setTimeout(r, ms));
  }
  function escapeHTML(s) {
    return s.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  }
  function revealAll(root) {
    $$("[data-reveal]", root).forEach((n) => n.classList.add("in"));
  }

  document.addEventListener("DOMContentLoaded", () => {
    initReveal();
    initCounters();
    initNav();
    initTilt();
    initAuth();
    initChat();
    initResume();
    initJobs();
    initDetail();
  });
})();
