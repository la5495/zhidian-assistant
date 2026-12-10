import { createRouter, createWebHistory } from 'vue-router'
import { useAuth } from '../stores/auth'

import Home from '../views/Home.vue'
import Login from '../views/Login.vue'
import Chat from '../views/Chat.vue'
import Resume from '../views/Resume.vue'
import Jobs from '../views/Jobs.vue'
import JobDetail from '../views/JobDetail.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', name: 'home', component: Home },
    { path: '/login', name: 'login', component: Login, meta: { guestOnly: true } },
    { path: '/chat', name: 'chat', component: Chat, meta: { requiresAuth: true } },
    { path: '/resume', name: 'resume', component: Resume, meta: { requiresAuth: true } },
    { path: '/jobs', name: 'jobs', component: Jobs },
    { path: '/jobs/:id', name: 'job-detail', component: JobDetail },
    { path: '/:pathMatch(.*)*', redirect: '/' },
  ],
  scrollBehavior() {
    return { top: 0 }
  },
})

router.beforeEach(async (to) => {
  const auth = useAuth()
  if (!auth.ready) await auth.bootstrap()
  if (to.meta.requiresAuth && !auth.isLoggedIn) {
    return { path: '/login', query: { next: to.fullPath } }
  }
  if (to.meta.guestOnly && auth.isLoggedIn) {
    return { path: '/chat' }
  }
})

export default router
