import type { Handle } from '@sveltejs/kit';
import { restoreSession } from '$lib/server/auth';

export const handle: Handle = async ({ event, resolve }) => {
	const session = await restoreSession(event.cookies, event.url);
	event.locals.user = session.user;
	event.locals.authUnavailable = session.authUnavailable;
	return resolve(event);
};
