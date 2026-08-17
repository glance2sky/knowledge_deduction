const DEFAULT_API_BASE_URL = "http://127.0.0.1:8000";

chrome.runtime.onMessage.addListener((message, _sender, sendResponse) => {
  if (!message || message.type !== "KD_ASSIST") {
    return false;
  }

  requestAssist(message.payload)
    .then((data) => sendResponse({ ok: true, data }))
    .catch((error) => {
      sendResponse({
        ok: false,
        error: error instanceof Error ? error.message : "请求失败"
      });
    });

  return true;
});

async function requestAssist(payload) {
  const apiBaseUrl = await readApiBaseUrl();
  const endpoint = `${apiBaseUrl.replace(/\/$/, "")}/api/assist`;
  let response;
  try {
    response = await fetch(endpoint, {
      method: "POST",
      headers: {
        "Content-Type": "application/json"
      },
      body: JSON.stringify(payload)
    });
  } catch (error) {
    throw new Error(`无法连接后端 ${endpoint}：${error instanceof Error ? error.message : "网络请求失败"}`);
  }

  const text = await response.text();

  if (!response.ok) {
    throw new Error(`后端接口 ${endpoint} 返回 ${response.status}：${text.slice(0, 300)}`);
  }

  try {
    return JSON.parse(text);
  } catch (error) {
    throw new Error(`后端接口 ${endpoint} 返回了非 JSON 内容：${text.slice(0, 300)}`);
  }
}

function readApiBaseUrl() {
  return new Promise((resolve) => {
    chrome.storage.local.get({ apiBaseUrl: DEFAULT_API_BASE_URL }, (items) => {
      resolve(String(items.apiBaseUrl || DEFAULT_API_BASE_URL).trim() || DEFAULT_API_BASE_URL);
    });
  });
}
