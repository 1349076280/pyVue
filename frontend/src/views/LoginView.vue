<template>
  <div class="page">
    <el-card class="card">
      <template #header>
        <div class="title">登录</div>
      </template>

      <el-form :model="form" label-width="120px" @submit.prevent>
        <el-form-item label="用户名或邮箱">
          <el-input v-model="form.username_or_email" autocomplete="username" />
        </el-form-item>
        <el-form-item label="密码">
          <el-input
            v-model="form.password"
            type="password"
            show-password
            autocomplete="current-password" />
        </el-form-item>

        <el-form-item>
          <el-button type="primary" :loading="submitting" @click="onSubmit">
            登录
          </el-button>
          <el-button @click="goRegister">注册</el-button>
        </el-form-item>
      </el-form>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { reactive, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import { ElMessage } from "element-plus";

import { api, getApiErrorMessage, setAccessToken } from "../api/client";

const router = useRouter();
const route = useRoute();

const submitting = ref(false);
const form = reactive({
  username_or_email: "",
  password: "",
});

async function onSubmit() {
  if (!form.username_or_email.trim() || !form.password) {
    ElMessage.error("请输入用户名/邮箱和密码");
    return;
  }
  submitting.value = true;
  try {
    const res = await api.post("/api/auth/login", {
      username_or_email: form.username_or_email,
      password: form.password,
    });
    setAccessToken(res.data.access_token);
    ElMessage.success("登录成功");
    const redirect = (route.query.redirect as string) || "/";
    await router.replace(redirect);
  } catch (e: any) {
    ElMessage.error(getApiErrorMessage(e, "登录失败"));
  } finally {
    submitting.value = false;
  }
}

function goRegister() {
  router.push({ name: "register" });
}
</script>

<style scoped>
.page {
  width: 100%;
  display: flex;
  justify-content: center;
  padding: 24px;
}

.card {
  width: 520px;
}

.title {
  font-size: 18px;
  font-weight: 600;
}
</style>
