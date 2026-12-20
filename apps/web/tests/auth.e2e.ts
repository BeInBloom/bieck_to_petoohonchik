import { test, expect, type APIRequestContext, type Page } from '@playwright/test';
import { clearMailpitMessagesForEmail, waitForPasswordResetUrl } from './mailpit';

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

async function loginUser(page: Page, email: string, password: string) {
	await page.getByLabel('Email', { exact: true }).fill(email);
	await page.getByLabel('Пароль', { exact: true }).fill(password);
	await page.getByRole('button', { name: 'Войти', exact: true }).click();
}

for (const javaScriptEnabled of [true, false]) {
	test.describe(javaScriptEnabled ? 'enhanced forms' : 'native forms', () => {
		test.use({ javaScriptEnabled });

		test('login, reload and global logout revoke the session', async ({
			page,
			request,
			context
		}, info) => {
			const { apiUrl } = info.config.metadata;
			const { email, password, name } = await registerUser(request, apiUrl);
			const urls: string[] = [];
			page.on('request', (request) => urls.push(request.url()));

			await page.goto('/login');
			const header = page.locator('.app-header');
			const logout = header.getByRole('button', { name: 'Выйти', exact: true });

			const sent = page.waitForRequest(
				(req) => req.method() === 'POST' && new URL(req.url()).pathname === '/login'
			);
			await loginUser(page, email, password);
			expect((await sent).headers()['x-sveltekit-action']).toBe(
				javaScriptEnabled ? 'true' : undefined
			);
			await expect(logout).toBeVisible();
			await expect(page).toHaveURL('/');
			const session = (await context.cookies()).find((cookie) => cookie.name === 'session');
			expect(session).toMatchObject({ httpOnly: true, sameSite: 'Lax', path: '/' });

			const initial = await page.reload();
			expect(await initial?.text()).toContain(name);
			await expect(header.getByText(name)).toBeVisible();
			await logout.click();
			await expect(header.getByRole('link', { name: 'Войти', exact: true })).toBeVisible();
			await expect(page).toHaveURL('/');
			expect((await context.cookies()).some((cookie) => cookie.name === 'session')).toBe(false);
			const stale = await request.get(`${apiUrl}/auth/me`, {
				headers: { cookie: `session=${session?.value}` }
			});
			expect(stale.status()).toBe(401);
			expect(urls.some((url) => url.includes(password) || url.includes('/auth/me'))).toBe(false);
		});

		test('failed logout shows an alert and keeps the session', async ({
			page,
			context,
			request
		}, info) => {
			const { apiUrl, offlineURL } = info.config.metadata;
			const { email, password } = await registerUser(request, apiUrl);
			await page.goto('/login');
			await loginUser(page, email, password);
			await expect(page).toHaveURL('/');
			const session = (await context.cookies()).find((cookie) => cookie.name === 'session');
			expect(session).toBeDefined();

			// Only the first logout goes to the preview server with an unavailable API.
			await page.route(
				'**/logout',
				async (route) => {
					const response = await route.fetch({
						url: `${offlineURL}/logout`,
						headers: { ...route.request().headers(), origin: offlineURL }
					});
					await route.fulfill({ response });
				},
				{ times: 1 }
			);
			const logout = page
				.locator('.app-header')
				.getByRole('button', { name: 'Выйти', exact: true });
			await logout.click();
			await expect(page.getByRole('alert').filter({ hasText: 'Не удалось выйти' })).toBeVisible();
			await expect(page).toHaveURL(javaScriptEnabled ? '/' : '/logout');
			expect((await context.cookies()).find((cookie) => cookie.name === 'session')?.value).toBe(
				session?.value
			);
			expect((await page.request.get(`${apiUrl}/auth/me`)).status()).toBe(200);
			if (!javaScriptEnabled) await page.goto('/');
			await logout.click();
			await expect(page.getByRole('alert').filter({ hasText: 'Не удалось выйти' })).toHaveCount(0);
			await expect(
				page.locator('.app-header').getByRole('link', { name: 'Войти', exact: true })
			).toBeVisible();
		});

		test('invalid credentials stay out of URLs and response data', async ({
			page,
			request
		}, info) => {
			const { email } = await registerUser(request, info.config.metadata.apiUrl);
			const password = 'wrong-private-password';
			await page.goto('/login');
			await page.getByLabel('Email', { exact: true }).fill(email);
			await page.getByLabel('Пароль', { exact: true }).fill(password);
			const result = page.waitForResponse((response) => response.request().method() === 'POST');
			await page.getByRole('button', { name: 'Войти', exact: true }).click();
			await expect(page.getByRole('alert')).toHaveText('Неверный email или пароль.');
			const response = await result;
			expect(response.url()).not.toContain(password);
			expect(page.url()).not.toContain(password);
			expect(await response.text()).not.toContain(password);
			expect(await page.content()).not.toContain(password);
		});

		test('registration validates confirmation and immediately creates a session', async ({
			page,
			context
		}) => {
			const email = `user-${crypto.randomUUID()}@example.com`;
			const password = 'registered-password';
			const name = 'Новый пользователь';
			await page.goto('/register');
			await expect(page.getByLabel('Пароль', { exact: true })).toHaveAttribute(
				'aria-describedby',
				'password-hint'
			);
			await page.getByLabel('Имя', { exact: true }).fill(name);
			await page.getByLabel('Email', { exact: true }).fill(email);
			await page.getByLabel('Пароль', { exact: true }).fill(password);
			await page.getByLabel('Повторите пароль', { exact: true }).fill('different-password');
			await page.getByRole('button', { name: 'Создать аккаунт' }).click();
			await expect(page.getByRole('alert')).toHaveText('Пароли не совпадают.');
			expect((await context.cookies()).some((cookie) => cookie.name === 'session')).toBe(false);

			await page.getByLabel('Пароль', { exact: true }).fill(password);
			await page.getByLabel('Повторите пароль', { exact: true }).fill(password);
			await page.getByRole('button', { name: 'Создать аккаунт' }).click();
			await expect(page).toHaveURL('/');
			await expect(page.locator('.app-header').getByText(name)).toBeVisible();
			const session = (await context.cookies()).find((cookie) => cookie.name === 'session');
			expect(session).toMatchObject({ httpOnly: true, sameSite: 'Lax', path: '/' });
		});

		test('login to registration preserves a safe local return path', async ({ page }) => {
			const email = `user-${crypto.randomUUID()}@example.com`;
			const password = 'registered-password';
			const name = 'Новый пользователь';
			const next = '/account?from=registration';
			await page.goto(`/login?next=${encodeURIComponent(next)}`);
			await page.getByRole('link', { name: 'Зарегистрироваться' }).click();
			await expect(page).toHaveURL(`/register?next=${encodeURIComponent(next)}`);
			await page.getByLabel('Имя', { exact: true }).fill(name);
			await page.getByLabel('Email', { exact: true }).fill(email);
			await page.getByLabel('Пароль', { exact: true }).fill(password);
			await page.getByLabel('Повторите пароль', { exact: true }).fill(password);
			await page.getByRole('button', { name: 'Создать аккаунт' }).click();
			await expect(page).toHaveURL(next);
			await expect(page.getByRole('heading', { name })).toBeVisible();
		});

		test('password reset request returns a non-disclosing success', async ({ page }) => {
			await page.goto('/forgot-password');
			await page
				.getByLabel('Email', { exact: true })
				.fill(`missing-${crypto.randomUUID()}@example.com`);
			await page.getByRole('button', { name: 'Отправить ссылку' }).click();
			await expect(page.getByRole('status')).toHaveText(
				'Если аккаунт с таким email существует, мы отправили ссылку для восстановления пароля.'
			);
		});

		test('a Mailpit reset link replaces the password and revokes the old credentials', async ({
			page,
			request,
			baseURL
		}, info) => {
			const { apiUrl, mailpitUrl } = info.config.metadata;
			const { email, password, name } = await registerUser(request, apiUrl);
			const newPassword = `reset-${crypto.randomUUID()}`;
			await clearMailpitMessagesForEmail(request, mailpitUrl, email);

			try {
				await page.goto('/forgot-password');
				await page.getByLabel('Email', { exact: true }).fill(email);
				await page.getByRole('button', { name: 'Отправить ссылку' }).click();
				await expect(page.getByRole('status')).toHaveText(
					'Если аккаунт с таким email существует, мы отправили ссылку для восстановления пароля.'
				);

				const resetUrl = new URL(await waitForPasswordResetUrl(request, mailpitUrl, email));
				expect(resetUrl.origin).toBe(baseURL);
				await page.goto(`${resetUrl.pathname}${resetUrl.search}`);
				await page.getByLabel('Новый пароль', { exact: true }).fill(newPassword);
				await page.getByLabel('Повторите новый пароль', { exact: true }).fill(newPassword);
				await page.getByRole('button', { name: 'Сохранить новый пароль' }).click();
				await expect(page.getByRole('status')).toHaveText(
					'Пароль изменён. Теперь вы можете войти с новым паролем.'
				);

				await page.goto('/login');
				await loginUser(page, email, password);
				await expect(page.getByRole('alert')).toHaveText('Неверный email или пароль.');
				await loginUser(page, email, newPassword);
				await expect(page).toHaveURL('/');
				await expect(page.locator('.app-header').getByText(name)).toBeVisible();
			} finally {
				await clearMailpitMessagesForEmail(request, mailpitUrl, email);
			}
		});

		test('reset URL rejects an invalid token without exposing the password', async ({ page }) => {
			const password = 'replacement-password';
			await page.goto('/reset-password?token=invalid-token');
			await page.getByLabel('Новый пароль', { exact: true }).fill(password);
			await page.getByLabel('Повторите новый пароль', { exact: true }).fill(password);
			await page.getByRole('button', { name: 'Сохранить новый пароль' }).click();
			await expect(page.getByRole('alert')).toHaveText(
				'Ссылка недействительна или устарела. Запросите восстановление ещё раз.'
			);
			expect(page.url()).toContain('/reset-password?token=invalid-token');
			expect(page.url()).not.toContain(password);
			expect(await page.content()).not.toContain(password);
		});

		test('password change keeps the current session', async ({ page, request, context }, info) => {
			const { apiUrl } = info.config.metadata;
			const { email, password, name } = await registerUser(request, apiUrl);
			const newPassword = 'new-private-password';
			await page.goto('/login');
			await loginUser(page, email, password);
			await expect(page).toHaveURL('/');
			const before = (await context.cookies()).find((cookie) => cookie.name === 'session');

			await page.goto('/account/password');
			await page.getByLabel('Текущий пароль', { exact: true }).fill(password);
			await page.getByLabel('Новый пароль', { exact: true }).fill(newPassword);
			await page.getByLabel('Повторите новый пароль', { exact: true }).fill(newPassword);
			await page.getByRole('button', { name: 'Изменить пароль' }).click();
			await expect(page.getByRole('status')).toHaveText(
				'Пароль изменён. Текущая сессия сохранена.'
			);
			const after = (await context.cookies()).find((cookie) => cookie.name === 'session');
			expect(after?.value).toBe(before?.value);
			const me = await request.get(`${apiUrl}/auth/me`, {
				headers: { cookie: `session=${after?.value}` }
			});
			expect(me.status()).toBe(200);
			await page.reload();
			await expect(page.locator('.app-header').getByText(name)).toBeVisible();
		});
	});
}

test('private password page uses a local next path after login', async ({
	page,
	request
}, info) => {
	const { email, password } = await registerUser(request, info.config.metadata.apiUrl);
	await page.goto('/account/password');
	await expect(page).toHaveURL(/\/login\?next=%2Faccount%2Fpassword$/);
	await loginUser(page, email, password);
	await expect(page).toHaveURL('/account/password');
	await expect(page.getByRole('heading', { name: 'Сменить пароль' })).toBeVisible();

	await page.locator('.app-header').getByRole('button', { name: 'Выйти', exact: true }).click();
	await expect(page).toHaveURL('/');
	await expect(
		page.locator('.app-header').getByRole('link', { name: 'Войти', exact: true })
	).toBeVisible();
	await page.goto('/login?next=https%3A%2F%2Fexample.com%2Fsteal');
	await loginUser(page, email, password);
	await expect(page).toHaveURL('/');
});

test('invalid sessions are removed during SSR', async ({ page, context, baseURL }) => {
	await context.addCookies([{ name: 'session', value: 'invalid', url: baseURL! }]);
	const response = await page.goto('/login');
	expect(response?.status()).toBe(200);
	await expect(page.getByRole('button', { name: 'Войти', exact: true })).toBeVisible();
	expect((await context.cookies()).some((cookie) => cookie.name === 'session')).toBe(false);
});

test('the login page survives API outages without losing the session', async ({
	page,
	context
}, info) => {
	const url = `${info.config.metadata.offlineURL}/login`;
	await context.addCookies([{ name: 'session', value: 'keep-me', url }]);
	const response = await page.goto(url);
	expect(response?.status()).toBe(200);
	await expect(page.getByRole('status')).toContainText('Авторизация временно недоступна');
	await expect(page.getByRole('button', { name: 'Войти', exact: true })).toBeVisible();
	expect(await context.cookies()).toContainEqual(
		expect.objectContaining({ name: 'session', value: 'keep-me' })
	);
});
