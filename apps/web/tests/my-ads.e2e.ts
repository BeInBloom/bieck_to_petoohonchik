import { expect, test, type APIRequestContext } from '@playwright/test';

const redPng = Buffer.from(
	'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR4nGP4z8AAAAMBAQDJ/pLvAAAAAElFTkSuQmCC',
	'base64'
);
const bluePng = Buffer.from(
	'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR4nGNgYPgPAAEDAQAIicLsAAAAAElFTkSuQmCC',
	'base64'
);
const greenPng = Buffer.from(
	'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR4nGNgaGAAAAEEAIFw9selAAAAAElFTkSuQmCC',
	'base64'
);

async function registerUser(request: APIRequestContext, apiUrl: string) {
	const credentials = {
		email: `owner-${crypto.randomUUID()}@example.com`,
		password: 'private-password',
		display_name: 'Владелец объявления'
	};
	const response = await request.post(`${apiUrl}/auth/register`, { data: credentials });
	expect(response.status()).toBe(201);
	return credentials;
}

async function login(page: import('@playwright/test').Page, email: string, password: string) {
	await page.goto('/login');
	await page.getByLabel('Email', { exact: true }).fill(email);
	await page.getByLabel('Пароль', { exact: true }).fill(password);
	await page.getByRole('button', { name: 'Войти', exact: true }).click();
	await expect(page.locator('.app-header').getByRole('button', { name: 'Выйти' })).toBeVisible();
}

test('owner creates, edits images and soft-deletes an ad', async ({ page, request }, info) => {
	const { apiUrl } = info.config.metadata;
	const user = await registerUser(request, apiUrl);
	const title = `Уютная будка ${crypto.randomUUID()}`;
	const updatedTitle = `${title}, обновлённая`;
	const contacts = `owner-${crypto.randomUUID()}@example.com, +7 900 000-00-00`;
	const categoriesResponse = await request.get(`${apiUrl}/categories`);
	expect(categoriesResponse.status()).toBe(200);
	const categories = await categoriesResponse.json();
	expect(
		categories.length,
		'The isolated e2e API needs at least one seeded category'
	).toBeGreaterThan(0);
	await login(page, user.email, user.password);

	await page.goto('/account');
	await expect(page.getByRole('heading', { name: user.display_name })).toBeVisible();
	await expect(page.locator('main').getByRole('link', { name: /Мои объявления/ })).toBeVisible();
	await expect(page.locator('main').getByRole('link', { name: /Смена пароля/ })).toBeVisible();

	await page.goto('/ads/new');
	await page.getByLabel('Заголовок').fill(title);
	await page.getByLabel('Описание').fill('Тёплая будка для небольшой собаки.');
	await page.getByLabel('Публичные контакты').fill(contacts);
	await page.getByLabel('Цена, ₽').fill('1290.50');
	await page.getByLabel('Категория').selectOption(String(categories[0].id));
	await page.getByLabel('Добавить изображения').setInputFiles([
		{ name: 'red.png', mimeType: 'image/png', buffer: redPng },
		{ name: 'blue.png', mimeType: 'image/png', buffer: bluePng },
		{ name: 'green.png', mimeType: 'image/png', buffer: greenPng }
	]);
	await expect(page.getByRole('img', { name: 'red.png' })).toBeVisible();
	await page.getByRole('button', { name: 'Создать объявление' }).click();
	await expect(page).toHaveURL('/my/ads?created=1');
	await expect(page.getByRole('status').filter({ hasText: 'Объявление создано.' })).toBeVisible();

	const ownResponse = await page.request.get(`${apiUrl}/ads/mine?limit=100`);
	expect(ownResponse.status()).toBe(200);
	const ownAds = await ownResponse.json();
	const created = ownAds.items.find((ad: { title: string }) => ad.title === title);
	expect(created).toMatchObject({
		price_minor: 129050,
		contacts,
		category_id: categories[0].id
	});
	expect(created.images).toHaveLength(3);
	const staleTab = await page.context().newPage();
	await staleTab.goto(`/ads/${created.id}/edit`);
	await staleTab.getByLabel('Заголовок').fill('Изменения во второй вкладке');
	const originalMainImage = created.images[0].id;
	const originalThirdImage = created.images[2].id;

	await page.goto(`/ads/${created.id}/edit`);
	await expect(page.getByLabel('Заголовок')).toHaveValue(title);
	await page.getByLabel('Заголовок').fill(updatedTitle);
	await page.getByLabel('Цена, ₽').fill('99.90');
	await page.getByLabel('Добавить изображения').setInputFiles({
		name: 'replacement.png',
		mimeType: 'image/png',
		buffer: greenPng
	});
	await page.getByRole('checkbox', { name: 'Удалить' }).first().check();
	await page.getByRole('button', { name: 'Сделать основным' }).last().click();
	await page.getByRole('button', { name: 'Сохранить изменения' }).click();
	await expect(page).toHaveURL('/my/ads?updated=1');
	await expect(page.getByRole('status').filter({ hasText: 'Изменения сохранены.' })).toBeVisible();

	await staleTab.getByRole('button', { name: 'Сохранить изменения' }).click();
	await expect(staleTab.getByText(/Галерея изменилась/)).toBeVisible();
	await expect(staleTab.getByLabel('Заголовок')).toHaveValue('Изменения во второй вкладке');
	await staleTab.getByRole('link', { name: 'Загрузить актуальную версию объявления' }).click();
	await expect(staleTab.getByLabel('Заголовок')).toHaveValue(updatedTitle);
	await staleTab.close();
	const updatedResponse = await page.request.get(`${apiUrl}/ads/${created.id}`);
	expect(updatedResponse.status()).toBe(200);
	const updated = await updatedResponse.json();
	expect(updated).toMatchObject({ title: updatedTitle, price_minor: 9990 });
	expect(updated.images).toHaveLength(3);
	expect(updated.images.map((image: { id: number }) => image.id)).not.toContain(originalMainImage);
	expect(updated.images[0].id).toBe(originalThirdImage);
	const imageResponse = await page.request.get(
		`${apiUrl}/ads/${created.id}/images/${updated.images[0].id}/content`
	);
	expect(imageResponse.status()).toBe(200);
	expect(imageResponse.headers()['content-type']).toContain('image/png');

	const card = page.locator('.ad-card').filter({ hasText: updated.title });
	await card.getByRole('button', { name: 'Удалить' }).click();
	const confirmation = page.getByRole('dialog', { name: 'Удалить объявление?' });
	await expect(confirmation).toBeVisible();
	await confirmation.getByRole('button', { name: 'Удалить' }).click();
	await expect(page).toHaveURL('/my/ads?deleted=1');
	await expect(page.getByRole('status').filter({ hasText: 'Объявление удалено.' })).toBeVisible();
	await expect(page.getByText(updated.title)).toHaveCount(0);
	const deleted = await page.request.get(`${apiUrl}/ads/${created.id}`);
	expect(deleted.status()).toBe(404);
});

test.describe('native ad image editing', () => {
	test.use({ javaScriptEnabled: false });

	test('keeps every existing image when saving without JavaScript', async ({
		page,
		request
	}, info) => {
		const { apiUrl } = info.config.metadata;
		const user = await registerUser(request, apiUrl);
		const categoriesResponse = await request.get(`${apiUrl}/categories`);
		expect(categoriesResponse.status()).toBe(200);
		const categories = await categoriesResponse.json();
		expect(categories.length).toBeGreaterThan(0);
		await login(page, user.email, user.password);

		const title = `Native edit ${crypto.randomUUID()}`;
		const createdResponse = await page.request.post(`${apiUrl}/ads`, {
			data: {
				title,
				description: 'Проверка сохранения существующих изображений без JavaScript.',
				contacts: 'native-edit@example.com',
				price_minor: 100_000,
				category_id: categories[0].id
			}
		});
		expect(createdResponse.status()).toBe(201);
		const created = await createdResponse.json();
		let imageIds: number[] = [];
		for (const file of [
			{ name: 'first.png', mimeType: 'image/png', buffer: redPng },
			{ name: 'second.png', mimeType: 'image/png', buffer: bluePng }
		]) {
			const uploadResponse = await page.request.post(`${apiUrl}/ads/${created.id}/images`, {
				multipart: { data: file }
			});
			expect(uploadResponse.status()).toBe(200);
			const uploaded = await uploadResponse.json();
			imageIds = uploaded.images.map((image: { id: number }) => image.id);
		}
		expect(imageIds).toHaveLength(2);

		await page.goto(`/ads/${created.id}/edit`);
		await expect(page.getByRole('img', { name: 'first.png' })).toBeVisible();
		await expect(page.locator('.ad-form__image-list')).toContainText('first.png');
		await expect(page.locator('.ad-form__image-list')).toContainText('second.png');
		await expect(page.locator('input[name="image_order"]')).toHaveValue(JSON.stringify(imageIds));
		const deleteCheckboxes = page.getByRole('checkbox', { name: 'Удалить' });
		await expect(deleteCheckboxes).toHaveCount(2);
		for (let index = 0; index < 2; index += 1) {
			await expect(deleteCheckboxes.nth(index)).not.toBeChecked();
		}

		const updatedTitle = `${title} updated`;
		await page.getByLabel('Заголовок').fill(updatedTitle);
		await page.getByRole('button', { name: 'Сохранить изменения' }).click();
		await expect(page).toHaveURL('/my/ads?updated=1');
		const updatedResponse = await page.request.get(`${apiUrl}/ads/${created.id}`);
		expect(updatedResponse.status()).toBe(200);
		const updated = await updatedResponse.json();
		expect(updated.title).toBe(updatedTitle);
		expect(updated.images.map((image: { id: number }) => image.id)).toEqual(imageIds);
	});
});

test('guests are redirected from account and ad management', async ({ page }) => {
	for (const path of ['/account', '/my/ads', '/ads/new', '/ads/1/edit']) {
		await page.goto(path);
		await expect(page).toHaveURL(`/login?next=${encodeURIComponent(path)}`);
	}
});

test('retrying a corrupt upload saves the original ad exactly once', async ({
	page,
	request
}, info) => {
	const { apiUrl } = info.config.metadata;
	const user = await registerUser(request, apiUrl);
	await login(page, user.email, user.password);
	const [category] = await (await request.get(`${apiUrl}/categories`)).json();
	await page.goto('/ads/new');
	await page.getByLabel('Заголовок').fill('Повторная загрузка');
	await page.getByLabel('Описание').fill('Объявление с изображением');
	await page.getByLabel('Публичные контакты').fill(user.email);
	await page.getByLabel('Цена, ₽').fill('10');
	await page.getByLabel('Категория').selectOption(String(category.id));
	const upload = page.getByLabel('Добавить изображения');
	await upload.setInputFiles({
		name: 'invalid.png',
		mimeType: 'image/png',
		buffer: Buffer.from('bad')
	});
	await page.getByRole('button', { name: 'Создать объявление' }).click();
	await expect(page.getByText(/Объявление создано, но изображения не загружены/)).toBeVisible();
	const adId = await page.locator('input[name=ad_id]').inputValue();
	await upload.setInputFiles({ name: 'valid.png', mimeType: 'image/png', buffer: redPng });
	await page.getByRole('button', { name: 'Сохранить', exact: true }).click();
	await expect(page).toHaveURL('/my/ads?created=1');
	const own = await (await page.request.get(`${apiUrl}/ads/mine`)).json();
	expect(own.total).toBe(1);
	expect(own.items[0]).toMatchObject({
		id: Number(adId),
		images: [{ original_filename: 'valid.png' }]
	});
});
