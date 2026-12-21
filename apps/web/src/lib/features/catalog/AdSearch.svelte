<script lang="ts">
	import { resolve } from '$app/paths';
	let { search = '', categoryId = null }: { search?: string; categoryId?: number | null } =
		$props();
</script>

<form class="ad-search" role="search" method="get" action={resolve('/ads')}>
	<svg viewBox="0 0 24 24" aria-hidden="true"
		><circle cx="10.5" cy="10.5" r="7.5" /><path d="m16 16 5 5" /></svg
	>
	<input
		aria-label="Поиск по объявлениям"
		name="search"
		type="search"
		value={search}
		placeholder="Что ищете?"
	/>
	{#if categoryId !== null}
		<input type="hidden" name="category" value={categoryId} />
	{/if}
	<button type="submit">Найти</button>
</form>

<style>
	.ad-search {
		display: flex;
		align-items: center;
		gap: 0.75rem;
		min-width: 0;
		background: white;
		padding: 0.375rem 0.375rem 0.375rem 1.125rem;
		border-radius: 18px;
		box-shadow: 0 2px 6px #35245b0a;
	}
	.ad-search:focus-within {
		box-shadow: 0 0 0 3px var(--primary);
	}
	svg {
		flex: none;
		width: 24px;
		stroke: var(--text);
		stroke-width: 2;
		fill: none;
		stroke-linecap: round;
	}
	input {
		flex: 1;
		min-width: 0;
		outline: none;
		font-size: 1rem;
		height: 44px;
	}
	input::placeholder {
		color: var(--text-muted);
	}
	button {
		border-radius: 13px;
		font-weight: 800;
		color: white;
		background: var(--primary);
		padding: 0.75rem 1.8rem;
		min-height: 44px;
		cursor: pointer;
		transition: background 0.15s;
	}
	button:hover {
		background: var(--primary-hover);
	}
	@media (max-width: 540px) {
		.ad-search {
			gap: 0.4rem;
			padding: 0.25rem 0.25rem 0.25rem 0.625rem;
			border-radius: 15px;
		}
		svg {
			width: 18px;
		}
		button {
			padding: 0.5rem 0.85rem;
			font-size: 0.925rem;
		}
	}
</style>
