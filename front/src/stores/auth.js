import { defineStore } from 'pinia'
import { api, setToken } from '../api/client'

export const useAuth = defineStore('auth', {
  state: () => ({
    user: null,
    profile: null,
    completeness: 0,
    ready: false,
  }),
  getters: {
    isLoggedIn: (state) => !!state.user,
    displayName: (state) =>
      state.profile?.name || state.user?.display_name || state.user?.username || '同学',
    initial: (state) => {
      const name = state.profile?.name || state.user?.display_name || state.user?.username || '我'
      return name.slice(0, 1)
    },
  },
  actions: {
    setUser(user) {
      this.user = user
      this.profile = user?.profile || null
      this.completeness = user?.profile_completeness || 0
    },
    clear() {
      this.user = null
      this.profile = null
      this.completeness = 0
      setToken('')
    },
    async bootstrap() {
      try {
        const data = await api('/auth/session')
        if (data.user) this.setUser(data.user)
        else this.clear()
      } catch {
        this.clear()
      } finally {
        this.ready = true
      }
    },
    async login(username, password) {
      const data = await api('/auth/login', { method: 'POST', body: { username, password } })
      setToken(data.token)
      this.setUser(data.user)
      return data
    },
    async register(username, password, email) {
      const data = await api('/auth/register', {
        method: 'POST',
        body: { username, password, email: email || null },
      })
      setToken(data.token)
      this.setUser(data.user)
      return data
    },
    async logout() {
      try {
        await api('/auth/logout', { method: 'POST' })
      } catch {
        /* 忽略登出失败，本地照样清理 */
      }
      this.clear()
    },
    async refresh() {
      try {
        const data = await api('/auth/me')
        this.setUser(data.user)
      } catch {
        /* 保持现状 */
      }
    },
  },
})
