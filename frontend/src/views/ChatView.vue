<template>
  <div class="page">
    <ChatInterface />
  </div>
</template>

<script setup lang="ts">
import ChatInterface from "../components/ChatInterface.vue";
</script>

<style scoped>
.page {
  min-height: calc(100vh - 60px);
  display: flex;
  justify-content: center;
  align-items: center;
  padding: 20px;
}
</style>
