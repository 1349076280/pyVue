<template>
  <div class="page">
    <el-card class="card">
      <template #header>
        <div class="title">注册</div>
      </template>

      <el-form :model="form" label-width="120px" @submit.prevent>
        <el-form-item label="邮箱">
          <el-input v-model="form.email" autocomplete="email" />
        </el-form-item>
        <el-form-item label="用户名">
          <el-input v-model="form.username" autocomplete="username" />
        </el-form-item>
        <el-form-item label="密码">
          <el-input
            v-model="form.password"
            type="password"
            show-password
            autocomplete="new-password" />
        </el-form-item>

        <el-form-item>
          <el-button type="primary" :loading="submitting" @click="onSubmit">
            注册
          </el-button>
          <el-button @click="goLogin">去登录</el-button>
        </el-form-item>
      </el-form>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { reactive, ref } from "vue";
import { useRouter } from "vue-router";
import { ElMessage } from "element-plus";

import { api, getApiErrorMessage, setAccessToken } from "../api/client";

const router = useRouter();

const submitting = ref(false);
const form = reactive({
  email: "",
  username: "",
  password: "",
});

async function onSubmit() {
  const email = form.email.trim();
  const username = form.username.trim();
  const password = form.password;

  if (!email || !username || !password) {
    ElMessage.error("请完整填写邮箱、用户名和密码");
    return;
  }
  if (username.length < 3) {
    ElMessage.error("用户名至少 3 个字符");
    return;
  }
  if (password.length < 8) {
    ElMessage.error("密码至少 8 个字符");
    return;
  }
  submitting.value = true;
  try {
    const res = await api.post("/api/auth/register", {
      email,
      username,
      password,
    });
    setAccessToken(res.data.access_token);
    ElMessage.success("注册成功");
    await router.replace({ name: "preferences" });
  } catch (e: any) {
    ElMessage.error(getApiErrorMessage(e, "注册失败"));
  } finally {
    submitting.value = false;
  }
}

function goLogin() {
  router.push({ name: "login" });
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
