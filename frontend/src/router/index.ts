import { createRouter, createWebHistory } from "vue-router";

import { getAccessToken } from "../api/client";
import ChatView from "../views/ChatView.vue";
import DecisionView from "../views/DecisionView.vue";
import LoginView from "../views/LoginView.vue";
import PreferencesView from "../views/PreferencesView.vue";
import RegisterView from "../views/RegisterView.vue";

export const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: "/", name: "chat", component: ChatView },
    { path: "/login", name: "login", component: LoginView },
    { path: "/register", name: "register", component: RegisterView },
    {
      path: "/preferences",
      name: "preferences",
      component: PreferencesView,
      meta: { requiresAuth: true },
    },
    {
      path: "/decision",
      name: "decision",
      component: DecisionView,
      meta: { requiresAuth: true },
    },
  ],
});

router.beforeEach((to) => {
  const requiresAuth = Boolean(to.meta?.requiresAuth);
  if (!requiresAuth) return true;
  if (getAccessToken()) return true;
  return { name: "login", query: { redirect: to.fullPath } };
});
