<script lang="ts">
	/* eslint-disable svelte/no-navigation-without-resolve */
	import mark from '$lib/assets/favicon.svg';
	import type { Snippet } from 'svelte';
	import AdMeta from './AdMeta.svelte';
	import Price from './Price.svelte';
	import type { AdCardData } from './types';

	type Props = {
		ad: AdCardData;
		href?: string;
		actions?: Snippet;
	};

	let { ad, href, actions }: Props = $props();
	const image = $derived(ad.images?.[0]);
</script>

<article class="ad-card" id={`ad-${ad.id}`} class:compact={Boolean(actions)}>
	<div class="ad-card__media">
		{#if image}
			<img src={image.src} alt={image.alt ?? ad.title} loading="lazy" decoding="async" />
		{:else}
			<div class="ad-card__placeholder" role="img" aria-label="Изображение отсутствует">
				<img src={mark} alt="" width="52" height="44" />
			</div>
		{/if}
	</div>

	<div class="ad-card__content">
		<div class="ad-card__heading">
			<h2 class="ad-card__title">
				<a href={href ?? `/ads/${ad.id}`}>{ad.title}</a>
			</h2>
			<Price amountMinor={ad.price_minor} />
		</div>
		{#if actions}<p class="ad-card__description">{ad.description}</p>{/if}
		<AdMeta categoryName={ad.category_name} createdAt={ad.created_at} status={ad.status} />
		{#if actions}
			<div class="ad-card__actions">{@render actions()}</div>
		{/if}
	</div>
</article>

<style>
	.ad-card {
		position: relative;
		display: flex;
		flex-direction: column;
		border-radius: 16px;
		border: 1px solid var(--border);
		background: white;
		box-shadow: var(--shadow-sm);
		transition:
			box-shadow 0.16s,
			border-color 0.16s;
		scroll-margin-block: 1rem;
	}
	.ad-card:hover {
		box-shadow: var(--shadow-md);
		border-color: var(--lavender);
	}
	.ad-card__media {
		margin: 0.4rem 0.4rem 0;
		aspect-ratio: 4/3;
		border-radius: 11px;
		overflow: hidden;
		background: var(--surface-muted);
	}
	.ad-card__media > img {
		width: 100%;
		height: 100%;
		object-fit: cover;
	}
	.ad-card__placeholder {
		display: grid;
		place-items: center;
		height: 100%;
	}
	.ad-card__placeholder img {
		width: 24%;
		opacity: 0.5;
	}
	.ad-card__content {
		display: flex;
		flex: 1;
		flex-direction: column;
		gap: 0.65rem;
		padding: 1rem;
	}
	.ad-card__heading {
		display: flex;
		flex-direction: column-reverse;
		gap: 0.3rem;
		align-items: flex-start;
	}
	.ad-card__heading :global(.price) {
		font-size: clamp(1.05rem, 1.55vw, 1.35rem);
		font-weight: 850;
		letter-spacing: -0.03em;
		max-width: 100%;
		white-space: normal;
		overflow-wrap: anywhere;
	}
	.ad-card__title {
		font-weight: 730;
		font-size: 1.05rem;
		line-height: 1.35;
		overflow: hidden;
		display: -webkit-box;
		-webkit-box-orient: vertical;
		-webkit-line-clamp: 2;
		line-clamp: 2;
	}
	.ad-card__title a::after {
		position: absolute;
		inset: 0;
		content: '';
	}
	.ad-card:hover a {
		color: var(--primary);
	}
	.ad-card:has(.ad-card__title a:focus-visible) {
		outline: 3px solid var(--primary);
		outline-offset: 2px;
	}
	.ad-card__content :global(.ad-meta) {
		margin-top: auto;
		overflow-wrap: anywhere;
	}
	.ad-card__description {
		display: -webkit-box;
		overflow: hidden;
		color: var(--text-muted);
		font-size: 0.925rem;
		overflow-wrap: anywhere;
		-webkit-box-orient: vertical;
		-webkit-line-clamp: 2;
		line-clamp: 2;
	}
	.ad-card__actions {
		display: flex;
		flex-wrap: wrap;
		gap: 0.5rem;
		position: relative;
	}
	.compact {
		flex-direction: row;
		align-items: flex-start;
	}
	.compact .ad-card__media {
		width: clamp(6rem, 20%, 12rem);
		margin: 1rem 0 1rem 1rem;
	}
	.compact .ad-card__heading {
		flex-direction: row;
		justify-content: space-between;
		gap: 1rem;
	}
	@media (max-width: 600px) {
		.ad-card__content {
			padding: 0.75rem;
			gap: 0.5rem;
		}
		.ad-card__title {
			font-size: 0.925rem;
		}
		.compact {
			display: block;
		}
		.compact .ad-card__media {
			width: auto;
			margin: 0.4rem;
		}
		.compact .ad-card__heading {
			flex-direction: column;
			gap: 0.25rem;
		}
	}
</style>
