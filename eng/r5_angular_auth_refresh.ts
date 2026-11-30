import '@angular/compiler';
import { provideExperimentalZonelessChangeDetection, VERSION } from '@angular/core';
import {
    HTTP_INTERCEPTORS, HttpBackend, HttpClient, HttpErrorResponse, HttpRequest, HttpResponse,
    provideHttpClient, withInterceptorsFromDi, withNoXsrfProtection,
} from '@angular/common/http';
import { createApplication } from '@angular/platform-browser';
import { Subject, Subscription, defer, of, throwError } from 'rxjs';
import { AbpHttpInterceptor, RefreshTokenService, TokenService } from 'abp-ng2-module';

type Case = 'default' | 'shared-success' | 'single-false' | 'single-error';
type Observation = { kind: string; request?: string; [key: string]: unknown };

const oldSession = 'fixture-old-session';
const newSession = 'fixture-renewed-session';
const header = 'X-Fixture-Read';
const observationMs = 750;

async function observe(scenario: Case) {
    if (!['default', 'shared-success', 'single-false', 'single-error'].includes(scenario)) {
        throw new Error('Unknown reading fixture');
    }
    const events: Observation[] = [];
    const refresh = new Subject<boolean>();
    const serviceError = new Error('Fixture refresh error');
    const subscriptions = new Map<string, Subscription>();
    const starts = new Map<string, number>();
    const backend: HttpBackend = {
        handle(request: HttpRequest<unknown>) {
            return defer(() => {
                const marker = request.headers.get(header) ?? '';
                const count = (starts.get(marker) ?? 0) + 1;
                starts.set(marker, count);
                const status = marker === 'following' || count > 1 ? 200 : 401;
                const authorization = (request.headers.getAll('Authorization') ?? []).map(value => {
                    if (value === `Bearer ${oldSession}`) return 'old-bearer';
                    if (value === `Bearer ${newSession}`) return 'new-bearer';
                    return 'other';
                });
                events.push({ kind: 'backend', request: marker, url: request.url,
                    method: request.method, status, authorization });
                if (status === 401) {
                    return throwError(() => new HttpErrorResponse({ status, url: request.url }));
                }
                return of(new HttpResponse({ status, url: request.url, body: { reading: marker } }));
            });
        },
    };
    const service: RefreshTokenService = {
        tryAuthWithRefreshToken() {
            events.push({ kind: 'refresh-call' });
            return refresh.asObservable();
        },
    };
    const application = await createApplication({
        providers: [
            provideExperimentalZonelessChangeDetection(),
            provideHttpClient(withNoXsrfProtection(), withInterceptorsFromDi()),
            { provide: HttpBackend, useValue: backend },
            { provide: HTTP_INTERCEPTORS, useClass: AbpHttpInterceptor, multi: true },
            ...(scenario === 'default' ? [] : [{ provide: RefreshTokenService, useValue: service }]),
        ],
    });
    const client = application.injector.get(HttpClient);
    const interceptor = application.injector.get(HTTP_INTERCEPTORS)[0];
    const instances = new WeakMap<object, number>();
    let instanceCount = 0;
    const instance = (object: object) => {
        if (!instances.has(object)) instances.set(object, ++instanceCount);
        return instances.get(object);
    };
    const scope = { application: instance(application), client: instance(client), interceptor: instance(interceptor) };
    const tokens = application.injector.get(TokenService);
    const initialStorageEmpty = !tokens.getToken();
    const serviceRegistered = application.injector.get(RefreshTokenService, null) === service;

    function read(marker: string) {
        events.push({ kind: 'subscribe', request: marker, scope });
        const subscription = client.get<{ reading: string }>(`/controlled/${marker}`, {
            headers: { [header]: marker }, observe: 'response',
        }).subscribe({
            next: response => events.push({ kind: 'next', request: marker, status: response.status,
                result: response.body?.reading ?? null }),
            error: (error: unknown) => events.push({
                kind: 'error', request: marker,
                error: error instanceof HttpErrorResponse ? 'http' : error === serviceError ? 'refresh' : 'other',
                status: error instanceof HttpErrorResponse ? error.status : null,
            }),
            complete: () => events.push({ kind: 'complete', request: marker }),
        });
        subscriptions.set(marker, subscription);
    }

    // 观察截止与主动回收均在业务订阅外单独记录。
    function checkpoint(kind: string) {
        events.push({ kind, pending: [...subscriptions].filter(([, sub]) => !sub.closed).map(([name]) => name) });
    }

    let observedMs = 0;
    try {
        tokens.setToken(oldSession);
        read('first');
        if (scenario === 'default') {
            checkpoint('first-checkpoint');
            read('following');
        } else {
            if (scenario === 'shared-success') read('second');
            checkpoint('refresh-pending');
            const outcome = scenario === 'shared-success' ? 'success' : scenario === 'single-false' ? 'false' : 'error';
            events.push({ kind: 'refresh-result', outcome });
            if (outcome === 'error') {
                refresh.error(serviceError);
            } else {
                if (outcome === 'success') tokens.setToken(newSession);
                refresh.next(outcome === 'success');
                refresh.complete();
            }
        }
        const started = performance.now();
        await new Promise<void>(resolve => setTimeout(resolve, observationMs));
        observedMs = Math.round(performance.now() - started);
        checkpoint('observation-end');
        for (const [marker, sub] of subscriptions) {
            if (!sub.closed) {
                events.push({ kind: 'cleanup-unsubscribe', request: marker });
                sub.unsubscribe();
            }
        }
    } finally {
        for (const sub of subscriptions.values()) sub.unsubscribe();
        tokens.clearToken();
        application.destroy();
        events.push({ kind: 'cleanup-end', storageEmpty: !tokens.getToken() });
    }

    return { scenario, angularVersion: VERSION.full, serviceRegistered, initialStorageEmpty, observationMs, observedMs, events };
}

Object.assign(window, { observeAuthRefresh: observe });
