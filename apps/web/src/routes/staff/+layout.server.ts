import type { LayoutServerLoad } from './$types';
import { requireStaff } from '$lib/features/staff/server';

export const load: LayoutServerLoad = (event) => {
	requireStaff(event);
	return { user: event.locals.user };
};
