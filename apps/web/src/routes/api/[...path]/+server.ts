import type { RequestHandler } from './$types';

import { proxyApiRequest } from '../proxy';

const proxy: RequestHandler = ({ request, fetch }) => proxyApiRequest(request, fetch);

export {
	proxy as DELETE,
	proxy as GET,
	proxy as HEAD,
	proxy as OPTIONS,
	proxy as PATCH,
	proxy as POST,
	proxy as PUT
};
