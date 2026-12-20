<script lang="ts">
	/* eslint-disable svelte/no-navigation-without-resolve */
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

<article class="ad-card">
	<div class="ad-card__media">
		{#if image}
			<img src={image.src} alt={image.alt ?? ad.title} loading="lazy" decoding="async" />
		{:else}
			<div class="ad-card__placeholder" role="img" aria-label="Изображение отсутствует">
				<svg viewBox="0 0 48 48" aria-hidden="true">
					<rect x="7" y="9" width="34" height="30" rx="3"></rect>
					<circle cx="18" cy="19" r="3"></circle>
					<path d="m11 35 9-10 6 6 5-5 7 9"></path>
				</svg>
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
		<p class="ad-card__description">{ad.description}</p>
		<AdMeta
			categoryName={ad.category_name}
			publishedAt={ad.published_at}
			createdAt={ad.created_at}
			status={ad.status}
		/>
		{#if actions}
			<div class="ad-card__actions">{@render actions()}</div>
		{/if}
	</div>
</article>

<style>
	.ad-card {
		display: grid;
		grid-template-columns: 9rem minmax(0, 1fr);
		overflow: hidden;
		border: 1px solid var(--border);
		border-radius: var(--radius);
		background: var(--surface);
		box-shadow: var(--shadow-sm);
		transition:
			border-color 140ms ease,
			box-shadow 140ms ease;
	}

	.ad-card:hover {
		border-color: color-mix(in srgb, var(--primary) 35%, var(--border));
		box-shadow: var(--shadow-md);
	}

	.ad-card__media {
		min-height: 100%;
		background: var(--surface-muted);
	}

	.ad-card__media img {
		display: block;
		width: 100%;
		height: 100%;
		min-height: 10rem;
		object-fit: cover;
	}

	.ad-card__placeholder {
		display: grid;
		place-items: center;
		height: 100%;
		min-height: 10rem;
		color: var(--text-muted);
	}

	.ad-card__placeholder svg {
		width: 2.75rem;
		height: 2.75rem;
		fill: none;
		stroke: currentColor;
		stroke-linecap: round;
		stroke-linejoin: round;
		stroke-width: 1.5;
	}

	.ad-card__content {
		display: grid;
		align-content: start;
		gap: 0.65rem;
		min-width: 0;
		padding: 1rem;
	}

	.ad-card__heading {
		display: flex;
		align-items: flex-start;
		justify-content: space-between;
		gap: 0.75rem;
	}

	.ad-card__title {
		min-width: 0;
		margin: 0;
		font-size: 1.075rem;
		line-height: 1.35;
		overflow-wrap: anywhere;
	}

	.ad-card__title a::after {
		position: absolute;
		inset: 0;
		content: '';
	}

	.ad-card {
		position: relative;
	}

	.ad-card__title a:focus-visible {
		outline: none;
	}

	.ad-card:has(.ad-card__title a:focus-visible) {
		outline: 3px solid color-mix(in srgb, var(--primary) 35%, transparent);
		outline-offset: 2px;
	}

	.ad-card__description {
		display: -webkit-box;
		overflow: hidden;
		margin: 0;
		color: var(--text-muted);
		font-size: 0.925rem;
		line-height: 1.5;
		overflow-wrap: anywhere;
		-webkit-box-orient: vertical;
		-webkit-line-clamp: 2;
		line-clamp: 2;
	}

	.ad-card__actions {
		position: relative;
		z-index: 1;
		display: flex;
		flex-wrap: wrap;
		gap: 0.5rem;
		margin-top: 0.25rem;
	}

	@media (max-width: 479px) {
		.ad-card {
			grid-template-columns: 6.5rem minmax(0, 1fr);
		}

		.ad-card__content {
			padding: 0.8rem;
		}

		.ad-card__heading {
			display: grid;
			gap: 0.35rem;
		}

		.ad-card__description {
			-webkit-line-clamp: 3;
			line-clamp: 3;
		}
	}
</style>
