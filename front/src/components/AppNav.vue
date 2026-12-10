<script setup>
import { ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuth } from '../stores/auth'

const auth = useAuth()
const route = useRoute()
const router = useRouter()
const open = ref(false)

watch(
  () => route.fullPath,
  () => {
    open.value = false
  }
)

async function logout() {
  await auth.logout()
  router.push('/login')
}
</script>

<template>
  <header class="nav">
    <div class="wrap nav-inner">
      <RouterLink class="brand" to="/">
        <span class="brand-mark">职</span>
        <span class="brand-text"><b>职点迷津</b><span>AI JOB ASSISTANT</span></span>
      </RouterLink>

      <nav class="nav-links">
        <RouterLink to="/">首页</RouterLink>
        <RouterLink to="/chat">智能对话</RouterLink>
        <RouterLink to="/jobs">找岗位</RouterLink>
        <RouterLink to="/resume">我的简历</RouterLink>
      </nav>

      <div class="nav-spacer"></div>

      <template v-if="auth.isLoggedIn">
        <div class="nav-user">
          <span class="nav-avatar">{{ auth.initial }}</span>
          <span>{{ auth.displayName }}</span>
          <button class="btn btn-ghost btn-sm" type="button" @click="logout">退出</button>
        </div>
      </template>
      <RouterLink v-else class="btn btn-primary btn-sm" to="/login">登录 / 注册</RouterLink>

      <button class="nav-mobile-btn" type="button" aria-label="打开菜单" @click="open = !open">
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
          <path d="M4 6h16M4 12h16M4 18h16" />
        </svg>
      </button>
    </div>

    <div class="mobile-menu" :class="{ open }">
      <RouterLink to="/">首页</RouterLink>
      <RouterLink to="/chat">智能对话</RouterLink>
      <RouterLink to="/jobs">找岗位</RouterLink>
      <RouterLink to="/resume">我的简历</RouterLink>
      <RouterLink v-if="!auth.isLoggedIn" to="/login">登录 / 注册</RouterLink>
      <button v-else class="btn btn-ghost btn-sm" type="button" @click="logout">退出登录</button>
    </div>
  </header>
</template>
