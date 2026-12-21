import { expect, test, type APIRequestContext, type BrowserContext } from '@playwright/test';

type Credentials = { email: string; password: string; display_name: string };

async function registerUser(
	request: APIRequestContext,
	apiUrl: string,
	displayName: string
): Promise<Credentials> {
	const credentials = {
		email: `comments-${crypto.randomUUID()}@example.com`,
		password: 'comments-private-password',
		display_name: displayName
	};
	const response = await request.post(`${apiUrl}/auth/register`, { data: credentials });
	expect(response.status()).toBe(201);
	return credentials;
}

async function login(request: APIRequestContext, apiUrl: string, credentials: Credentials) {
	const response = await request.post(`${apiUrl}/auth/login`, { data: credentials });
	expect(response.status()).toBe(200);
}

async function authenticatePage(context: BrowserContext, request: APIRequestContext) {
	const session = (await request.storageState()).cookies.find(
		(cookie) => cookie.name === 'session'
	);
	expect(session).toBeDefined();
	await context.addCookies([session!]);
}

async function createAd(request: APIRequestContext, apiUrl: string) {
	const staff = test.info().config.metadata.staff as Credentials | undefined;
	await login(request, apiUrl, staff!);
	const categoryResponse = await request.post(`${apiUrl}/categories`, {
		data: { name: `Комментарии ${crypto.randomUUID()}`, slug: `comments-${crypto.randomUUID()}` }
	});
	expect(categoryResponse.status()).toBe(201);
	const category = await categoryResponse.json();
	await registerUser(request, apiUrl, 'Автор объявления');
	const marker = `Обсуждение-${crypto.randomUUID()}`;
	const response = await request.post(`${apiUrl}/ads`, {
		data: {
			title: marker,
			description: `Подробное описание ${marker}\nВторая строка описания.`,
			contacts: `Телефон владельца ${marker}`,
			price_minor: 99_900,
			category_id: category.id
		}
	});
	expect(response.status()).toBe(201);
	return { id: (await response.json()).id as number, marker, categoryId: category.id as number };
}

for (const javaScriptEnabled of [true, false]) {
	test.describe(javaScriptEnabled ? 'enhanced comments' : 'native comments', () => {
		test.use({ javaScriptEnabled });

		test('лимит учитывает emoji и внешние пробелы, ошибка сохраняет текст', async ({
			page,
			request,
			context
		}, info) => {
			const ad = await createAd(request, info.config.metadata.apiUrl);
			await authenticatePage(context, request);
			await page.goto(`/ads/${ad.id}`);
			const field = page.getByLabel('Ваш комментарий');
			const submit = page.getByRole('button', { name: 'Добавить комментарий' });
			const limit = 'test '.repeat(999) + 'test🐶';
			const oversized = `  ${limit}!  `;
			await field.fill(oversized);
			await submit.click();
			await expect(page.getByRole('alert')).toHaveText(
				'Комментарий не должен превышать 5000 символов'
			);
			await expect(field).toHaveValue(oversized);
			await expect(page.getByText('5001 / 5000')).toBeVisible();
			await field.fill(`  ${limit}  `);
			await submit.click();
			await expect(page.locator('.comment')).toContainText(limit);
			await expect(field).toHaveValue('');
		});

		test('гость возвращается из login к объявлению и добавляет content-only комментарий, ошибка сохраняет текст', async ({
			page,
			request
		}, info) => {
			const staff = info.config.metadata.staff as Credentials | undefined;
			test.skip(!staff, 'Нужен staff fixture в metadata и изолированной БД e2e.');
			const { apiUrl } = info.config.metadata;
			const ad = await createAd(request, apiUrl);
			const returnPath = `/ads/${ad.id}?search=${encodeURIComponent(ad.marker)}&category=${ad.categoryId}&page=1`;

			await page.goto(returnPath);
			await expect(page.getByRole('heading', { name: ad.marker, exact: true })).toBeVisible();
			await expect(page.getByText(`Подробное описание ${ad.marker}`)).toBeVisible();
			await expect(page.getByText(`Телефон владельца ${ad.marker}`)).toBeVisible();
			const loginLink = page.getByRole('link', { name: 'Войти и прокомментировать' });
			const loginHref = await loginLink.evaluate((link) => {
				const url = new URL((link as HTMLAnchorElement).href);
				return `${url.pathname}${url.search}`;
			});
			expect(loginHref).toBe(`/login?next=${encodeURIComponent(returnPath)}`);
			await expect(page.getByLabel('Ваш комментарий')).toHaveCount(0);
			await expect(page.getByRole('heading', { name: 'Комментариев пока нет' })).toBeVisible();

			const credentials = await registerUser(request, apiUrl, 'Автор комментария');
			await loginLink.click();
			await expect(page).toHaveURL(`/login?next=${encodeURIComponent(returnPath)}`);
			await page.getByLabel('Email', { exact: true }).fill(credentials.email);
			await page.getByLabel('Пароль', { exact: true }).fill(credentials.password);
			await page.getByRole('button', { name: 'Войти', exact: true }).click();
			await expect(page).toHaveURL(returnPath);
			const content = page.getByLabel('Ваш комментарий');
			await expect(content).toBeVisible();
			const uniqueComment = `Комментарий ${crypto.randomUUID()}`;
			await content.fill(uniqueComment);
			await page.getByRole('button', { name: 'Добавить комментарий' }).click();
			await expect(page.getByText(uniqueComment)).toBeVisible();
			await expect(
				page
					.locator('.comment')
					.filter({ hasText: uniqueComment })
					.getByText('Автор комментария', { exact: true })
			).toBeVisible();
			await expect(content).toHaveValue('');
			await expect(page.getByText('Комментарий добавлен.')).toBeVisible();

			await content.fill('   ');
			await page.getByRole('button', { name: 'Добавить комментарий' }).click();
			await expect(page.getByRole('alert')).toContainText('Введите текст комментария.');
			await expect(content).toHaveValue('   ');
			await expect(page.getByText(uniqueComment)).toBeVisible();
		});
	});
}

test('pending блокирует повторную отправку комментария', async ({
	page,
	request,
	context
}, info) => {
	const staff = info.config.metadata.staff as Credentials | undefined;
	test.skip(!staff, 'Нужен staff fixture в metadata и изолированной БД e2e.');
	const { apiUrl } = info.config.metadata;
	const ad = await createAd(request, apiUrl);
	await authenticatePage(context, request);
	await page.goto(`/ads/${ad.id}`);
	const content = page.getByLabel('Ваш комментарий');
	await content.fill(`Один комментарий ${crypto.randomUUID()}`);

	let releaseResponse: (() => void) | undefined;
	const responseGate = new Promise<void>((resolve) => (releaseResponse = resolve));
	let submissions = 0;
	await page.route(`**/ads/${ad.id}?/comment`, async (route) => {
		submissions += 1;
		await responseGate;
		await route.continue();
	});
	await page.getByRole('button', { name: 'Добавить комментарий' }).click();
	await expect(page.getByRole('button', { name: 'Отправляем…' })).toBeDisabled();
	await expect(content).toBeDisabled();
	expect(submissions).toBe(1);
	releaseResponse?.();
	await expect(page.getByRole('button', { name: 'Добавить комментарий' })).toBeEnabled();
	await expect(content).toHaveValue('');
});
