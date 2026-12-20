import { describe, expect, it } from 'vitest';
import {
	parseAdSubmission,
	priceMinorToRubles,
	priceRublesToMinor,
	validateImageFiles
} from './form';

describe('ad form money conversion', () => {
	it('converts rubles to minor units without floating point errors', () => {
		expect(priceRublesToMinor('1290.50')).toBe(129050);
		expect(priceRublesToMinor('99,90')).toBe(9990);
		expect(priceRublesToMinor('0.01')).toBe(1);
		expect(priceMinorToRubles(9990)).toBe('99.90');
	});

	it('rejects negative, ambiguous and unsafe prices', () => {
		expect(priceRublesToMinor('-1')).toBeUndefined();
		expect(priceRublesToMinor('1.234')).toBeUndefined();
		expect(priceRublesToMinor('1e3')).toBeUndefined();
		expect(priceRublesToMinor('99999999999999.99')).toBeUndefined();
	});
});

describe('ad form validation', () => {
	it('keeps submitted values and reports required fields', () => {
		const data = new FormData();
		data.set('title', '  Черновик  ');
		data.set('price', '12.345');
		const result = parseAdSubmission(data);
		expect(result.values.title).toBe('Черновик');
		expect(result.input).toBeUndefined();
		expect(result.errors).toMatchObject({
			description: 'Введите описание.',
			contacts: 'Укажите публичные контакты для связи.',
			price: 'Введите цену в рублях, например 1250 или 1250.50.',
			category_id: 'Выберите категорию.'
		});
	});

	it('validates image count, type, size and empty files', () => {
		const png = new File([new Uint8Array([1, 2, 3])], 'small.png', { type: 'image/png' });
		const text = new File(['not an image'], 'ad.txt', { type: 'text/plain' });
		const empty = new File([], 'empty.png', { type: 'image/png' });
		expect(validateImageFiles([png], 9)).toBeUndefined();
		expect(validateImageFiles([png, png], 9)).toContain('не более 10');
		expect(validateImageFiles([text])).toContain('JPEG, PNG и WebP');
		expect(validateImageFiles([empty])).toContain('пустое');
		const upload = new FormData();
		upload.set('images', empty);
		expect(parseAdSubmission(upload).images).toEqual([empty]);
		expect(
			validateImageFiles([
				new File([new Uint8Array(5 * 1024 * 1024 + 1)], 'large.png', { type: 'image/png' })
			])
		).toContain('5 МБ');
	});
});
