<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { api } from '../api/client'
import { useAuth } from '../stores/auth'
import VerdictBadge from '../components/VerdictBadge.vue'
import { reasonStatusLabel, verdictLabel } from '../utils/markdown'

const route = useRoute()
const auth = useAuth()
const data = ref(null)
const loading = ref(true)
const error = ref('')

const job = computed(() => data.value?.job || null)
const match = computed(() => data.value?.match || null)
const reasons = computed(() => match.value?.reasons || [])
const verdict = computed(() => match.value?.verdict || '')

function statusClass(status) {
  return status === 'PASS' ? 'pass' : status === 'FAIL' ? 'fail' : 'unknown'
}
function statusIcon(status) {
  return status === 'PASS' ? '✓' : status === 'FAIL' ? '✕' : '?'
}
function fmtDate(value) {
  return value ? String(value).slice(0, 10) : '—'
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    data.value = await api(`/jobs/${route.params.id}`)
  } catch (e) {
    error.value = e.message
  } finally {
    loading.value = false
  }
}

onMounted(load)
watch(() => route.params.id, load)
</script>

<template>
  <main class="wrap job-detail-page">
    <RouterLink class="back-link" to="/jobs">← 返回岗位列表</RouterLink>

    <div v-if="loading" class="skeleton" style="height: 320px; margin-top: 1rem"></div>
    <p v-else-if="error" class="alert error">{{ error }}</p>

    <div v-else-if="job" class="detail-layout">
      <div>
        <div class="crumb">
          <RouterLink to="/jobs">岗位推荐</RouterLink>
          <span>/</span>
          <span>{{ job.title }}</span>
        </div>

        <h1 class="detail-title">{{ job.title }}</h1>
        <div class="detail-sub">
          <span>{{ job.company || '单位未标注' }}</span>
          <span v-if="job.company_nature" class="chip line">{{ job.company_nature }}</span>
          <span v-if="job.recruit_type" class="chip">{{ job.recruit_type }}</span>
          <span v-if="job.location" class="chip">{{ job.location }}</span>
          <span v-if="job.education" class="chip">{{ job.education }}</span>
          <span v-if="job.is_demo" class="chip demo">演示数据</span>
        </div>

        <div v-if="job.is_demo" class="alert warn" style="margin-bottom: 1rem">
          该岗位为<b>演示模拟数据</b>，仅用于展示资格匹配机制，不是职点迷津真实岗位。
        </div>

        <section class="detail-section">
          <h2>岗位信息</h2>
          <div class="info-grid">
            <div class="info-item"><div class="k">招聘单位</div><div class="v">{{ job.company || '未标注' }}</div></div>
            <div class="info-item"><div class="k">单位性质</div><div class="v">{{ job.company_nature || '未标注' }}</div></div>
            <div class="info-item"><div class="k">工作地点</div><div class="v">{{ job.location || '未标注' }}</div></div>
            <div class="info-item"><div class="k">学历要求</div><div class="v">{{ job.education || '未标注' }}</div></div>
            <div class="info-item"><div class="k">招聘类型</div><div class="v">{{ job.recruit_type || '未标注' }}</div></div>
            <div class="info-item"><div class="k">报名截止</div><div class="v">{{ job.deadline || (job.deadline_kind === 'open_ended' ? '无固定截止' : '未标注') }}</div></div>
          </div>
        </section>

        <section class="detail-section">
          <h2>岗位要求原文</h2>
          <div class="quote">
            {{ job.major_requirement || job.description || '当前为公开摘要，完整岗位要求需登录职点迷津原文核对。' }}
          </div>
          <p class="small muted" style="margin-top: 0.5rem">以上为采集到的岗位要求摘要，实际以原公告为准。</p>
        </section>

        <section v-if="match" class="detail-section">
          <h2>资格匹配依据</h2>
          <table class="match-table">
            <thead>
              <tr><th>硬性条件</th><th>你的情况</th><th>判定</th><th>依据</th></tr>
            </thead>
            <tbody>
              <tr v-for="r in reasons" :key="r.condition">
                <td>{{ r.condition }}</td>
                <td>{{ r.user_value || '—' }}</td>
                <td>
                  <span class="state" :class="statusClass(r.status)">
                    <span class="ic">{{ statusIcon(r.status) }}</span>
                    {{ reasonStatusLabel(r.status) }}
                  </span>
                </td>
                <td class="evi-q">{{ r.evidence }}</td>
              </tr>
            </tbody>
          </table>
          <div v-if="match.missing?.length" class="alert warn" style="margin-top: 0.8rem">
            需要确认：{{ match.missing.join('、') }}
          </div>
        </section>

        <section v-else class="detail-section">
          <div class="alert warn">
            登录后可查看这个岗位与你的资格匹配依据。
            <RouterLink to="/login" style="text-decoration: underline">去登录</RouterLink>
          </div>
        </section>

        <section class="detail-section">
          <h2>来源与时效</h2>
          <div class="timeline">
            <div class="t-item"><div><b>数据采集：</b>{{ job.collected_at || '—' }}</div></div>
            <div class="t-item"><div><b>岗位发布：</b>{{ fmtDate(job.publish_date) }}</div></div>
            <div class="t-item">
              <div>
                <b>来源页面：</b>
                <a
                  v-if="job.source_url && !job.is_demo"
                  :href="job.source_url"
                  target="_blank"
                  rel="noopener"
                  style="text-decoration: underline; color: var(--ink-800)"
                >
                  职点迷津岗位原文 ↗
                </a>
                <span v-else class="muted">演示数据，无原文链接</span>
              </div>
            </div>
          </div>
          <div class="warn" style="margin-top: 0.9rem">
            {{ data?.disclaimer || '岗位信息以原公告为准，投递前请核对最新要求与截止时间。' }}
          </div>
        </section>
      </div>

      <aside class="aside-card">
        <div class="verdict-big">
          <VerdictBadge v-if="verdict" :verdict="verdict" stamp />
          <span v-else class="chip">登录后判定</span>
          <p v-if="match">
            共 {{ reasons.length }} 项条件核对：{{ reasons.filter((r) => r.status === 'PASS').length }} 项满足，
            {{ reasons.filter((r) => r.status === 'FAIL').length }} 项不满足，
            {{ reasons.filter((r) => r.status === 'UNKNOWN').length }} 项需确认。
          </p>
          <p v-else>登录并根据档案生成判定。</p>
        </div>
        <div class="aside-list">
          <div class="row"><span>招聘单位</span><b>{{ job.company || '未标注' }}</b></div>
          <div class="row"><span>工作地点</span><b>{{ job.location || '未标注' }}</b></div>
          <div class="row"><span>报名截止</span><b>{{ job.deadline || '未标注' }}</b></div>
          <div class="row"><span>数据快照</span><b>{{ fmtDate(job.collected_at) }}</b></div>
        </div>
        <div class="aside-actions">
          <a
            v-if="job.source_url && !job.is_demo"
            class="btn btn-primary btn-block"
            :href="job.source_url"
            target="_blank"
            rel="noopener"
          >
            去原文核对 ↗
          </a>
          <span v-else class="btn btn-ghost btn-block" aria-disabled="true" style="opacity: 0.65; cursor: not-allowed">
            演示数据 · 无原文链接
          </span>
          <RouterLink class="btn btn-ghost btn-block" to="/jobs">返回岗位列表</RouterLink>
        </div>
        <p class="small muted" style="margin-top: 0.9rem; line-height: 1.6">
          我们不会替你投递，也不会预测录取概率。只把「能不能报」讲清楚。
        </p>
      </aside>
    </div>
  </main>
</template>
