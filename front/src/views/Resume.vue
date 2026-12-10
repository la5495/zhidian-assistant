<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { api } from '../api/client'
import { useAuth } from '../stores/auth'

const auth = useAuth()
const router = useRouter()

const FIELDS = [
  { key: 'name', label: '姓名' },
  { key: 'education', label: '学历' },
  { key: 'school', label: '学校' },
  { key: 'major', label: '专业' },
  { key: 'graduation_month', label: '毕业时间' },
  { key: 'is_fresh_graduate', label: '应届身份', type: 'bool' },
  { key: 'political_status', label: '政治面貌' },
  { key: 'language_level', label: '外语' },
  { key: 'target_cities', label: '意向城市', type: 'list' },
  { key: 'expected_industry', label: '意向行业' },
  { key: 'gender', label: '性别' },
  { key: 'birth_date', label: '出生年月' },
  { key: 'hometown', label: '生源地' },
]

const CONFLICT_LABELS = {
  education: '学历',
  major: '专业',
  graduation_month: '毕业时间',
  political_status: '政治面貌',
  language_level: '外语',
  target_cities: '意向城市',
}

const fileInput = ref(null)
const result = ref(null)
const fields = ref({})
const profile = ref(null)
const loading = ref(false)
const saving = ref(false)
const error = ref('')
const message = ref('')
const parserSource = ref('llm')
const dragging = ref(false)

const parsedCount = computed(
  () =>
    Object.values(fields.value).filter((v) => {
      if (Array.isArray(v)) return v.length > 0
      return v !== null && v !== undefined && v !== ''
    }).length
)
const progress = computed(() => Math.round((parsedCount.value / FIELDS.length) * 100))
const ringOffset = computed(() => 151 * (1 - progress.value / 100))

function normalizeConflictValue(key, value) {
  if (key === 'target_cities') {
    const arr = Array.isArray(value) ? value : String(value).split(/[、,，/\s]+/)
    return arr
      .map((v) => String(v).trim())
      .filter(Boolean)
      .sort()
      .join('|')
  }
  return String(value).trim()
}

const conflicts = computed(() => {
  if (!result.value || !profile.value) return []
  const out = []
  const keys = ['education', 'major', 'graduation_month', 'political_status', 'language_level', 'target_cities']
  for (const key of keys) {
    const a = profile.value[key]
    const b = fields.value[key]
    if (a === null || a === undefined || a === '' || b === null || b === undefined || b === '') continue
    if (normalizeConflictValue(key, a) !== normalizeConflictValue(key, b)) {
      out.push({ field: key, profile_value: a, resume_value: b })
    }
  }
  return out
})

function confidenceClass(value) {
  return value === 'high' ? 'high' : value === 'mid' ? 'mid' : 'low'
}
function confidenceText(value) {
  return value === 'high' ? '高' : value === 'mid' ? '中' : '低'
}
function displayValue(key, value) {
  if (key === 'is_fresh_graduate') return value === true ? '应届' : value === false ? '非应届' : '未提及'
  if (Array.isArray(value)) return value.join('、')
  return value
}

function applyResult(data) {
  result.value = data
  const initial = {}
  for (const f of FIELDS) {
    initial[f.key] = data.parsed?.[f.key] ?? null
  }
  if (Array.isArray(initial.target_cities)) initial.target_cities = initial.target_cities.join('、')
  fields.value = initial
}

async function loadLatest() {
  try {
    const prof = await api('/profile')
    profile.value = prof.profile
  } catch {
    /* 忽略 */
  }
  try {
    const data = await api('/resume/latest')
    if (data.resume) applyResult(data.resume)
  } catch {
    /* 无简历时忽略 */
  }
}

function triggerFile() {
  fileInput.value?.click()
}

async function onFile(event) {
  const file = event.target.files?.[0]
  if (!file) return
  await upload(file)
  event.target.value = ''
}

async function upload(file) {
  loading.value = true
  error.value = ''
  message.value = ''
  try {
    const fd = new FormData()
    fd.append('file', file)
    const data = await api('/resume/upload', { method: 'POST', body: fd })
    applyResult(data)
    parserSource.value = data.parser || 'llm'
    message.value =
      parserSource.value === 'regex'
        ? `已用规则解析「${data.filename}」（模型暂不可用），请逐字段核对。`
        : `已解析「${data.filename}」，请核对下方字段。`
  } catch (e) {
    error.value = e.message
  } finally {
    loading.value = false
  }
}

function onDrop(event) {
  dragging.value = false
  const file = event.dataTransfer.files?.[0]
  if (file) upload(file)
}

async function confirm() {
  if (!result.value) return
  saving.value = true
  error.value = ''
  try {
    const payload = {}
    for (const f of FIELDS) {
      let v = fields.value[f.key]
      if (f.type === 'list' && typeof v === 'string') v = v.split(/[、,，/\s]+/).filter(Boolean)
      if (f.type === 'bool') v = v === true || v === '是' || v === 'true'
      payload[f.key] = v
    }
    await api(`/resume/${result.value.resume_id}/confirm`, {
      method: 'PUT',
      body: { fields: payload, apply_to_profile: true },
    })
    await auth.refresh()
    message.value = '已保存到你的求职档案，正在跳转到岗位匹配…'
    setTimeout(() => router.push('/jobs'), 800)
  } catch (e) {
    error.value = e.message
  } finally {
    saving.value = false
  }
}

onMounted(loadLatest)
</script>

<template>
  <main class="wrap" style="padding: 2.4rem 0 4rem">
    <div class="section-head" style="margin-bottom: 1.4rem">
      <div>
        <span class="eyebrow">Resume parsing</span>
        <h1 style="font-size: clamp(1.8rem, 3.6vw, 2.6rem)">简历解析与核对</h1>
        <p class="muted" style="margin: 0.4rem 0 0">
          解析结果逐项可改。你确认后的信息才会参与资格匹配。
        </p>
      </div>
      <RouterLink class="btn btn-ghost btn-sm" to="/chat">返回对话</RouterLink>
    </div>

    <p v-if="error" class="alert error" style="margin-bottom: 1rem">{{ error }}</p>
    <p v-if="message" class="alert ok" style="margin-bottom: 1rem">{{ message }}</p>

    <div class="resume-layout">
      <section>
        <div
          class="dropzone"
          :class="{ drag: dragging }"
          @click="triggerFile"
          @dragover.prevent="dragging = true"
          @dragleave.prevent="dragging = false"
          @drop.prevent="onDrop"
        >
          <div class="icon">
            <svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7">
              <path d="M12 16V4m0 0 4 4m-4-4L8 8" />
              <path d="M4 16v2a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-2" />
            </svg>
          </div>
          <b>{{ loading ? '正在解析简历…' : '拖拽简历到这里，或点击上传' }}</b>
          <p class="small muted" style="margin: 0.4rem 0 0">支持 PDF / DOCX，单个文件不超过 10MB</p>
          <p v-if="result" class="small" style="margin: 0.5rem 0 0; color: var(--jade)">
            当前文件：{{ result.filename }}
          </p>
          <input ref="fileInput" type="file" accept=".pdf,.docx" hidden @change="onFile" />
        </div>

        <div v-if="result" class="card card-pad" style="margin-top: 1rem">
          <div class="section-title-row">
            <h3 style="margin: 0">解析概览</h3>
            <span class="chip" :class="result.status === 'confirmed' ? 'gold' : ''">
              {{ result.status === 'confirmed' ? '已确认' : '待确认' }}
            </span>
          </div>
          <div class="profile-line"><span>已识别字段</span><b>{{ parsedCount }} / {{ FIELDS.length }}</b></div>
          <div class="profile-line"><span>完成度</span><b>{{ progress }}%</b></div>
          <div class="profile-line"><span>待确认冲突</span><b>{{ conflicts.length }} 处</b></div>
          <p class="small muted" style="margin: 0.7rem 0 0">
            提示：点击右侧任意字段，可在字段下方看到它在简历中的原文出处。
          </p>
        </div>

        <div v-if="profile" class="card card-pad" style="margin-top: 1rem">
          <h3 style="margin-top: 0">当前档案</h3>
          <div class="profile-line"><span>学历</span><b>{{ profile.education || '未填写' }}</b></div>
          <div class="profile-line"><span>专业</span><b>{{ profile.major || '未填写' }}</b></div>
          <div class="profile-line"><span>毕业时间</span><b>{{ profile.graduation_month || '未填写' }}</b></div>
          <div class="profile-line"><span>政治面貌</span><b>{{ profile.political_status || '未填写' }}</b></div>
          <div class="profile-line"><span>意向城市</span><b>{{ (profile.target_cities || []).join('、') || '未填写' }}</b></div>
        </div>
      </section>

      <section>
        <div class="panel-head">
          <h2>解析结果</h2>
          <div class="parse-progress">
            <div class="ring" style="width: 44px; height: 44px">
              <svg width="44" height="44" viewBox="0 0 44 44">
                <circle cx="22" cy="22" r="18" fill="none" stroke="rgba(16,36,63,.1)" stroke-width="4"></circle>
                <circle
                  cx="22" cy="22" r="18" fill="none" stroke="var(--jade)" stroke-width="4"
                  stroke-linecap="round" stroke-dasharray="151" :stroke-dashoffset="ringOffset"
                  style="transition: stroke-dashoffset .6s ease"
                ></circle>
              </svg>
              <span class="val" style="font-size: 0.66rem">{{ progress }}%</span>
            </div>
            <span>解析完成</span>
          </div>
        </div>

        <template v-if="result">
          <div v-for="c in conflicts" :key="c.field" class="conflict-bar">
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" style="flex: none; margin-top: 2px">
              <path d="M12 9v4m0 4h.01" />
              <path d="M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0Z" />
            </svg>
            <div>
              <b>待确认：</b>档案中「{{ CONFLICT_LABELS[c.field] || c.field }}」为
              {{ displayValue(c.field, c.profile_value) }}，简历中为
              {{ displayValue(c.field, c.resume_value) }}。保存时以你右侧填写的内容为准，不会静默覆盖。
            </div>
          </div>

          <div class="parse-list">
            <div v-for="f in FIELDS" :key="f.key" class="parse-row">
              <span class="k">{{ f.label }}</span>
              <span class="v">
                <select v-if="f.type === 'bool'" v-model="fields[f.key]" class="input" style="height: 34px; padding: 0 0.5rem">
                  <option :value="true">应届</option>
                  <option :value="false">非应届</option>
                  <option :value="null">未提及</option>
                </select>
                <input v-else v-model="fields[f.key]" :aria-label="f.label" />
              </span>
              <span class="conf" :class="confidenceClass(result.confidence?.[f.key])">
                <i></i>{{ confidenceText(result.confidence?.[f.key]) }}
              </span>
              <span v-if="result.source_quotes?.[f.key]" class="quote-inline source-quote">
                原文：{{ result.source_quotes[f.key] }}
              </span>
            </div>
          </div>

          <div style="display: flex; gap: 0.6rem; margin-top: 1rem; flex-wrap: wrap">
            <button class="btn btn-primary" type="button" :disabled="saving" @click="confirm">
              <span v-if="saving" class="spinner light"></span>
              <span v-else>确认并开始匹配 →</span>
            </button>
            <button class="btn btn-ghost" type="button" @click="triggerFile">重新上传</button>
          </div>
        </template>

        <div v-else class="card card-pad">
          <h3 style="margin-top: 0">还没有解析结果</h3>
          <p class="muted small">上传一份 PDF 或 DOCX 简历，我们会提取以下字段供你核对：</p>
          <div class="job-meta" style="margin-top: 0.7rem">
            <span v-for="f in FIELDS" :key="f.key" class="chip">{{ f.label }}</span>
          </div>
          <p class="small muted" style="margin-top: 1rem">
            没有简历也可以先返回对话，按档案信息查看岗位匹配。
          </p>
        </div>
      </section>
    </div>
  </main>
</template>
