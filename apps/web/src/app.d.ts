// See https://svelte.dev/docs/kit/types#app.d.ts

import type { CurrentUser } from '$lib/api/auth';

// for information about these interfaces
declare global {
	namespace App {
		// interface Error {}
		interface Locals {
			user: CurrentUser | null;
			authUnavailable: boolean;
		}
		// interface PageData {}
		// interface PageState {}
		// interface Platform {}
	}
}

export {};
