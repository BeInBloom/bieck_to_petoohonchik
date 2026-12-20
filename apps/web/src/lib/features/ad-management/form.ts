import type { Ad, AdInput } from '$lib/api/ads';

export const MAX_AD_IMAGES = 10;
export const MAX_AD_IMAGE_SIZE = 5 * 1024 * 1024;
export const ACCEPTED_AD_IMAGE_TYPES = ['image/jpeg', 'image/png', 'image/webp'];

export type AdFormValues = {
	title: string;
	description: string;
	contacts: string;
	price: string;
	category_id: string;
};

export type AdFormField = keyof AdFormValues | 'images';
export type AdFormErrors = Partial<Record<AdFormField, string>>;

export type AdFormResult = {
	values: AdFormValues;
	errors: AdFormErrors;
	message?: string;
	adId?: number;
	partial?: boolean;
	conflict?: boolean;
};

export type AdImageView = {
	id: number;
	src: string;
	name: string;
};

export const emptyAdFormValues: AdFormValues = {
	title: '',
	description: '',
	contacts: '',
	price: '',
	category_id: ''
};

export type ParsedAdSubmission = {
	values: AdFormValues;
	input?: AdInput;
	images: File[];
	originalImageIds: number[];
	imageOrder: number[];
	deletedImageIds: number[];
	errors: AdFormErrors;
};

export function adFormValues(ad: Ad): AdFormValues {
	return {
		title: ad.title,
		description: ad.description,
		contacts: ad.contacts,
		price: priceMinorToRubles(ad.price_minor),
		category_id: String(ad.category_id)
	};
}

export function priceMinorToRubles(priceMinor: number): string {
	const rubles = Math.floor(priceMinor / 100);
	const kopecks = String(priceMinor % 100).padStart(2, '0');
	return `${rubles}.${kopecks}`;
}

export function priceRublesToMinor(value: string): number | undefined {
	const normalized = value.trim().replace(',', '.');
	if (!/^(?:0|[1-9]\d{0,12})(?:\.\d{0,2})?$/.test(normalized)) return undefined;
	const [rubles, kopecks = ''] = normalized.split('.');
	const priceMinor = Number(rubles) * 100 + Number(kopecks.padEnd(2, '0'));
	return Number.isSafeInteger(priceMinor) ? priceMinor : undefined;
}

export function validateImageFiles(
	files: readonly File[],
	existingImageCount = 0
): string | undefined {
	if (files.length + existingImageCount > MAX_AD_IMAGES) {
		return `В объявлении может быть не более ${MAX_AD_IMAGES} изображений.`;
	}
	if (files.some((file) => file.size > MAX_AD_IMAGE_SIZE)) {
		return 'Каждое изображение должно быть не больше 5 МБ.';
	}
	if (files.some((file) => !ACCEPTED_AD_IMAGE_TYPES.includes(file.type))) {
		return 'Допустимы только изображения JPEG, PNG и WebP.';
	}
	if (files.some((file) => file.size === 0)) return 'Нельзя загрузить пустое изображение.';
	return undefined;
}

export function parseAdSubmission(form: FormData): ParsedAdSubmission {
	const values: AdFormValues = {
		title: stringValue(form, 'title').trim(),
		description: stringValue(form, 'description').trim(),
		contacts: stringValue(form, 'contacts').trim(),
		price: stringValue(form, 'price').trim(),
		category_id: stringValue(form, 'category_id')
	};
	const errors: AdFormErrors = {};
	if (!values.title) errors.title = 'Введите заголовок.';
	else if (values.title.length > 256) errors.title = 'Заголовок не должен превышать 256 символов.';
	if (!values.description) errors.description = 'Введите описание.';
	if (!values.contacts) errors.contacts = 'Укажите публичные контакты для связи.';

	const priceMinor = priceRublesToMinor(values.price);
	if (priceMinor === undefined) {
		errors.price = 'Введите цену в рублях, например 1250 или 1250.50.';
	}
	const categoryId = positiveInteger(values.category_id);
	if (categoryId === undefined) errors.category_id = 'Выберите категорию.';

	const images = form
		.getAll('images')
		.filter(
			(value): value is File => value instanceof File && (value.size > 0 || value.name !== '')
		);
	const originalImageIds = parseImageOrder(form.get('original_image_ids'));
	const imageOrder = parseImageOrder(form.get('image_order'));
	if (imageOrder === null || originalImageIds === null)
		errors.images = 'Не удалось определить порядок изображений.';
	const deletedImageIds = form
		.getAll('delete_image')
		.map((value) => (typeof value === 'string' ? positiveInteger(value) : undefined))
		.filter((value): value is number => value !== undefined);

	if (deletedImageIds.length !== form.getAll('delete_image').length) {
		errors.images = 'Не удалось определить удаляемые изображения.';
	}

	return {
		values,
		input:
			priceMinor === undefined || categoryId === undefined
				? undefined
				: {
						title: values.title,
						description: values.description,
						contacts: values.contacts,
						price_minor: priceMinor,
						category_id: categoryId
					},
		images,
		originalImageIds: originalImageIds ?? [],
		imageOrder: imageOrder ?? originalImageIds ?? [],
		deletedImageIds,
		errors
	};
}

function parseImageOrder(value: FormDataEntryValue | null): number[] | undefined | null {
	if (typeof value !== 'string' || !value) return undefined;
	try {
		const parsed: unknown = JSON.parse(value);
		if (!Array.isArray(parsed)) return null;
		const ids = parsed.map((id) =>
			typeof id === 'number' ? positiveInteger(String(id)) : undefined
		);
		if (ids.some((id) => id === undefined)) return null;
		return ids as number[];
	} catch {
		return null;
	}
}

function stringValue(form: FormData, name: string): string {
	const value = form.get(name);
	return typeof value === 'string' ? value : '';
}

function positiveInteger(value: string): number | undefined {
	if (!/^[1-9]\d*$/.test(value)) return undefined;
	const parsed = Number(value);
	return Number.isSafeInteger(parsed) ? parsed : undefined;
}
