<script lang="ts">
	type Props = {
		amountMinor: number | null | undefined;
		currency?: string;
		locale?: string;
	};

	let { amountMinor, currency = 'RUB', locale = 'ru-RU' }: Props = $props();

	const formatted = $derived(
		amountMinor === null || amountMinor === undefined
			? ''
			: new Intl.NumberFormat(locale, {
					style: 'currency',
					currency,
					maximumFractionDigits: 2
				}).format(amountMinor / 100)
	);
</script>

{#if amountMinor === null || amountMinor === undefined}
	<span class="price price--unknown">Цена не указана</span>
{:else}
	<data class="price" value={amountMinor / 100}>{formatted}</data>
{/if}

<style>
	.price {
		color: var(--text);
		font-size: 1.125rem;
		font-weight: 700;
		line-height: 1.35;
		white-space: nowrap;
	}

	.price--unknown {
		color: var(--text-muted);
		font-size: 0.925rem;
		font-weight: 600;
	}
</style>
