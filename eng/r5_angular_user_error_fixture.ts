import '@angular/compiler';
import { provideExperimentalZonelessChangeDetection } from '@angular/core';
import {
    HTTP_INTERCEPTORS, HttpBackend, HttpClient, HttpErrorResponse, HttpHeaders,
    HttpRequest, provideHttpClient, withInterceptorsFromDi, withNoXsrfProtection,
} from '@angular/common/http';
import { createApplication } from '@angular/platform-browser';
import { throwError } from 'rxjs';
import { AbpHttpInterceptor } from 'abp-ng2-module';

type Receipt = { status: number; contentType: string; body: object };
type ResponseType = 'json' | 'blob';

declare const abp: { message: { error: (message: string) => void } };

async function observe(receipt: Receipt, installed: boolean) {
    const paths = { json: '/controlled/json', blob: '/controlled/blob' };
    const requests: { url: string; method: string; responseType: string; requestedWith: string | null }[] = [];
    const backend: HttpBackend = {
        handle(request: HttpRequest<unknown>) {
            requests.push({
                url: request.url, method: request.method, responseType: request.responseType,
                requestedWith: request.headers.get('X-Requested-With'),
            });
            const error = request.responseType === 'blob'
                ? new Blob([JSON.stringify(receipt.body)], { type: receipt.contentType })
                : structuredClone(receipt.body);
            return throwError(() => new HttpErrorResponse({
                error, status: receipt.status,
                headers: new HttpHeaders({ 'Content-Type': receipt.contentType }),
                url: request.url,
            }));
        },
    };
    const interceptor = { provide: HTTP_INTERCEPTORS, useClass: AbpHttpInterceptor, multi: true };
    const application = await createApplication({
        providers: [
            provideExperimentalZonelessChangeDetection(),
            provideHttpClient(withNoXsrfProtection(), ...(installed ? [withInterceptorsFromDi()] : [])),
            { provide: HttpBackend, useValue: backend },
            ...(installed ? [interceptor] : []),
        ],
    });
    const client = application.injector.get(HttpClient);

    async function invoke(responseType: ResponseType) {
        const surface = document.getElementById('messages')!;
        surface.replaceChildren();
        abp.message.error = (message: string) => {
            const alert = document.createElement('p');
            alert.setAttribute('role', 'alert');
            alert.textContent = message;
            surface.append(alert);
        };
        const requestOffset = requests.length;
        const options = { headers: new HttpHeaders(), responseType };
        const subscriber = { errors: 0, next: 0, complete: 0 };
        let lastError: unknown;
        await new Promise<void>((resolve) => {
            client.request('GET', paths[responseType], options).subscribe({
                next: () => subscriber.next++,
                error: error => {
                    subscriber.errors++;
                    lastError = error;
                    resolve();
                },
                complete: () => {
                    subscriber.complete++;
                    resolve();
                },
            });
        });
        const failure = lastError instanceof HttpErrorResponse ? lastError : null;
        const raw = failure?.error;
        const blob = raw instanceof Blob;
        const object = raw !== null && typeof raw === 'object' && Object.getPrototypeOf(raw) === Object.prototype;
        const body = blob ? JSON.parse(await raw.text()) : object ? raw : null;
        const alerts = Array.from(surface.querySelectorAll<HTMLElement>('[role=alert]'));
        return {
            callerHeader: options.headers.get('X-Requested-With'),
            requests: requests.slice(requestOffset), subscriber, httpErrorResponse: failure !== null,
            status: failure?.status ?? null, contentType: failure?.headers.get('Content-Type') ?? null,
            url: failure?.url ?? null, shape: blob ? 'blob' : object ? 'object' : null, body,
            blobType: blob ? raw.type : null,
            messages: alerts.filter(alert => alert.checkVisibility()).map(alert => alert.innerText),
        };
    }

    try {
        return { json: await invoke('json'), blob: await invoke('blob') };
    } finally {
        application.destroy();
    }
}

Object.assign(window, { observeAngularError: observe });
