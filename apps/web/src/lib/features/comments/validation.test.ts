import { expect, test } from 'vitest';
import { validateComment } from './validation';

test.each([4999, 5000, 5001])('checks %i code points after trimming', (length) => {
	const content = '🐾'.repeat(length);
	const result = validateComment('  ' + content + '\n');
	expect(result.content).toBe(content);
	expect(result.length).toBe(length);
	expect(result.error).toBe(length > 5000 ? 'Комментарий не должен превышать 5000 символов' : null);
});

test.each(['', ' \t\n '])('rejects blank content %j', (content) => {
	expect(validateComment(content).error).toBe('Введите текст комментария.');
});

test('native form line breaks count as one character like textarea input', () => {
	expect(validateComment('а\r\nб')).toEqual({ content: 'а\nб', length: 3, error: null });
});
