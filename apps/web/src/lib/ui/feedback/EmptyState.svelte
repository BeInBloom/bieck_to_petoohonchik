<script lang="ts">
	/* eslint-disable svelte/no-navigation-without-resolve */
	import type { Snippet } from 'svelte';

	type Props = {
		title: string;
		description?: string;
		actionLabel?: string;
		actionHref?: string;
		actions?: Snippet;
	};

	let { title, description, actionLabel, actionHref, actions }: Props = $props();
	const baseId = $props.id();
	const titleId = `${baseId}-title`;
</script>

<section class="empty-state" aria-labelledby={titleId}>
	<svg class="empty-state__icon" viewBox="0 0 48 48" aria-hidden="true">
		<rect x="8" y="10" width="32" height="28" rx="4"></rect>
		<path d="M15 20h18M15 26h12"></path>
	</svg>
	<h2 id={titleId} class="empty-state__title">{title}</h2>
	{#if description}
		<p class="empty-state__description">{description}</p>
	{/if}
	{#if actions}
		<div class="empty-state__actions">{@render actions()}</div>
	{:else if actionLabel && actionHref}
		<a class="empty-state__action" href={actionHref}>{actionLabel}</a>
	{/if}
</section>

<style>
	.empty-state {
		display: flex;
		flex-direction: column;
		align-items: center;
		max-width: 34rem;
		margin: 0 auto;
		padding: 2.5rem 1rem;
		text-align: center;
	}

	.empty-state__icon {
		width: 3rem;
		height: 3rem;
		margin-bottom: 1rem;
		fill: var(--surface-muted);
		stroke: var(--text-muted);
		stroke-linecap: round;
		stroke-linejoin: round;
		stroke-width: 1.5;
	}

	.empty-state__title {
		margin: 0;
		font-size: 1.25rem;
		line-height: 1.3;
	}

	.empty-state__description {
		margin: 0.65rem 0 0;
		color: var(--text-muted);
		line-height: 1.55;
	}

	.empty-state__actions {
		display: flex;
		flex-wrap: wrap;
		justify-content: center;
		gap: 0.75rem;
		margin-top: 1.25rem;
	}

	.empty-state__action {
		display: inline-flex;
		align-items: center;
		min-height: 44px;
		margin-top: 1.25rem;
		padding: 0.7rem 1rem;
		border-radius: var(--radius);
		background: var(--primary);
		color: #fff;
		font-weight: 600;
	}
</style>
