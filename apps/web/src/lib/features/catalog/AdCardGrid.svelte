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
		gap: 1rem;
	}
</style>
