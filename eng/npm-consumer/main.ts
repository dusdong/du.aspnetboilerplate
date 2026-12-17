import { Component, EnvironmentInjector, VERSION, createEnvironmentInjector, importProvidersFrom } from '@angular/core';
import { HTTP_INTERCEPTORS, HttpClient, HttpErrorResponse, provideHttpClient, withInterceptorsFromDi } from '@angular/common/http';
import { bootstrapApplication } from '@angular/platform-browser';
import { lastValueFrom, materialize, of, throwError, timeout, toArray } from 'rxjs';
import { AbpModule, AbpHttpInterceptor, RefreshTokenService, TokenService } from '@du-abp/abp-ng2-module';
import { TokenService as PeerService } from 'adapter-peer';

@Component({selector: 'app-root', template: 'ABP', standalone: true})
class App {}

function check(condition: boolean, message: string) {
  if (!condition) throw new Error(message);
}

async function exercise() {
  const app = await bootstrapApplication(App, {providers: [importProvidersFrom(AbpModule)]});
  const parent = app.injector.get(EnvironmentInjector);
  const tokens = parent.get(TokenService);
  check(TokenService === PeerService && parent.get(PeerService) === tokens, '消费库和应用服务身份不同');
  abp.multiTenancy.setTenantIdCookie(42);
  abp.utils.setCookieValue('Abp.Localization.CultureName', 'zh-CN', undefined, '/');
  const messages: string[] = [];
  // 保留真实的全局资源和 Cookie 操作，仅接管错误弹窗。
  abp.message.error = (message: string) => messages.push(message);
  const scenarios = [];
  for (const kind of ['ok', 'ordinary', 'blob', 'absent', 'renew', 'failed', 'error']) {
    let calls = 0;
    const failure = new Error('refresh');
    const refresh = {
      tryAuthWithRefreshToken() {
        calls++;
        if (kind === 'error') return throwError(() => failure);
        if (kind === 'renew') tokens.setToken('renewed');
        return of(kind === 'renew');
      }
    };
    const child = createEnvironmentInjector([
      provideHttpClient(withInterceptorsFromDi()),
      {provide: HTTP_INTERCEPTORS, useClass: AbpHttpInterceptor, multi: true},
      ...(kind === 'absent' ? [] : [{provide: RefreshTokenService, useValue: refresh}])
    ], parent);
    try {
      tokens.setToken('initial');
      check(abp.auth.getToken() === 'initial', '全局资源和服务读取不同');
      const http = child.get(HttpClient);
      const url = '/api/' + kind;
      const request = kind === 'blob' ? http.get(url, {responseType: 'blob'}) : http.get(url);
      // 超时在通知收集之后触发，不会被计作请求错误。
      const events = await lastValueFrom(request.pipe(materialize(), toArray(), timeout(8000)));
      const terminal = events.map(e => e.kind).join('');
      const error = events[0].error;
      check(calls === (['renew', 'failed', 'error'].includes(kind) ? 1 : 0), kind + ' 续期次数');
      if (kind === 'ok' || kind === 'renew') {
        check(terminal === 'NC' && (events[0].value as {result: string}).result === kind, kind + ' 成功响应');
      } else if (kind === 'error') {
        check(terminal === 'E' && error === failure, '续期错误未交付');
      } else {
        const status = kind === 'ordinary' || kind === 'blob' ? 400 : 401;
        check(terminal === 'E' && error instanceof HttpErrorResponse && error.status === status, kind + ' 状态');
        if (kind === 'blob') {
          check(error.error instanceof Blob && messages.join() === kind, 'Blob 错误未解析');
          check(JSON.parse(await error.error.text()).error.message === kind, 'Blob 原文不同');
        } else {
          check(error.error.error.message === kind, kind + ' 业务错误未交付');
        }
      }
      scenarios.push({kind, calls, terminal});
    } finally {
      child.destroy();
    }
  }
  return {angular: VERSION.full, sameService: true, scenarios};
}

exercise().catch(error => ({failure: String(error)})).then(result =>
  fetch('/result', {method: 'POST', body: JSON.stringify(result)}));
