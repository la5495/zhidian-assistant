<script setup>
import { onMounted, ref } from 'vue'
import { api } from '../api/client'
import { useAuth } from '../stores/auth'
import JobCard from '../components/JobCard.vue'

const auth = useAuth()
const items = ref([])
const stats = ref({ eligible: 0, uncertain: 0, ineligible: 0 })
const total = ref(0)
const meta = ref(null)
const loading = ref(true)
const error = ref('')
const q = ref('')
const verdict = ref('')
const sort = ref('latest')
const page = ref(1)
const pageSize = 20
let timer = null

const filters = [
  { key: '', label: '全部' },
  { key: 'ELIGIBLE', label: '可报名' },
  { key: 'UNCERTAIN', label: '需确认' },
  { key: 'NOT_ELIGIBLE', label: '不可报名' },
]

async function load() {
  loading.value = true
  error.value = ''
  try {
    const params = new URLSearchParams({ page: String(page.value), page_size: String(pageSize), sort: sort.value })
    if (q.value.trim()) params.set('q', q.value.trim())
    if (verdict.value) params.set('verdict', verdict.value)
    const data = await api(`/jobs?${params.toString()}`)
    items.value = data.items
    stats.value = data.stats
    total.value = data.total
    meta.value = data.meta
  } catch (e) {
    error.value = e.message
  } finally {
    loading.value = false
  }
}

function search() {
  clearTimeout(timer)
  timer = setTimeout(() => {
    page.value = 1
    load()
  }, 300)
}

function setVerdict(key) {
  verdict.value = key
  page.value = 1
  load()
}

function setSort(key) {
  sort.value = key
  page.value = 1
  load()
}

function changePage(delta) {
  const next = page.value + delta
  if (next < 1) return
  if ((next - 1) * pageSize >= total.value) return
  page.value = next
  load()
}

onMounted(load)
</script>

<template>
  <main class="wrap">
    <div class="jobs-head">
      <span class="eyebrow">Matched for you</span>
      <h1>为你匹配的岗位</h1>
      <p class="muted" style="margin: 0.4rem 0 0">
        依据你的档案逐条核对硬性条件。每条结论都附岗位原文，可回原文核对。
      </p>

      <div v-if="!auth.isLoggedIn" class="alert warn jobs-auth-banner">
        你还没有登录，当前仅展示公开岗位。登录后可查看「可报名 / 需确认 / 不可报名」判定。
        <RouterLink to="/login" style="text-decoration: underline; white-space: nowrap">去登录</RouterLink>
      </div>

      <div v-if="meta?.demo_jobs" class="alert warn jobs-auth-banner">
        岗位库含 <b>{{ meta.demo_jobs }}</b> 条<b>演示模拟数据</b>（岗位卡已标注「演示数据」），仅用于展示功能，不是职点迷津真实岗位。
      </div>

      <div class="toolbar">
        <input v-model="q" class="input" placeholder="搜索岗位 / 公司，例如：运营、抖音" aria-label="搜索岗位" @input="search" />
        <div class="filters">
          <button
            v-for="f in filters"
            :key="f.key"
            class="filter-chip"
            :class="{ active: verdict === f.key }"
            type="button"
            @click="setVerdict(f.key)"
          >
            {{ f.label }}
          </button>
        </div>
        <div class="filters" style="margin-left: auto">
          <button class="filter-chip" :class="{ active: sort === 'latest' }" type="button" @click="setSort('latest')">最新发布</button>
          <button class="filter-chip" :class="{ active: sort === 'deadline' }" type="button" @click="setSort('deadline')">按截止时间</button>
        </div>
      </div>

      <div class="jobs-stats">
        <span>当前展示 <b>{{ total }}</b> 个岗位</span>
        <span>可报名 <b>{{ stats.eligible }}</b></span>
        <span>需确认 <b>{{ stats.uncertain }}</b></span>
        <span>不可报名 <b>{{ stats.ineligible }}</b></span>
        <span v-if="meta?.collected_at" class="muted">数据快照 {{ meta.collected_at.slice(0, 10) }}</span>
      </div>
    </div>

    <p v-if="error" class="alert error">{{ error }}</p>

    <div v-if="loading" class="job-grid">
      <div v-for="i in 4" :key="i" class="skeleton"></div>
    </div>

    <div v-else-if="items.length" class="job-grid">
      <JobCard v-for="job in items" :key="job.id" :job="job" />
    </div>

    <div v-else class="empty">没有符合条件的岗位，换个关键词或筛选条件试试。</div>

    <div v-if="total > pageSize" class="pager">
      <button class="btn btn-ghost btn-sm" type="button" :disabled="page === 1" @click="changePage(-1)">上一页</button>
      <span>第 {{ page }} 页 / 共 {{ Math.ceil(total / pageSize) }} 页</span>
      <button class="btn btn-ghost btn-sm" type="button" :disabled="page * pageSize >= total" @click="changePage(1)">下一页</button>
    </div>

    <p v-if="meta?.coverage_note" class="coverage-note" style="margin: 1.2rem 0 2.4rem">
      数据覆盖说明：{{ meta.coverage_note }}
    </p>
  </main>
</template>
