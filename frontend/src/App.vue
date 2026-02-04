<template>
  <el-container class="layout">
    <el-header class="header">
      <div class="brand" @click="goChat">多智能体对话系统</div>
      <div class="nav">
        <el-button size="small" @click="goChat">对话</el-button>
        <el-button size="small" @click="goPreferences">偏好</el-button>
        <el-button size="small" @click="goDecision">决策</el-button>
        <el-button
          v-if="!isAuthed"
          size="small"
          type="primary"
          @click="goLogin">
          登录
        </el-button>
        <el-button v-else size="small" @click="logout">退出</el-button>
      </div>
    </el-header>

    <el-main class="main">
      <router-view />
    </el-main>
  </el-container>
</template>

<script setup lang="ts">
import { computed, ref } from "vue";
import { useRouter } from "vue-router";
import { ElMessage } from "element-plus";

import { clearAccessToken, getAccessToken } from "./api/client";

const router = useRouter();
const tokenRef = ref(getAccessToken());
const isAuthed = computed(() => Boolean(tokenRef.value));

router.afterEach(() => {
  tokenRef.value = getAccessToken();
});

function goChat() {
  router.push({ name: "chat" });
}

function goLogin() {
  router.push({ name: "login" });
}

function goPreferences() {
  router.push({ name: "preferences" });
}

function goDecision() {
  router.push({ name: "decision" });
}

function logout() {
  clearAccessToken();
  tokenRef.value = null;
  ElMessage.success("已退出");
  router.push({ name: "chat" });
}
</script>

<style>
* {
  margin: 0;
  padding: 0;
  box-sizing: border-box;
}

body {
  font-family: "Segoe UI", "Microsoft YaHei", sans-serif;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  min-height: 100vh;
}

.layout {
  min-height: 100vh;
}

.header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 20px;
  background: rgba(255, 255, 255, 0.95);
  backdrop-filter: blur(8px);
}

.brand {
  font-size: 16px;
  font-weight: 700;
  cursor: pointer;
}

.nav {
  display: flex;
  gap: 8px;
}

.main {
  padding: 0;
}
</style>
