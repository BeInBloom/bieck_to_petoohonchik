import {
	expect,
	test,
	type APIRequestContext,
	type BrowserContext,
	type Page
} from '@playwright/test';

type Credentials = { email: string; password: string; display_name: string };
type Category = { id: number; name: string; slug: string; parent_id: number | null };

function staffCredentials(): Credentials {
	return test.info().config.metadata.staff as Credentials;
}

async function login(
	request: APIRequestContext,
	apiUrl: string,
	credentials: Pick<Credentials, 'email' | 'password'>
) {
	const response = await request.post(`${apiUrl}/auth/login`, { data: credentials });
	expect(response.status()).toBe(200);
}

async function loginStaff(page: Page, staff: Credentials) {
	await page.goto('/login');
	await page.getByLabel('Email', { exact: true }).fill(staff.email);
	await page.getByLabel('Пароль', { exact: true }).fill(staff.password);
	await page.getByRole('button', { name: 'Войти', exact: true }).click();
	await expect(page).toHaveURL('/');
	await expect(page.locator('.app-header').getByText(staff.display_name)).toBeVisible();
}

async function registerUser(request: APIRequestContext, apiUrl: string): Promise<Credentials> {
	const credentials = {
		email: `staff-test-${crypto.randomUUID()}@example.com`,
		password: 'staff-test-user-password',
		display_name: `Пользователь ${crypto.randomUUID()}`
	};
	const response = await request.post(`${apiUrl}/auth/register`, { data: credentials });
	expect(response.status()).toBe(201);
	return credentials;
}

async function authenticatePage(context: BrowserContext, request: APIRequestContext) {
	const session = (await request.storageState()).cookies.find(
		(cookie) => cookie.name === 'session'
	);
	expect(session).toBeDefined();
	await context.addCookies([session!]);
	return session!;
}

async function seededCategory(request: APIRequestContext, apiUrl: string): Promise<Category> {
	const response = await request.get(`${apiUrl}/categories`);
	expect(response.status()).toBe(200);
	const categories: Category[] = await response.json();
	const category = categories.find((item) => item.slug === 'e2e-child');
	expect(category, 'The isolated e2e API should seed a parent/child category pair').toBeDefined();
	expect(category?.parent_id).not.toBeNull();
	return category!;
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
			description: `Описание ${title}`,
			contacts: `Контакты ${title}`,
			price_minor: 10_000,
			category_id: categoryId
		}
	});
	expect(response.status()).toBe(201);
	return (await response.json()).id;
}

test('staff создаёт, редактирует и удаляет дочернюю категорию через UI', async ({ page }, info) => {
	const { apiUrl } = info.config.metadata;
	await loginStaff(page, staffCredentials());
	const parentResponse = await page.request.get(`${apiUrl}/categories/e2e-parent`);
	expect(parentResponse.status()).toBe(200);
	const parent: Category = await parentResponse.json();
	const marker = crypto.randomUUID();
	const name = `E2E категория ${marker}`;
	const slug = 'new';
	const updatedName = `${name} обновлённая`;
	const updatedSlug = `${slug}-updated`;

	await page.goto('/staff/categories/new');
	await page.getByLabel('Название', { exact: true }).fill(name);
	await page.getByLabel('Slug', { exact: true }).fill(slug);
	await page.getByLabel('Родительская категория').selectOption(String(parent.id));
	await page.getByRole('button', { name: 'Создать категорию', exact: true }).click();
	await expect(page).toHaveURL(`/staff/categories?created=${encodeURIComponent(slug)}`);
	await expect(page.getByRole('status')).toHaveText('Категория создана.');
	let row = page.locator('.category-list__item').filter({ hasText: name });
	await expect(row.getByText('Подкатегория', { exact: true })).toBeVisible();

	await row.getByRole('link', { name: `Редактировать ${name}`, exact: true }).click();
	await expect(page).toHaveURL('/staff/categories/new/edit');
	await page.getByLabel('Название', { exact: true }).fill(updatedName);
	await page.getByLabel('Slug', { exact: true }).fill(updatedSlug);
	await page.getByRole('button', { name: 'Сохранить категорию', exact: true }).click();
	await expect(page).toHaveURL(`/staff/categories?updated=${encodeURIComponent(updatedSlug)}`);
	await expect(page.getByRole('status')).toHaveText('Изменения сохранены.');
	row = page.locator('.category-list__item').filter({ hasText: updatedName });
	await expect(row.getByText(`/${updatedSlug}`, { exact: true })).toBeVisible();
	expect((await page.request.get(`${apiUrl}/categories/${updatedSlug}`)).status()).toBe(200);
	expect((await page.request.get(`${apiUrl}/categories/${slug}`)).status()).toBe(404);

	await row.locator('summary').click();
	await row.getByRole('button', { name: 'Подтвердить удаление', exact: true }).click();
	await expect(page.getByRole('status')).toHaveText('Категория удалена.');
	await expect(page.locator('.category-list__item').filter({ hasText: updatedName })).toHaveCount(
		0
	);
	expect((await page.request.get(`${apiUrl}/categories/${updatedSlug}`)).status()).toBe(404);
});

test('staff скрывает и возвращает комментарий, изменяя публичную видимость', async ({
	page,
	request,
	context
}, info) => {
	const { apiUrl } = info.config.metadata;
	await registerUser(request, apiUrl);
	const category = await seededCategory(request, apiUrl);
	const adId = await createAd(
		request,
		apiUrl,
		category.id,
		`Модерация комментария ${crypto.randomUUID()}`
	);
	const content = `Комментарий для модерации ${crypto.randomUUID()}`;
	const created = await request.post(`${apiUrl}/ads/${adId}/comments`, { data: { content } });
	expect(created.status()).toBe(201);
	await login(request, apiUrl, staffCredentials());
	await authenticatePage(context, request);

	await page.goto('/staff/comments');
	const card = page.locator('.comment-card').filter({ hasText: content });
	await expect(card.getByText(content, { exact: true })).toBeVisible();
	await expect(card.getByText('Опубликован', { exact: true })).toBeVisible();
	await card.getByRole('button', { name: 'Скрыть комментарий', exact: true }).click();
	await expect(page.getByRole('status').filter({ hasText: 'Комментарий скрыт.' })).toBeVisible();
	await expect(card.getByText('Скрыт', { exact: true })).toBeVisible();
	let visibleComments = await (await request.get(`${apiUrl}/ads/${adId}/comments`)).json();
	expect(visibleComments.some((comment: { content: string }) => comment.content === content)).toBe(
		false
	);

	await card.getByRole('button', { name: 'Вернуть комментарий', exact: true }).click();
	await expect(
		page.getByRole('status').filter({ hasText: 'Комментарий снова опубликован.' })
	).toBeVisible();
	await expect(card.getByText('Опубликован', { exact: true })).toBeVisible();
	visibleComments = await (await request.get(`${apiUrl}/ads/${adId}/comments`)).json();
	expect(visibleComments.some((comment: { content: string }) => comment.content === content)).toBe(
		true
	);
});

test('guest получает 401 и login redirect, а обычный пользователь — 403', async ({
	page,
	request,
	context
}, info) => {
	const { apiUrl } = info.config.metadata;
	const category = {
		name: `Запрещённая категория ${crypto.randomUUID()}`,
		slug: `forbidden-${crypto.randomUUID()}`,
		parent_id: null
	};
	expect((await request.get(`${apiUrl}/staff/comments`)).status()).toBe(401);
	expect((await request.post(`${apiUrl}/categories`, { data: category })).status()).toBe(401);
	await page.goto('/staff/categories');
	await expect(page).toHaveURL('/login?next=%2Fstaff%2Fcategories');

	await registerUser(request, apiUrl);
	expect((await request.get(`${apiUrl}/staff/comments`)).status()).toBe(403);
	expect((await request.post(`${apiUrl}/categories`, { data: category })).status()).toBe(403);
	await authenticatePage(context, request);
	const response = await page.goto('/staff');
	expect(response?.status()).toBe(403);
	await expect(page.getByText('Недостаточно прав для доступа к служебному разделу.')).toBeVisible();
});

test('только staff скрывает и снова публикует объявление', async ({
	page,
	request,
	context
}, info) => {
	const { apiUrl } = info.config.metadata;
	expect((await request.post(`${apiUrl}/ads/1/hide`)).status()).toBe(401);
	await registerUser(request, apiUrl);
	const category = await seededCategory(request, apiUrl);
	const adId = await createAd(
		request,
		apiUrl,
		category.id,
		`Модерация объявления ${crypto.randomUUID()}`
	);
	expect((await request.post(`${apiUrl}/ads/${adId}/hide`)).status()).toBe(403);

	await login(request, apiUrl, staffCredentials());
	const staffSession = await authenticatePage(context, request);
	const comment = 'Видимый комментарий до скрытия';
	expect(
		(await request.post(`${apiUrl}/ads/${adId}/comments`, { data: { content: comment } })).status()
	).toBe(201);
	await page.goto(`/ads/${adId}`);
	await page.getByRole('button', { name: 'Скрыть объявление', exact: true }).click();
	await expect(page.getByRole('button', { name: 'Опубликовать снова', exact: true })).toBeVisible();
	await expect(page.getByText('Скрыто', { exact: true })).toBeVisible();
	await expect(page.getByText(comment)).toBeVisible();
	await expect(page.getByText(/Пока объявление скрыто/)).toBeVisible();
	await expect(page.getByRole('heading', { name: 'Новый комментарий' })).toHaveCount(0);

	await context.clearCookies();
	const hiddenResponse = await page.reload();
	expect(hiddenResponse?.status()).toBe(404);
	await context.addCookies([staffSession]);
	await page.reload();
	await page.getByRole('button', { name: 'Опубликовать снова', exact: true }).click();
	await expect(page.getByRole('button', { name: 'Скрыть объявление', exact: true })).toBeVisible();
	await expect(page.getByText('Объявление снова опубликовано.', { exact: true })).toBeVisible();
	await expect(page.getByRole('heading', { name: 'Новый комментарий' })).toBeVisible();
	await context.clearCookies();
	expect((await page.reload())?.status()).toBe(200);
});
