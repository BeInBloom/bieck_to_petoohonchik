import { test, expect, type APIRequestContext } from '@playwright/test';

async function registerUser(request: APIRequestContext, apiUrl: string) {
	const email = `user-${crypto.randomUUID()}@example.com`;
	const password = 'private-password';
	const name = 'Анна';
	const registered = await request.post(`${apiUrl}/auth/register`, {
		data: { email, password, display_name: name }
	});
	expect(registered.status()).toBe(201);
	return { email, password, name };
}

for (const javaScriptEnabled of [true, false]) {
	test.describe(javaScriptEnabled ? 'enhanced forms' : 'native forms', () => {
		test.use({ javaScriptEnabled });

		test('login, reload and logout revoke the session', async ({
			page,
			request,
			context
		}, info) => {
			const { apiUrl } = info.config.metadata;
			const { email, password, name } = await registerUser(request, apiUrl);
			const urls: string[] = [];
			page.on('request', (request) => urls.push(request.url()));

			await page.goto('/');
			const login = page.getByRole('button', { name: 'Войти' });
			const logout = page.getByRole('button', { name: 'Выйти' });
			await page.getByLabel('Email').fill(email);
			await page.getByLabel('Пароль').fill(password);

			const sent = page.waitForRequest((req) => req.method() === 'POST');
			await login.click();
			expect((await sent).headers()['x-sveltekit-action']).toBe(
				javaScriptEnabled ? 'true' : undefined
			);
			await expect(logout).toBeVisible();
			await expect(page).toHaveURL('/');
			const session = (await context.cookies()).find((cookie) => cookie.name === 'session');
			expect(session).toMatchObject({ httpOnly: true, sameSite: 'Lax', path: '/' });

			const initial = await page.reload();
			expect(await initial?.text()).toContain(`>${name}<`);
			await expect(page.getByText(name)).toBeVisible();
			await logout.click();
			await expect(login).toBeVisible();
			await expect(page).toHaveURL('/');
			expect((await context.cookies()).some((cookie) => cookie.name === 'session')).toBe(false);
			const stale = await request.get(`${apiUrl}/auth/me`, {
				headers: { cookie: `session=${session?.value}` }
			});
			expect(stale.status()).toBe(401);
			expect(urls.some((url) => url.includes(password) || url.includes('/auth/me'))).toBe(false);
		});

		test('invalid credentials stay out of URLs and response data', async ({
			page,
			request
		}, info) => {
			const { email } = await registerUser(request, info.config.metadata.apiUrl);
			const password = 'wrong-private-password';
			await page.goto('/');
			await page.getByLabel('Email').fill(email);
			await page.getByLabel('Пароль').fill(password);
			const result = page.waitForResponse((response) => response.request().method() === 'POST');
			await page.getByRole('button', { name: 'Войти' }).click();
			await expect(page.getByRole('alert')).toHaveText('Неверный email или пароль.');
			const response = await result;
			expect(response.url()).not.toContain(password);
			expect(page.url()).not.toContain(password);
			expect(await response.text()).not.toContain(password);
			expect(await page.content()).not.toContain(password);
		});
	});
}

test('invalid sessions are removed during SSR', async ({ page, context, baseURL }) => {
	await context.addCookies([{ name: 'session', value: 'invalid', url: baseURL! }]);
	const response = await page.goto('/');
	expect(response?.status()).toBe(200);
	await expect(page.getByRole('button', { name: 'Войти' })).toBeVisible();
	expect((await context.cookies()).some((cookie) => cookie.name === 'session')).toBe(false);
});

test('the public page survives API outages without losing the session', async ({
	page,
	context
}, info) => {
	const url = info.config.metadata.offlineURL;
	await context.addCookies([{ name: 'session', value: 'keep-me', url }]);
	const response = await page.goto(url);
	expect(response?.status()).toBe(200);
	await expect(page.getByRole('status')).toContainText('Авторизация временно недоступна');
	await expect(page.getByRole('button', { name: 'Войти' })).toBeVisible();
	expect(await context.cookies()).toContainEqual(
		expect.objectContaining({ name: 'session', value: 'keep-me' })
	);
});
