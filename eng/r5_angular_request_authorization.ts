import '@angular/compiler';
import { provideExperimentalZonelessChangeDetection, VERSION } from '@angular/core';
import {
    HTTP_INTERCEPTORS, HttpBackend, HttpClient, HttpHeaders, HttpRequest, HttpResponse,
    provideHttpClient, withInterceptorsFromDi, withNoXsrfProtection,
} from '@angular/common/http';
import { createApplication } from '@angular/platform-browser';
import { of, timeout } from 'rxjs';
import { AbpHttpInterceptor, TokenService } from 'abp-ng2-module';

type FixtureInput = {
    url: string;
    caller: string | null;
    stored: string | null;
    registered: boolean;
};

async function observe({ url, caller, stored, registered }: FixtureInput) {
    const requests: { url: string; method: string; authorization: string[] | null }[] = [];
    const backend: HttpBackend = {
        handle(request: HttpRequest<unknown>) {
            requests.push({
                url: request.url,
                method: request.method,
                authorization: request.headers.getAll('Authorization'),
            });
            return of(new HttpResponse({
                url: request.url, status: 200, body: { request: request.url, result: 'received' },
            }));
        },
    };
    const interceptor = { provide: HTTP_INTERCEPTORS, useClass: AbpHttpInterceptor, multi: true };
    const application = await createApplication({
        providers: [
            provideExperimentalZonelessChangeDetection(),
            provideHttpClient(withNoXsrfProtection(), ...(registered ? [withInterceptorsFromDi()] : [])),
            { provide: HttpBackend, useValue: backend },
            ...(registered ? [interceptor] : []),
        ],
    });
    const tokens = application.injector.get(TokenService);
    const storage = { before: tokens.getToken() || null, active: null as string | null, after: null as string | null };
    const subscriber = { responses: [] as { status: number; body: unknown }[], errors: 0, completions: 0 };

    try {
        tokens.clearToken();
        if (stored !== null) {
            tokens.setToken(stored);
        }
        storage.active = tokens.getToken() || null;
        const headers = caller === null ? new HttpHeaders() : new HttpHeaders({ Authorization: caller });
        const client = application.injector.get(HttpClient);
        await new Promise<void>((resolve) => {
            client.get(url, { headers, observe: 'response' }).pipe(timeout(5000)).subscribe({
                next: response => subscriber.responses.push({ status: response.status, body: response.body }),
                error: () => {
                    subscriber.errors++;
                    resolve();
                },
                complete: () => {
                    subscriber.completions++;
                    resolve();
                },
            });
        });
    } finally {
        tokens.clearToken();
        storage.after = tokens.getToken() || null;
        application.destroy();
    }
    return { angularVersion: VERSION.full, storage, requests, subscriber };
}

Object.assign(window, { observeRequestAuthorization: observe });
