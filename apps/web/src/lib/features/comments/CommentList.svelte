<script lang="ts">
	import type { Comment } from '$lib/api/comments';
	import EmptyState from '$lib/ui/feedback/EmptyState.svelte';
	import StatusNotice from '$lib/ui/feedback/StatusNotice.svelte';

	let { comments, loadError = null }: { comments: readonly Comment[]; loadError?: string | null } =
		$props();

	function formatDate(value: string): string {
		return new Intl.DateTimeFormat('ru-RU', {
			dateStyle: 'long',
			timeStyle: 'short'
		}).format(new Date(value));
	}
</script>

{#if loadError}
	<StatusNotice variant="error" title="Комментарии недоступны" message={loadError} />
{:else if comments.length === 0}
	<EmptyState
		title="Комментариев пока нет"
		description="Станьте первым, кто задаст вопрос или оставит отзыв."
	/>
{:else}
	<ol class="comment-list">
		{#each comments as comment (comment.id)}
			<li class="comment">
				<header class="comment__header">
					<strong>{comment.author.display_name}</strong>
					<time datetime={comment.created_at}>{formatDate(comment.created_at)}</time>
				</header>
				<p class="comment__content">{comment.content}</p>
			</li>
		{/each}
	</ol>
{/if}

<style>
	.comment-list {
		display: grid;
		gap: 1rem;
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.comment {
		padding: 1rem;
		border: 1px solid var(--border);
		border-radius: var(--radius);
		background: var(--surface);
	}

	.comment__header {
		display: flex;
		flex-wrap: wrap;
		align-items: baseline;
		justify-content: space-between;
		gap: 0.35rem 1rem;
	}

	.comment__header time {
		color: var(--text-muted);
		font-size: 0.8rem;
	}

	.comment__content {
		margin: 0.65rem 0 0;
		line-height: 1.6;
		overflow-wrap: anywhere;
		white-space: pre-wrap;
	}
</style>
