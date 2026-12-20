import { expect, type APIRequestContext } from '@playwright/test';

type MailpitMessageSummary = {
	ID: string;
	To: { Address: string }[];
};

type MailpitMessage = {
	Text: string;
};

async function listMessages(
	request: APIRequestContext,
	mailpitUrl: string
): Promise<MailpitMessageSummary[]> {
	const response = await request.get(`${mailpitUrl}/api/v1/messages?limit=200`);
	expect(response.status()).toBe(200);
	return (await response.json()).messages;
}

function messagesForEmail(messages: MailpitMessageSummary[], email: string) {
	const normalizedEmail = email.toLowerCase();
	return messages.filter((message) =>
		message.To.some((recipient) => recipient.Address.toLowerCase() === normalizedEmail)
	);
}

export async function clearMailpitMessagesForEmail(
	request: APIRequestContext,
	mailpitUrl: string,
	email: string
) {
	const messages = messagesForEmail(await listMessages(request, mailpitUrl), email);
	if (messages.length === 0) return;
	const response = await request.delete(`${mailpitUrl}/api/v1/messages`, {
		data: { IDs: messages.map((message) => message.ID) }
	});
	expect(response.status()).toBe(200);
}

export async function waitForPasswordResetUrl(
	request: APIRequestContext,
	mailpitUrl: string,
	email: string
): Promise<string> {
	let messageId: string | undefined;
	await expect
		.poll(
			async () => {
				const messages = messagesForEmail(await listMessages(request, mailpitUrl), email);
				messageId = messages[0]?.ID;
				return messageId;
			},
			{ timeout: 15_000 }
		)
		.toBeDefined();

	const response = await request.get(`${mailpitUrl}/api/v1/message/${messageId}`);
	expect(response.status()).toBe(200);
	const message: MailpitMessage = await response.json();
	const match = message.Text.match(/https?:\/\/[^\s]+\/reset-password\?token=[^\s]+/);
	expect(match, 'Password reset email should contain a reset URL').not.toBeNull();
	return match![0];
}
