markers => {
    const originalDocument = document;
    const hub = abp.signalr.hubs.common;
    const signalR = abp.signalr;
    const {connect, startConnection} = signalR;
    const start = hub.start;
    const now = () => performance.timeOrigin + performance.now();
    const armedAt = now();
    const relay = [];
    const notifications = [];
    const toasts = [];
    const initialConnection = hub.connectionId;
    let initialConnectEvents = 0;
    let visible = new Map();

    const lifecycle = (kind, connection = hub.connectionId) => relay.push({
        kind, connection, at: now(),
        sameDocument: document === originalDocument,
        sameHub: window.abp.signalr.hubs.common === hub,
    });
    hub.onreconnecting(() => lifecycle('reconnecting'));
    hub.onreconnected(connection => lifecycle('reconnected', connection));
    abp.event.on('abp.signalr.connected', () => initialConnectEvents++);
    abp.event.on('abp.notifications.received', item => {
        const data = item?.notification?.data;
        const marker = data?.message || data?.properties?.Message;
        if (markers.includes(marker)) {
            notifications.push({
                marker, at: now(), notificationId: item.id, dataType: data.type,
                tenantId: item.tenantId, userId: item.userId,
            });
        }
    });

    const sample = () => {
        const current = new Map();
        for (const toast of originalDocument.querySelectorAll('.swal2-popup.swal2-toast')) {
            const body = toast.querySelector('.swal2-html-container');
            const marker = body?.innerText.trim();
            if (!markers.includes(marker) ||
                !body.checkVisibility({checkOpacity: true, checkVisibilityCSS: true})) continue;
            const rect = body.getBoundingClientRect();
            if (!(rect.width > 0 && rect.height > 0 && rect.bottom > 0 && rect.top < innerHeight &&
                rect.right > 0 && rect.left < innerWidth)) continue;
            current.set(toast, marker);
            if (visible.get(toast) !== marker) toasts.push({marker, at: now()});
        }
        visible = current;
    };
    new MutationObserver(sample).observe(originalDocument.body, {
        childList: true, subtree: true, attributes: true, characterData: true,
    });
    const frame = () => {
        sample();
        requestAnimationFrame(frame);
    };
    requestAnimationFrame(frame);
    window.__r5RealtimeSnapshot = () => {
        sample();
        return {
            armedAt, sampledAt: now(), initialConnection, connection: hub.connectionId,
            sameDocument: document === originalDocument, sameHub: window.abp.signalr.hubs.common === hub,
            sameEntryPoints: window.abp.signalr === signalR && signalR.connect === connect &&
                signalR.startConnection === startConnection && hub.start === start,
            state: hub.state, transport: signalR.withUrlOptions.transport,
            session: {tenantId: abp.session.tenantId, userId: abp.session.userId},
            desktopPermission: window.Notification?.permission ?? null,
            initialConnectEvents, lifecycle: relay, notifications, toasts,
        };
    };
}
