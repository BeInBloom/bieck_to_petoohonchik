<script lang="ts">
	import { resolve } from '$app/paths';
	import StaffCommentList from '$lib/features/staff/StaffCommentList.svelte';
	import EmptyState from '$lib/ui/feedback/EmptyState.svelte';
	import StatusNotice from '$lib/ui/feedback/StatusNotice.svelte';
	import type { PageProps } from './$types';

	let { data, form }: PageProps = $props();
	const hiddenCount = $derived(
		data.comments.filter((comment) => comment.hidden_at !== null).length
	);
</script>

<svelte:head>
	<title>Комментарии — модерация — Pets Board</title>
</svelte:head>

<section class="comments-page" aria-labelledby="comments-title">
	<header>
		<h1 id="comments-title">Комментарии</h1>
		<p>
			Скрытые комментарии остаются доступны здесь, но не отображаются на публичной странице
			объявления.
		</p>
		{#if !data.loadError && data.comments.length > 0}
			<p class="comments-page__summary" role="status">
				Всего: {data.comments.length}. Скрыто: {hiddenCount}.
			</p>
		{/if}
	</header>

	{#if form?.success}
		<StatusNotice variant="success" message={form.message} />
	{/if}
	{#if data.loadError}
		<StatusNotice variant="error" message={data.loadError} />
		<a class="comments-page__retry" href={resolve('/staff/comments')}>Повторить загрузку</a>
	{:else if data.comments.length === 0}
		<EmptyState
			title="Комментариев пока нет"
			description="Когда пользователи начнут обсуждать объявления, комментарии появятся здесь."
		/>
	{:else}
		<StaffCommentList comments={data.comments} {form} />
	{/if}
</section>

<style>
	.comments-page {
		display: grid;
		gap: 1.25rem;
	}

	h1 {
		margin: 0;
		font-size: clamp(1.75rem, 4vw, 2.35rem);
		line-height: 1.15;
	}

	header p {
		max-width: 48rem;
		margin: 0.55rem 0 0;
		color: var(--text-muted);
	}

	header .comments-page__summary {
		font-size: 0.9rem;
		font-weight: 650;
	}

	.comments-page__retry {
		justify-self: start;
		color: var(--primary);
		font-weight: 650;
		text-decoration: underline;
		text-underline-offset: 0.2em;
	}
</style>
