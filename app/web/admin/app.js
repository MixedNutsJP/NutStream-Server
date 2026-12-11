"use strict";
// NutStream 管理コンソール。access token はメモリ保持のみ（Cookie/保存なし）。
// 同一オリジンの内部リスナー経由で /api/v1/* を叩く。

const API = "/api/v1";
let token = null;
let me = null;

const $ = (id) => document.getElementById(id);

function toast(message, kind) {
  const el = $("toast");
  el.textContent = message;
  el.className = kind || "";
  setTimeout(() => { el.className = "hidden"; }, 3200);
}

async function api(method, path, body) {
  const headers = {};
  if (token) headers["Authorization"] = "Bearer " + token;
  if (body !== undefined) headers["Content-Type"] = "application/json";
  const resp = await fetch(API + path, {
    method,
    headers,
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });
  let data = null;
  const text = await resp.text();
  if (text) { try { data = JSON.parse(text); } catch (_e) { data = null; } }
  if (!resp.ok) {
    const code = data && data.error ? data.error.code : resp.status;
    const msg = data && data.error ? data.error.message : "エラー";
    const err = new Error(msg);
    err.code = code;
    err.status = resp.status;
    throw err;
  }
  return data;
}

function showLogin() {
  $("login-view").classList.remove("hidden");
  $("admin-view").classList.add("hidden");
  $("session").classList.add("hidden");
}

function showAdmin() {
  $("login-view").classList.add("hidden");
  $("admin-view").classList.remove("hidden");
  $("session").classList.remove("hidden");
  $("whoami").textContent = me ? (me.display_name || me.username) : "";
}

function logout() {
  token = null; me = null;
  $("login-username").value = "";
  $("login-password").value = "";
  showLogin();
}

function esc(s) {
  return String(s == null ? "" : s).replace(/[&<>"']/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

async function loadAccounts() {
  const rows = await api("GET", "/admin/accounts");
  const body = $("accounts-body");
  body.innerHTML = "";
  for (const a of rows) {
    const tr = document.createElement("tr");
    const state = a.disabled
      ? '<span class="badge off">停止</span>'
      : '<span class="badge on">有効</span>';
    tr.innerHTML =
      "<td>" + esc(a.id) + "</td>" +
      "<td>" + esc(a.username) + "</td>" +
      "<td>" + esc(a.display_name || "") + "</td>" +
      "<td>" + esc((a.permissions || []).join(", ")) + "</td>" +
      "<td>" + state + "</td>" +
      '<td><div class="row-actions"></div></td>';
    const actions = tr.querySelector(".row-actions");

    const pw = document.createElement("button");
    pw.textContent = "PW変更"; pw.className = "secondary";
    pw.onclick = () => changePassword(a.username);
    actions.appendChild(pw);

    const toggle = document.createElement("button");
    toggle.textContent = a.disabled ? "有効化" : "停止";
    toggle.className = a.disabled ? "secondary" : "danger";
    toggle.onclick = () => setDisabled(a.username, !a.disabled);
    actions.appendChild(toggle);

    // 削除は停止とは別機能（行削除）。自分自身は削除不可なのでボタンを出さない。
    if (!me || me.username !== a.username) {
      const del = document.createElement("button");
      del.textContent = "削除"; del.className = "danger";
      del.onclick = () => deleteAccount(a.username);
      actions.appendChild(del);
    }

    body.appendChild(tr);
  }
}

async function deleteAccount(username) {
  if (!confirm(`アカウント「${username}」を完全に削除します（停止とは異なり元に戻せません）。よろしいですか？`)) return;
  try {
    await api("DELETE", `/admin/accounts/${encodeURIComponent(username)}`);
    toast(`${username} を削除しました`, "ok");
    await loadAccounts();
  } catch (e) { toast("削除失敗: " + e.message, "err"); }
}

async function changePassword(username) {
  const next = prompt(`「${username}」の新しいパスワード（8文字以上）:`);
  if (next == null) return;
  if (next.length < 8) { toast("パスワードは8文字以上", "err"); return; }
  try {
    await api("PUT", `/admin/accounts/${encodeURIComponent(username)}/password`, { new_password: next });
    toast(`${username} のパスワードを変更しました`, "ok");
  } catch (e) { toast("失敗: " + e.message, "err"); }
}

async function setDisabled(username, disabled) {
  const action = disabled ? "disable" : "enable";
  try {
    await api("POST", `/admin/accounts/${encodeURIComponent(username)}/${action}`);
    toast(`${username} を${disabled ? "停止" : "有効化"}しました`, "ok");
    await loadAccounts();
  } catch (e) { toast("失敗: " + e.message, "err"); }
}

async function doLogin(ev) {
  ev.preventDefault();
  const username = $("login-username").value.trim();
  const password = $("login-password").value;
  try {
    const res = await api("POST", "/auth/login", { username, password, device_name: "admin-console" });
    if (!res.user.permissions.includes("music.admin")) {
      toast("このアカウントには管理権限（music.admin）がありません", "err");
      return;
    }
    token = res.access_token;
    me = res.user;
    showAdmin();
    await loadAccounts();
  } catch (e) {
    toast("ログイン失敗: " + e.message, "err");
  }
}

async function doCreate(ev) {
  ev.preventDefault();
  const username = $("new-username").value.trim();
  const password = $("new-password").value;
  const display = $("new-display").value.trim();
  const permissions = $("new-admin").checked ? ["music.read", "music.admin"] : ["music.read"];
  try {
    await api("POST", "/admin/accounts", {
      username,
      password,
      display_name: display || null,
      permissions,
    });
    toast(`${username} を作成しました`, "ok");
    ev.target.reset();
    await loadAccounts();
  } catch (e) { toast("作成失敗: " + e.message, "err"); }
}

async function doRescan() {
  if (!confirm("ライブラリの差分再スキャンを実行します（数十秒かかる場合があります）。よろしいですか？")) return;
  const btn = $("rescan");
  btn.disabled = true; btn.textContent = "スキャン中…";
  try {
    const r = await api("POST", "/admin/rescan");
    toast(`スキャン完了: scanned=${r.scanned} inserted=${r.inserted} updated=${r.updated} deleted=${r.deleted}`, "ok");
  } catch (e) { toast("スキャン失敗: " + e.message, "err"); }
  finally { btn.disabled = false; btn.textContent = "ライブラリ再スキャン"; }
}

async function reloadAll() {
  await loadAccounts();
}

window.addEventListener("DOMContentLoaded", () => {
  $("login-form").addEventListener("submit", doLogin);
  $("create-form").addEventListener("submit", doCreate);
  $("logout").addEventListener("click", logout);
  $("reload").addEventListener("click", () => reloadAll().catch((e) => toast(e.message, "err")));
  $("rescan").addEventListener("click", doRescan);
  showLogin();
});
