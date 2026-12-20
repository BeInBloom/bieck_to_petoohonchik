<script lang="ts">
	import { enhance } from '$app/forms';
	import { resolve } from '$app/paths';
	import type { SubmitFunction } from '@sveltejs/kit';
	import type { StaffComment } from '$lib/api/comments';
	import Button from '$lib/ui/forms/Button.svelte';
	import type { CommentModerationResult } from './comments';

	let {
		comments,
		form = null
	}: {
		comments: readonly StaffComment[];
		form?: CommentModerationResult | null;
	} = $props();

	let pendingId = $state<number | null>(null);
	const dateFormatter = new Intl.DateTimeFormat('ru-RU', {
		dateStyle: 'medium',
		timeStyle: 'short',
		timeZone: 'UTC'
	});

	const submit: SubmitFunction = ({ formData, cancel }) => {
		if (pendingId !== null) return cancel();
		pendingId = Number(formData.get('comment_id'));
		return async ({ update }) => {
			try {
				await update({ reset: false });
			} finally {
				pendingId = null;
			}
		};
	};
</script>

<div class="comment-list">
	{#each comments as comment (comment.id)}
		<article class:hidden={comment.hidden_at !== null} class="comment-card">
			<header class="comment-card__header">
				<div>
					<h2>{comment.author.display_name}</h2>
					<p>
						Комментарий №{comment.id} к
						<a href={resolve('/ads/[id]', { id: String(comment.ad_id) })}
							>объявлению №{comment.ad_id}</a
						>
					</p>
				</div>
				<span class:published={comment.hidden_at === null} class="comment-card__status">
					{comment.hidden_at === null ? 'Опубликован' : 'Скрыт'}
				</span>
			</header>

			<p class="comment-card__content">{comment.content}</p>
			<div class="comment-card__meta">
				<time datetime={comment.created_at} title="Время указано в UTC">
					Создан: {dateFormatter.format(new Date(comment.created_at))} UTC
				</time>
				{#if comment.hidden_at}
					<time datetime={comment.hidden_at} title="Время указано в UTC">
						Скрыт: {dateFormatter.format(new Date(comment.hidden_at))} UTC
					</time>
				{/if}
			</div>

			{#if form?.commentId === comment.id && !form.success}
				<p class="comment-card__error" role="alert">{form.message}</p>
			{/if}

			<form method="post" action="?/moderate" class="comment-card__actions" use:enhance={submit}>
				<input type="hidden" name="comment_id" value={comment.id} />
				<input type="hidden" name="hidden" value={comment.hidden_at === null ? 'true' : 'false'} />
				<Button
					type="submit"
					variant={comment.hidden_at === null ? 'secondary' : 'primary'}
					disabled={pendingId !== null}
				>
					{#if pendingId === comment.id}
						{comment.hidden_at === null ? 'Скрываем…' : 'Восстанавливаем…'}
					{:else}
						{comment.hidden_at === null ? 'Скрыть комментарий' : 'Вернуть комментарий'}
					{/if}
				</Button>
			</form>
		</article>
	{/each}
</div>

<style>
	.comment-list {
		display: grid;
		gap: 1rem;
	}

	.comment-card {
		display: grid;
		gap: 1rem;
		padding: 1.25rem;
		border: 1px solid var(--border);
		border-radius: calc(var(--radius) + 4px);
		background: var(--surface);
		box-shadow: var(--shadow-sm);
	}

	.comment-card.hidden {
		border-left: 4px solid var(--text-muted);
		background: color-mix(in srgb, var(--surface-muted) 45%, var(--surface));
	}

	.comment-card__header {
		display: flex;
		align-items: flex-start;
		justify-content: space-between;
		gap: 1rem;
	}

	.comment-card__header h2 {
		margin: 0;
		font-size: 1.05rem;
		overflow-wrap: anywhere;
	}

	.comment-card__header p {
		margin: 0.25rem 0 0;
		color: var(--text-muted);
		font-size: 0.875rem;
	}

	.comment-card__header a {
		color: var(--primary);
		text-decoration: underline;
		text-underline-offset: 0.18em;
	}

	.comment-card__status {
		flex-shrink: 0;
		padding: 0.25rem 0.6rem;
		border-radius: 999px;
		background: var(--surface-muted);
		color: var(--text-muted);
		font-size: 0.8rem;
		font-weight: 700;
	}

	.comment-card__status.published {
		background: #effaf5;
		color: var(--success);
	}

	.comment-card__content {
		margin: 0;
		line-height: 1.6;
		overflow-wrap: anywhere;
		white-space: pre-wrap;
	}

	.comment-card__meta {
		display: flex;
		flex-wrap: wrap;
		gap: 0.4rem 1rem;
		color: var(--text-muted);
		font-size: 0.8rem;
	}

	.comment-card__error {
		margin: 0;
		padding: 0.75rem;
		border-radius: var(--radius);
		background: #fff4f2;
		color: var(--danger);
		font-size: 0.9rem;
	}

	.comment-card__actions {
		display: flex;
		justify-content: flex-start;
	}

	@media (max-width: 479px) {
		.comment-card__header {
			flex-direction: column;
			gap: 0.65rem;
		}
	}
</style>
