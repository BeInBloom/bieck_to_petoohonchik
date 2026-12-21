<script lang="ts">
	import { resolve } from '$app/paths';
	import companions from '$lib/assets/companions.svg';
	import AdSearch from '$lib/features/catalog/AdSearch.svelte';
	import AdCardGrid from '$lib/features/catalog/AdCardGrid.svelte';
	import { buildCategoryTree } from '$lib/ui/categories/category-tree';
	import EmptyState from '$lib/ui/feedback/EmptyState.svelte';
	import StatusNotice from '$lib/ui/feedback/StatusNotice.svelte';
	import PageContainer from '$lib/ui/layout/PageContainer.svelte';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();
	const roots = $derived(buildCategoryTree(data.categories));
</script>

<svelte:head>
	<title>Питомцы и зоотовары — Pets Board</title>
	<meta
		name="description"
		content="Свежие объявления о домашних животных и зоотоварах от частных владельцев на Pets Board."
	/>
</svelte:head>

<PageContainer>
	<section class="hero" aria-labelledby="home-title">
		<div class="hero__content">
			<h1 id="home-title">Питомцы<br />и всё для них</h1>
			<AdSearch />
		</div>
		<img src={companions} alt="" width="530" height="264" />
	</section>
	{#if roots.length}
		<nav class="categories" aria-label="Категории">
			<a href={resolve('/ads')}
				><svg viewBox="0 0 24 24" aria-hidden="true"
					><path d="M6 17c0-3 4-7 6-7s6 4 6 7c0 4-4 2-6 2s-6 2-6-2Z" /><ellipse
						cx="4"
						cy="10"
						rx="2"
						ry="3"
					/><ellipse cx="9" cy="5" rx="2" ry="3" /><ellipse cx="15" cy="5" rx="2" ry="3" /><ellipse
						cx="20"
						cy="10"
						rx="2"
						ry="3"
					/></svg
				>Все категории</a
			>
			{#each roots as category (category.id)}
				<a href={resolve(`/ads?category=${category.id}` as '/ads')}>{category.name}</a>
			{/each}
		</nav>
	{/if}
	<section aria-labelledby="latest-ads-title">
		<header class="latest-heading">
			<h2 id="latest-ads-title">Свежие объявления</h2>
			<a href={resolve('/ads')} aria-label="Все объявления"
				><span>Все<span class="all-long">&nbsp;объявления</span></span><span
					class="arrow"
					aria-hidden="true">→</span
				></a
			>
		</header>
		{#if data.loadError}
			<StatusNotice variant="error" title="Объявления недоступны" message={data.loadError} />
		{:else if !data.ads.length}
			<EmptyState
				title="Объявлений пока нет"
				description="Здесь можно рассказать о питомце или предложить зоотовары."
				actionLabel="Подать объявление"
				actionHref="/ads/new"
			/>
		{:else}
			<AdCardGrid ads={data.ads} />
		{/if}
	</section>
</PageContainer>

<style>
	.hero {
		position: relative;
		display: grid;
		align-items: center;
		padding: clamp(1.6rem, 2.4vw, 2.25rem) clamp(1.5rem, 3.5vw, 3.25rem);
		background: var(--lavender);
		border-radius: 24px;
	}
	.hero__content {
		width: 57%;
		position: relative;
		z-index: 1;
	}
	h1 {
		font-size: clamp(2rem, 3.5vw, 2.875rem);
		line-height: 1.12;
		font-weight: 750;
		letter-spacing: -0.015em;
		margin-bottom: 1.5rem;
	}
	.hero img {
		position: absolute;
		bottom: -4%;
		right: 2%;
		width: 41%;
		max-height: 103%;
		object-fit: contain;
		object-position: bottom right;
	}
	.categories {
		display: flex;
		gap: 0.625rem;
		overflow-x: auto;
		margin: 1.5rem -0.25rem 0;
		padding: 0.25rem;
		scrollbar-width: thin;
	}
	.categories a {
		display: flex;
		align-items: center;
		justify-content: center;
		gap: 0.5rem;
		border-radius: 14px;
		min-height: 48px;
		flex: auto;
		background: var(--surface-muted);
		padding: 0.75rem 1.25rem;
		white-space: nowrap;
		font-weight: 750;
		transition: background 0.15s;
	}
	.categories a:hover {
		background: var(--lavender);
	}
	.categories svg {
		width: 23px;
		fill: var(--lime);
		stroke: var(--text);
		stroke-width: 1.8;
	}
	.latest-heading {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 0.5rem;
		margin: 2rem 0 1.25rem;
	}
	.latest-heading h2 {
		font: 700 clamp(1.4rem, 2.1vw, 1.875rem)/1.2 var(--display);
		letter-spacing: -0.015em;
	}
	.latest-heading a {
		color: var(--primary);
		font-weight: 800;
		display: flex;
		align-items: center;
		gap: 0.5rem;
		min-height: 44px;
	}
	.latest-heading a:hover {
		text-decoration: underline;
	}
	.latest-heading .arrow {
		font-size: 1.5rem;
	}
	@media (max-width: 850px) {
		.hero__content {
			width: 64%;
		}
		.hero img {
			width: 35%;
			right: 1%;
		}
		.latest-heading {
			margin: 1.25rem 0 0.75rem;
		}
	}
	@media (max-width: 680px) {
		.hero {
			padding: 1.25rem 0.875rem 1rem;
			border-radius: 18px;
		}
		.hero__content {
			width: 100%;
		}
		h1 {
			font-size: clamp(1rem, 4.9vw, 1.8rem);
			margin: 0 0 1.2rem 0.25rem;
			line-height: 1.22;
		}
		.hero img {
			width: 39%;
			bottom: 4.15rem;
			right: 2%;
			max-height: 51%;
		}
		.categories {
			margin-top: 0.75rem;
			gap: 0.5rem;
		}
		.categories a {
			padding: 0.5rem 0.85rem;
			font-size: 0.875rem;
			min-height: 44px;
		}
		.latest-heading h2 {
			font-size: clamp(0.95rem, 4.2vw, 1.4rem);
		}
		.latest-heading a {
			font-size: 0.875rem;
			gap: 0.25rem;
			line-height: 1.15;
		}
	}
	@media (max-width: 480px) {
		.all-long {
			display: none;
		}
		.latest-heading {
			margin: 0.75rem 0 0.5rem;
		}
	}
</style>
