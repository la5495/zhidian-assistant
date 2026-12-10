<script setup>
import { computed, nextTick, onMounted, reactive, ref } from 'vue'
import { api, streamChat } from '../api/client'
import { useAuth } from '../stores/auth'
import JobCard from '../components/JobCard.vue'
import { formatText } from '../utils/markdown'

const auth = useAuth()
const sessions = ref([])
const currentSessionId = ref(null)
const messages = ref([])
const input = ref('')
const sending = ref(false)
const error = ref('')
const degraded = ref('')
const messagesEl = ref(null)

const quickPrompts = [
  '上海有哪些我能报的岗位？',
  '我的简历还缺什么？',
  '上海和杭州的岗位各有多少？',
  '有哪些岗位不能报，为什么？',
]

const profileLines = computed(() => {
  const p = auth.profile || {}
  return [
    ['学历', p.education],
    ['专业', p.major],
    ['毕业', p.graduation_month],
    ['意向城市', Array.isArray(p.target_cities) ? p.target_cities.join(' / ') : p.target_cities],
  ].filter(([, value]) => value)
})

const ringOffset = computed(() => 151 * (1 - (auth.completeness || 0) / 100))

async function scrollToBottom() {
  await nextTick()
  if (messagesEl.value) messagesEl.value.scrollTop = messagesEl.value.scrollHeight
}

function scrollSoon() {
  scrollToBottom()
}

function welcome(text) {
  messages.value = [
    {
      role: 'assistant',
      content:
        text ||
        '你好，我是小雁。我会先看你的档案，再逐条核对岗位的硬性条件——能报的、要确认的、不能报的，我都会说清楚，并且告诉你依据在哪。',
      jobs: [],
      streaming: false,
    },
  ]
}

async function loadSessions() {
  const data = await api('/chat/sessions')
  sessions.value = data.items || []
}

async function openSession(id) {
  currentSessionId.value = id
  degraded.value = ''
  const data = await api(`/chat/sessions/${id}/messages`)
  messages.value = (data.items || []).map((m) => ({
    role: m.role,
    content: m.content,
    jobs: m.jobs || [],
    streaming: false,
  }))
  await scrollToBottom()
}

function newChat() {
  currentSessionId.value = null
  error.value = ''
  degraded.value = ''
  welcome()
}

async function send(text) {
  const content = (text ?? input.value).trim()
  if (!content || sending.value) return
  input.value = ''
  error.value = ''
  degraded.value = ''
  sending.value = true

  messages.value.push({ role: 'user', content, jobs: [], streaming: false })
  const assistant = reactive({ role: 'assistant', content: '', jobs: [], streaming: true })
  messages.value.push(assistant)
  await scrollToBottom()

  try {
    await streamChat(
      { session_id: currentSessionId.value, message: content },
      {
        meta: (data) => {
          currentSessionId.value = data.session_id
        },
        delta: (data) => {
          assistant.content += data.text || ''
          scrollSoon()
        },
        degraded: (data) => {
          degraded.value = data.reason || '模型服务暂不可用，当前为本地规则回复。'
          assistant.degraded = true
          scrollSoon()
        },
        jobs: (data) => {
          assistant.jobs = data.items || []
          scrollSoon()
        },
        done: () => {
          assistant.streaming = false
          loadSessions().catch(() => {})
        },
      }
    )
  } catch (e) {
    if (!assistant.content) assistant.content = '抱歉，对话服务暂时不可用，请稍后重试。'
    error.value = e.message
  } finally {
    assistant.streaming = false
    sending.value = false
    loadSessions().catch(() => {})
    scrollSoon()
  }
}

onMounted(async () => {
  try {
    await loadSessions()
    if (sessions.value.length) await openSession(sessions.value[0].id)
    else welcome()
  } catch (e) {
    error.value = e.message
    welcome()
  }
})
</script>

<template>
  <div class="app-shell">
    <aside class="chat-side">
      <div class="side-head">
        <b>我的对话</b>
        <span class="chip gold">{{ sessions.length }}</span>
      </div>
      <button class="side-new" type="button" @click="newChat">＋ 新建对话</button>

      <div
        v-for="s in sessions"
        :key="s.id"
        class="session"
        :class="{ active: s.id === currentSessionId }"
        @click="openSession(s.id)"
      >
        {{ s.title }}
        <small>{{ (s.updated_at || '').slice(0, 16).replace('T', ' ') }}</small>
      </div>
      <p v-if="!sessions.length" class="chat-side-empty">还没有对话，直接在右侧开始提问吧。</p>

      <div class="side-user">
        <span class="nav-avatar">{{ auth.initial }}</span>
        <div>
          <b>{{ auth.displayName }}</b>
          <small class="muted" style="display: block; font-size: 0.72rem">
            {{ auth.profile?.major || '档案待完善' }}
          </small>
        </div>
      </div>
    </aside>

    <section class="chat-main">
      <div class="chat-top">
        <div class="who">
          <span class="avatar ai">雁</span>
          <div>
            <b>小雁<span class="hide-sm"> · AI 求职助手</span></b>
            <div class="status">在线 · 已读取你的档案</div>
          </div>
        </div>
        <span class="chip line">数据来自职点迷津</span>
      </div>

      <p v-if="degraded" class="alert warn" style="margin: 0 1.2rem 0.6rem">
        {{ degraded }}——回答内容为规则匹配结果，不是模型对话；数据判定仍然有效。
      </p>

      <div ref="messagesEl" class="messages">
        <div v-for="(m, i) in messages" :key="i" class="msg" :class="m.role === 'user' ? 'user' : 'ai'">
          <div class="avatar" :class="m.role === 'user' ? 'me' : 'ai'">
            {{ m.role === 'user' ? auth.initial : '雁' }}
          </div>
          <div class="bubble">
            <template v-if="m.role === 'user'">
              <p style="margin: 0; white-space: pre-wrap">{{ m.content }}</p>
            </template>
            <template v-else>
              <p v-if="m.content" style="margin: 0" v-html="formatText(m.content)"></p>
              <span v-if="m.streaming && !m.content" class="typing"><i></i><i></i><i></i></span>
              <span v-if="m.streaming && m.content" class="caret"></span>
              <div v-if="m.jobs?.length" class="chat-jobs">
                <JobCard v-for="job in m.jobs" :key="job.id" :job="job" compact />
              </div>
              <p v-if="m.degraded" class="small muted" style="margin: 0.55rem 0 0">
                本条为规则回复（模型服务不可用），非模型生成。
              </p>
            </template>
          </div>
        </div>
      </div>

      <p v-if="error" class="alert error" style="margin: 0 1.2rem 0.6rem">{{ error }}</p>

      <div class="quick" aria-label="快捷提问">
        <button v-for="p in quickPrompts" :key="p" type="button" @click="send(p)">{{ p }}</button>
      </div>

      <div class="composer">
        <input
          v-model="input"
          class="input"
          placeholder="问问小雁：我能报哪些岗位？为什么？"
          autocomplete="off"
          :disabled="sending"
          @keydown.enter.exact.prevent="send()"
        />
        <button class="send" type="button" aria-label="发送" :disabled="sending" @click="send()">
          <span v-if="sending" class="spinner light"></span>
          <svg v-else width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M22 2 11 13" />
            <path d="M22 2 15 22l-4-9-9-4 20-7Z" />
          </svg>
        </button>
      </div>
    </section>

    <aside class="chat-rail">
      <div class="rail-card">
        <h4>档案完整度</h4>
        <div style="display: flex; align-items: center; gap: 0.9rem; margin-top: 0.6rem">
          <div class="ring">
            <svg width="54" height="54" viewBox="0 0 54 54">
              <circle cx="27" cy="27" r="24" fill="none" stroke="rgba(16,36,63,.1)" stroke-width="5"></circle>
              <circle
                cx="27" cy="27" r="24" fill="none" stroke="var(--gold)" stroke-width="5"
                stroke-linecap="round" stroke-dasharray="151" :stroke-dashoffset="ringOffset"
                style="transition: stroke-dashoffset 0.6s ease"
              ></circle>
            </svg>
            <span class="val">{{ auth.completeness }}%</span>
          </div>
          <div class="small muted">
            {{ auth.completeness >= 100 ? '档案已完整，匹配会更准。' : '补全政治面貌和生源地后，匹配会更准。' }}
          </div>
        </div>
        <div style="margin-top: 0.7rem">
          <div v-for="[label, value] in profileLines" :key="label" class="profile-line">
            <span>{{ label }}</span><b>{{ value }}</b>
          </div>
        </div>
      </div>

      <div class="rail-card">
        <h4>简历</h4>
        <p class="small muted" style="margin: 0.4rem 0 0.7rem">
          上传简历可自动补全档案，并让匹配更准确。
        </p>
        <RouterLink class="btn btn-ghost btn-sm btn-block" to="/resume">上传 / 核对简历</RouterLink>
      </div>

      <div class="rail-card">
        <h4>可信提示</h4>
        <p class="trust-note">
          <b>结论有证据：</b>每条“可报名”都附岗位原文片段。<br />
          <b>不确定就直说：</b>信息缺失时标记“需确认”。<br />
          <b>数据可溯源：</b>岗位带原始链接与采集时间。
        </p>
      </div>
    </aside>
  </div>
</template>
