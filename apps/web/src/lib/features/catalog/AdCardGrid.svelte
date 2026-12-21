<script lang="ts">
	import AdCard from '$lib/ui/ads/AdCard.svelte';
	import type { PresentedAd } from './present-ad';

	let {
		ads,
		getHref = (ad: PresentedAd) => `/ads/${ad.id}`
	}: {
		ads: readonly PresentedAd[];
		getHref?: (ad: PresentedAd) => string;
	} = $props();
</script>

<div class="ad-grid">
	{#each ads as ad (ad.id)}
		<AdCard {ad} href={getHref(ad)} />
	{/each}
</div>

<style>
	.ad-grid {
		display: grid;
		gap: clamp(0.75rem, 1.5vw, 1.25rem);
		grid-template-columns: repeat(var(--columns, 4), minmax(0, 1fr));
	}
	@media (max-width: 1080px) {
		.ad-grid {
			grid-template-columns: repeat(3, minmax(0, 1fr));
		}
	}
	@media (max-width: 940px) {
		.ad-grid {
			grid-template-columns: repeat(2, minmax(0, 1fr));
		}
	}
	@media (max-width: 369px) {
		.ad-grid {
			grid-template-columns: minmax(0, 1fr);
		}
	}
</style>
