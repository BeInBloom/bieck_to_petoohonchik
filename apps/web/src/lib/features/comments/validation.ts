export const MAX_COMMENT_LENGTH = 5000;

export function validateComment(raw: string) {
	const content = raw.replace(/\r\n?/g, '\n').trim();
	const length = Array.from(content).length;
	let error = null;
	if (!length) error = 'Введите текст комментария.';
	else if (length > MAX_COMMENT_LENGTH) {
		error = `Комментарий не должен превышать ${MAX_COMMENT_LENGTH} символов`;
	}
	return { content, length, error };
}
