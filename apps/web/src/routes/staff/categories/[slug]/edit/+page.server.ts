import { error, fail, redirect, type Actions } from '@sveltejs/kit';

import type { Category } from '$lib/api/categories';
import { readCategoryInput } from '$lib/features/staff/categories';
import {
	categoryFormError,
	requireStaff,
	staffApi,
	staffLoadError
} from '$lib/features/staff/server';
import type { PageServerLoad } from './$types';

export const load: PageServerLoad = async (event) => {
	requireStaff(event);
	let category: Category | null = null;
	let categories: Category[] = [];
	let loadError: string | null = null;
	try {
		const api = staffApi(event);
		[category, categories] = await Promise.all([
			api.categories.get(event.params.slug),
			api.categories.list()
		]);
	} catch (cause) {
		loadError = staffLoadError(cause, event, 'Категория не найдена.');
	}
	return { category, categories, loadError, slug: event.params.slug };
};

export const actions = {
	default: async (event) => {
		requireStaff(event);
		const result = readCategoryInput(await event.request.formData());
		if (result.fieldErrors) return fail(400, result);
		const originalSlug = event.params.slug;
		if (!originalSlug) error(404, 'Категория не найдена.');
		try {
			await staffApi(event).categories.update(originalSlug, result.input);
		} catch (cause) {
			return categoryFormError(cause, result.values, event);
		}
		redirect(303, `/staff/categories?updated=${encodeURIComponent(result.input.slug)}`);
	}
} satisfies Actions;
