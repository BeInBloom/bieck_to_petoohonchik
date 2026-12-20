<script lang="ts">
	import { enhance } from '$app/forms';
	import type { SubmitFunction } from '@sveltejs/kit';
	import { untrack } from 'svelte';
	import Button from '$lib/ui/forms/Button.svelte';
	import FieldMessage from '$lib/ui/forms/FieldMessage.svelte';
	import FormField from '$lib/ui/forms/FormField.svelte';
	import Textarea from '$lib/ui/forms/Textarea.svelte';

	export type CommentActionData = {
		content?: string;
		commentError?: string;
		commentSuccess?: boolean;
	} | null;

	let { actionData = null }: { actionData?: CommentActionData } = $props();
	let content = $state(untrack(() => actionData?.content ?? ''));
	let pending = $state(false);
	const errorId = $props.id();

	const submit: SubmitFunction = ({ cancel, formData }) => {
		if (pending) return cancel();
		pending = true;
		const submittedContent = String(formData.get('content') ?? '');
		return async ({ result, update }) => {
			try {
				await update({ reset: false });
				content = result.type === 'success' ? '' : submittedContent;
			} finally {
				pending = false;
			}
		};
	};
</script>

<form class="comment-form" method="post" action="?/comment" use:enhance={submit}>
	<FormField
		id="comment-content"
		label="Ваш комментарий"
		hint="Не указывайте пароли и другие конфиденциальные данные."
	>
		{#snippet children(hintId)}
			<Textarea
				id="comment-content"
				name="content"
				bind:value={content}
				placeholder="Задайте вопрос об объявлении"
				rows={4}
				required
				disabled={pending}
				invalid={Boolean(actionData?.commentError)}
				aria-describedby={[hintId, actionData?.commentError ? errorId : undefined]
					.filter(Boolean)
					.join(' ') || undefined}
			/>
		{/snippet}
	</FormField>
	{#if actionData?.commentError}
		<FieldMessage id={errorId} variant="error" message={actionData.commentError} />
	{:else if actionData?.commentSuccess}
		<FieldMessage variant="success" message="Комментарий добавлен." />
	{/if}
	<div>
		<Button type="submit" disabled={pending}>
			{pending ? 'Отправляем…' : 'Добавить комментарий'}
		</Button>
	</div>
</form>

<style>
	.comment-form {
		display: grid;
		gap: 1rem;
		padding: 1.25rem;
		border: 1px solid var(--border);
		border-radius: var(--radius);
		background: var(--surface);
	}
</style>
