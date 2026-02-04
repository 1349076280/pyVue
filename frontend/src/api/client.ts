import axios from "axios";

const TOKEN_KEY = "access_token";

export function getAccessToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function setAccessToken(token: string): void {
  localStorage.setItem(TOKEN_KEY, token);
}

export function clearAccessToken(): void {
  localStorage.removeItem(TOKEN_KEY);
}

export function getApiErrorMessage(error: unknown, fallback: string): string {
  const e = error as any;

  const detail = e?.response?.data?.detail;
  if (typeof detail === "string" && detail.trim()) {
    return detail;
  }

  if (Array.isArray(detail)) {
    const parts = detail
      .map((item) => {
        const loc = Array.isArray(item?.loc)
          ? item.loc.filter((x: unknown) => x !== "body").join(".")
          : "";

        const type = item?.type as string | undefined;
        const msg = item?.msg as string | undefined;

        if (type === "missing") {
          return loc ? `${loc} 为必填项` : "参数缺失";
        }
        if (type === "string_too_short") {
          const min = item?.ctx?.min_length as number | undefined;
          if (loc && min) return `${loc} 至少 ${min} 个字符`;
          if (min) return `至少 ${min} 个字符`;
        }
        if (type === "string_too_long") {
          const max = item?.ctx?.max_length as number | undefined;
          if (loc && max) return `${loc} 最多 ${max} 个字符`;
          if (max) return `最多 ${max} 个字符`;
        }
        if (type === "value_error") {
          return loc ? `${loc} 参数错误` : "参数错误";
        }

        if (loc && msg) return `${loc}: ${msg}`;
        if (msg) return msg;
        return loc ? `${loc} 参数错误` : "参数错误";
      })
      .filter(Boolean);
    if (parts.length) return parts.join("；");
  }

  const message = e?.message;
  if (typeof message === "string" && message.trim()) {
    return message;
  }

  return fallback;
}

export const api = axios.create({
  baseURL: "",
});

api.interceptors.request.use((config) => {
  const token = getAccessToken();
  if (token) {
    config.headers = config.headers ?? {};
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});
