<script setup>
import { computed, onMounted, ref } from 'vue'
import { api } from '../api/client'
import { useAuth } from '../stores/auth'

const auth = useAuth()
const coverage = ref(null)
const error = ref('')

onMounted(async () => {
  try {
    coverage.value = await api('/meta/coverage')
  } catch (e) {
    error.value = e.message
  }
})

const realJobs = computed(() => coverage.value?.real_jobs ?? 54)
const demoJobs = computed(() => coverage.value?.demo_jobs ?? 0)
const collectedAt = computed(() => (coverage.value?.collected_at || '2026-12-09').slice(0, 10))
</script>

<template>
  <main>
    <section class="wrap hero">
      <div class="orb gold"></div>
      <div class="orb blue"></div>

      <div>
        <span class="eyebrow">央国企 AI 求职助手</span>
        <h1 class="display">让每一个岗位，<br />都值得你 <span class="mark">报名</span>。</h1>
        <p class="lead">
          基于职点迷津真实岗位数据，逐条核对学历、专业、应届身份与截止时间。
          只推荐你真正能报的岗位，并且每句话都能追溯到原文。
        </p>
        <div class="hero-actions">
          <RouterLink class="btn btn-primary" :to="auth.isLoggedIn ? '/chat' : '/login'">
            {{ auth.isLoggedIn ? '继续对话' : '开始对话' }}
            <svg class="arrow" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <path d="M5 12h14M13 6l6 6-6 6" />
            </svg>
          </RouterLink>
          <RouterLink class="btn btn-ghost" to="/jobs">浏览岗位</RouterLink>
        </div>
        <div class="hero-note">
          <span><i></i>数据来自职点迷津</span>
          <span><i></i>可报名 / 需确认 / 不可报名</span>
          <span><i></i>结论附原文证据</span>
        </div>
      </div>

      <div class="hero-stack" aria-hidden="true">
        <article class="job-card">
          <header>
            <div>
              <div class="job-title">法务副经理</div>
              <div class="job-company">上海实业(集团) · 国企</div>
            </div>
            <span class="stamp ineligible">不可报名</span>
          </header>
          <div class="job-meta">
            <span class="chip">北京</span><span class="chip">本科</span><span class="chip">社招</span>
          </div>
          <div class="evi-mini fail">岗位要求法律专业，且为社招，应届不满足。</div>
        </article>
        <article class="job-card">
          <header>
            <div>
              <div class="job-title">达人运营实习生</div>
              <div class="job-company">抖音 · 民营企业</div>
            </div>
            <span class="stamp eligible">可报名</span>
          </header>
          <div class="job-meta">
            <span class="chip">上海 / 杭州</span><span class="chip gold">市场营销</span><span class="chip">实习</span>
          </div>
          <div class="evi-mini">原文：本科及以上学历在读，市场营销等专业。</div>
        </article>
        <article class="job-card">
          <header>
            <div>
              <div class="job-title">项目经理</div>
              <div class="job-company">杭州水处理 · 央企</div>
            </div>
            <span class="stamp uncertain">需确认</span>
          </header>
          <div class="job-meta">
            <span class="chip">杭州</span><span class="chip">本科</span><span class="chip">专业未明确</span>
          </div>
          <div class="evi-mini unknown">专业要求未明确，不硬判，提示人工确认。</div>
        </article>
      </div>
    </section>

    <div class="ticker" aria-hidden="true">
      <div class="ticker-track">
        <span>达人运营实习生 <b>可报名</b></span>
        <span>项目经理 <b>需确认</b></span>
        <span>法务副经理 <b>不可报名</b></span>
        <span>食安管理岗 <b>专业不符</b></span>
        <span>车间班长岗 <b>社招 / 地点</b></span>
        <span>资深质量工程师 <b>不可报名</b></span>
        <span>达人运营实习生 <b>可报名</b></span>
        <span>项目经理 <b>需确认</b></span>
        <span>法务副经理 <b>不可报名</b></span>
        <span>食安管理岗 <b>专业不符</b></span>
      </div>
    </div>

    <section class="wrap" style="padding-top: 0">
      <div class="stats">
        <div class="stat">
          <div class="num">8.9<small>万</small></div>
          <div class="label">职点迷津站点岗位总量</div>
        </div>
        <div class="stat">
          <div class="num">{{ realJobs }}<small>个</small></div>
          <div class="label">真实公开采集（{{ collectedAt }}）</div>
        </div>
        <div class="stat">
          <div class="num">3<small>态</small></div>
          <div class="label">可报名 / 需确认 / 不可报名</div>
        </div>
        <div class="stat">
          <div class="num">100<small>%</small></div>
          <div class="label">岗位带原文链接，可溯源</div>
        </div>
      </div>
      <p v-if="error" class="alert error" style="margin-top: 1rem">数据加载失败：{{ error }}</p>
      <p v-else-if="demoJobs" class="coverage-note" style="margin-top: 1rem">
        另有 <b>{{ demoJobs }}</b> 条<b>演示模拟岗位</b>（界面已标注「演示数据」），仅用于展示三态匹配与对话，不是职点迷津真实岗位。
      </p>
    </section>

    <section class="section wrap">
      <div class="section-head">
        <div>
          <span class="eyebrow">Trust by design</span>
          <h2>可信，不是口号，是机制</h2>
          <p>三条硬规则写进产品逻辑：数据可溯源、结论有证据、不确定就直说。</p>
        </div>
      </div>
      <div class="principles">
        <article class="principle">
          <span class="idx">01 / TRACEABLE</span>
          <h3>数据可溯源</h3>
          <p>每个岗位都带原始链接与采集时间，点开就能回到职点迷津原文核对。</p>
          <span class="big-num">源</span>
        </article>
        <article class="principle">
          <span class="idx">02 / EVIDENCE</span>
          <h3>结论有证据</h3>
          <p>“可报名”背后是逐条硬性条件比对，每条结论都附岗位原文片段。</p>
          <span class="big-num">证</span>
        </article>
        <article class="principle">
          <span class="idx">03 / HONESTY</span>
          <h3>不确定就直说</h3>
          <p>关键信息缺失时标记“需确认”，绝不把“看起来像”包装成“你能报”。</p>
          <span class="big-num">诚</span>
        </article>
      </div>
    </section>

    <section class="section wrap" style="padding-top: 0">
      <div class="section-head">
        <div>
          <span class="eyebrow">How it works</span>
          <h2>四步，从简历到可报名岗位</h2>
        </div>
      </div>
      <div class="flow">
        <div class="flow-step">
          <span class="no">01</span><h3>建档案 / 传简历</h3>
          <p>学历、专业、毕业年份、政治面貌与简历自动解析，逐项可核对。</p>
        </div>
        <div class="flow-step">
          <span class="no">02</span><h3>逐条资格比对</h3>
          <p>规则引擎 + 模型解析，学历 / 专业 / 应届身份 / 截止时间逐项判定。</p>
        </div>
        <div class="flow-step">
          <span class="no">03</span><h3>三态结果呈现</h3>
          <p>可报名、需确认、不可报名分开呈现，不可报名必须给出原因。</p>
        </div>
        <div class="flow-step">
          <span class="no">04</span><h3>回原文核对</h3>
          <p>每个结论附岗位原文与来源链接，改简历后重新匹配。</p>
        </div>
      </div>
    </section>

    <section class="section wrap" style="padding-top: 0">
      <div class="section-head">
        <div>
          <span class="eyebrow">Start now</span>
          <h2>现在就试一次</h2>
          <p>登录后上传简历，30 秒看到你能报的岗位。</p>
        </div>
        <RouterLink class="btn btn-primary" :to="auth.isLoggedIn ? '/resume' : '/login'">
          {{ auth.isLoggedIn ? '上传简历' : '登录体验' }}
        </RouterLink>
      </div>
      <div class="pages">
        <RouterLink class="page-card" to="/chat">
          <div class="thumb"><div class="t-line w55"></div><div class="t-line w70"></div><div class="t-line w40"></div><div class="t-pill"></div><div class="t-pill"></div></div>
          <div class="body"><b>智能对话</b><span>流式回复 · 岗位卡 · 来源引用</span></div>
        </RouterLink>
        <RouterLink class="page-card" to="/resume">
          <div class="thumb"><div class="t-line w70"></div><div class="t-line w40"></div><div class="t-line w55"></div><div class="t-pill"></div><div class="t-pill"></div></div>
          <div class="body"><b>简历解析核对</b><span>逐字段可编辑 · 原文出处</span></div>
        </RouterLink>
        <RouterLink class="page-card" to="/jobs">
          <div class="thumb"><div class="t-line w40"></div><div class="t-line w55"></div><div class="t-line w70"></div><div class="t-pill"></div><div class="t-pill"></div></div>
          <div class="body"><b>岗位推荐</b><span>三态徽章 · 筛选 · 匹配摘要</span></div>
        </RouterLink>
      </div>
    </section>

    <footer class="footer">
      <div class="wrap footer-inner">
        <div>© 2026 职点迷津 AI 求职助手</div>
        <div class="mono small">DATA SNAPSHOT · {{ collectedAt }}</div>
      </div>
    </footer>
  </main>
</template>
