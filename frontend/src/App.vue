<script setup>
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import DefaultLayout from '@/layouts/DefaultLayout.vue'
import BlankLayout from '@/layouts/BlankLayout.vue'

// 라우트 meta.layout 으로 레이아웃을 고른다 (기본: 헤더가 있는 DefaultLayout)
const route = useRoute()
const layouts = { default: DefaultLayout, blank: BlankLayout }
const layout = computed(() => layouts[route.meta.layout] ?? DefaultLayout)
</script>

<template>
  <component :is="layout">
    <RouterView />
  </component>
</template>
