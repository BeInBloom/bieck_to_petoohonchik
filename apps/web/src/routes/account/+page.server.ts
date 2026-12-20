import { requireAdUser } from '$lib/features/ad-management/server';
import type { PageServerLoad } from './$types';

export const load: PageServerLoad = ({ locals, url }) => ({
	user: requireAdUser(locals, url)
});
