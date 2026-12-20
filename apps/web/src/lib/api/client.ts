type Method = 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE';

type QueryPrimitive = string | number | boolean;
export type QueryValue = QueryPrimitive | null | undefined | readonly QueryPrimitive[];
export type QueryParams = Record<string, QueryValue>;

export type ApiClientOptions = {
	baseUrl?: string;
	fetch?: typeof fetch;
	headers?: HeadersInit;
};

export type RequestOptions = {
	method?: Method;
	headers?: HeadersInit;
	body?: unknown;
	query?: QueryParams;
	signal?: AbortSignal;
};

export type ApiResponse<T> = {
	data: T;
	response: Response;
};

export type ApiErrorKind =
	| 'bad_request'
	| 'unauthorized'
	| 'forbidden'
	| 'not_found'
	| 'conflict'
	| 'validation'
	| 'server'
	| 'network'
	| 'http';

export class ApiError extends Error {
	readonly status: number;
	readonly payload: unknown;
	readonly kind: ApiErrorKind;
	readonly fieldErrors: Readonly<Record<string, readonly string[]>>;
	readonly globalErrors: readonly string[];

	constructor(message: string, status: number, payload: unknown, kind = errorKind(status)) {
		super(message);
		this.name = 'ApiError';
		this.status = status;
		this.payload = payload;
		this.kind = kind;

		const errors = readErrors(payload);
		this.fieldErrors = errors.fieldErrors;
		this.globalErrors = errors.globalErrors;
	}
}

export class ApiNetworkError extends ApiError {
	override readonly cause: unknown;

	constructor(cause: unknown) {
		super('API network request failed', 0, undefined, 'network');
		this.name = 'ApiNetworkError';
		this.cause = cause;
	}
}

export class ApiClient {
	readonly #baseUrl: string;
	readonly #fetch: typeof fetch;
	readonly #headers: Headers;

	constructor(options: ApiClientOptions = {}) {
		this.#baseUrl = (options.baseUrl ?? '/api').replace(/\/+$/, '');
		const fetcher = options.fetch ?? fetch;
		this.#fetch = (input, init) => fetcher(input, init);
		this.#headers = new Headers(options.headers);
		this.#headers.set('accept', 'application/json');
	}

	public url(path: string, query?: QueryParams): string {
		const normalizedPath = path.startsWith('/') ? path : `/${path}`;
		const search = serializeQuery(query);
		return `${this.#baseUrl}${normalizedPath}${search ? `?${search}` : ''}`;
	}

	public async request<T>(path: string, options: RequestOptions = {}): Promise<T> {
		const result = await this.requestWithResponse<T>(path, options);
		return result.data;
	}

	public async requestWithResponse<T>(
		path: string,
		options: RequestOptions = {}
	): Promise<ApiResponse<T>> {
		let response: Response;
		let payload: unknown;
		try {
			response = await this.#fetch(this.url(path, options.query), this.createRequest(options));
			payload = await readPayload(response);
		} catch (error) {
			throw new ApiNetworkError(error);
		}

		if (!response.ok) {
			const errors = readErrors(payload);
			const message =
				errors.globalErrors[0] ?? Object.values(errors.fieldErrors)[0]?.[0] ?? 'API request failed';
			throw new ApiError(message, response.status, payload);
		}
		return { data: payload as T, response };
	}

	public get<T>(path: string, options: Omit<RequestOptions, 'method' | 'body'> = {}): Promise<T> {
		return this.request<T>(path, { ...options, method: 'GET' });
	}

	public post<T>(
		path: string,
		body?: unknown,
		options: Omit<RequestOptions, 'method' | 'body'> = {}
	): Promise<T> {
		return this.request<T>(path, { ...options, method: 'POST', body });
	}

	public put<T>(
		path: string,
		body?: unknown,
		options: Omit<RequestOptions, 'method' | 'body'> = {}
	): Promise<T> {
		return this.request<T>(path, { ...options, method: 'PUT', body });
	}

	public patch<T>(
		path: string,
		body?: unknown,
		options: Omit<RequestOptions, 'method' | 'body'> = {}
	): Promise<T> {
		return this.request<T>(path, { ...options, method: 'PATCH', body });
	}

	public delete<T>(
		path: string,
		options: Omit<RequestOptions, 'method' | 'body'> = {}
	): Promise<T> {
		return this.request<T>(path, { ...options, method: 'DELETE' });
	}

	private createRequest(options: RequestOptions): RequestInit {
		const headers = new Headers(this.#headers);
		new Headers(options.headers).forEach((value, key) => headers.set(key, value));

		let body: BodyInit | undefined;
		if (options.body !== undefined) {
			if (isRawBody(options.body)) {
				body = options.body;
				if (isFormData(options.body)) headers.delete('content-type');
			} else {
				headers.set('content-type', 'application/json');
				body = JSON.stringify(options.body);
			}
		}

		return {
			method: options.method ?? 'GET',
			headers,
			credentials: 'include',
			redirect: 'error',
			body,
			signal: options.signal
		};
	}
}

export function serializeQuery(query: QueryParams = {}): string {
	const params = new URLSearchParams();
	for (const [key, value] of Object.entries(query)) {
		if (value === undefined || value === null) continue;
		if (Array.isArray(value)) {
			for (const item of value) params.append(key, String(item));
		} else {
			params.append(key, String(value));
		}
	}
	return params.toString();
}

function errorKind(status: number): ApiErrorKind {
	if (status === 400) return 'bad_request';
	if (status === 401) return 'unauthorized';
	if (status === 403) return 'forbidden';
	if (status === 404) return 'not_found';
	if (status === 409) return 'conflict';
	if (status === 422) return 'validation';
	if (status >= 500) return 'server';
	return 'http';
}

async function readPayload(response: Response): Promise<unknown> {
	if (response.status === 204 || response.status === 205) return undefined;
	const text = await response.text();
	if (!text) return undefined;

	const contentType = response.headers.get('content-type') ?? '';
	if (!contentType.includes('application/json')) return text;
	try {
		return JSON.parse(text) as unknown;
	} catch {
		return text;
	}
}

function isFormData(body: unknown): body is FormData {
	return typeof FormData !== 'undefined' && body instanceof FormData;
}

function isRawBody(body: unknown): body is BodyInit {
	return (
		isFormData(body) ||
		(typeof Blob !== 'undefined' && body instanceof Blob) ||
		body instanceof URLSearchParams ||
		body instanceof ArrayBuffer ||
		ArrayBuffer.isView(body)
	);
}

function readErrors(payload: unknown): {
	fieldErrors: Record<string, readonly string[]>;
	globalErrors: string[];
} {
	const fieldErrors: Record<string, string[]> = {};
	const globalErrors: string[] = [];
	if (typeof payload === 'string') {
		if (payload) globalErrors.push(payload);
		return { fieldErrors, globalErrors };
	}
	if (!isRecord(payload)) return { fieldErrors, globalErrors };

	if (typeof payload.detail === 'string' && payload.detail) globalErrors.push(payload.detail);
	readExtraErrors(payload.extra, fieldErrors, globalErrors);
	return { fieldErrors, globalErrors };
}

function readExtraErrors(
	extra: unknown,
	fieldErrors: Record<string, string[]>,
	globalErrors: string[]
): void {
	if (Array.isArray(extra)) {
		for (const item of extra) readErrorEntry(item, fieldErrors, globalErrors);
		return;
	}
	if (!isRecord(extra)) return;

	if ('key' in extra || 'field' in extra || 'loc' in extra) {
		readErrorEntry(extra, fieldErrors, globalErrors);
		return;
	}
	for (const [field, value] of Object.entries(extra)) {
		for (const message of errorMessages(value)) addFieldError(fieldErrors, field, message);
	}
}

function readErrorEntry(
	entry: unknown,
	fieldErrors: Record<string, string[]>,
	globalErrors: string[]
): void {
	if (typeof entry === 'string') {
		if (entry) globalErrors.push(entry);
		return;
	}
	if (!isRecord(entry)) return;

	const messages = errorMessages(entry.message ?? entry.msg);
	const field = errorField(entry);
	if (field) {
		for (const message of messages) addFieldError(fieldErrors, field, message);
	} else {
		globalErrors.push(...messages);
	}
}

function errorField(entry: Record<string, unknown>): string | undefined {
	if (typeof entry.key === 'string') return entry.key;
	if (typeof entry.field === 'string') return entry.field;
	if (Array.isArray(entry.loc)) {
		const field = entry.loc.at(-1);
		return typeof field === 'string' || typeof field === 'number' ? String(field) : undefined;
	}
	return undefined;
}

function errorMessages(value: unknown): string[] {
	if (typeof value === 'string') return value ? [value] : [];
	if (Array.isArray(value)) return value.filter((item): item is string => typeof item === 'string');
	return [];
}

function addFieldError(
	fieldErrors: Record<string, string[]>,
	field: string,
	message: string
): void {
	(fieldErrors[field] ??= []).push(message);
}

function isRecord(value: unknown): value is Record<string, unknown> {
	return typeof value === 'object' && value !== null && !Array.isArray(value);
}
