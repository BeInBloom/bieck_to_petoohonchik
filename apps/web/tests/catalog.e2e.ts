import { expect, test, type APIRequestContext, type BrowserContext } from '@playwright/test';

type Credentials = { email: string; password: string; display_name: string };

async function registerUser(request: APIRequestContext, apiUrl: string): Promise<Credentials> {
	const credentials = {
		email: `catalog-${crypto.randomUUID()}@example.com`,
		password: 'catalog-private-password',
		display_name: 'Владелец каталога'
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

async function createAd(
	request: APIRequestContext,
	apiUrl: string,
	categoryId: number,
	title: string
): Promise<number> {
	const response = await request.post(`${apiUrl}/ads`, {
		data: {
			title,
			description: `Полное описание ${title}`,
			contacts: `Контакты ${title}`,
			price_minor: 125_000,
			category_id: categoryId
		}
	});
	expect(response.status()).toBe(201);
	return (await response.json()).id;
}

test('каталог сохраняет уникальный поисковый запрос в URL и показывает пустой результат', async ({
	page
}) => {
	const marker = `нет-такого-${crypto.randomUUID()}`;
	await page.goto('/ads');
	await expect(page.getByRole('heading', { name: 'Объявления', exact: true })).toBeVisible();
	await page.getByLabel('Поиск по объявлениям').fill(marker);
	await page.getByRole('button', { name: 'Найти' }).click();
	await expect(page).toHaveURL(`/ads?search=${encodeURIComponent(marker)}`);
	await expect(page.getByRole('heading', { name: 'Ничего не найдено' })).toBeVisible();
	await page.getByRole('link', { name: 'Сбросить фильтры' }).click();
	await expect(page).toHaveURL('/ads');
});

test('некорректная пагинация показывает validation state', async ({ page }) => {
	await page.goto('/ads?page=0');
	await expect(page.getByRole('alert')).toContainText(
		'Номер страницы должен быть положительным целым числом.'
	);
	await expect(page.getByLabel('Поиск по объявлениям')).toBeVisible();
});

test('несуществующее объявление возвращает 404', async ({ page }) => {
	const response = await page.goto('/ads/9223372036854775806');
	expect(response?.status()).toBe(404);
	await expect(page.getByText('Объявление не найдено.')).toBeVisible();
});

test('главная и каталог показывают error state при недоступном API', async ({ page }, info) => {
	const offlineURL = info.config.metadata.offlineURL;
	await page.goto(offlineURL);
	await expect(page.getByRole('alert')).toContainText('Не удалось загрузить последние объявления');
	await page.goto(`${offlineURL}/ads`);
	await expect(page.getByRole('alert')).toContainText('Не удалось загрузить объявления');
	await expect(
		page.getByRole('status').filter({ hasText: 'Фильтр временно недоступен' })
	).toBeVisible();
});

test('поиск, descendants, пагинация и query при detail/back работают вместе', async ({
	page,
	request,
	context
}, info) => {
	const staff = info.config.metadata.staff as Credentials | undefined;
	test.skip(!staff, 'Нужен staff fixture в metadata и изолированной БД e2e.');
	const { apiUrl } = info.config.metadata;
	const marker = `Каталог-${crypto.randomUUID()}`;
	await login(request, apiUrl, staff!);
	const rootResponse = await request.post(`${apiUrl}/categories`, {
		data: { name: `${marker} родитель`, slug: `root-${crypto.randomUUID()}`, parent_id: null }
	});
	expect(rootResponse.status()).toBe(201);
	const root = await rootResponse.json();
	const childResponse = await request.post(`${apiUrl}/categories`, {
		data: { name: `${marker} потомок`, slug: `child-${crypto.randomUUID()}`, parent_id: root.id }
	});
	expect(childResponse.status()).toBe(201);
	const child = await childResponse.json();

	await registerUser(request, apiUrl);
	const adIds: number[] = [];
	for (let index = 0; index < 11; index += 1) {
		adIds.push(await createAd(request, apiUrl, child.id, `${marker} ${index + 1}`));
	}
	await authenticatePage(context, request);

	await page.goto(`/ads?search=${encodeURIComponent(marker)}&category=${root.id}&page=999`);
	await expect(page).toHaveURL(
		`/ads?search=${encodeURIComponent(marker)}&category=${root.id}&page=2`
	);
	await expect(page.locator('.ad-card')).toHaveCount(1);
	await expect(page.getByText('Найдено объявлений: 11')).toBeVisible();
	await page.getByRole('link', { name: 'Страница 1', exact: true }).click();
	await expect(page.locator('.ad-card')).toHaveCount(10);
	const lastCard = page.locator('.ad-card').last();
	await lastCard.getByRole('link').click();
	await page.getByRole('link', { name: 'Назад к объявлениям' }).click();
	await expect(lastCard).toBeInViewport({ ratio: 0.9 });
	await expect(lastCard.getByRole('link')).toBeFocused();
	await expect(page.getByText('Найдено объявлений: 11')).toBeVisible();
	await page.getByRole('link', { name: 'Страница 2', exact: true }).click();
	await expect(page.locator('.ad-card')).toHaveCount(1);
	const title = `${marker} 1`;
	await page.getByRole('link', { name: title, exact: true }).click();
	await expect(page).toHaveURL(
		`/ads/${adIds[0]}?search=${encodeURIComponent(marker)}&category=${root.id}&page=2`
	);
	await expect(page.getByRole('heading', { name: title, exact: true })).toBeVisible();
	await expect(page.getByRole('link', { name: 'Редактировать' })).toBeVisible();
	await page.getByRole('link', { name: 'Назад к объявлениям' }).click();
	await expect(page).toHaveURL(
		`/ads?search=${encodeURIComponent(marker)}&category=${root.id}&page=2`
	);
	await expect(page.locator('.ad-card')).toHaveCount(1);
});

for (const javaScriptEnabled of [true, false]) {
	test.describe(javaScriptEnabled ? 'enhanced detail delete' : 'native detail delete', () => {
		test.use({ javaScriptEnabled });

		test('владелец подтверждает удаление и возвращается к исходным search/category/page', async ({
			page,
			request,
			context
		}, info) => {
			const staff = info.config.metadata.staff as Credentials | undefined;
			test.skip(!staff, 'Нужен staff fixture в metadata и изолированной БД e2e.');
			const { apiUrl } = info.config.metadata;
			await login(request, apiUrl, staff!);
			const marker = `Удаление-${crypto.randomUUID()}`;
			const categoryResponse = await request.post(`${apiUrl}/categories`, {
				data: { name: marker, slug: `delete-${crypto.randomUUID()}` }
			});
			const category = await categoryResponse.json();
			await registerUser(request, apiUrl);
			const adId = await createAd(request, apiUrl, category.id, `${marker} target`);
			for (let index = 0; index < 11; index += 1) {
				await createAd(request, apiUrl, category.id, `${marker} ${index + 1}`);
			}
			await authenticatePage(context, request);
			const returnQuery = new URLSearchParams({
				search: marker,
				category: String(category.id),
				page: '2'
			}).toString();
			const detailUrl = `/ads/${adId}?${returnQuery}`;
			await page.goto(detailUrl);
			const deleteButton = page.getByRole('button', { name: 'Удалить объявление' });
			if (javaScriptEnabled) {
				await deleteButton.click();
				const confirmation = page.getByRole('dialog', { name: 'Удалить объявление?' });
				await expect(confirmation).toBeVisible();
				expect((await request.get(`${apiUrl}/ads/${adId}`)).status()).toBe(200);
				await confirmation.getByRole('button', { name: 'Отмена' }).click();
				await expect(confirmation).not.toBeVisible();
				await expect(page).toHaveURL(detailUrl);
				await deleteButton.click();
				await confirmation.getByRole('button', { name: 'Удалить', exact: true }).click();
			} else {
				await deleteButton.click();
			}
			await expect(page).toHaveURL(`/ads?${returnQuery}`);
			await expect(page.locator('.ad-card')).toHaveCount(1);
			expect((await request.get(`${apiUrl}/ads/${adId}`)).status()).toBe(404);
			const response = await page.goto(`/ads/${adId}`);
			expect(response?.status()).toBe(404);
		});
	});
}

test('модератор скрывает и снова публикует объявление через API-права', async ({
	page,
	request,
	context
}, info) => {
	const staff = info.config.metadata.staff as Credentials | undefined;
	test.skip(!staff, 'Нужен staff fixture в metadata и изолированной БД e2e.');
	const { apiUrl } = info.config.metadata;
	await login(request, apiUrl, staff!);
	const categoryResponse = await request.post(`${apiUrl}/categories`, {
		data: { name: `Модерация ${crypto.randomUUID()}`, slug: `moderation-${crypto.randomUUID()}` }
	});
	expect(categoryResponse.status()).toBe(201);
	const category = await categoryResponse.json();
	await registerUser(request, apiUrl);
	const adId = await createAd(request, apiUrl, category.id, `Модерация ${crypto.randomUUID()}`);
	await login(request, apiUrl, staff!);
	const staffSession = (await request.storageState()).cookies.find(
		(cookie) => cookie.name === 'session'
	);
	expect(staffSession).toBeDefined();
	await context.addCookies([staffSession!]);
	await page.goto(`/ads/${adId}`);
	await page.getByRole('button', { name: 'Скрыть объявление' }).click();
	await expect(page.getByRole('button', { name: 'Опубликовать снова' })).toBeVisible();
	await expect(page.getByText('Скрыто', { exact: true })).toBeVisible();

	await context.clearCookies();
	const hiddenResponse = await page.reload();
	expect(hiddenResponse?.status()).toBe(404);
	await context.addCookies([staffSession!]);
	await page.reload();
	await page.getByRole('button', { name: 'Опубликовать снова' }).click();
	await expect(page.getByRole('button', { name: 'Скрыть объявление' })).toBeVisible();
	await expect(page.getByText('Объявление снова опубликовано.')).toBeVisible();
});

test('главная и каталог сохраняют сетку на мобильных и широких экранах', async ({
	page,
	request
}, info) => {
	const { apiUrl } = info.config.metadata;
	await registerUser(request, apiUrl);
	const [category] = await (await request.get(`${apiUrl}/categories`)).json();
	await createAd(request, apiUrl, category.id, 'Котёнок ищет дом');
	const layouts = [
		// Ширина окна, число колонок на главной и в каталоге
		[320, 1, 1],
		[390, 2, 2],
		[768, 2, 2],
		[1024, 3, 3],
		[1440, 4, 3],
		[1920, 4, 3]
	];
	for (const path of ['/', '/ads']) {
		await page.goto(path);
		await page.evaluate(() => document.fonts.ready);
		for (const [width, home, catalog] of layouts) {
			await page.setViewportSize({ width, height: 900 });
			await expect(page.getByRole('searchbox')).toBeInViewport();
			expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(width);
			const columns = await page
				.locator('.ad-grid')
				.evaluate((grid) => getComputedStyle(grid).gridTemplateColumns.split(' ').length);
			expect(columns).toBe(path === '/' ? home : catalog);
		}
	}
});
