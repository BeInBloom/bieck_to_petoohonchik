const localOrigin = 'http://litestar.local';

export function safeNextPath(value: string | null | undefined): string {
	if (!value || !value.startsWith('/') || value.startsWith('//') || value.includes('\\')) {
		return '/';
	}

	try {
		const url = new URL(value, localOrigin);
		if (url.origin !== localOrigin || url.pathname.startsWith('//')) return '/';
		return `${url.pathname}${url.search}${url.hash}`;
	} catch {
		return '/';
	}
}

export function loginPath(next: string): string {
	return `/login?next=${encodeURIComponent(safeNextPath(next))}`;
}
