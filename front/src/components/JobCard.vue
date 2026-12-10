<script setup>
import { computed } from 'vue'
import { verdictClass, verdictLabel } from '../utils/markdown'

const props = defineProps({
  job: { type: Object, required: true },
  compact: { type: Boolean, default: false },
})

const match = computed(() => props.job.match || null)
const verdict = computed(() => match.value?.verdict || '')
const label = computed(() => verdictLabel(verdict.value))
const cls = computed(() => verdictClass(verdict.value))

const chips = computed(() => {
  const job = props.job
  const list = []
  if (job.location) list.push(job.location)
  if (job.education) list.push(job.education)
  if (job.recruit_type) list.push(job.recruit_type)
  return list.slice(0, 4)
})

const keyReason = computed(() => {
  const reasons = match.value?.reasons || []
  return (
    reasons.find((r) => r.status === 'FAIL') ||
    reasons.find((r) => r.status === 'UNKNOWN' && !r.soft) ||
    reasons.find((r) => r.status === 'PASS' && r.condition === '专业') ||
    reasons.find((r) => r.status === 'PASS') ||
    null
  )
})

const keyReasonClass = computed(() => {
  const status = keyReason.value?.status
  return status === 'FAIL' ? 'fail' : status === 'UNKNOWN' ? 'unknown' : ''
})

const deadlineText = computed(() => {
  const job = props.job
  if (job.deadline) return `截止 ${job.deadline}`
  if (job.deadline_kind === 'open_ended') return '无固定截止'
  return '截止时间未标注'
})
</script>

<template>
  <article class="job-card" :class="{ compact }">
    <header>
      <div>
        <div class="job-title">{{ job.title }}</div>
        <div class="job-company">
          {{ job.company || '单位未标注' }}
          <span v-if="job.company_nature" class="chip line">{{ job.company_nature }}</span>
          <span v-if="job.is_demo || job.source_policy_class === 'demo'" class="chip demo">演示数据</span>
        </div>
      </div>
      <span v-if="verdict" class="stamp" :class="cls">{{ label }}</span>
      <span v-else class="chip">登录后判定</span>
    </header>

    <div class="job-meta">
      <span v-for="c in chips" :key="c" class="chip">{{ c }}</span>
    </div>

    <div v-if="keyReason" class="evi-mini" :class="keyReasonClass">
      {{ keyReason.condition }}：{{ keyReason.evidence || keyReason.job_requirement }}
    </div>

    <div class="job-foot">
      <span>{{ deadlineText }}</span>
      <RouterLink class="link" :to="`/jobs/${job.id}`">查看依据 →</RouterLink>
    </div>
  </article>
</template>
