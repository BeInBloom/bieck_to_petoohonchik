import { serverApiBaseUrl } from '$lib/server/api';

const requestHeadersToStrip = [
	'connection',
	'content-length',
	'host',
	'keep-alive',
	'proxy-authenticate',
	'proxy-authorization',
	'te',
	'trailer',
	'transfer-encoding',
	'upgrade'
];
const responseHeadersToStrip = [...requestHeadersToStrip, 'content-encoding'];

type ServerRequestInit = RequestInit & { duplex?: 'half' };

export async function proxyApiRequest(
	request: Request,
	fetcher: typeof fetch,
	baseUrl = serverApiBaseUrl()
): Promise<Response> {
	const incomingUrl = new URL(request.url);
	const apiPath = incomingUrl.pathname.slice('/api'.length);
	const target = new URL(`${baseUrl.replace(/\/+$/, '')}${apiPath}${incomingUrl.search}`);
	const headers = new Headers(request.headers);
	for (const header of requestHeadersToStrip) headers.delete(header);

	const init: ServerRequestInit = {
		method: request.method,
		headers,
		redirect: 'follow'
	};
	if (request.method !== 'GET' && request.method !== 'HEAD') {
		init.body = request.body;
		init.duplex = 'half';
	}

	const response = await fetcher(target, init);
	const responseHeaders = new Headers(response.headers);
	for (const header of responseHeadersToStrip) responseHeaders.delete(header);
	return new Response(response.body, {
		status: response.status,
		statusText: response.statusText,
		headers: responseHeaders
	});
}
