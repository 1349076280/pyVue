<template>
  <div class="page">
    <el-card class="card">
      <template #header>
        <div class="header">
          <div class="title">决策评估</div>
          <div class="actions">
            <el-button size="small" @click="goPreferences">偏好设置</el-button>
          </div>
        </div>
      </template>

      <el-form :model="form" label-width="120px" @submit.prevent>
        <el-form-item label="从草稿导入(JSON)">
          <el-input
            v-model="draftJson"
            type="textarea"
            :rows="6"
            placeholder='粘贴 JSON，例如：{"goal":"invest","context":{"budget":"low"}}' />
        </el-form-item>
        <el-form-item>
          <el-button @click="applyDraft">解析并填充</el-button>
          <el-button @click="clearDraft">清空草稿</el-button>
        </el-form-item>

        <el-form-item label="目标">
          <el-input v-model="form.goal" placeholder="例如：choose_plan / invest" />
        </el-form-item>
        <el-form-item label="上下文(JSON)">
          <el-input
            v-model="form.contextJson"
            type="textarea"
            :rows="6"
            placeholder='例如：{"budget":"low"}' />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" :loading="submitting" @click="evaluate">
            评估
          </el-button>
        </el-form-item>
      </el-form>

      <div v-if="result" class="result">
        <el-divider content-position="left">推荐结果</el-divider>
        <el-descriptions :column="2" border>
          <el-descriptions-item
            v-for="(v, k) in result.recommendation"
            :key="k"
            :label="String(k)">
            {{ v }}
          </el-descriptions-item>
        </el-descriptions>

        <el-divider content-position="left">命中规则</el-divider>
        <el-table :data="result.applied_rules" size="small" style="width: 100%">
          <el-table-column prop="id" label="规则ID" width="220" />
          <el-table-column prop="weight" label="权重" width="100" />
          <el-table-column label="when">
            <template #default="scope">
              <pre class="json">{{ JSON.stringify(scope.row.when, null, 2) }}</pre>
            </template>
          </el-table-column>
          <el-table-column label="then">
            <template #default="scope">
              <pre class="json">{{ JSON.stringify(scope.row.then, null, 2) }}</pre>
            </template>
          </el-table-column>
        </el-table>

        <el-divider content-position="left">规则图</el-divider>
        <el-row :gutter="16">
          <el-col :span="12">
            <div class="subTitle">节点</div>
            <el-table :data="result.graph.nodes" size="small" style="width: 100%">
              <el-table-column prop="id" label="id" />
              <el-table-column prop="type" label="type" width="120" />
              <el-table-column prop="matched" label="matched" width="120" />
            </el-table>
          </el-col>
          <el-col :span="12">
            <div class="subTitle">边</div>
            <el-table :data="result.graph.edges" size="small" style="width: 100%">
              <el-table-column prop="from" label="from" />
              <el-table-column prop="to" label="to" />
            </el-table>
          </el-col>
        </el-row>
      </div>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { reactive, ref } from "vue";
import { useRouter } from "vue-router";
import { ElMessage } from "element-plus";

import { api, getApiErrorMessage } from "../api/client";

type DecisionResult = {
  recommendation: Record<string, any>;
  applied_rules: Array<Record<string, any>>;
  graph: {
    nodes: Array<Record<string, any>>;
    edges: Array<Record<string, any>>;
  };
};

const router = useRouter();

const submitting = ref(false);
const result = ref<DecisionResult | null>(null);
const draftJson = ref("");

const form = reactive({
  goal: "",
  contextJson: "{}",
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

  const d = parsed?.decision ?? parsed;
  if (!d || typeof d !== "object") {
    ElMessage.error("草稿 JSON 结构不正确");
    return;
  }
  if (typeof d.goal === "string") {
    form.goal = d.goal;
  }
  if (d.context && typeof d.context === "object") {
    form.contextJson = JSON.stringify(d.context, null, 2);
  }

  ElMessage.success("已填充到表单，可直接评估");
}

function goPreferences() {
  router.push({ name: "preferences" });
}

async function evaluate() {
  if (!form.goal.trim()) {
    ElMessage.error("请输入目标");
    return;
  }

  let context: Record<string, any> = {};
  try {
    context = form.contextJson.trim() ? JSON.parse(form.contextJson) : {};
  } catch {
    ElMessage.error("上下文不是合法 JSON");
    return;
  }

  submitting.value = true;
  try {
    const res = await api.post("/api/decision/evaluate", {
      goal: form.goal,
      context,
    });
    result.value = res.data;
    ElMessage.success("评估完成");
  } catch (e: any) {
    ElMessage.error(getApiErrorMessage(e, "评估失败"));
  } finally {
    submitting.value = false;
  }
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
  width: 1100px;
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

.result {
  margin-top: 16px;
}

.subTitle {
  font-size: 14px;
  font-weight: 600;
  margin-bottom: 8px;
}

.json {
  margin: 0;
  font-size: 12px;
  white-space: pre-wrap;
}
</style>
