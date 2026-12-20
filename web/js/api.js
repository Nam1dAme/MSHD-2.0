/**
 * HTTP 接口封装、会话令牌交互、全局提示条与防重复点击锁。
 */

import { $ } from "./state.js";

let toastTimer = null;
let authBlocked = false;

export const isAuthBlocked = () => authBlocked;

/** 弹窗位于浏览器顶层，提示条需挂入当前弹窗才能保持可见。 */
export function toast(message) {
  const t = $("toast");
  ($("modal").open ? $("modal") : document.body).append(t);
  t.textContent = message;
  t.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => (t.hidden = true), 4000);
}

/** 统一携带会话令牌。FormData 由浏览器自动生成边界，下载则保留二进制内容。 */
export async function api(path, method = "GET", data, blob = false) {
  const headers = {};
  const token = sessionStorage.getItem("token");
  if (token) headers.Authorization = "Bearer " + token;
  if (data && !(data instanceof FormData)) {
    headers["Content-Type"] = "application/json";
    data = JSON.stringify(data);
  }
  const r = await fetch("/api/" + path, { method, headers, body: data });
  if (r.status === 401) {
    if (!authBlocked) {
      const key = prompt("请输入部署时设置的访问令牌");
      if (key) {
        sessionStorage.setItem("token", key);
        location.reload();
        return new Promise(() => {});
      }
      authBlocked = true;
    }
    throw Error("未提供有效访问令牌");
  }
  if (!r.ok) {
    // 严格导入失败时响应中仍有可回查的批次和诊断信息。
    const details = await r.json().catch(() => null);
    const error = new Error(details?.error || "请求失败 " + r.status);
    error.details = details;
    throw error;
  }
  return blob ? r.blob() : r.json();
}

export function download(url, name) {
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  a.click();
}

/** 防止用户双击触发并发重复提交。 */
export function withLock(btn, fn) {
  return async (...args) => {
    if (!btn || btn.disabled) return;
    btn.disabled = true;
    try {
      return await fn(...args);
    } finally {
      if (btn.isConnected) btn.disabled = false;
    }
  };
}

export function installErrorBanner() {
  window.addEventListener("unhandledrejection", (e) => {
    const msg = e.reason?.message || (typeof e.reason === "string" ? e.reason : "请求失败");
    toast(msg);
    e.preventDefault();
  });
}
