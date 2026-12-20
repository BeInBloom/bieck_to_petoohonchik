import { fail, redirect, type Actions } from '@sveltejs/kit';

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
	let categories: Category[] = [];
	let loadError: string | null = null;
	try {
		categories = await staffApi(event).categories.list();
	} catch (cause) {
		loadError = staffLoadError(cause, event);
	}
	return { categories, loadError };
};

export const actions = {
	default: async (event) => {
		requireStaff(event);
		const result = readCategoryInput(await event.request.formData());
		if (result.fieldErrors) return fail(400, result);
		try {
			await staffApi(event).categories.create(result.input);
		} catch (cause) {
			return categoryFormError(cause, result.values, event);
		}
		redirect(303, `/staff/categories?created=${encodeURIComponent(result.input.slug)}`);
	}
} satisfies Actions;
