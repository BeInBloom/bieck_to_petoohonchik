<script lang="ts">
	import { resolve } from '$app/paths';
	import AdCardGrid from '$lib/features/catalog/AdCardGrid.svelte';
	import EmptyState from '$lib/ui/feedback/EmptyState.svelte';
	import StatusNotice from '$lib/ui/feedback/StatusNotice.svelte';
	import PageContainer from '$lib/ui/layout/PageContainer.svelte';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();
</script>

<svelte:head>
	<title>Последние объявления — Pets Board</title>
	<meta name="description" content="Последние объявления о животных на Pets Board." />
</svelte:head>

<PageContainer>
	<section class="latest-ads" aria-labelledby="latest-ads-title">
		<header class="latest-ads__header">
			<div>
				<h1 id="latest-ads-title">Последние объявления</h1>
				<p>Новые предложения от владельцев и тех, кто ищет питомца.</p>
			</div>
			<a class="latest-ads__all" href={resolve('/ads')}>Все объявления</a>
		</header>

		{#if data.loadError}
			<StatusNotice variant="error" title="Объявления недоступны" message={data.loadError} />
		{:else if data.ads.length === 0}
			<EmptyState
				title="Объявлений пока нет"
				description="Здесь появятся самые свежие объявления, как только их опубликуют."
				actionLabel="Открыть каталог"
				actionHref="/ads"
			/>
		{:else}
			<AdCardGrid ads={data.ads} />
		{/if}
	</section>
</PageContainer>

<style>
	.latest-ads {
		display: grid;
		gap: 1.5rem;
	}

	.latest-ads__header {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 1rem;
	}

	h1 {
		margin: 0;
		font-size: clamp(1.65rem, 4vw, 2.25rem);
		line-height: 1.2;
	}

	p {
		margin: 0.45rem 0 0;
		color: var(--text-muted);
	}

	.latest-ads__all {
		display: inline-flex;
		align-items: center;
		justify-content: center;
		min-height: 44px;
		flex: 0 0 auto;
		padding: 0.65rem 0.9rem;
		border: 1px solid var(--border);
		border-radius: var(--radius);
		background: var(--surface);
		color: var(--primary);
		font-weight: 650;
	}

	.latest-ads__all:hover {
		background: var(--surface-muted);
	}

	@media (max-width: 479px) {
		.latest-ads__header {
			align-items: stretch;
			flex-direction: column;
		}
	}
</style>
