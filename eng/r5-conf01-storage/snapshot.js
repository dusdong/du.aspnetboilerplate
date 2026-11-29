"use strict";

const cookieNames = ["Abp.AuthToken", "enc_auth_token"];
const routes = {initial: "/account/login", before: "/app/users", after: "/account/login"};

globalThis.captureConf01Storage = async (side, phase) => {
    try {
        if (!chrome.extension.inIncognitoContext || !Object.hasOwn(routes, phase)
            || !Object.hasOwn(conf01Run.origins, side)) {
            return null;
        }
        const origin = conf01Run.origins[side];
        if (!/^http:\/\/127\.0\.0\.1:\d+$/.test(origin)) {
            return null;
        }
        const url = origin + routes[phase];
        const tabs = (await chrome.tabs.query({url: "http://127.0.0.1/*"}))
            .filter(tab => tab.incognito && tab.url === url);
        if (tabs.length !== 1) {
            return null;
        }

        const tabId = tabs[0].id;
        const frame = {tabId, frameId: 0};
        const before = await chrome.webNavigation.getFrame(frame);
        if (before?.url !== url || !before.documentId) {
            return null;
        }

        const entries = new Map();
        // 使用扩展自身隐私上下文的默认存储。空分区条件涵盖所有分区。
        const cookies = await chrome.cookies.getAll({domain: "127.0.0.1", partitionKey: {}});
        if (new Set(cookies.map(cookie => cookie.storeId)).size > 1) {
            return null;
        }
        for (const cookie of cookies) {
            if (!cookieNames.includes(cookie.name)) {
                continue;
            }
            if (cookie.domain !== "127.0.0.1" || !cookie.path.startsWith("/")) {
                return null;
            }
            const key = JSON.stringify([cookie.name, cookie.path]);
            const state = cookie.value === "" ? "empty" : "nonempty";
            if (state === "nonempty" || !entries.has(key)) {
                entries.set(key, {name: cookie.name, path: cookie.path, state});
            }
        }

        const after = await chrome.webNavigation.getFrame(frame);
        if (after?.url !== url || after.documentId !== before.documentId) {
            return null;
        }
        return {runId: conf01Run.runId, side, phase, tabId,
            documentId: before.documentId, complete: true, entries: [...entries.values()]};
    } catch {
        return null;
    }
};
