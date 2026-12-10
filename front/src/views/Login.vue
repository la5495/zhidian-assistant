<script setup>
import { reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuth } from '../stores/auth'

const auth = useAuth()
const route = useRoute()
const router = useRouter()

const mode = ref('login')
const showPassword = ref(false)
const loading = ref(false)
const message = ref('')
const form = reactive({ username: '', password: '' })

async function submit() {
  message.value = ''
  if (!form.username.trim() || !form.password.trim()) {
    message.value = '请填写账号和密码。'
    return
  }
  if (form.password.length < 6) {
    message.value = '密码至少 6 位。'
    return
  }
  loading.value = true
  try {
    if (mode.value === 'login') await auth.login(form.username.trim(), form.password)
    else await auth.register(form.username.trim(), form.password)
    router.push(route.query.next || '/chat')
  } catch (e) {
    message.value = e.message
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <main class="auth login-page-wrap">
    <section class="auth-left">
      <div>
        <span class="eyebrow" style="color: rgba(247, 242, 232, 0.65)">Decide with evidence</span>
        <div class="auth-quote" style="margin-top: 1rem">
          求职不是<em>信息战</em>，<br />是<em>决策战</em>。
        </div>
        <p class="auth-sub" style="margin-top: 1.2rem">
          职点迷津帮你把「能不能报」讲清楚：学历、专业、应届身份、截止时间逐条核对，
          每条结论都回到岗位原文。
        </p>
      </div>
      <div class="auth-seal">
        <div class="big-seal">可核验</div>
        <p class="small" style="color: rgba(247, 242, 232, 0.55); margin-top: 1rem">
          数据来自职点迷津公开岗位 · 结论附原文证据
        </p>
      </div>
    </section>

    <section class="auth-right">
      <div class="auth-card">
        <span class="eyebrow">Welcome</span>
        <h1>{{ mode === 'login' ? '欢迎回来' : '创建你的求职档案' }}</h1>
        <p class="muted small" style="margin: 0.2rem 0 0">
          {{ mode === 'login' ? '登录后继续你的求职档案与对话记录。' : '注册后即可上传简历并开始资格匹配。' }}
        </p>

        <div class="auth-tabs" role="tablist">
          <button :class="{ active: mode === 'login' }" type="button" @click="mode = 'login'">登录</button>
          <button :class="{ active: mode === 'register' }" type="button" @click="mode = 'register'">注册</button>
        </div>

        <form @submit.prevent="submit">
          <div class="field">
            <label for="username">登录邮箱 / 用户名</label>
            <input id="username" v-model="form.username" class="input" type="text" placeholder="例如 remind" autocomplete="username" />
          </div>
          <div class="field">
            <label for="password">密码</label>
            <div class="input-wrap">
              <input
                id="password"
                v-model="form.password"
                class="input"
                :type="showPassword ? 'text' : 'password'"
                placeholder="至少 6 位"
                autocomplete="current-password"
              />
              <button class="eye" type="button" aria-label="显示密码" @click="showPassword = !showPassword">
                <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8">
                  <path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12Z" />
                  <circle cx="12" cy="12" r="3" />
                </svg>
              </button>
            </div>
          </div>

          <div class="auth-row">
            <label class="check"><input type="checkbox" checked /> 记住此账号</label>
            <span class="muted">忘记密码请联系管理员</span>
          </div>

          <button class="btn btn-primary btn-block" type="submit" :disabled="loading">
            <span v-if="loading" class="spinner light"></span>
            <span v-else>{{ mode === 'login' ? '登 录' : '注册并开始' }}</span>
          </button>
          <p v-if="message" class="form-msg error">{{ message }}</p>
        </form>

        <div class="demo-hint">
          评审体验账号：<code>remind</code> / <code>123456</code>
        </div>
        <p class="auth-foot">登录即表示同意用户协议与隐私政策。</p>
      </div>
    </section>
  </main>
</template>
