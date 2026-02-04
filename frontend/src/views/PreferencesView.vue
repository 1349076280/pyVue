<template>
  <div class="page">
    <el-card class="card">
      <template #header>
        <div class="header">
          <div class="title">偏好设置</div>
          <div class="actions">
            <el-button size="small" @click="goDecision">去决策</el-button>
          </div>
        </div>
      </template>

      <el-form :model="form" label-width="140px" @submit.prevent>
        <el-form-item label="从对话草稿导入">
          <el-input
            v-model="draftJson"
            type="textarea"
            :rows="6"
            placeholder='粘贴 JSON，例如：{"risk_tolerance":"low","extra":{"rules":[]}}' />
        </el-form-item>
        <el-form-item>
          <el-button @click="applyDraft">解析并填充</el-button>
          <el-button @click="clearDraft">清空草稿</el-button>
        </el-form-item>

        <el-form-item label="preference_1">
          <el-input v-model="form.preference_1" />
        </el-form-item>
        <el-form-item label="preference_2">
          <el-input v-model="form.preference_2" />
        </el-form-item>
        <el-form-item label="决策风格">
          <el-select v-model="form.decision_style" placeholder="请选择">
            <el-option label="理性" value="rational" />
            <el-option label="直觉" value="intuitive" />
            <el-option label="混合" value="mixed" />
          </el-select>
        </el-form-item>
        <el-form-item label="风险偏好">
          <el-select v-model="form.risk_tolerance" placeholder="请选择">
            <el-option label="低" value="low" />
            <el-option label="中" value="medium" />
            <el-option label="高" value="high" />
          </el-select>
        </el-form-item>
        <el-form-item label="语言">
          <el-select v-model="form.language" placeholder="请选择">
            <el-option label="中文（zh-CN）" value="zh-CN" />
            <el-option label="英文（en-US）" value="en-US" />
          </el-select>
        </el-form-item>
        <el-form-item label="时区">
          <el-input v-model="form.timezone" placeholder="例如：Asia/Shanghai" />
        </el-form-item>

        <el-form-item label="规则(rules)">
          <el-input
            v-model="form.rulesJson"
            type="textarea"
            :rows="6"
            placeholder='可选：粘贴 rules 数组 JSON，例如：[{"id":"risk_low","when":{"risk_tolerance":"low"},"then":{"strategy":"conservative"},"weight":1}]' />
        </el-form-item>

        <el-form-item>
          <el-button type="primary" :loading="saving" @click="save"
            >保存</el-button
          >
          <el-button :loading="loading" @click="load">刷新</el-button>
        </el-form-item>
      </el-form>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from "vue";
import { useRouter } from "vue-router";
import { ElMessage } from "element-plus";

import { api, getApiErrorMessage } from "../api/client";

type Preference = {
  preference_1: string | null;
  preference_2: string | null;
  decision_style: string | null;
  risk_tolerance: string | null;
  language: string | null;
  timezone: string | null;
  rulesJson: string;
};

const router = useRouter();

const loading = ref(false);
const saving = ref(false);

const draftJson = ref("");
const extraBase = ref<Record<string, any>>({});

const form = reactive<Preference>({
  preference_1: null,
  preference_2: null,
  decision_style: null,
  risk_tolerance: null,
  language: null,
  timezone: null,
  rulesJson: "",
});

function clearDraft() {
  draftJson.value = "";
}

function applyDraft() {
  if (!draftJson.value.trim()) {
    ElMessage.error("请先粘贴草稿 JSON");
    return;
  }
  let parsed: any;
  try {
    parsed = JSON.parse(draftJson.value);
  } catch {
    ElMessage.error("草稿不是合法 JSON");
    return;
  }

  const p = parsed?.preferences ?? parsed;
  if (!p || typeof p !== "object") {
    ElMessage.error("草稿 JSON 结构不正确");
    return;
  }

  Object.assign(form, {
    preference_1: p.preference_1 ?? null,
    preference_2: p.preference_2 ?? null,
    decision_style: p.decision_style ?? null,
    risk_tolerance: p.risk_tolerance ?? null,
    language: p.language ?? null,
    timezone: p.timezone ?? null,
  });

  const extra = p.extra;
  if (extra && typeof extra === "object") {
    extraBase.value = extra;
    if (Array.isArray(extra.rules)) {
      form.rulesJson = JSON.stringify(extra.rules, null, 2);
    }
  }

  ElMessage.success("已填充到表单，可直接保存");
}

async function load() {
  loading.value = true;
  try {
    const res = await api.get("/api/preferences/me");
    extraBase.value = (res.data.extra as Record<string, any>) || {};
    Object.assign(form, {
      preference_1: res.data.preference_1 ?? null,
      preference_2: res.data.preference_2 ?? null,
      decision_style: res.data.decision_style ?? null,
      risk_tolerance: res.data.risk_tolerance ?? null,
      language: res.data.language ?? null,
      timezone: res.data.timezone ?? null,
      rulesJson: Array.isArray(extraBase.value.rules)
        ? JSON.stringify(extraBase.value.rules, null, 2)
        : "",
    });
  } catch (e: any) {
    ElMessage.error(getApiErrorMessage(e, "加载偏好失败"));
  } finally {
    loading.value = false;
  }
}

async function save() {
  saving.value = true;
  try {
    let extra: Record<string, any> = { ...(extraBase.value || {}) };
    const rulesText = form.rulesJson.trim();
    if (rulesText) {
      let rulesParsed: any;
      try {
        rulesParsed = JSON.parse(rulesText);
      } catch {
        ElMessage.error("rules 不是合法 JSON");
        return;
      }
      if (!Array.isArray(rulesParsed)) {
        ElMessage.error("rules 必须是数组");
        return;
      }
      extra.rules = rulesParsed;
    } else {
      delete extra.rules;
    }
    const payload: any = {
      preference_1: form.preference_1,
      preference_2: form.preference_2,
      decision_style: form.decision_style,
      risk_tolerance: form.risk_tolerance,
      language: form.language,
      timezone: form.timezone,
    };
    if (Object.keys(extra).length) {
      payload.extra = extra;
    }

    await api.put("/api/preferences/me", payload);
    ElMessage.success("保存成功");
  } catch (e: any) {
    ElMessage.error(getApiErrorMessage(e, "保存失败"));
  } finally {
    saving.value = false;
  }
}

function goDecision() {
  router.push({ name: "decision" });
}

onMounted(() => {
  load();
});
</script>

<style scoped>
.page {
  width: 100%;
  display: flex;
  justify-content: center;
  padding: 24px;
}

.card {
  width: 900px;
}

.header {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.title {
  font-size: 18px;
  font-weight: 600;
}

.actions {
  display: flex;
  gap: 8px;
}
</style>
