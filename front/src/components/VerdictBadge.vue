<script setup>
import { computed } from 'vue'
import { verdictClass, verdictLabel } from '../utils/markdown'

const props = defineProps({
  verdict: { type: String, default: '' },
  stamp: { type: Boolean, default: false },
})

const label = computed(() => verdictLabel(props.verdict))
const cls = computed(() => verdictClass(props.verdict))
</script>

<template>
  <span v-if="verdict" :class="stamp ? ['stamp', cls] : ['verdict', cls]">
    <span v-if="!stamp" class="dot"></span>{{ label }}
  </span>
</template>
