<script setup>
import AppNav from './components/AppNav.vue'
</script>

<template>
  <div class="grain"></div>
  <AppNav />
  <router-view v-slot="{ Component }">
    <transition name="fade" mode="out-in">
      <component :is="Component" />
    </transition>
  </router-view>
</template>
