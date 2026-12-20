import { fail, type Actions } from '@sveltejs/kit';

import type { Category } from '$lib/api/categories';
import type { CategoryDeleteResult } from '$lib/features/staff/categories';
import {
	categoryDeleteError,
	requireStaff,
	staffApi,
	staffLoadError
} from '$lib/features/staff/server';
import type { PageServerLoad } from './$types';

export const load: PageServerLoad = async (event) => {
	requireStaff(event);
	let categories: Category[] = [];
	let loadError: string | null = null;
	try {
		categories = await staffApi(event).categories.list();
	} catch (cause) {
		loadError = staffLoadError(cause, event);
	}

	const created = event.url.searchParams.get('created');
	const updated = event.url.searchParams.get('updated');
	return {
		categories,
		loadError,
		successMessage: created ? 'Категория создана.' : updated ? 'Изменения сохранены.' : null
	};
};

export const actions = {
	delete: async (event) => {
		requireStaff(event);
		const form = await event.request.formData();
		const value = form.get('slug');
		const slug = typeof value === 'string' ? value.trim() : '';
		if (!slug) {
			return fail(400, {
				slug: '',
				message: 'Не удалось определить категорию для удаления.',
				deleted: false
			} satisfies CategoryDeleteResult);
		}
		try {
			await staffApi(event).categories.delete(slug);
		} catch (cause) {
			return categoryDeleteError(cause, slug, event);
		}
		return { slug, message: 'Категория удалена.', deleted: true } satisfies CategoryDeleteResult;
	}
} satisfies Actions;
